# =============================================================================
# RETRODB - Game Metadata Service
# =============================================================================
# Shared helpers for game metadata merging:
#   - Rating cross-mapping (manual edit + AI fill).
#   - Game-card dict shaping for /api/games and /api/games/card-data.
#   - Metadata-apply orchestrator (apply_hybrid_metadata_to_game; its
#     docstring names the two jobs that bypass it)
#     used by routes/games.py and services/jobs/bulk_scrape.py so both
#     go through the same source-name normalization + secondary-source build
#     instead of each reaching into scraper_manager or scraper.hybrid_scraper
#     directly.
# =============================================================================

import logging
import re
from datetime import date

from services import apply_progress, rpcs3_compat
from services.game_utils import (
    map_rating,
    IMPORT_SOURCES,
    RATING_COLUMNS,
    RATING_SYSTEM_KEYS,
    generate_sort_title,
    normalize_players_value,
)
from services.image_srcset import boxart_srcset, boxart_dir_listing
from services.upscale_queue import upscale_later

logger = logging.getLogger(__name__)

# 'RP' is "Rating Pending" — not an actual maturity level. Treat it as empty
# so cross-mapping replaces it with a real rating from another system.
_RP_VALUES = frozenset({'RP', 'rp'})

# Field groups used by normalize_game_edit (Pass 42.1).
_GAME_EDIT_RATING_KEYS = RATING_COLUMNS


def cross_map_ratings(ratings):
    """Fill empty rating slots from any available rating via maturity tier.

    Args:
        ratings: dict keyed by system ('esrb', 'pegi', ...) with raw rating
                 values (strings; empty strings or None mean "missing").

    Returns:
        dict: new dict with the same keys; empty slots filled from the first
              mappable source.
    """
    result = {k: (ratings.get(k) or '') for k in RATING_SYSTEM_KEYS}
    # Snapshot the GIVEN ratings before filling. The loop writes `result` in
    # place, so reading it back made a slot filled earlier in this same pass a
    # source for later slots and tier collapse compounded — a CERO 'D' game
    # derived GRAC '15' and ClassInd '14' (both a tier low) instead of '18'
    # and '16'. RATING_SYSTEM_KEYS order is priority over the ratings the
    # caller supplied, not over ones this loop invented (Pass 59.20).
    sources = dict(result)
    for tgt_key in RATING_SYSTEM_KEYS:
        if result[tgt_key] and result[tgt_key] not in _RP_VALUES:
            continue
        for src_key in RATING_SYSTEM_KEYS:
            if src_key == tgt_key:
                continue
            src_val = sources[src_key]
            if not src_val or src_val in _RP_VALUES:
                continue
            mapped = map_rating(src_key, src_val, tgt_key)
            if mapped:
                result[tgt_key] = mapped
                break
    return result


# Year first only: in "1-5-2024" the day and the month cannot be told apart.
_TYPED_DATE_RE = re.compile(r'(\d{4})(?:[-/]\s*(\d{1,2})(?:[-/]\s*(\d{1,2}))?)?')


def _read_typed_date(value):
    """The stored form of a typed release date, or None if it cannot be read.

    A value that is not text (only a hand-made JSON body sends one) cannot be
    read either, rather than raising (PASS-59-448).
    """
    match = _TYPED_DATE_RE.fullmatch(value) if isinstance(value, str) else None
    if not match:
        return None
    parts = [int(part) for part in match.groups() if part]
    try:
        read = date(*(parts + [1, 1])[:3])
    except ValueError:
        return None
    return read.isoformat()[:(4, 7, 10)[len(parts) - 1]]


def refused_release_date(payload, normalized, stored):
    """Whether an edit must be refused for its release date (PASS-59-812).

    The stored value sent back untouched is not refused, even when it cannot
    be read, or an old row could not be edited at all.
    """
    typed = payload.get('release_date')
    return (bool(typed) and 'release_date' not in normalized
            and str(typed).strip() != str(stored or '').strip())


