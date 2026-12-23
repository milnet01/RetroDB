# =============================================================================
# RETRODB - Media cleanup
# =============================================================================
# Per-game media deletion + orphan detection for every folder in
# _media_layout(). The orphan sweep also covers the box_faces and box_scans
# folders (find_orphaned_media).
# =============================================================================

import logging
import math
import os

import config
from services.media_paths import video_dir
from services.security import safe_path

logger = logging.getLogger(__name__)


# The one list of a game's media, for the deletes, the scans and the SELECT
# column lists. Per field: (db_field, root_dir, container_prefix, is_list).
# `root_dir` is where files live on disk when the DB value is a bare filename.
# `container_prefix` is the top-level segment that indicates a stored value is
# already a container-relative path (e.g. "images/boxart/foo.png"), in which
# case we join against the tree that holds that container (_container_base).
# Built at call time (not module import) so it tracks the live config paths.
def _media_layout():
    return (
        ('boxart',      os.path.join(config.IMAGE_PATH, 'boxart'),      'images/', False),
        ('boxart_3d',   os.path.join(config.IMAGE_PATH, 'boxart_3d'),   'images/', False),
        ('screenshots', os.path.join(config.IMAGE_PATH, 'screenshots'), 'images/', True),
        ('fanart',      os.path.join(config.IMAGE_PATH, 'fanart'),      'images/', False),
        ('game_logo',   os.path.join(config.IMAGE_PATH, 'game_logos'),  'images/', False),
        ('boxart_back', os.path.join(config.IMAGE_PATH, 'boxart_back'), 'images/', False),
        ('video',       video_dir(),                                    'videos/', False),
        ('manual',      os.path.join(config.IMAGE_PATH, 'manuals'),     'images/', False),
    )


def _container_base(container_prefix):
    """The directory a container-relative value is joined to.

    Pass 59.72 -- "images/..." lives under the parent of IMAGE_PATH, the
    writable tree; find_orphaned_media computes its rel_path against the same
    base. Joining it to STATIC_PATH pointed into the read-only bundle in a
    frozen build. "videos/..." is joined to the parent of the video folder.
    """
    if container_prefix == 'images/':
        return os.path.dirname(config.IMAGE_PATH)
    return os.path.dirname(video_dir())


def _locate(value, root_dir, container_prefix):
    """The path a DB media value names, and the directory it was joined to."""
    if value.startswith('/') or value.startswith(container_prefix):
        base = _container_base(container_prefix)
        return os.path.join(base, value.lstrip('/')), base
    return os.path.join(root_dir, value), root_dir


def _resolve_media_path(value, root_dir, container_prefix):
    """The file a delete may remove for a DB media value, or None.

    PASS-59-789 — it must lie in the field's own folder as well as under the
    directory the value was joined to, and must not be a symlink: removing
    what a link points at is not removing what the row names.
    """
    path, base = _locate(value, root_dir, container_prefix)
    if os.path.islink(path):
        return None
    resolved = safe_path(path, base)
    return resolved and safe_path(resolved, root_dir)


def _referenced_path(value, root_dir, container_prefix):
    """Where to look for the file a stored reference names, or None if unsafe.

    Wider than _resolve_media_path, because here a wrong "missing" costs the
    reference: either the field's folder (which may itself be a symlink to
    another drive) or the directory the value was joined to will do.

    The joined-to directory is not always STATIC_PATH. In a PyInstaller build
    config.py splits the two: STATIC_PATH is the read-only bundle (sys._MEIPASS) and IMAGE_PATH
    is the writable dir beside the launcher. Every image field's root_dir is
    under IMAGE_PATH, so validating those against STATIC_PATH asked whether a
    path in one tree sat inside an unrelated one -- always False. That made
    _media_ref_exists report the WHOLE library missing, and "clear missing
    media references" NULLed every boxart / boxart_3d / fanart / screenshots /
    video / manual column in one click. The Pass 54.1 mass-missing guard could
    not catch it: that guard is handed the real, populated IMAGE_PATH dir and
    correctly reports it healthy. Invisible from a source checkout, where the
    two roots coincide.
    """
    path, base = _locate(value, root_dir, container_prefix)
    return safe_path(path, root_dir) or safe_path(path, base)


