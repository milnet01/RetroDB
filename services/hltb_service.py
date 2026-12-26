# =============================================================================
# RETRODB - HowLongToBeat (HLTB) Service Layer
# =============================================================================
# Three independent concerns that used to live inside routes/games_hltb.py:
#
#   - HLTBLookup           — single-game lookup + save + clear + generic search
#   - HLTBPendingQueue     — review queue for bulk-lookup matches that need
#                            a human glance (alt-title hits, low-confidence
#                            primaries, another platform or year), and saved
#                            matches sent back for a second look
#   - HLTBBulkOrchestrator — thin wrapper over services.jobs.hltb_bulk_job
#                            that stitches in hltb_pending_matches queue depth
#
# Error semantics: each class raises a typed subclass of HLTBError carrying an
# HTTP status code. Routes catch HLTBError and map it to the error() envelope;
# callers from non-HTTP contexts (CLI, tests, future admin UI) can handle the
# exceptions directly without going through jsonify.
# =============================================================================

import json
import logging

from flask_babel import gettext as _

from services.database import query, execute

logger = logging.getLogger(__name__)

# PASS-59-363: how many alternate titles one search tries, and how long each.
_MAX_ALT_TITLES = 10
_MAX_ALT_TITLE_LEN = 200

# Queue reasons for a match the bulk job did not apply.
OTHER_GAME_REASONS = ('wrong_platform', 'wrong_year')
# Queue reasons for a match already on the game: rejecting one clears it.
STORED_REASONS = ('stored_platform', 'stored_title')


class HLTBError(Exception):
    """Base class for HLTB service errors. Carries an HTTP-friendly status code."""

    status_code = 400

    def __init__(self, message, status_code=None):
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code


class GameNotFound(HLTBError):
    status_code = 404


class NoHLTBMatch(HLTBError):
    status_code = 404


class HLTBNotAnswering(HLTBError):
    status_code = 503


class MissingPlaytime(HLTBError):
    status_code = 400


class PendingMatchNotFound(HLTBError):
    status_code = 404


def extract_alt_titles(alternate_titles_json):
    """Decode games.alternate_titles JSON into a flat list of title strings."""
    if not alternate_titles_json:
        return []
    try:
        parsed = json.loads(alternate_titles_json)
    except (ValueError, TypeError):
        return []
    if not isinstance(parsed, list):
        return []
    titles = []
    for entry in parsed:
        if isinstance(entry, dict):
            t = entry.get('title')
            if isinstance(t, str) and t.strip():
                titles.append(t.strip())
    return titles


def match_platform_text(match_platform):
    """A match's platform (a list, or text) as one comma-separated string, or
    None when empty. The one place that turns the list into text; callers that
    send it to the page use `or ''`."""
    if isinstance(match_platform, (list, tuple)):
        return ', '.join(str(p) for p in match_platform) or None
    return match_platform or None


def _lookup_source(value):
    """A source name sent by the page, or None if it is not a looked-up source."""
    return value if value in LOOKUP_SOURCES else None


