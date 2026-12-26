# =============================================================================
# RETRODB - Game cleanup
# =============================================================================
# Game-centric cleanup operations driven by /api/maintenance/*:
#
#   clean_missing_roms()  — drop games whose ROM files no longer exist on disk
#   clear_clz_imports()   — drop every game with a clz_import/ placeholder path
#   clear_scraped_data()  — null scraped metadata columns + reset titles
#   fix_labels(), fix_release_dates(), fix_ai_region_mismatches() — tidy stored
#                           names, dates and AI regions
#   delete_games_detached() — the one "unlink, then delete" every removal uses
# =============================================================================

import functools
import logging
import os

from services.database import execute, get_db, get_db_with_context, query
from services.game_utils import IMPORT_SOURCES, RATING_COLUMNS, reset_game_title_from_filename
from services.media_cleanup import GAMES_MEDIA_SQL, delete_game_images, unshared_media
from services.normalization import canonicalize_metadata
from services.release_dates import source_date
from services import upscale_queue

logger = logging.getLogger(__name__)


# Virtual rom_path prefixes for games imported from external platforms —
# these have no on-disk ROM, so don't treat them as "missing".
VIRTUAL_ROM_PREFIXES = tuple(IMPORT_SOURCES)

# How many removed games the two clean-up actions list back to the page. The
# page counts the rest from the list it receives, so this is the only copy.
REMOVED_PREVIEW_LIMIT = 50


_SCRAPED_FIELDS = (
    'description', 'genre', 'publisher', 'developer', 'release_date',
    'players', 'modes', 'perspective', 'dimension', 'game_structure',
    *RATING_COLUMNS, 'region',
    'franchise', 'similar_games', 'playtime_estimate', 'controller_support',
    'save_type', 'critic_score', 'critic_score_count', 'user_score',
    'user_score_count', 'units_sold', 'sales_all_platforms', 'release_dates', 'boxart', 'boxart_3d', 'screenshots', 'fanart',
    'game_logo', 'boxart_back', 'video', 'manual', 'moby_score', 'mobygames_id', 'box_scans',
    'rating', 'campaign', 'edition', 'other_platforms', 'alternate_titles',
    'hltb_match_name', 'hltb_match_platform', 'hltb_match_confidence', 'hltb_id',
    'hltb_players', 'playtime_source', 'playtime_source_id', 'playtime_reports',
)


def scraped_fields_null_clause():
    """The SET list that empties every scraped field: bulk Clear Scraped Data
    and the game page's Reset both use it, so they clear the same fields
    (PASS-59-415). The names are this module's constants, never input."""
    # The "match reviewed" mark goes with the match; the column holds no NULL.
    return ', '.join([f"{field} = NULL" for field in _SCRAPED_FIELDS]
                     + ['hltb_match_reviewed = 0'])


def delete_games_detached(conn, game_ids):
    """Delete these games on `conn`, first unlinking every row that points at
    them: bonus discs lose their parent and PSN games their link. A new table
    that points at games is unlinked here, once. The caller owns the
    transaction and the clean-up after it (after_removal)."""
    ids = list(game_ids)
    CHUNK = 500   # SQLite caps host parameters near 999
    for start in range(0, len(ids), CHUNK):
        chunk = ids[start:start + CHUNK]
        placeholders = ','.join('?' * len(chunk))
        conn.execute(
            f"UPDATE games SET parent_game_id = NULL, is_bonus_disc = 0 "
            f"WHERE parent_game_id IN ({placeholders})", chunk)
        conn.execute(
            f"UPDATE psn_games SET linked_game_id = NULL, link_set_by_hand = 0 "
            f"WHERE linked_game_id IN ({placeholders})", chunk)
        conn.execute(f"DELETE FROM games WHERE id IN ({placeholders})", chunk)


# Files a ROM folder holds that are not games. Hidden ones are covered by the
# dot rule in _is_empty_dir.
_FOLDER_LEFTOVERS = frozenset({'systeminfo.txt', 'thumbs.db', 'ehthumbs.db', 'desktop.ini'})


def _is_empty_dir(path):
    """True when path is a directory holding nothing but hidden files and
    leftovers (or cannot be listed)."""
    try:
        with os.scandir(path) as it:
            return all(entry.name.startswith('.') or entry.name.lower() in _FOLDER_LEFTOVERS
                       for entry in it)
    except OSError:
        return True


def _is_gone(rom_path):
    """True only when the disk says nothing is at rom_path. A link to a drive
    that is away is still there, and any other error means we cannot tell."""
    try:
        os.stat(rom_path)
    except FileNotFoundError:
        return not os.path.lexists(rom_path)
    except OSError:
        return False
    return False