def normalize_game_edit(payload):
    """Sanitise a game-edit payload for an UPDATE on the games row.

    Single source of truth for the form-POST (`game_view edit_metadata`)
    and JSON (`api_game_edit`) edit paths — Pass 42.1 collapses the two
    independent normalisations that had drifted (form-POST cross-mapped
    ratings + generated sort_title; JSON did neither).

    Behaviour:
        - Strips whitespace on every string value; the empty string maps to None.
        - `release_date`: accepts `YYYY`, `YYYY-MM` or `YYYY-MM-DD`, with
          `/` or `-` and a one-digit month or day. A value that cannot be
          read is left out of the result, so no caller clears a date with it.
        - `players`: routed through `normalize_players_value` so the INTEGER
          column stays well-typed (Pass 40.6 invariant).
        - `units_sold`: routed through `scrape_ai.parse_units_sold`; junk
          or zero → None.
        - Rating cross-map: fires only on the rating keys that are
          actually present in the payload, so callers that pass a single
          rating field do not get the other systems written underneath them.
        - `sort_title`: auto-generated from `title` when `title` is provided
          and `sort_title` is empty / missing.
        - `similar_games`: comma-separated list re-joined with one space after
          each comma; empties dropped.

    Args:
        payload: dict of edit fields (raw values, possibly with surrounding
                 whitespace, possibly with the empty string for "clear").

    Returns:
        dict: shallow copy of `payload` with the transforms above applied.
              Keys absent from `payload` stay absent in the result; an
              unreadable `release_date` is dropped (see
              `refused_release_date`).
    """
    out = dict(payload)

    # Whitespace strip + empty-string-to-None on every string field.  This
    # lets callers feed `request.form.get(...).strip()` or `request.json[k]`
    # without per-field handling at the call site.
    for k in list(out.keys()):
        v = out[k]
        if isinstance(v, str):
            v = v.strip()
            out[k] = v if v != '' else None

    # release_date — a year, or a year and month, is kept as scrapers store
    # it when that is all a source knows (PASS-59-164).
    if out.get('release_date'):
        read = _read_typed_date(out['release_date'])
        if read:
            out['release_date'] = read
        else:
            del out['release_date']

    # players — INTEGER column; Pass 40.6 invariant.
    if 'players' in out:
        out['players'] = normalize_players_value(out['players'])

    # units_sold — INTEGER column; read like the AI's figures, so
    # "2,400,000" and "2.4 million" both store 2400000.
    if 'units_sold' in out:
        from scraper.scrape_ai import parse_units_sold
        out['units_sold'] = parse_units_sold(out['units_sold'])

    # similar_games — re-join with single space after comma, drop empties.
    if out.get('similar_games') and not isinstance(out['similar_games'], str):
        out['similar_games'] = None
    if out.get('similar_games'):
        out['similar_games'] = ', '.join(
            part.strip() for part in out['similar_games'].split(',')
            if part.strip()
        )

    # Rating cross-map.  Only run when at least one rating key is present
    # in the payload, and only assign back the keys the caller actually
    # included (so a JSON caller updating just `esrb_rating` does not have
    # the other eight systems written by side effect).
    rating_keys_present = [k for k in _GAME_EDIT_RATING_KEYS if k in payload]
    if rating_keys_present:
        rating_input = {
            k.replace('_rating', ''): (out.get(k) or '')
            for k in _GAME_EDIT_RATING_KEYS
        }
        mapped = cross_map_ratings(rating_input)
        for k in rating_keys_present:
            short = k.replace('_rating', '')
            mapped_value = mapped.get(short, '')
            out[k] = mapped_value if mapped_value else None

    # sort_title — generate from title if title given and sort_title blank.
    if out.get('title') and not out.get('sort_title'):
        out['sort_title'] = generate_sort_title(out['title'])

    return out


def edit_title_lock(stored_title, stored_locked, new_title, keep):
    """The `title_locked` value an edit-window save writes (PASS-59-159 §4.3).

    A title different from the stored one locks it, whatever the tick box
    says. Otherwise the "Keep this title when scraping" box decides; `keep`
    is None when the save did not send it, and the stored value stays.
    """
    if new_title and new_title != stored_title:
        return 1
    if keep is None:
        return 1 if stored_locked else 0
    return 1 if keep else 0