def _whole_number(value):
    """An ID or count sent by the page, or None if it is not one."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _normalize_confidence(confidence):
    """A 0-100 percent, or a list holding one, as a 0-1 fraction; None stays None.

    Every source sends a percent (hltb_lookup's round(score * 100)), so 1 is
    1%, not 100% (PASS-59-249).
    """
    if isinstance(confidence, (list, tuple)):
        confidence = confidence[0] if confidence else None
    if confidence is None:
        return None
    try:
        return float(confidence) / 100.0
    except (ValueError, TypeError):
        return None


# The review page's filter buttons. Approve all / Reject all refuse any other
# value, so a missing or mistyped filter never acts on the whole queue
# (PASS-59-599).
REVIEW_FILTERS = ('all', 'alt_title', 'low_confidence', 'other_game', 'stored')


def _bulk_filter_clause(filter_value):
    """_resolve_filter_clause for a bulk approve or reject; refuses an unknown filter."""
    if filter_value not in REVIEW_FILTERS:
        raise HLTBError(_('Unknown review filter'))
    return _resolve_filter_clause(filter_value)


def _resolve_filter_clause(filter_value):
    """Map the UI filter to a (where_clause, params) pair."""
    if filter_value == 'alt_title':
        return ("WHERE reason = 'alt_title'", ())
    if filter_value == 'low_confidence':
        return ("WHERE reason = 'low_confidence'", ())
    if filter_value == 'other_game':
        return (f"WHERE reason IN ({','.join('?' * len(OTHER_GAME_REASONS))})", OTHER_GAME_REASONS)
    if filter_value == 'stored':
        return (f"WHERE reason IN ({','.join('?' * len(STORED_REASONS))})", STORED_REASONS)
    return ("", ())


def playtime_text(main_story, main_plus_sides, completionist, average=None):
    """The stored playtime text, 'Main: 6.5 hrs | Main+Extras: 8 hrs | 100%: 12 hrs',
    or None. RAWG's one figure is 'Average: 25 hrs'. A missing time is left out.
    The page builds the same text in formatHltbPlaytime (static/js/utils.js),
    which shows a missing time as '--'. services/playtime.py parses it."""
    from scraper.playtime_sources import format_playtime
    parts = []
    if main_story:
        parts.append(f"Main: {format_playtime(main_story)}")
    if main_plus_sides:
        parts.append(f"Main+Extras: {format_playtime(main_plus_sides)}")
    if completionist:
        parts.append(f"100%: {format_playtime(completionist)}")
    if average:
        parts.append(f"Average: {format_playtime(average)}")
    return ' | '.join(parts) if parts else None


def _playtime_text(found):
    """playtime_text of one lookup_playtime match."""
    return playtime_text(found['main_story'], found['main_plus_sides'], found['completionist'],
                         found.get('average'))


# Columns write_match may keep when the new value is NULL (see keep_old).
_KEEPABLE_COLUMNS = ('playtime_estimate', 'hltb_id', 'hltb_players', 'playtime_source',
                     'playtime_source_id', 'playtime_reports')

# Where a looked-up time came from (games.playtime_source). 'manual' is a time
# typed in by hand (save_manual_times).
LOOKUP_SOURCES = ('igdb', 'rawg', 'hltb')


def write_match(run, game_id, *, playtime, match_name, match_platform, confidence,
                hltb_id, players, reviewed, keep_old=(), only_unreviewed=False,
                source=None):
    """The one statement that writes a looked-up play-time match onto a game.

    run(sql, params) executes it: execute, or a job's own connection.
    match_platform is a list or text; confidence a 0-100 percent (see
    _normalize_confidence). reviewed is True once a person confirmed the match.
    keep_old names columns (from _KEEPABLE_COLUMNS) that keep their stored value
    when the new one is NULL. With no source given, keeping playtime_estimate
    keeps the three source columns too; a given source always writes them
    outright, so an IGDB or RAWG result never shows an older source's count.
    only_unreviewed leaves a confirmed match and a typed time alone.

    source is where the time came from (LOOKUP_SOURCES). hltb_id and players are
    that source's game id and count of reports: for 'hltb' (or no source, an old
    caller) they go to games.hltb_id and hltb_players, as before; for IGDB and
    RAWG they go to playtime_source_id and playtime_reports, and the HowLongToBeat
    columns are emptied, since they would link to the wrong site.
    """
    unknown = set(keep_old) - set(_KEEPABLE_COLUMNS)
    if unknown:
        raise ValueError(f'cannot keep {sorted(unknown)}')
    if source is not None and source not in LOOKUP_SOURCES:
        raise ValueError(f'unknown play-time source {source!r}')

    hltb_owned = source in (None, 'hltb')
    def slot(column, kept):
        return f"COALESCE(?, {column})" if kept else "?"

    def source_slot(column):
        return slot(column, column in keep_old
                    or (source is None and 'playtime_estimate' in keep_old))

    guard = (" AND COALESCE(hltb_match_reviewed, 0) = 0"
             " AND COALESCE(playtime_source, '') != 'manual'") if only_unreviewed else ""
    run(f"""
        UPDATE games SET
            playtime_estimate = {slot('playtime_estimate', 'playtime_estimate' in keep_old)},
            hltb_match_name = ?,
            hltb_match_platform = ?,
            hltb_match_confidence = ?,
            hltb_match_reviewed = {1 if reviewed else 0},
            hltb_id = {slot('hltb_id', hltb_owned and 'hltb_id' in keep_old)},
            hltb_players = {slot('hltb_players', hltb_owned and 'hltb_players' in keep_old)},
            playtime_source = {source_slot('playtime_source')},
            playtime_source_id = {source_slot('playtime_source_id')},
            playtime_reports = {source_slot('playtime_reports')}
        WHERE id = ?{guard}
    """, (playtime, match_name, match_platform_text(match_platform),
          _normalize_confidence(confidence),
          hltb_id if hltb_owned else None, players if hltb_owned else None,
          source, hltb_id if source else None, players if source else None, game_id))


MANUAL_TIME_MAX_HOURS = 10000


def _typed_hours(value):
    """One typed time as hours (a float), or None when the box is empty."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    try:
        hours = None if isinstance(value, bool) else float(value)
    except (TypeError, ValueError):
        hours = None
    if hours is None or not 0 <= hours <= MANUAL_TIME_MAX_HOURS:
        raise HLTBError(_('A play time must be a number of hours from 0 to %(max)s')
                        % {'max': MANUAL_TIME_MAX_HOURS})
    return hours