def _cannot_check(value, root_dir, container_prefix):
    """True if the disk will not say whether the file is there (PASS-59-789),
    as with a folder the app may not read."""
    path = _referenced_path(value, root_dir, container_prefix)
    if not path:
        return False
    try:
        os.stat(path)
    except (FileNotFoundError, NotADirectoryError):
        return False
    except OSError:
        return True
    return False


def _try_remove(path, label):
    if not path or not os.path.exists(path):
        return False
    try:
        os.remove(path)
        return True
    except Exception as e:
        logger.warning(f"Could not delete {label} {path}: {e}")
        return False


def media_dir_is_healthy(directory):
    """True if a media directory looks present and populated.

    Pass 54.1 mass-missing guard. A media file's absence is only an
    unambiguous "stale DB reference" when the directory it lives in is present
    AND still holds other files. A directory that is *gone* (an unmounted
    external drive) or has been *emptied wholesale* (a bulk external deletion)
    makes every referenced file look missing at once — auto-clearing on that
    signal would erase the record of what art thousands of games had. So when
    a directory looks unhealthy we preserve the references and warn instead of
    clearing. Mirrors ``clean_missing_roms``'s mount guard for ROMs.

    Returns False on any OSError (missing dir, permission/IO error) — the safe
    direction is to treat an ambiguous directory as unhealthy and keep the refs.
    """
    try:
        with os.scandir(directory) as it:
            for entry in it:
                if _is_media_original(entry.name) and entry.is_file():
                    return True
        return False
    except OSError:
        return False


# What file managers leave behind in a folder. Hidden ones are covered by the
# dot rule below.
_LEFTOVER_NAMES = frozenset({'thumbs.db', 'ehthumbs.db', 'desktop.ini'})


def _is_media_original(name):
    """A file a game could name: not a hidden or temp file (`.save_*`), not a
    file manager's leftover, and not a `-sm` / `-md` card variant, which
    outlive their original."""
    if name.startswith('.') or name.lower() in _LEFTOVER_NAMES:
        return False
    stem = os.path.splitext(name)[0]
    return not stem.endswith(('-sm', '-md'))


def shown_screenshots(value):
    """The screenshots a page should show from a stored list. Never writes.

    PASS-59-238 — views once wrote back the list without the files they
    could not find, so an unmounted folder emptied every opened game's list.
    A healthy folder hides a missing file; an unhealthy one shows the list
    as stored. Stale names are cleared only by the scans.
    """
    shots = [s.strip() for s in (value or '').split(',') if s.strip()]
    ss_dir = os.path.join(config.IMAGE_PATH, 'screenshots')
    if not shots or not media_dir_is_healthy(ss_dir):
        return shots
    return [s for s in shots if os.path.exists(os.path.join(ss_dir, s))]


def _swept_dirs():
    """(folder, media type, base for rel_path) of every media folder.

    Pass 48.4 — each entry carries the base its rel_path is computed against,
    instead of inferring it from a ``'static' in dir_path`` substring test.
    Image dirs resolve against the parent of IMAGE_PATH so rel_path is
    ``images/<sub>/<file>`` (the form DB references use); the video dir resolves
    against its own parent so rel_path is ``videos/<file>``. In standalone
    (PyInstaller) builds STATIC_PATH and IMAGE_PATH diverge, so the old
    substring inference produced a wrong, ``../``-laden relpath.
    """
    image_base = os.path.dirname(config.IMAGE_PATH)
    media_dirs = [(root_dir, field, _container_base(prefix))
                  for field, root_dir, prefix, _is_list in _media_layout()]
    # Folders no column above names, swept by the same rules.
    media_dirs += [
        # PASS-59-142 — Slipcase box faces, named <game_id>_<face>_<token>.
        # A merge can leave one named only by the kept game's record, whose
        # id is not in its name, so the sweep reads the record too.
        (os.path.join(config.IMAGE_PATH, 'box_faces'),   'box_faces',   image_base),
        # PASS-59-183 — MobyGames box scans, <game_id>_<kind>_<n>_<token>.
        # A replaced record's files are deleted when it is replaced. A merged
        # game's record can name files under the removed game's id.
        (os.path.join(config.IMAGE_PATH, 'box_scans'),   'box_scans',   image_base),
        # PASS-59-399 — the strip's small copies, under their scan's name.
        (os.path.join(config.IMAGE_PATH, 'box_scans', 'thumbs'), 'box_scans', image_base),
    ]
    return media_dirs


