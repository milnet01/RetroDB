# =============================================================================
# RETRODB - AI Fill
# =============================================================================
# Fills one game's empty metadata from the AI, with the smart overwrite
# rules, rating cross-mapping, controller-default preference and the
# scrape-history entry. The game page's AI Fill button and the bulk run on
# ROM Tools > Bulk AI Fill both use fill_game().
# =============================================================================

import json as json_lib
import logging
import os
from datetime import datetime, timezone

from services.analytics import invalidate_analytics_cache
from services.database import execute, get_db_with_context, query
from services.field_sources import credits as field_credits
from services.game_query import invalidate_filter_cache, load_game
from services.game_metadata_service import cross_map_ratings
from services.game_utils import (
    generate_sort_title, infer_rating_from_content,
    normalize_players_value,
    RATING_SYSTEM_KEYS, RATING_SYSTEMS,
)

logger = logging.getLogger(__name__)

_COUNT_OF = {'critic_score_count': 'critic_score', 'user_score_count': 'user_score'}

# The bulk run's on/off switches: switch key -> the columns it covers, in the
# order the page shows them. 'title' is the official name. Every column of
# scrape_ai.AI_FILLABLE_FIELDS is under one switch (tests/test_ai_fill_bulk.py).
FIELD_GROUPS = {
    'title': ['title'],
    'description': ['description'],
    'genre': ['genre'],
    'developer': ['developer'],
    'publisher': ['publisher'],
    'release_date': ['release_date'],
    'release_dates': ['release_dates'],
    'units_sold': ['units_sold'],
    'players': ['players'],
    'modes': ['modes'],
    'region': ['region'],
    'franchise': ['franchise'],
    'similar_games': ['similar_games'],
    'other_platforms': ['other_platforms'],
    'controller_support': ['controller_support'],
    'save_type': ['save_type'],
    'game_structure': ['game_structure'],
    'perspective': ['perspective'],
    'dimension': ['dimension'],
    'campaign': ['campaign'],
    'edition': ['edition'],
    'ratings': [RATING_SYSTEMS[k]['db_column'] for k in RATING_SYSTEM_KEYS],
    'critic_score': ['critic_score', 'critic_score_count'],
    'user_score': ['user_score', 'user_score_count'],
}


def columns_for(groups):
    """The columns under the switch keys `groups`; None (every field) for None."""
    if groups is None:
        return None
    return {col for g in groups for col in FIELD_GROUPS[g]}


def _same_value(field, new, old):
    """Do the AI's answer and the stored value say the same thing once both
    are in stored form? `1-4` players is 4, and a list is a set (PASS-59-242)."""
    if field == 'players':
        return normalize_players_value(new) == normalize_players_value(old)
    def words(text):
        return {w.strip().casefold() for w in str(text).split(',') if w.strip()}
    return words(new) == words(old)


# Columns a bulk re-run reports as still missing in the history entry: the
# facts a person looks up by hand. The scores, sales, release dates and rating
# boards other than ESRB and PEGI are left out on purpose: the AI often has no
# answer for them, and listing them would mark nearly every game as incomplete.
# Every AI_FILLABLE_FIELDS column is either here or in _NOT_TRACKED_AS_MISSING
# (tests/test_pass59_596_ai_fill_readable.py), so a new AI field forces a choice.
_TRACKED_AS_MISSING = [
    'genre', 'description', 'developer', 'publisher', 'release_date',
    'players', 'modes', 'esrb_rating', 'pegi_rating', 'region',
    'franchise', 'similar_games', 'controller_support', 'save_type',
    'game_structure', 'perspective', 'dimension', 'campaign',
    'other_platforms', 'edition',
]
_NOT_TRACKED_AS_MISSING = [
    'critic_score', 'critic_score_count', 'user_score', 'user_score_count',
    'units_sold', 'release_dates',
    *[RATING_SYSTEMS[k]['db_column'] for k in RATING_SYSTEM_KEYS
      if RATING_SYSTEMS[k]['db_column'] not in ('esrb_rating', 'pegi_rating')],
]

# Columns read back after the write and logged as an error when empty. These
# two are the ones that were once found missing after an AI fill (the
# controller and rating fix-ups write beside them); the log line is a canary,
# not a check of every column.
_READ_BACK_COLUMNS = ('esrb_rating', 'edition')

_INT_FIELDS = {'critic_score', 'critic_score_count', 'user_score', 'user_score_count',
               'units_sold', 'players'}