def hand_typed_times(main, extra, complete, loaded_text):
    """(changed, text) for the three typed boxes of an edit window.

    text is the stored play-time text those boxes give, or None for all three
    empty. changed is False when the boxes hold what the window showed when it
    opened (loaded_text, the time stored then), so a save that touched no box
    writes nothing, even when the time was replaced meanwhile or is a RAWG
    average the boxes cannot show. Raises HLTBError(400) for a bad box.
    """
    from services.playtime import playtime_boxes
    hours = [_typed_hours(v) for v in (main, extra, complete)]
    shown = playtime_boxes(loaded_text)
    unchanged = all((round(typed, 2) if typed else None) == shown[key]
                    for typed, key in zip(hours, ('main', 'extra', 'complete')))
    return (not unchanged), playtime_text(*hours)


def save_manual_times(game_id, main, extra, complete):
    """Store hand-typed play times; the server half of the edit windows' boxes.

    main, extra, complete are the Main, Main+Extras and 100% boxes: hours as a
    number or numeric text, 0 to 10000, or None / '' for an empty box (0 counts
    as empty). Raises HLTBError(400) for any other value and GameNotFound for an
    unknown game. All three empty clears the time and its source. Otherwise the
    time is stored with source 'manual', no source id or report count, no
    HowLongToBeat match, and the match marked confirmed, so the bulk lookup
    leaves it alone. Returns True when the game changed, False when the typed
    boxes give the text already stored (an unchanged save writes nothing).
    """
    hours = [_typed_hours(v) for v in (main, extra, complete)]
    row = query("SELECT playtime_estimate FROM games WHERE id = ?", (game_id,), one=True)
    if not row:
        raise GameNotFound(_('Game not found'))
    text = playtime_text(*hours)
    if (text or None) == (row['playtime_estimate'] or None):
        return False
    if text is None:
        execute("""
            UPDATE games SET playtime_estimate = NULL, playtime_source = NULL,
                playtime_source_id = NULL, playtime_reports = NULL,
                hltb_match_name = NULL, hltb_match_platform = NULL,
                hltb_match_confidence = NULL, hltb_match_reviewed = 0,
                hltb_id = NULL, hltb_players = NULL
            WHERE id = ?
        """, (game_id,))
    else:
        execute("""
            UPDATE games SET playtime_estimate = ?, playtime_source = 'manual',
                playtime_source_id = NULL, playtime_reports = NULL,
                hltb_match_name = NULL, hltb_match_platform = NULL,
                hltb_match_confidence = NULL, hltb_match_reviewed = 1,
                hltb_id = NULL, hltb_players = NULL
            WHERE id = ?
        """, (text, game_id))
    _drop_listing_caches()
    _drop_queued(game_id)
    return True