def _media_links():
    """(name, real path of its target) of every symlink in a media folder."""
    links = []
    for dir_path, _media_type, _rel_base in _swept_dirs():
        if not os.path.isdir(dir_path):
            continue
        with os.scandir(dir_path) as entries:
            links += [(entry.name, os.path.realpath(entry.path))
                      for entry in entries if entry.is_symlink()]
    return links


def _files_links_use():
    """Real paths that a link in use points at (PASS-59-819), for a delete.
    None when that cannot be checked, and then nothing may be removed."""
    from services.database import query
    try:
        links = _media_links()
        if not links:
            return set()
        named = names_still_used([name for name, _target in links])
        live = {prefix + str(row['id'])
                for prefix, table in (('', 'games'), ('w', 'wishlist'))
                for row in query(f"SELECT id FROM {table}")}
    except Exception as e:
        logger.warning(f"Media links could not be checked, keeping files: {e}")
        return None
    return {target for name, target in links
            if name in named or name.split('_')[0] in live}


def screenshot_used_elsewhere(path, game_id):
    """Whether the screenshot at `path` must stay although `game_id` drops it:
    another row lists it, or a link in use points at it. True when that
    cannot be checked."""
    name = os.path.basename(path)
    if names_still_used([name], besides_game=game_id):
        return True
    if os.path.islink(path):
        return False  # removing a link leaves its target
    targets = _files_links_use()
    return targets is None or os.path.realpath(path) in targets


def delete_game_images(games):
    """Delete image/media files for a list of game rows.

    `games` is an iterable of dict-like rows with boxart/boxart_3d/fanart/
    screenshots/video/manual columns. Returns the number of files removed.
    """
    # Pass 48.5 — boxart-family fields carry responsive `-sm`/`-md` siblings
    # (written by image_utils._make_responsive_variants) that the DB never
    # references. Unlink them alongside the primary so they don't strand on
    # disk until the next orphan sweep. Lazy import keeps the heavier image
    # stack out of the orphan-detection-only code path.
    from services.image_utils import _RESPONSIVE_VARIANTS, _variant_path

    deleted = 0
    linked = []  # holds _files_links_use(), asked once, when first needed

    def remove(path, label):
        """Remove the file unless a link in use points at it."""
        if not path or not os.path.exists(path):
            return False
        if not linked:
            linked.append(_files_links_use())
        if linked[0] is None or os.path.realpath(path) in linked[0]:
            return False
        return _try_remove(path, label)

    for game in games:
        keys = game.keys() if hasattr(game, 'keys') else game
        for field, root_dir, container_prefix, is_list in _media_layout():
            if field not in keys:
                continue
            value = game[field]
            if not value:
                continue

            if is_list:
                for entry in value.split(','):
                    entry = entry.strip()
                    if not entry:
                        continue
                    resolved = _resolve_media_path(entry, root_dir, container_prefix)
                    if remove(resolved, field):
                        deleted += 1
            else:
                resolved = _resolve_media_path(value, root_dir, container_prefix)
                if remove(resolved, field):
                    deleted += 1
                if resolved and field in _RESPONSIVE_VARIANTS:
                    for suffix, _w in _RESPONSIVE_VARIANTS[field]:
                        if remove(_variant_path(resolved, suffix), field):
                            deleted += 1

    return deleted


def unshared_media(row):
    """The media values of a games or wishlist row, without any file that a
    row in the database still names. Read it after the row is deleted or
    cleared, so that the row does not count itself."""
    keys = row.keys()
    named = []
    for field, _root, _prefix, is_list in _media_layout():
        if field in keys and row[field]:
            # A single value is one name, which may itself hold a comma.
            named += row[field].split(',') if is_list else [row[field]]
    still_named = names_still_used(named)

    own = {}
    for field, _root, _prefix, is_list in _media_layout():
        if field not in keys or not row[field]:
            continue
        if is_list:
            entries = [e.strip() for e in row[field].split(',') if e.strip()]
            own[field] = ','.join(e for e in entries if os.path.basename(e) not in still_named)
        elif os.path.basename(row[field].strip()) not in still_named:
            own[field] = row[field]
    return own