def import_source_for_rom_path(rom_path):
    """Classify a ROM path's import provenance.

    Returns 'clz', 'steam', 'xbox', 'psn', or None.
    """
    rp = rom_path or ''
    return next((source for prefix, source in IMPORT_SOURCES.items()
                 if rp.startswith(prefix)), None)


# Columns pulled into a game-card dict. The row must have been selected with
# these (plus the achievement/psn joins handled in the SQL).
_CARD_COLUMNS = (
    'id', 'title', 'sort_title', 'system_id', 'boxart', 'boxart_3d', 'fanart',
    'game_logo', 'genre', 'franchise', 'developer', 'publisher', 'release_date', 'modes',
    *RATING_COLUMNS,
    'critic_score', 'critic_score_count', 'user_score', 'user_score_count',
    'completion_status', 'scraped', 'has_retroachievements', 'is_bonus_disc',
)


def build_game_card(row, rpcs3_info=None):
    """Shape a games JOIN systems row into the card-data dict used by
    /api/games and /api/games/card-data.

    Args:
        row: sqlite3.Row with card columns + system_name, system_folder,
             system_type, bonus_count, version_group_id, version_count
             (PASS-59-106), earned_achievements, achievement_total,
             achievement_pct, achievement_source, psn_earned, psn_total.
        rpcs3_info: optional dict with 'earned' and 'total' from RPCS3 local
                    trophies (PS3 only).

    Returns:
        dict: card-compatible dict matching the keys both endpoints used.
    """
    import_source = import_source_for_rom_path(row['rom_path'] if 'rom_path' in row.keys() else None)

    card = {col: row[col] for col in _CARD_COLUMNS}
    card.update({
        'system_name': row['system_name'],
        'system_folder': row['system_folder'],
        'system_type': row['system_type'] or '',
        'bonus_count': row['bonus_count'],
        'version_group_id': row['version_group_id'],
        'version_count': row['version_count'],
        'import_source': import_source,
        'achievement_earned': row['earned_achievements'],
        'achievement_total': row['achievement_total'],
        'achievement_pct': row['achievement_pct'],
        'achievement_source': row['achievement_source'],
        'psn_earned': row['psn_earned'],
        'psn_total': row['psn_total'],
        'rpcs3_earned': rpcs3_info['earned'] if rpcs3_info else None,
        'rpcs3_total': rpcs3_info['total'] if rpcs3_info else None,
        'rpcs3_compat': rpcs3_compat.status_for_game(row),
    })

    # Pass FU.2 — emit pre-computed `srcset` strings so the JS card renderer
    # can pick a 160 w / 320 w variant instead of always fetching the full
    # 1080 h original. `boxart_dir_listing` memoizes one `os.scandir` per
    # request on `flask.g`, so a 500-card page does two scans total instead
    # of N × (stat + PIL.Image.open) calls.
    if card.get('boxart'):
        card['boxart_srcset'] = boxart_srcset(
            card['boxart'],
            image_type='boxart',
            existing=boxart_dir_listing('boxart'),
        )
    if card.get('boxart_3d'):
        card['boxart_3d_srcset'] = boxart_srcset(
            card['boxart_3d'],
            image_type='boxart_3d',
            existing=boxart_dir_listing('boxart_3d'),
        )

    return card


# =============================================================================
# METADATA APPLY ORCHESTRATOR
# =============================================================================
# Raw search-result `source` field values (what the per-scraper search
# routines tag their results with) vs. the short-form names
# hybrid_scraper.apply_hybrid_metadata dispatches on. Normalizing here means
# bulk callers that previously passed 'thegamesdb' straight through (bypassing
# the manager's source_map step) now actually hit the primary-source branch
# in the hybrid pipeline instead of silently falling through to fallback.
_SOURCE_NAME_MAP = {
    'thegamesdb': 'tgdb',
    'tgdb': 'tgdb',
    'igdb': 'igdb',
    'esde': 'esde',
    'rawg': 'rawg',
    'screenscraper': 'screenscraper',
    'mobygames': 'mobygames',
    'ai': 'ai',
}


def _normalize_source(source):
    """Normalize a raw search-result `source` value to hybrid_scraper's short form."""
    return _SOURCE_NAME_MAP.get(source, source)