def fill_game(game, fields=None):
    """Ask the AI about one game (a load_game() row) and save what it fills.

    `fields` is the set of columns it may fill (see columns_for); None fills
    every field. Returns the list of fields filled (empty when the AI has no
    value to give), or None when it gave no usable answer.

    The steps, in order: ask the AI (the values shown to it are not the stored
    ones, see _prompt_values); turn its answer into `sets` (column -> new
    value); run the fix-ups that read and change `sets`; keep only the chosen
    columns; drop what changed while the AI answered; write.
    """
    game_id = game['id']
    game, listed = _fill_listed_sales(game, fields)
    from scraper.scrape_ai import (
        AI_FILLABLE_FIELDS, NoValues, NothingToAsk, PartialValues,
        get_game_details as ai_get_details,
    )
    from scraper.hybrid_scraper import get_system_default_controller_name

    ai_fields = AI_FILLABLE_FIELDS
    # User, 2026-11-04: what a person typed is never corrected by the AI.
    credited = field_credits(game.get('scrape_history'))
    hand_edited = {f for f, src in credited.items() if src == 'manual'}
    db_default_ctrl = get_system_default_controller_name(game['system_id'])
    prompt_values = _prompt_values(game, ai_fields, hand_edited, db_default_ctrl)
    # MobyGames' terms forbid feeding its content to an AI, so a value it
    # supplied is neither shown to the AI nor checked by it.
    # (Judged on the stored value, as the AI is shown similar games blank.)
    from_moby = {f for f, src in credited.items()
                 if src == 'MobyGames' and f in ai_fields and f != 'similar_games'
                 and str(game.get(f, '') or '').strip()}
    ask_fields = fields
    if from_moby:
        ask_fields = (set(fields) if fields is not None
                      else set(ai_fields) | {'title'}) - from_moby

    # The file name decides the region, so the AI is not asked (PASS-59-204).
    from scraper.filename_regions import extract_region_from_filename
    file_region = extract_region_from_filename(os.path.basename(game.get('rom_path') or ''))
    if file_region:
        prompt_values['region'] = prompt_values.get('region') or file_region

    ai_data = ai_get_details(
        game_id, game['title'], game['system_name'],
        game['system_folder'], existing_metadata=prompt_values,
        only_fields=ask_fields,
    )

    if not ai_data and not isinstance(ai_data, NoValues):
        return None

    sets, filled_fields, replaced = _answer_to_sets(
        game, ai_data, ai_fields, hand_edited, from_moby, file_region)

    # `answered` is the answer alone, as it was before any fix-up ran: a
    # fix-up that needs the official title, the mapped ratings or any other
    # fix-up's result must read `sets`, not this.
    answered = dict(sets)
    _apply_fixups(sets, filled_fields, game, ai_data, answered, ai_fields,
                  hand_edited, db_default_ctrl)

    # Every guard below covers every fix-up above it, so a new fix-up goes
    # in _apply_fixups, not after this point.
    if fields is not None:
        sets, filled_fields = _keep_chosen(sets, filled_fields, fields)

    # A field changed while the AI answered keeps its new value, and the
    # history keeps what was added meanwhile (PASS-59-257).
    now = load_game(game_id) or game
    _drop_changed_meanwhile(sets, filled_fields, replaced, game, now)
    game = {**game, 'scrape_history': now.get('scrape_history')}

    # An answer with nothing new is recorded too, so a bulk re-run does not
    # ask, and pay for, the same game again (PASS-59-586). A failed answer
    # returned above and records nothing; a game the AI was not asked about
    # costs nothing to pick again, so it is not marked done.
    history_json = (None if isinstance(ai_data, NothingToAsk)
                    else _history_json(game, filled_fields, replaced, answered,
                                       partial=isinstance(ai_data, PartialValues)))
    if history_json is not None:
        sets['scrape_history'] = history_json

    _save(game_id, sets, filled_fields)
    return listed + filled_fields