def delete_unshared_media(row, box_faces=True):
    """Delete the media files a just-deleted games or wishlist row named,
    except any file another row still names (PASS-59-238). Returns the count.
    The game page's Clear passes box_faces=False: a Slipcase box is never
    scraped data (PASS-59-142).

    Call after the row's DELETE, so a failure here strands only files the
    orphan sweep can reclaim, never a reference to a missing file.
    """
    keys = row.keys()
    own = unshared_media(row)
    if box_faces and 'box_faces' in keys:
        from services.box_faces import delete_faces_of
        delete_faces_of(row)
    from services.box_scans import delete_scans_of
    delete_scans_of(row)
    return delete_game_images([own])


_GAMES_MEDIA_COLUMNS = tuple(field for field, _root, _prefix, _is_list in _media_layout())
# The wishlist table has no column for these.
_NOT_ON_WISHLIST = ('game_logo', 'boxart_back')
_WISHLIST_MEDIA_COLUMNS = tuple(c for c in _GAMES_MEDIA_COLUMNS if c not in _NOT_ON_WISHLIST)
# The one SELECT list of media columns, for every query that reads a game's or
# wishlist item's files; a new media type is added to _media_layout,
# and to _NOT_ON_WISHLIST when the wishlist table lacks its column.
GAMES_MEDIA_SQL = ', '.join(_GAMES_MEDIA_COLUMNS)
WISHLIST_MEDIA_SQL = ', '.join(_WISHLIST_MEDIA_COLUMNS)


def names_still_used(values, besides_game=None):
    """The file names among `values` (media values or paths) that a games or
    wishlist row still names. Only rows that may name one are read, not the
    whole library per deleted game (PASS-59-396): LIKE narrows the rows in
    SQLite, then the exact name is checked here, since `_` in a file name is
    a LIKE wildcard. The game `besides_game` is not counted."""
    from services.database import query
    names = {os.path.basename(v.strip()) for v in values if v and v.strip()}
    names.discard('')
    found = set()
    ordered = sorted(names)
    for table, columns in (('games', _GAMES_MEDIA_COLUMNS), ('wishlist', _WISHLIST_MEDIA_COLUMNS)):
        # 20 names at a time keeps the OR chain far below SQLite's
        # expression-depth limit.
        for start in range(0, len(ordered), 20):
            chunk = ordered[start:start + 20]
            where = ' OR '.join(f"{c} LIKE ?" for c in columns for _ in chunk)
            params = [f'%{n}%' for _c in columns for n in chunk]
            if table == 'games' and besides_game is not None:
                where = f"id != ? AND ({where})"
                params = [besides_game, *params]
            rows = query(f"SELECT {', '.join(columns)} FROM {table} WHERE {where}", params)
            found |= {os.path.basename(v) for v in _collect_referenced_files(rows)} & names
    return found


def _collect_referenced_files(rows):
    """Every media value the rows name. Wishlist rows lack some columns."""
    referenced = set()
    layout = _media_layout()
    for row in rows:
        keys = row.keys()
        for field, _root, _prefix, is_list in layout:
            value = row[field] if field in keys else None
            if not value:
                continue
            if is_list:
                referenced.update(e.strip() for e in value.split(',') if e.strip())
            else:
                referenced.add(value)
    return referenced


def _box_file_names(games):
    """Every file the games' box_faces and box_scans records name."""
    from services import box_faces, box_scans
    names = set()
    for row in games:
        keys = row.keys()
        for column, module in (('box_faces', box_faces), ('box_scans', box_scans)):
            if column in keys:
                names.update(module.file_names(row[column]))
    return names


def _original_of(filename):
    """`x.png` for the card copy `x-sm.png` or `x-md.png`, else None."""
    stem, ext = os.path.splitext(filename)
    if stem.endswith(('-sm', '-md')):
        return stem[:-3] + ext
    return None