def _lookup_reply(found):
    """One lookup_playtime match as the lookup route sends it. hltb_id and
    source_id are the same number: the source's id for the game."""
    return {
        'hltb_id': found.get('game_id'),
        'source': found.get('source'),
        'source_id': found.get('game_id'),
        'reports': found.get('players'),
        'players': found.get('players'),
        'playtime': _playtime_text(found),
        'match_name': found['match_name'],
        'match_platform': match_platform_text(found.get('match_platform')) or '',
        'confidence': found['match_confidence'],
        'platform_mismatch': found.get('platform_mismatch', False),
        'release_year': found.get('release_world'),
        'main_story': found['main_story'],
        'main_plus_sides': found['main_plus_sides'],
        'completionist': found['completionist'],
        'average': found.get('average'),
    }


def _search_reply(found):
    """One lookup_playtime match as the search route sends it: times as text."""
    from scraper.playtime_sources import format_playtime

    def text(key):
        return format_playtime(found[key]) if found.get(key) else None

    return {
        'hltb_id': found.get('game_id'),
        'source': found.get('source'),
        'source_id': found.get('game_id'),
        'reports': found.get('players'),
        'players': found.get('players'),
        'main_story': text('main_story'),
        'main_extra': text('main_plus_sides'),
        'completionist': text('completionist'),
        'average': text('average'),
        'match_name': found.get('match_name', ''),
        'match_platform': found.get('match_platform', ''),
        'confidence': found.get('match_confidence', 0),
        'platform_mismatch': found.get('platform_mismatch', False),
        'release_year': found.get('release_world'),
    }


def _drop_listing_caches():
    """Filters and analytics read play time: drop their caches after a write."""
    from services.analytics import invalidate_analytics_cache
    from services.game_query import invalidate_filter_cache
    invalidate_filter_cache()
    invalidate_analytics_cache()


def _drop_queued(game_id):
    """Drop a game's queued match once a person sets or clears its match, so a
    stale row cannot later clear or replace that choice (PASS-59-371)."""
    execute("DELETE FROM hltb_pending_matches WHERE game_id = ?", (game_id,))


def stored_match_problem(game):
    """Why a saved match looks wrong: a queue reason, or None."""
    from scraper.hltb_lookup import SYSTEM_TO_HLTB_PLATFORM, on_platform
    from scraper.playtime_sources import TITLE_FLOOR, title_score

    # A saved platform is judged by HowLongToBeat's platform names; IGDB's and
    # RAWG's are spelled differently, so only a HowLongToBeat match is.
    wanted = None
    if game.get('playtime_source') in (None, 'hltb'):
        wanted = SYSTEM_TO_HLTB_PLATFORM.get((game['system_folder'] or '').lower())
    if wanted and game['hltb_match_platform'] \
            and not on_platform(wanted, game['hltb_match_platform']):
        return 'stored_platform'
    titles = [game['title']] + extract_alt_titles(game['alternate_titles'])
    if not any(title_score(t, game['hltb_match_name']) >= TITLE_FLOOR for t in titles):
        return 'stored_title'
    return None