def clean_missing_roms():
    """Remove games from the DB whose rom_path is not a real, present file.

    Returns (removed_count, removed_games_preview) where the preview is
    capped at the first REMOVED_PREVIEW_LIMIT removals for UI display.

    Pass 32.4: one SELECT to enumerate candidates, filesystem checks in
    Python, then one single-transaction batched UPDATE/DELETE so we never
    leave the DB with orphan parent_game_id references if interrupted.
    """
    games = query("SELECT id, title, rom_path FROM games")

    missing = []
    for game in games:
        rom_path = game['rom_path']
        if not rom_path:
            continue
        if rom_path.startswith(VIRTUAL_ROM_PREFIXES):
            continue
        if _is_gone(rom_path):
            # Guard against a transiently-offline mount (NFS / USB / external
            # drive): if the ROM's own parent directory is also gone, the
            # file's absence is ambiguous and could be an unmounted share —
            # skip it rather than risk mass-deleting an entire library. A
            # genuinely-removed ROM leaves its parent directory intact, so it
            # is still caught. The user can re-scan once the mount is back.
            # Only apply the guard when there IS a parent dir to test — a bare
            # filename (dirname == '') has no mount to check, so fall through
            # and treat its absence as genuinely-missing.
            #
            # The same ambiguity holds when the parent exists but is empty: an
            # unplugged drive leaves its empty mount folder behind, perhaps
            # with a stray file in it, so a ROM kept directly in the drive's
            # top folder looks just like a deleted one. A folder that still
            # holds other files is a live folder, so a ROM missing from it is
            # genuinely gone.
            parent = os.path.dirname(rom_path)
            if parent and (not os.path.isdir(parent) or _is_empty_dir(parent)):
                continue
            missing.append({
                'id': game['id'],
                'title': game['title'],
                'path': rom_path,
            })

    if not missing:
        return 0, []

    missing_ids = [m['id'] for m in missing]

    # One transaction for the reads and the deletes (chunked for SQLite's
    # host-parameter cap). The write lock is taken first, so no game can be
    # renamed between reading its path and deleting it.
    rows = []
    checked = {m['id']: m['path'] for m in missing}
    with get_db_with_context() as conn:
        conn.execute("BEGIN IMMEDIATE")
        for start in range(0, len(missing_ids), 500):
            chunk = missing_ids[start:start + 500]
            rows += conn.execute(
                f"SELECT * FROM games WHERE id IN ({','.join('?' * len(chunk))})",
                chunk).fetchall()
        # A game renamed since its file was looked for is kept.
        renamed = {row['id'] for row in rows if row['rom_path'] != checked[row['id']]}
        rows = [row for row in rows if row['id'] not in renamed]
        missing = [m for m in missing if m['id'] not in renamed]
        delete_games_detached(conn, [m['id'] for m in missing])

    if not missing:
        return 0, []
    after_removal(rows)
    for m in missing:
        logger.info(f"Removed missing ROM: {m['title']} ({m['path']})")

    return len(missing), missing[:REMOVED_PREVIEW_LIMIT]


def clear_clz_imports():
    """Delete every game whose rom_path begins with clz_import/.

    Returns (removed_count, removed_games_preview) — preview is the first
    REMOVED_PREVIEW_LIMIT titles by alphabetical order.
    """
    count_row = query("SELECT COUNT(*) as count FROM games WHERE rom_path LIKE 'clz_import/%'", one=True)
    count = count_row['count'] if count_row else 0

    if count == 0:
        return 0, []

    clz_games = query(
        "SELECT id, title, rom_path FROM games WHERE rom_path LIKE 'clz_import/%' ORDER BY title LIMIT ?",
        (REMOVED_PREVIEW_LIMIT,),
    )
    removed_games = [{'id': g['id'], 'title': g['title'], 'path': g['rom_path']} for g in clz_games]

    # One transaction, so an interruption leaves no half-cleared links
    # (PASS-59-548).
    with get_db_with_context() as conn:
        rows = conn.execute("SELECT * FROM games WHERE rom_path LIKE 'clz_import/%'").fetchall()
        delete_games_detached(conn, [row['id'] for row in rows])
    after_removal(rows)
    logger.info(f"Removed {count} CLZ Import games")

    return count, removed_games


def after_removal(rows):
    """Delete the removed games' pictures and other files, except any another
    row still names, and refresh the library's filter lists, as deleting one
    game does (PASS-59-548). Runs after the rows' DELETE, so a failure
    strands only files the orphan sweep reclaims."""
    from services.game_query import invalidate_filter_cache
    from services.media_cleanup import delete_unshared_media
    invalidate_filter_cache()
    for row in rows:
        try:
            delete_unshared_media(row)
        except Exception as exc:
            logger.warning(f"Media of removed game {row['id']} not cleaned: {exc}")
    upscale_queue.forget_cleared()