def find_orphaned_media(games, wishlist=(), scan_started_at=None):
    """Walk media directories and return (orphan_list, total_bytes).

    A file is considered orphaned if its "<game_id>_" filename prefix does not
    match any live game ID and its filename is not referenced by any games row.

    PASS-59-238 — wishlist pictures are named "w<item_id>_..."
    (wishlist_scraper's fake_db_id). Pass the wishlist rows as ``wishlist``,
    or every one of them is an orphan; a file a wishlist row names is kept too.

    A caller that reads the rows just before this call passes the time it
    started reading as ``scan_started_at``, so a file written after that read
    is spared (PASS-59-789).

    Pass 45.7 — each orphan dict carries the mtime observed at scan time AND
    the scan-start timestamp. ``clean_orphaned_files`` later checks both:
    if the file's current mtime is newer than the scan-start time, a scraper
    has touched it between scan and delete (race) and we skip the unlink.
    Also skips symlinks at scan time so a symlinked entry inside the media
    dirs (rare but possible from manual admin work) can never be unlinked
    by the cleaner.
    """
    import time as _time

    games, wishlist = list(games), list(wishlist)  # each is read twice
    game_ids = {g['id'] for g in games}
    wishlist_ids = {w['id'] for w in wishlist}
    referenced_files = _collect_referenced_files(games + wishlist)
    # Pass 48.2 matches orphans on basename; a set keeps that one lookup per
    # file instead of a walk over every reference (orphans x references).
    referenced_basenames = {os.path.basename(ref) for ref in referenced_files}
    # A merge hands a row another game's box files, so their id prefix no
    # longer protects them; a scan's thumbs/ copy has the scan's name.
    referenced_basenames |= _box_file_names(games)

    def in_use(filename):
        """Does a row name this file, or does its id prefix name a live row?"""
        try:
            file_prefix = filename.split('_')[0]
            if file_prefix.isdigit() and int(file_prefix) in game_ids:
                return True
            if file_prefix[:1] == 'w' and file_prefix[1:].isdigit() \
                    and int(file_prefix[1:]) in wishlist_ids:
                return True
        except (ValueError, IndexError):
            pass
        # Pass 48.2 — match on basename, not a substring. A DB value may
        # store a path (e.g. ``images/boxart/42.png``); comparing basenames
        # keeps that protected without the old ``filename in ref`` test also
        # sparing unrelated refs that merely contain the name as a substring
        # (e.g. ``42.png`` inside ``442.png`` or ``42.png.bak``).
        # PASS-59-789 — the card copies of a kept original stay too.
        return (filename in referenced_basenames
                or _original_of(filename) in referenced_basenames)

    # PASS-59-819 — a file that a link in use points at is in use, whichever
    # media folder holds it. Removing it would break the link.
    media_dirs = _swept_dirs()
    link_targets = {target for name, target in _media_links() if in_use(name)}

    orphaned = []
    total_size = 0
    if scan_started_at is None:
        scan_started_at = _time.time()

    for dir_path, media_type, rel_base in media_dirs:
        if not os.path.exists(dir_path):
            continue

        for filename in os.listdir(dir_path):
            filepath = os.path.join(dir_path, filename)
            # Pass 45.7 — refuse to ever consider symlinks. ``os.remove``
            # on a symlink unlinks the link itself (not the target), so
            # the worst case is benign, but the orphan detector wasn't
            # designed for them and a symlinked subdirectory inside the
            # media tree would leak through ``os.path.isfile`` (which
            # follows the link).
            if os.path.islink(filepath):
                continue
            if not os.path.isfile(filepath):
                continue

            is_orphaned = (not in_use(filename)
                           and os.path.realpath(filepath) not in link_targets)

            if is_orphaned:
                rel_path = os.path.relpath(filepath, rel_base)
                if filename in referenced_files or rel_path in referenced_files:
                    is_orphaned = False
                # Pass 48.2 — match on basename, not a substring. A DB
                # value may store a path (e.g. ``images/boxart/42.png``);
                # comparing basenames keeps that protected without the old
                # ``filename in ref`` test also sparing unrelated refs that
                # merely contain the name as a substring (e.g. ``42.png``
                # inside ``442.png`` or ``42.png.bak``).
                elif filename in referenced_basenames:
                    is_orphaned = False
                # PASS-59-789 — the card copies of a kept original stay too.
                elif _original_of(filename) in referenced_basenames:
                    is_orphaned = False

            if is_orphaned:
                try:
                    stat = os.stat(filepath)
                    size = stat.st_size
                    mtime = stat.st_mtime
                except OSError:
                    continue
                total_size += size
                orphaned.append({
                    'path': filepath,
                    'filename': filename,
                    'type': media_type,
                    'size': size,
                    # Pass 45.7 — recheck fields used by clean_orphaned_files
                    # to defeat the snapshot-then-delete race. Both must be
                    # carried in the dict so the route's preview→clean
                    # sequence keeps working without an extra arg.
                    'mtime': mtime,
                    'scan_started_at': scan_started_at,
                })

    return orphaned, total_size