def _fill_listed_sales(game, fields):
    """(the game, the columns filled): an empty sales figure is filled from
    Wikipedia's best-seller lists first, so the AI is not asked for it
    (PASS-59-344)."""
    if game.get('units_sold') or (fields is not None and 'units_sold' not in fields):
        return game, []
    from scraper import wikipedia_sales
    from services.field_sources import _entries
    units = wikipedia_sales.units_sold(game.get('system_folder'), game.get('title'))
    if not units:
        return game, []
    history = [*_entries(game.get('scrape_history')), {
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'primary_source': wikipedia_sales.LABEL, 'sources_used': [wikipedia_sales.LABEL],
        'fields_filled': [f'units_sold ({wikipedia_sales.LABEL})'], 'fields_missing': [],
        'scrape_mode': 'sales_list'}]
    with get_db_with_context() as conn:
        written = conn.execute(
            "UPDATE games SET units_sold = ?, scrape_history = ? "
            "WHERE id = ? AND units_sold IS ? AND scrape_history IS ?",
            (units, json_lib.dumps(history), game['id'], game.get('units_sold'),
             game.get('scrape_history'))).rowcount
    if not written:
        return game, []
    invalidate_analytics_cache()
    return load_game(game['id']) or game, ['units_sold']


def _prompt_values(game, ai_fields, hand_edited, db_default_ctrl):
    """The per-field values the AI is shown. NOT what is stored: some are
    blanked so the AI answers afresh (similar games, an "exclusive" platform
    list, a default controller) and the system's curated controller replaces
    the stored one. Never use it as the game's current values."""
    from scraper.hybrid_scraper import should_use_default_controller

    shown = {field: str(game.get(field, '') or '') or '' for field in ai_fields}
    # Always re-fetch similar_games (scraper data unreliable)
    shown['similar_games'] = ''
    if ((shown.get('other_platforms', '') or '').strip().lower() == 'exclusive'
            and 'other_platforms' not in hand_edited):
        shown['other_platforms'] = ''
    if not db_default_ctrl and should_use_default_controller(shown.get('controller_support', '')):
        shown['controller_support'] = ''
    elif db_default_ctrl:
        shown['controller_support'] = db_default_ctrl
    return shown


def _answer_to_sets(game, ai_data, ai_fields, hand_edited, from_moby, file_region):
    """The AI's answer as (sets, filled_fields, replaced).

    `sets` maps column -> value, one key per column, so a later fix-up
    overrides an earlier assignment instead of appending a duplicate
    `col = ?`. `replaced` maps a corrected column to the value it had.
    """
    from scraper.field_vocabulary import VALIDATE_FIELDS

    filled_fields = []
    replaced = {}
    sets = {}
    for field, value in ai_data.items():
        if (field not in ai_fields or not value or field in from_moby
                or (field == 'region' and file_region)):
            continue
        current = str(game.get(field, '') or '').strip()
        # A count belongs to its score, so it is written only with an AI score.
        if field in _COUNT_OF and (current or game.get(_COUNT_OF[field]) or not ai_data.get(_COUNT_OF[field])):
            continue
        should_apply = False

        if not current:
            should_apply = True
        elif field == 'similar_games' and field not in hand_edited:
            should_apply = True
        elif (field == 'other_platforms' and current.lower() == 'exclusive'
              and field not in hand_edited):
            should_apply = True
        elif (field in VALIDATE_FIELDS and field not in hand_edited
              and not _same_value(field, value, current)):
            should_apply = True
            replaced[field] = current[:200]
            logger.info(f"AI fill: correcting {field}: '{current}' → '{value}'")

        if should_apply:
            if field == 'players':
                # AI is prompted to return players as a range ("1-4"), which
                # int(float()) below would reject — dropping the field. Route
                # it through the canonical normalizer (range → max int) like
                # the form/JSON/bulk edit paths do.
                value = normalize_players_value(value)
                if value is None:
                    continue
            elif field in _INT_FIELDS:
                try:
                    value = int(float(value))
                except (ValueError, TypeError, OverflowError):
                    continue
                # Pass 45.3: AI returning 0 for an int field is "unknown",
                # not a legitimate score/count of zero — skip so curated
                # or previously-scraped non-zero values survive (matches
                # the scraper-fill-only invariant in CLAUDE.md).
                if value == 0:
                    continue
            sets[field] = value
            filled_fields.append(field)

    # A sales total across several consoles comes with the sales question,
    # and fills only an empty one (PASS-59-343).
    if ai_data.get('sales_all_platforms') and not game.get('sales_all_platforms'):
        sets['sales_all_platforms'] = ai_data['sales_all_platforms']
        filled_fields.append('sales_all_platforms')

    # A name spelled like one in the library apart from capitals takes the
    # library's spelling (PASS-59-298).
    from services.normalization import use_library_spellings
    use_library_spellings(sets)

    if file_region and not game.get('region'):
        sets['region'] = file_region
    return sets, filled_fields, replaced