class HLTBLookup:
    """Single-game HLTB lookup, save, clear, and generic search."""

    def lookup(self, game_id, search_title=None, preview=False):
        """Look up playtime for one game. Writes to the DB unless preview=True.

        Raises GameNotFound if the game row doesn't exist.
        Raises NoHLTBMatch if HLTB has no match for the search title.
        """
        from scraper.playtime_sources import HLTBUnavailable, lookup_playtime, release_year

        game = query("""
            SELECT g.*, s.folder AS system_folder, s.name AS system_name
            FROM games g
            JOIN systems s ON g.system_id = s.id
            WHERE g.id = ?
        """, (game_id,), one=True)

        if not game:
            raise GameNotFound(_('Game not found'))

        title = str(search_title or '').strip() or game['title']
        # The stored IGDB id and alternate titles stand for the game's own
        # title; typed text is searched as typed.
        own = title.casefold() == (game.get('title') or '').strip().casefold()
        alt_titles = extract_alt_titles(game.get('alternate_titles')) if own else None

        try:
            result = lookup_playtime(title, game['system_folder'],
                                     year=release_year(game.get('release_date')),
                                     alternate_titles=alt_titles, raise_unavailable=True,
                                     igdb_id=game.get('igdb_id') if own else None,
                                     platform_name=game.get('system_name'))
        except HLTBUnavailable:
            raise HLTBNotAnswering(_('The play time sources are not answering. Try again later.')) from None

        if not result:
            raise NoHLTBMatch(_('No play time found for "%(title)s"') % {'title': title})

        reply = _lookup_reply(result)
        playtime_str = reply['playtime']

        if playtime_str and not preview:
            write_match(execute, game_id, playtime=playtime_str,
                        match_name=result['match_name'],
                        match_platform=result.get('match_platform'),
                        confidence=result['match_confidence'],
                        hltb_id=result.get('game_id'), players=result.get('players'),
                        reviewed=False, source=result.get('source'))
            _drop_listing_caches()
            # An older queued row must not later clear or replace this match.
            _drop_queued(game_id)

        return {
            **reply,
            'search_term_used': result.get('search_term_used'),
            'matched_via_alternate': result.get('matched_via_alternate', False),
            'choices': [_lookup_reply(c) for c in result.get('choices', [])],
        }

    def search(self, search_query, system_folder, year=None,
               alternate_titles=None, game_id=None):
        """Generic HLTB search by title. Does not write to the DB.

        If `alternate_titles` is omitted and `game_id` is supplied, the game's
        stored alt titles are loaded from the DB as a fallback, but only when
        the query is the game's own title: typed text is searched as typed.

        Raises HLTBError(400) if no search query is provided.
        Raises NoHLTBMatch if HLTB has no match.
        """
        from scraper.playtime_sources import HLTBUnavailable, lookup_playtime

        q = str(search_query or '').strip()
        if not q:
            raise HLTBError(_('No search query provided'))

        # Capped (PASS-59-363): each title is a request to an outside service,
        # and the caller chooses the list.
        alts = [str(t).strip()[:_MAX_ALT_TITLE_LEN]
                for t in alternate_titles if str(t).strip()][:_MAX_ALT_TITLES] \
            if isinstance(alternate_titles, list) else []

        # The query is the game's own title: look it up by its IGDB id, and
        # fall back to its stored alternate titles. Typed text is searched as typed.
        igdb_id = platform_name = None
        if game_id is not None:
            try:
                row = query(
                    "SELECT g.title, g.alternate_titles, g.igdb_id, s.name AS system_name "
                    "FROM games g JOIN systems s ON g.system_id = s.id WHERE g.id = ?",
                    (int(game_id),), one=True,
                )
                if row and (row.get('title') or '').strip().casefold() == q.casefold():
                    igdb_id = row.get('igdb_id')
                    platform_name = row.get('system_name')
                    if not alts:
                        alts = extract_alt_titles(row.get('alternate_titles'))
            except (ValueError, TypeError):
                pass

        # Default folder 'ps4' preserves legacy behaviour — PSN trophy pages
        # call this endpoint without knowing the system folder.
        folder = (str(system_folder) if system_folder is not None else '').strip() or 'ps4'
        year_str = (str(year) if year is not None else '').strip() or None

        try:
            result = lookup_playtime(q, folder, year=year_str,
                                     alternate_titles=alts or None, raise_unavailable=True,
                                     igdb_id=igdb_id, platform_name=platform_name)
        except HLTBUnavailable:
            raise HLTBNotAnswering(_('The play time sources are not answering. Try again later.')) from None

        if not result:
            raise NoHLTBMatch(_('No play time found for "%(query)s"') % {'query': q})

        return {
            **_search_reply(result),
            'search_term_used': result.get('search_term_used'),
            'matched_via_alternate': result.get('matched_via_alternate', False),
            'choices': [_search_reply(c) for c in result.get('choices', [])],
        }

    def save_result(self, game_id, payload):
        """Persist HLTB playtime + match info onto the games row.

        Raises MissingPlaytime if `payload['playtime']` is missing / empty.
        """
        playtime = payload.get('playtime')
        if not playtime:
            raise MissingPlaytime(_('No playtime provided'))
        if not query("SELECT 1 FROM games WHERE id = ?", (game_id,), one=True):
            raise GameNotFound(_('Game not found'))

        write_match(execute, game_id, playtime=playtime,
                    match_name=payload.get('match_name'),
                    match_platform=payload.get('match_platform'),
                    confidence=payload.get('confidence'),
                    hltb_id=_whole_number(payload.get('hltb_id')),
                    players=_whole_number(payload.get('players')),
                    reviewed=True, source=_lookup_source(payload.get('source')))
        _drop_listing_caches()
        _drop_queued(game_id)

    def clear(self, game_id):
        """Clear HLTB playtime + match fields on a games row."""
        execute("""
            UPDATE games SET
                playtime_estimate = NULL,
                hltb_match_name = NULL,
                hltb_match_platform = NULL,
                hltb_match_confidence = NULL,
                hltb_match_reviewed = 0,
                hltb_id = NULL,
                hltb_players = NULL,
                playtime_source = NULL,
                playtime_source_id = NULL,
                playtime_reports = NULL
            WHERE id = ?
        """, (game_id,))
        _drop_listing_caches()
        _drop_queued(game_id)