def clean_orphaned_files(files, scan_started_override=None):
    """Delete the given orphan file list. Returns (deleted, errors, freed_bytes).

    Pass 45.7 — at delete time we re-check three things to defeat the
    snapshot-then-delete race against concurrent scrapers:
      1. The file still exists (a peer cleaner / user-initiated delete
         may already have removed it).
      2. It's still NOT a symlink — defence in depth against admin
         tinkering between scan and clean.
      3. It was not modified after the scan STARTED. Comparing with the
         mtime the scan recorded is not enough: a file written during the
         scan, before its own stat, records equal values, and the row that
         names it may be newer than the scan's list of games. That weaker
         check runs only for a caller that gives no scan start.
    A skipped file is logged at info so admins can see the cleaner
    deferred work rather than silently doing nothing.

    Pass 48.4 — ``scan_started_override`` lets the /clean route pass the
    *original preview* scan-start time. That route re-scans before deleting
    (so the file SET stays server-derived and trustworthy), but a fresh scan
    stamps each dict with a NEW scan-start, which would erase the preview→
    clean window the 45.7 defense was built for. With the override set we
    instead skip any candidate modified since the preview — a file a scraper
    wrote during the review window whose DB row may not have committed yet.
    A bogus override can only make the cleaner MORE conservative (or behave
    normally); it can never cause a referenced file to be deleted because the
    candidate set is still the server's own re-scan.
    """
    deleted = 0
    errors = 0
    skipped = 0
    freed_size = 0

    # inf or nan would let every file through the guard (PASS-59-364).
    if scan_started_override is not None and not math.isfinite(scan_started_override):
        scan_started_override = None

    for file_info in files:
        filepath = file_info['path']
        try:
            if not os.path.exists(filepath):
                continue
            if os.path.islink(filepath):
                logger.info(
                    f"Skipping orphan candidate (symlink appeared after scan): {filepath}"
                )
                skipped += 1
                continue
            stat = os.stat(filepath)
            scan_mtime = file_info.get('mtime')
            scan_started_at = file_info.get('scan_started_at')
            if scan_started_override is not None:
                # The earlier of the two start times wins: a client value can
                # tighten the guard but never lift the server's own.
                guard_time = (scan_started_override if scan_started_at is None
                              else min(scan_started_override, scan_started_at))
                # Pass 48.4 — gate on the original preview time directly. The
                # per-file mtime/scan_started_at were captured by the /clean
                # re-scan (≈now), so they can't see the preview→clean window;
                # the preview timestamp can.
                if stat.st_mtime > guard_time:
                    logger.info(
                        f"Skipping orphan candidate (modified since preview): {filepath}"
                    )
                    skipped += 1
                    continue
            # Not modified after the scan started: docs/specs/image-pipeline.md
            # §10 item 3. This also spares a `.save_*` temp file that
            # image_utils._atomic_save has written to since then.
            elif scan_started_at is not None:
                if stat.st_mtime > scan_started_at:
                    logger.info(
                        f"Skipping orphan candidate (modified during cleanup window): {filepath}"
                    )
                    skipped += 1
                    continue
            # Only when the scan start is unknown (older callers) fall back to
            # the weaker mtime-equality check.
            elif scan_mtime is not None and stat.st_mtime > scan_mtime:
                logger.info(
                    f"Skipping orphan candidate (modified since scan): {filepath}"
                )
                skipped += 1
                continue
            os.remove(filepath)
            freed_size += stat.st_size
            deleted += 1
            logger.info(f"Deleted orphaned file: {filepath}")
        except Exception as e:
            errors += 1
            logger.warning(f"Failed to delete orphaned file {filepath}: {e}")

    if skipped:
        logger.info(f"Orphan cleanup: skipped {skipped} files modified during the cleanup window")
    return deleted, errors, freed_size