def apply_hybrid_metadata_to_game(db_game_id, primary_source, primary_id, system_folder,
                                  explicit_secondary=None,
                                  secondary_sources=None, fill_gaps=True,
                                  force_overwrite=False, primary_data=None,
                                  keep_media=False, automatic_pick=False):
    """Apply primary-source metadata, then fill gaps from secondary scrapers.

    Entry point for the game page's Apply and the bulk scrape job. It adds
    source-name normalization, the secondary-source list, the upscale-later
    hold, the progress timer and the MobyGames catch-up start. Two jobs call
    `scraper.hybrid_scraper.apply_hybrid_metadata` directly and bypass all of
    that on purpose: Steam sync (services/jobs/platform_sync.py, passes
    `mark_scraped=False`) and the MobyGames catch-up (services/jobs/
    mobygames_catch_up.py, passes `only_source`; going through here would start
    the catch-up from inside itself). This wrapper takes neither argument. A
    step added here reaches only the paths below, not those two.

      - Manual edit (routes/games.py) passes `explicit_secondary`, the
        results the user ticked; only those sources and AI fill gaps.
      - Background bulk (services/jobs/bulk_scrape.py) passes pre-curated `primary_data` +
        `secondary_sources` directly.

    Args:
        db_game_id: Database game ID.
        primary_source: Raw or short-form source name for the primary scraper.
        primary_id: ID of the chosen primary-source result.
        system_folder: System folder (required for ES-DE and ScreenScraper).
        explicit_secondary: Optional list of user-picked secondary selections
            [{'source', 'id', 'name'}, ...], fetched by ID. Any list, even an
            empty one, forces `restrict_to_selected=True` in the underlying
            hybrid apply so unselected scrapers are skipped (PASS-59-134).
        secondary_sources: Optional pre-built secondary list (bulk paths).
        fill_gaps: If True, search remaining scrapers for any field the
            primary left empty.
        force_overwrite: If True, overwrite existing fields (full-rescrape).
        keep_media: With force_overwrite, keep media already on disk.
        primary_data: Optional pre-fetched primary-source result dict; saves
            a re-fetch round-trip.

    Returns:
        dict: {'success', 'filled_fields', 'missing_fields', 'sources_used'}
              as produced by scraper.hybrid_scraper.apply_hybrid_metadata. On
              unexpected failure, {'success': False}: the single-source routes
              can overwrite curated values, so none takes over (PASS-59-214).
    """
    from scraper.hybrid_scraper import apply_hybrid_metadata as hybrid_apply

    primary = _normalize_source(primary_source)

    if explicit_secondary is not None and secondary_sources is None:
        secondary_sources = []
        for sel in explicit_secondary:
            src = _normalize_source(sel.get('source'))
            if src != primary:
                secondary_sources.append({
                    'source': src,
                    'id': sel.get('id'),
                    'name': sel.get('name', ''),
                })
        logger.info(
            f"Using {len(secondary_sources)} explicit secondary selection(s): "
            f"{[s['source'] + ':' + s.get('name', '') for s in secondary_sources]}"
        )

    # A bulk job's timer already runs (it includes the search); this one is
    # for an apply started on its own, such as the game page's Apply.
    owns_timer = apply_progress.timing_start(f"game {db_game_id}")
    try:
        with upscale_later(db_game_id):
            return hybrid_apply(
                db_game_id=db_game_id,
                primary_source=primary,
                primary_id=primary_id,
                system_folder=system_folder,
                secondary_sources=secondary_sources or [],
                fill_gaps=fill_gaps,
                force_overwrite=force_overwrite,
                keep_media=keep_media,
                primary_data=primary_data,
                restrict_to_selected=explicit_secondary is not None,
                automatic_pick=automatic_pick,
            )
    except Exception as e:
        logger.error(f"Error in hybrid metadata apply: {e}", exc_info=True)
        return {'success': False}
    finally:
        if owns_timer:
            apply_progress.timing_end()
        # A game MobyGames passed over waits for the hour's reset (PASS-59-183).
        from services.jobs import mobygames_catch_up_job
        mobygames_catch_up_job.start_if_pending()