def preview_scraped_data(system_id=None):
    """Count the games that would be affected by a clear_scraped_data() call."""
    if system_id:
        row = query(
            "SELECT COUNT(*) as count FROM games WHERE system_id = ? AND scraped = 1",
            (system_id,), one=True,
        )
    else:
        row = query("SELECT COUNT(*) as count FROM games WHERE scraped = 1", one=True)
    return row['count'] if row else 0


def clear_scraped_data(system_id=None, delete_images=False):
    """Null scraped metadata columns and reset titles to their filename forms.
    A locked title (PASS-59-159) keeps its value: reset_game_title_from_filename
    skips it.

    If `delete_images` is set, also remove every boxart/boxart_3d/screenshot/
    fanart/video/manual file linked from the affected games.

    Returns (cleared_count, images_deleted).
    """
    set_clause = scraped_fields_null_clause() + ", scraped = 0, scrape_history = NULL"

    images_deleted = 0

    # `scraped = 1` mirrors preview_scraped_data() exactly. Without it the
    # preview counted the scraped rows and the action cleared the whole table,
    # so the dialog promised N and did something else entirely — and with
    # delete_images it unlinked hand-uploaded custom art on never-scraped rows
    # and reset their hand-edited titles. Keep the two in lockstep: the preview
    # is the promise this function is measured against.
    if system_id:
        games = query(
            f"SELECT id, {GAMES_MEDIA_SQL}, box_scans, box_faces "
            "FROM games WHERE system_id = ? AND scraped = 1",
            (system_id,),
        )
    else:
        games = query(f"SELECT id, {GAMES_MEDIA_SQL}, box_scans, box_faces FROM games WHERE scraped = 1")

    game_ids_to_reset = [g['id'] for g in games]

    # Null the DB references BEFORE unlinking files. The reverse order (delete
    # files, then UPDATE) leaves dangling boxart/screenshot pointers site-wide
    # if the UPDATE raises (lock, disk-full, interrupt): the files are gone but
    # the columns still name them. Doing the UPDATE first means a later
    # delete_game_images() failure only strands files on disk, never a broken DB
    # reference. The orphan sweep keeps them while their game is live.
    # `games` already holds the captured paths, so the delete still has them.
    # The titles are reset in the same transaction: a re-run skips a game
    # this UPDATE has already marked unscraped.
    with get_db_with_context() as conn:
        if system_id:
            conn.execute(
                f"UPDATE games SET {set_clause} WHERE system_id = ? AND scraped = 1",
                (system_id,),
            )
        else:
            conn.execute(f"UPDATE games SET {set_clause} WHERE scraped = 1")
        for game_id in game_ids_to_reset:
            reset_game_title_from_filename(game_id, conn)
    cleared = len(game_ids_to_reset)
    upscale_queue.forget_cleared()
    from services.game_query import invalidate_filter_cache
    invalidate_filter_cache()     # its genres, makers and years are gone (PASS-59-548)

    if delete_images:
        # A generator, so each game's names are read just before its files go:
        # a scrape running meanwhile may have saved one of them again.
        images_deleted = delete_game_images(unshared_media(game) for game in games)
    # The scans go with their record whatever delete_images says: the orphan
    # sweep keeps a live game's files, so nothing else would remove them.
    # A 3D box built from those scans goes too; an imported one stays
    # (PASS-59-326 §4.6).
    from services.box_faces import remove_if_built
    from services.box_scans import delete_scans_of
    for game in games:
        delete_scans_of(game)
        remove_if_built(game)

    logger.info(
        f"Cleared scraped data from {cleared} games"
        + (f", deleted {images_deleted} images" if delete_images else "")
    )

    return cleared, images_deleted


_LABEL_COLUMNS = ('genre', 'modes', 'perspective', 'dimension', 'game_structure', 'players')


def _filled_by(history, field):
    """The source the newest scrape to record `field` credits, or None."""
    from services.field_sources import credits
    return credits(history).get(field)