def _apply_fixups(sets, filled_fields, game, ai_data, answered, ai_fields,
                  hand_edited, db_default_ctrl):
    """The fix-ups that run after the answer is read: they change `sets` and
    `filled_fields` in place. Each reads `answered` (the answer alone) or the
    stored game for what a column held before, never the other's output."""
    # The AI's official name replaces the title; the old one is kept as
    # an alternate title. A locked title is never asked about
    # (scrape_ai.official_title_context), so it is never replaced.
    title_val = (game.get('title', '') or '').strip()
    official = ai_data.get('official_title')
    if official and official != title_val and not game.get('title_locked'):
        from scraper.metadata_normalizer import alt_title_entry, merge_alt_titles
        if title_val and title_val.lower() != official.lower():
            alts = merge_alt_titles(
                game.get('alternate_titles'),
                [alt_title_entry(title_val, region=ai_data.get('old_title_region'),
                                 source='ai')],
                primary_title=official)
            alts = [a for a in alts if a['title'].lower() != official.lower()]
            sets['alternate_titles'] = json_lib.dumps(alts) if alts else None
        logger.info(f"AI fill: official title '{title_val}' → '{official}'")
        sets['title'] = official
        filled_fields.append('title')
        title_val = official
    if title_val:
        new_sort = generate_sort_title(title_val)
        if new_sort and new_sort != (game.get('sort_title', '') or ''):
            sets['sort_title'] = new_sort

    # Cross-map empty rating fields from any available rating. The helper
    # treats 'RP' (Rating Pending) as empty so it gets replaced.
    effective = {
        k: answered.get(RATING_SYSTEMS[k]['db_column'])
           or (game.get(RATING_SYSTEMS[k]['db_column'], '') or '').strip()
        for k in RATING_SYSTEM_KEYS
    }
    mapped = cross_map_ratings(effective)
    # A rating the person set by hand, RP included, stays (PASS-59-599).
    for key in RATING_SYSTEM_KEYS:
        col = RATING_SYSTEMS[key]['db_column']
        if col in hand_edited:
            continue
        if mapped[key] and mapped[key] != effective[key]:
            sets[col] = mapped[key]
            filled_fields.append(col)
            logger.info(f"AI fill: auto-mapped {RATING_SYSTEMS[key]['name']} '{mapped[key]}'")

    # Content-based rating inference (fallback when still no ratings)
    has_any_rating = any(
        (answered.get(RATING_SYSTEMS[k]['db_column']) or (game.get(RATING_SYSTEMS[k]['db_column'], '') or '').strip())
        not in ('', None, 'RP', 'rp')
        for k in RATING_SYSTEM_KEYS
    )
    if not has_any_rating:
        infer_data = {f: answered.get(f) or str(game.get(f, '') or '').strip() for f in ai_fields}
        infer_data['system_folder'] = game.get('system_folder', '')
        inferred = infer_rating_from_content(infer_data)
        if inferred:
            for col, val in inferred.items():
                if col in hand_edited:
                    continue
                sets[col] = val
                filled_fields.append(col)
            logger.info(f"AI fill: inferred ratings from content ({len(inferred)} systems)")

    # Curated DB controller wins over AI/scraped data, not over a typed one.
    ctrl = answered.get('controller_support') or (game.get('controller_support', '') or '').strip()
    if db_default_ctrl and 'controller_support' not in hand_edited:
        if ctrl != db_default_ctrl:
            sets['controller_support'] = db_default_ctrl
            if 'controller_support' not in filled_fields:
                filled_fields.append('controller_support')

    franchise_val = answered.get('franchise') or (game.get('franchise', '') or '').strip()
    if franchise_val.lower() == 'standalone' and 'franchise' not in hand_edited:
        sets['franchise'] = None
        if 'franchise' in filled_fields:
            filled_fields.remove('franchise')

    other_plats = answered.get('other_platforms') or (
        '' if 'other_platforms' in hand_edited
        else (game.get('other_platforms', '') or '').strip())
    if other_plats and other_plats.lower() != 'exclusive':
        parts = [p.strip() for p in other_plats.split(',') if p.strip()]
        seen = set()
        unique = []
        for p in parts:
            if p.lower() not in seen:
                seen.add(p.lower())
                unique.append(p)
        sorted_str = ', '.join(sorted(unique))
        if sorted_str != other_plats:
            sets['other_platforms'] = sorted_str
            logger.info(f"AI fill: sorted platforms '{other_plats}' → '{sorted_str}'")