def _media_ref_exists(value, root_dir, container_prefix):
    """True if a DB media value resolves to a real file on disk."""
    path = _referenced_path(value, root_dir, container_prefix)
    return bool(path) and os.path.exists(path)


class _FolderIndex:
    """`_media_ref_exists` for a whole-library pass, one folder read at a time.

    `safe_path` resolves every part of both paths for each value, which on a
    large library was most of a multi-second check (PASS-59-676). Here each
    folder is resolved and listed once; a name that is a symlink in its
    folder takes the full `_media_ref_exists` check, so a link pointing out of
    the media tree is still refused.
    """

    def __init__(self):
        # (folder, base) -> (names, links), or None when the folder is outside
        # base or cannot be listed
        self._folders = {}

    def _listing(self, folder, base):
        key = (folder, base)
        if key not in self._folders:
            real_base = os.path.realpath(base)
            real_folder = os.path.realpath(folder)
            if real_folder != real_base and not real_folder.startswith(real_base + os.sep):
                self._folders[key] = None
            else:
                names, links = set(), set()
                self._folders[key] = (names, links)
                try:
                    with os.scandir(folder) as entries:
                        for entry in entries:
                            (links if entry.is_symlink() else names).add(entry.name)
                except (FileNotFoundError, NotADirectoryError):
                    pass
                except OSError:  # unlistable: ask after each file instead
                    self._folders[key] = None
        return self._folders[key]

    def exists(self, value, root_dir, container_prefix):
        path, base = _locate(value, root_dir, container_prefix)
        path = os.path.normpath(path)
        folder, name = os.path.split(path)
        listing = self._listing(folder, base) if name else None
        if listing is None:
            return _media_ref_exists(value, root_dir, container_prefix)
        names, links = listing
        if name in links:
            return _media_ref_exists(value, root_dir, container_prefix)
        return name in names


def find_missing_media_refs(games):
    """Find games whose media DB references point to files no longer on disk.

    The inverse of ``find_orphaned_media`` (files with no DB reference); this
    finds DB references with no file, so a maintenance action can clear them
    and let scrapers re-download.

    Returns ``(affected, guarded)``:

      * ``affected`` — ``[{id, title, fields: [{field, value}, ...]}]`` for
        games with at least one *clearable* stale reference. A multi-value
        ``screenshots`` column is only flagged when EVERY referenced file is
        gone (a single NULL can't express a partial prune — the scraper's
        fill-path handles partial screenshot pruning on the next re-scrape).

      * ``guarded`` — ``[{field, count}]`` for references skipped by the
        Pass 54.1 mass-missing guard: their on-disk directory is missing,
        empty or unreadable, or the disk will not say whether the file is
        there, so treating the files as stale is unsafe (an
        unmounted drive / bulk deletion). The caller surfaces these as a warning instead of
        clearing them.
    """
    layout = _media_layout()
    ref_exists = _FolderIndex().exists
    # Scan directory health once per field, not once per game.
    dir_health = {root_dir: media_dir_is_healthy(root_dir)
                  for _, root_dir, _, _ in layout}

    affected = []
    guarded_counts = {}  # field -> refs skipped because its dir looks unhealthy
    for game in games:
        game_fields = []
        for field, root_dir, container_prefix, is_list in layout:
            value = game[field]
            if not value:
                continue
            if is_list:
                items = [s.strip() for s in value.split(',') if s.strip()]
                if not items:
                    continue
                # Clearable only when the whole set is gone.
                if any(ref_exists(s, root_dir, container_prefix) for s in items):
                    continue
            elif ref_exists(value, root_dir, container_prefix):
                continue
            # This reference points at a file that is not on disk.
            names = items if is_list else [value]
            if not dir_health[root_dir] or any(
                    _cannot_check(n, root_dir, container_prefix) for n in names):
                guarded_counts[field] = guarded_counts.get(field, 0) + 1
                continue
            game_fields.append({'field': field, 'value': value})
        if game_fields:
            affected.append({
                'id': game['id'],
                'title': game['title'],
                'fields': game_fields,
            })

    guarded = [{'field': f, 'count': c} for f, c in sorted(guarded_counts.items())]
    return affected, guarded