def _label_changes():
    """(id, stored columns, new columns) for rows whose names or counts would change.

    RAWG used to send a default of 1 player. It no longer does, and because a
    filled field is never refilled, those old ones block a real count.
    """
    columns = ', '.join(_LABEL_COLUMNS)
    found = []
    for row in query(f"SELECT id, scrape_history, {columns} FROM games"):
        stored = {c: row[c] for c in _LABEL_COLUMNS}
        wanted = dict(stored)
        # The plain text test first: reading every game's history is slow.
        if wanted['players'] == 1 and 'RAWG' in (row['scrape_history'] or '') and _filled_by(row['scrape_history'], 'players') == 'RAWG':
            wanted['players'] = None
        canonicalize_metadata(wanted)
        wanted = {c: (v if v != '' else None) for c, v in wanted.items()}
        if wanted != {c: (v if v != '' else None) for c, v in stored.items()}:
            found.append((row['id'], stored, wanted))
    return found


def count_label_changes():
    """How many games hold names or player counts the tidy would change."""
    return len(_label_changes())


def fix_labels():
    """Give stored rows the canonical names (PASS-59-206). Returns the count."""
    set_clause = ', '.join(f'{c} = ?' for c in _LABEL_COLUMNS)
    # `IS` skips a row changed since the search, and matches an empty value.
    same_clause = ' AND '.join(f'{c} IS ?' for c in _LABEL_COLUMNS)
    fixed = 0
    with get_db_with_context() as conn:
        for game_id, stored, wanted in _label_changes():
            fixed += conn.execute(
                f"UPDATE games SET {set_clause} WHERE id = ? AND {same_clause}",
                (*wanted.values(), game_id, *stored.values()),
            ).rowcount
    logger.info(f"Tidied names or player counts on {fixed} game(s)")
    return fixed


def _tidied_date(stored, source):
    """What a stored `release_date` from `source` really knows (PASS-59-207).

    A date no scrape credits may have been typed by hand, so it stays. 1 January
    1970 stays empty either way: no game came out then.
    """
    if stored == '1970-01-01':
        return None
    if source is None:
        return stored
    if source == 'IGDB':
        # IGDB's year-only dates were stored as the last day of the year.
        return stored[:4] if stored.endswith('-12-31') else stored
    return source_date(stored, padded_months=source == 'ES-DE') or stored


@functools.lru_cache(maxsize=16384)
def _date_can_change(stored):
    """Whether any source's credit would change this date. Most would not, and
    their games' histories need no reading (PASS-59-718)."""
    return any(_tidied_date(stored, source) != stored for source in ('IGDB', 'ES-DE', ''))


def _release_date_changes():
    """(id, stored date, new date) for rows whose date claims more than is known."""
    found = []
    for row in query("SELECT id, release_date, scrape_history FROM games "
                     "WHERE release_date IS NOT NULL AND release_date != ''"):
        if not _date_can_change(row['release_date']):
            continue
        wanted = _tidied_date(row['release_date'], _filled_by(row['scrape_history'], 'release_date'))
        if wanted != row['release_date']:
            found.append((row['id'], row['release_date'], wanted))
    return found


def count_release_date_changes():
    """How many games hold a date the tidy would change."""
    return len(_release_date_changes())


def fix_release_dates():
    """Cut stored release dates back to what their source knew. Returns the count."""
    fixed = 0
    with get_db_with_context() as conn:
        for game_id, stored, wanted in _release_date_changes():
            # `release_date = ?` skips a row changed since the search.
            fixed += conn.execute(
                "UPDATE games SET release_date = ? WHERE id = ? AND release_date = ?",
                (wanted, game_id, stored),
            ).rowcount
    logger.info(f"Tidied the release date on {fixed} game(s)")
    return fixed


def _ai_region_mismatches():
    """(id, stored region, file's region) where the AI's region contradicts the file.

    A stored value that is one of a two-region file's regions agrees with it.
    """
    from scraper.filename_regions import extract_region_from_filename

    rows = query("""SELECT id, rom_path, region FROM games
                    WHERE scrape_history LIKE '%"region (AI)"%'""")
    found = []
    for row in rows:
        tag = extract_region_from_filename(os.path.basename(row['rom_path'] or ''))
        if tag and row['region'] not in (tag, *tag.split('/')):
            found.append((row['id'], row['region'], tag.split('/')[0]))
    return found


def count_ai_region_mismatches():
    """How many games hold an AI region their file name contradicts."""
    return len(_ai_region_mismatches())


def fix_ai_region_mismatches():
    """Give those games their file name's region (PASS-59-204). Returns the count."""
    fixed = 0
    with get_db_with_context() as conn:
        for game_id, stored, tag in _ai_region_mismatches():
            # `IS` keeps a region changed since the search, and matches an empty one.
            fixed += conn.execute(
                "UPDATE games SET region = ? WHERE id = ? AND region IS ?",
                (tag, game_id, stored),
            ).rowcount
    logger.info(f"Set {fixed} region(s) from file names, replacing the AI's guess")
    return fixed