class HLTBPendingQueue:
    """Pending-match review queue: list, approve / reject, approve-all / reject-all."""

    def list(self):
        """Return every queued pending match, joined with game + system info."""
        rows = query("""
            SELECT p.id, p.game_id, p.hltb_id, p.source, p.match_name, p.match_platform,
                   p.confidence, p.players, p.playtime, p.main_story, p.main_plus_sides,
                   p.completionist, p.search_term_used, p.matched_via_alternate,
                   p.reason, p.created_at,
                   g.title AS game_title, s.name AS system_name
            FROM hltb_pending_matches p
            JOIN games g ON p.game_id = g.id
            JOIN systems s ON g.system_id = s.id
            ORDER BY p.reason, g.title
        """)
        items = []
        for r in rows or []:
            d = dict(r)
            d['matched_via_alternate'] = bool(d.get('matched_via_alternate'))
            items.append(d)
        return items

    def _apply(self, pending_row):
        # queue_stored_suspects queues a saved match without its source ID or
        # report count, so applying that row must not erase them.
        keep = (('hltb_id', 'hltb_players', 'playtime_source_id', 'playtime_reports')
                if pending_row.get('reason') in STORED_REASONS else ())
        write_match(execute, pending_row['game_id'],
                    playtime=pending_row.get('playtime'),
                    match_name=pending_row.get('match_name'),
                    match_platform=pending_row.get('match_platform'),
                    confidence=pending_row.get('confidence'),
                    hltb_id=pending_row.get('hltb_id'),
                    players=pending_row.get('players'),
                    reviewed=True,
                    keep_old=keep,
                    source=_lookup_source(pending_row.get('source')))
        _drop_listing_caches()
        execute("DELETE FROM hltb_pending_matches WHERE id = ?", (pending_row['id'],))

    def approve(self, pending_id, choice=None):
        """Apply one pending match to its game row and drop it from the queue.
        choice, a lookup result the person picked instead, is saved in its place.

        Raises PendingMatchNotFound if the queue row is missing.
        Raises MissingPlaytime if choice has no playtime.
        """
        row = query("SELECT * FROM hltb_pending_matches WHERE id = ?",
                    (pending_id,), one=True)
        if not row:
            raise PendingMatchNotFound(_('Pending match not found'))
        if choice is None:
            self._apply(dict(row))
            return
        lookup_service.save_result(row['game_id'], choice)
        execute("DELETE FROM hltb_pending_matches WHERE id = ?", (pending_id,))

    def reject(self, pending_id):
        """Drop one pending match from the queue. Rejecting a saved match
        also clears it from the game."""
        row = query("SELECT game_id, reason FROM hltb_pending_matches WHERE id = ?",
                    (pending_id,), one=True)
        if row and row['reason'] in STORED_REASONS:
            lookup_service.clear(row['game_id'])
        execute("DELETE FROM hltb_pending_matches WHERE id = ?", (pending_id,))

    def approve_all(self, filter_value):
        """Apply every pending match matching the filter. Returns the count applied."""
        where, params = _bulk_filter_clause(filter_value)
        rows = query(f"SELECT * FROM hltb_pending_matches {where}", params)
        applied = 0
        for r in rows or []:
            # A time typed meanwhile takes its game's row off the queue.
            if not query("SELECT 1 FROM hltb_pending_matches WHERE id = ?", (r['id'],), one=True):
                continue
            self._apply(dict(r))
            applied += 1
        return applied

    def reject_all(self, filter_value):
        """Drop every pending match matching the filter. Returns the count dropped."""
        where, params = _bulk_filter_clause(filter_value)
        rows = query(f"SELECT id, game_id, reason FROM hltb_pending_matches {where}",
                     params)
        for row in rows or []:
            if row['reason'] in STORED_REASONS:
                lookup_service.clear(row['game_id'])
            # By id, not by filter: a match queued meanwhile was never seen.
            execute("DELETE FROM hltb_pending_matches WHERE id = ?", (row['id'],))
        return len(rows or [])

    def _stored_suspects(self):
        """Saved matches with a time that look wrong, as (row, reason). Skips a
        match a person approved and a game already waiting in the queue."""
        rows = query("""
            SELECT g.id, g.title, g.alternate_titles, g.playtime_estimate,
                   g.playtime_source, g.hltb_match_name, g.hltb_match_platform, g.hltb_match_confidence,
                   s.folder AS system_folder
            FROM games g
            JOIN systems s ON g.system_id = s.id
            WHERE g.playtime_estimate IS NOT NULL AND g.playtime_estimate != ''
              AND g.hltb_match_name IS NOT NULL AND g.hltb_match_name != ''
              AND g.hltb_match_reviewed = 0
              AND g.id NOT IN (SELECT game_id FROM hltb_pending_matches)
        """)
        found = []
        for row in rows or []:
            reason = stored_match_problem(row)
            if reason:
                found.append((row, reason))
        return found

    def count_stored_suspects(self):
        """How many saved matches queue_stored_suspects would queue."""
        return len(self._stored_suspects())

    def queue_stored_suspects(self):
        """Send suspect saved matches to the queue. The games do not change
        until a person decides. Returns the count queued."""
        found = self._stored_suspects()
        for row, reason in found:
            confidence = row['hltb_match_confidence']
            execute("""
                INSERT INTO hltb_pending_matches
                    (game_id, match_name, match_platform, confidence, playtime, reason, source)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(game_id) DO NOTHING
            """, (row['id'], row['hltb_match_name'], row['hltb_match_platform'],
                  None if confidence is None else confidence * 100,
                  row['playtime_estimate'], reason, row['playtime_source']))
        return len(found)


class HLTBBulkOrchestrator:
    """Thin wrapper around services.jobs.hltb_bulk_job that stitches in queue depth."""

    def start(self, only_missing=True, confidence_threshold=95):
        from services.jobs import hltb_bulk_job
        return hltb_bulk_job.start(only_missing=only_missing,
                                   confidence_threshold=confidence_threshold)

    def status(self):
        from services.jobs import hltb_bulk_job
        status = hltb_bulk_job.get_status()
        queue_row = query("SELECT COUNT(*) AS c FROM hltb_pending_matches",
                          (), one=True)
        status['pending_review'] = queue_row['c'] if queue_row else 0
        return status

    def cancel(self):
        from services.jobs import hltb_bulk_job
        return hltb_bulk_job.cancel()


# Module-level singletons. Stateless classes, so one shared instance is fine.
lookup_service = HLTBLookup()
pending_queue = HLTBPendingQueue()
bulk_orchestrator = HLTBBulkOrchestrator()