def _keep_chosen(sets, filled_fields, fields):
    """`sets` and `filled_fields` cut down to the chosen columns. The fix-ups
    can touch any column; a chosen title also lets its sort title and
    alternates through, and chosen units sold the all-platforms total."""
    allowed = set(fields)
    if 'title' in fields:
        allowed |= {'sort_title', 'alternate_titles'}
    if 'units_sold' in fields:
        allowed.add('sales_all_platforms')
    return ({col: val for col, val in sets.items() if col in allowed},
            [f for f in filled_fields if f in allowed])


def _drop_changed_meanwhile(sets, filled_fields, replaced, before, now):
    """Remove from the three collections every column whose stored value in
    `now` (read after the AI answered) differs from `before`."""
    for col in [col for col in sets if str(now.get(col) or '') != str(before.get(col) or '')]:
        del sets[col]
        replaced.pop(col, None)
        if col in filled_fields:
            filled_fields.remove(col)
    # A count is written only beside its own score.
    for count_col, score_col in _COUNT_OF.items():
        if count_col in sets and str(now.get(score_col) or '') != str(before.get(score_col) or ''):
            del sets[count_col]
            if count_col in filled_fields:
                filled_fields.remove(count_col)


def _history_json(game, filled_fields, replaced, answered, partial=False):
    """The game's scrape history with this AI fill added, as JSON; None when
    it cannot be built. The still-missing list holds _TRACKED_AS_MISSING."""
    try:
        existing_history = []
        unreadable = None
        hist_raw = game.get('scrape_history')
        if hist_raw:
            try:
                existing_history = json_lib.loads(hist_raw)
            except (ValueError, TypeError):
                unreadable = hist_raw
            if not isinstance(existing_history, list):
                existing_history, unreadable = [], hist_raw
        still_missing = [
            f for f in _TRACKED_AS_MISSING
            if not (answered.get(f) or str(game.get(f, '') or '').strip())
        ]
        history_entry = {
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'primary_source': 'AI Fill',
            'sources_used': ['AI'],
            'fields_filled': [f'{f} (AI)' for f in filled_fields],
            'fields_missing': still_missing,
            # Only 'ai_fill' marks the game done for Bulk AI Fill; a half
            # answer keeps its credits and is asked again.
            'scrape_mode': 'ai_fill_partial' if partial else 'ai_fill'
        }
        if replaced:
            history_entry['replaced'] = replaced
        if unreadable:
            # Kept as written: it may hold hand-edit credits worth recovering.
            history_entry['unreadable_history'] = unreadable
        existing_history.append(history_entry)
        return json_lib.dumps(existing_history)
    except Exception as e:
        logger.warning(f"AI fill: failed to build scrape history: {e}")
        return None


def _save(game_id, sets, filled_fields):
    """Write `sets` to the game, drop the caches that read it, and log any
    _READ_BACK_COLUMNS value that did not stick."""
    if not sets:
        return
    # The lock was read before the AI call; a title locked meanwhile
    # keeps its name, sort title and alternates (PASS-59-159 §4.3).
    locked_form = {
        'title': 'CASE WHEN title_locked = 1 THEN title ELSE COALESCE(?, title) END',
        'sort_title': 'CASE WHEN title_locked = 1 THEN sort_title '
                      'ELSE COALESCE(?, sort_title) END',
        'alternate_titles': 'CASE WHEN title_locked = 1 THEN alternate_titles ELSE ? END',
    }
    assignments = ', '.join(f'{col} = {locked_form.get(col, "?")}' for col in sets)
    execute(f"UPDATE games SET {assignments} WHERE id = ?", (*sets.values(), game_id))
    # AI fill writes genre/developer/publisher/franchise/modes/ratings, and a
    # new title, all of which feed the Library filter dropdowns — same cache
    # discipline as the edit paths in routes/games.py.
    invalidate_filter_cache()
    invalidate_analytics_cache()

    verify = query(f"SELECT {', '.join(_READ_BACK_COLUMNS)} FROM games WHERE id = ?",
                   (game_id,), one=True)
    if verify:
        for col in _READ_BACK_COLUMNS:
            if col in filled_fields and not (verify.get(col, '') or '').strip():
                logger.error(f"AI fill: VERIFICATION FAILED — {col} not persisted for game {game_id}")