# A cover an older scrape took from RAWG is named `<id>_rawg_boxart.<ext>`, or
# `w<id>_...` on the wishlist. RAWG has no covers: these are background pictures,
# and being stored they block a real cover (PASS-59-203).
_RAWG_COVER_TABLES = ('games', 'wishlist')
_RAWG_COVER_LIKE = r"boxart LIKE '%\_rawg\_boxart.%' ESCAPE '\'"


def count_rawg_covers():
    """How many games and wishlist items show a RAWG picture as their cover."""
    from services.database import query

    return sum(
        query(f"SELECT COUNT(*) AS n FROM {table} WHERE {_RAWG_COVER_LIKE}", one=True)['n']
        for table in _RAWG_COVER_TABLES
    )


def clear_rawg_covers():
    """Empty every cover taken from RAWG and delete its files. Returns the count.

    Other covers and all fanart stay. A file goes only after its row is saved
    empty, and `AND boxart = ?` keeps a cover replaced since the search.
    """
    from services.database import get_db_with_context
    from services.game_media_service import remove_media_file

    removed = []
    with get_db_with_context() as conn:
        for table in _RAWG_COVER_TABLES:
            rows = conn.execute(
                f"SELECT id, boxart FROM {table} WHERE {_RAWG_COVER_LIKE}"
            ).fetchall()
            for row in rows:
                cur = conn.execute(
                    f"UPDATE {table} SET boxart = NULL WHERE id = ? AND boxart = ?",
                    (row['id'], row['boxart']),
                )
                if cur.rowcount:
                    removed.append(row['boxart'])

    for filename in removed:
        remove_media_file(filename, 'boxart')
    logger.info(f"Cleared {len(removed)} RAWG picture(s) used as box art")
    return len(removed)


def clear_missing_media_refs():
    """Clear DB media references that point to files no longer on disk.

    Re-derives the affected set server-side (never trusts a client-supplied
    list) and NULLs each stale field under one transaction. Honours the
    Pass 54.1 mass-missing guard via ``find_missing_media_refs`` — references
    into a missing/empty media directory are preserved, not cleared.

    The conditional ``AND <field> = ?`` WHERE mirrors the scraper's fill-path
    clear: it protects against a concurrent upload that replaced the value
    between the scan and this write, so only the exact stale value is NULL'd.

    Returns ``(cleared, affected_games, guarded)``.
    """
    from services.database import get_db_with_context, query, safe_column

    games = query(f"SELECT id, title, {GAMES_MEDIA_SQL} FROM games")
    affected, guarded = find_missing_media_refs(games)
    if not affected:
        return 0, 0, guarded

    # `field` already comes from the allowlisted _media_layout, but pass it
    # through safe_column for defence-in-depth before the f-string.
    allowed_cols = {field for field, _, _, _ in _media_layout()}
    cleared = 0
    with get_db_with_context() as conn:
        for g in affected:
            for ref in g['fields']:
                col = safe_column(ref['field'], allowed_cols)
                cur = conn.execute(
                    f"UPDATE games SET {col} = NULL WHERE id = ? AND {col} = ?",
                    (g['id'], ref['value']),
                )
                if cur.rowcount and cur.rowcount > 0:
                    cleared += cur.rowcount

    logger.info(
        f"Cleared {cleared} stale media reference(s) across {len(affected)} game(s)"
        + (f"; {sum(x['count'] for x in guarded)} preserved by the mass-missing guard"
           if guarded else "")
    )
    return cleared, len(affected), guarded
