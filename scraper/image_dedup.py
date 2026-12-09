# =============================================================================
# IMAGE DEDUPLICATION
# =============================================================================
# Perceptual-hash (dHash) helpers shared by every per-source scraper
# (`scraper/metadata_merger.py::apply_*_to_metadata`) to avoid appending
# visually-identical screenshots that have been scraped from more than one
# source.
#
# The 64-bit difference hash is tolerant of re-encoding / resize differences
# but not tolerant of crops or real gameplay variation, so threshold=10 has
# empirically worked well across sources (TGDB, IGDB, RAWG, ScreenScraper).
# =============================================================================

import os
import logging
import threading
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from PIL import Image

from config import IMAGE_PATH
from services.image_utils import ALLOWED_IMAGE_FORMATS

logger = logging.getLogger(__name__)


def compute_dhash(image_path, hash_size=8):
    """Compute a difference hash (dHash) for an image.

    Returns a 64-bit integer (for hash_size=8) or None on error.
    """
    try:
        img = Image.open(image_path, formats=ALLOWED_IMAGE_FORMATS).convert('L').resize(
            (hash_size + 1, hash_size), Image.LANCZOS
        )
        try:
            pixels = img.tobytes()  # mode L: one byte per pixel
            diff = 0
            for row in range(hash_size):
                for col in range(hash_size):
                    offset = row * (hash_size + 1) + col
                    if pixels[offset] > pixels[offset + 1]:
                        diff |= 1 << (row * hash_size + col)
            return diff
        finally:
            img.close()
    except (OSError, ValueError, Image.DecompressionBombError):
        # Pass 41.14.A — DecompressionBombError is a separate exception
        # (not a subclass of OSError/ValueError) raised by PIL when an
        # image's decoded pixel count exceeds Image.MAX_IMAGE_PIXELS. A
        # single bomb-image in a scraped screenshot batch would otherwise
        # propagate out of compute_dhash and abort the dedup loop for the
        # whole game.
        return None


# Hashes of files already read, by (path, mtime, size): the source mergers of
# one scrape compare against the same existing screenshots, and each used to
# decode them all again (PASS-59-412). A rewritten file has a new key.
_hash_cache = {}
_hash_cache_lock = threading.Lock()
_HASH_CACHE_MAX = 4096


def _file_dhash(path):
    """compute_dhash(path), read once per version of the file."""
    try:
        st = os.stat(path)
    except OSError:
        return None
    key = (os.fspath(path), st.st_mtime_ns, st.st_size)
    with _hash_cache_lock:
        if key in _hash_cache:
            return _hash_cache[key]
    h = compute_dhash(path)
    with _hash_cache_lock:
        if len(_hash_cache) >= _HASH_CACHE_MAX:
            _hash_cache.clear()
        _hash_cache[key] = h
    return h


def get_existing_screenshot_hashes(filenames, game_id=None):
    """Compute dHash for each filename under IMAGE_PATH/screenshots.

    Returns a list of (filename, hash_int) tuples, skipping any file that
    failed to hash (missing, corrupt, unreadable). With `game_id`, the
    screenshots the user removed from that game are added too, so a merge
    drops a download that looks like one of them (PASS-59-222).
    """
    hashes = []
    for fname in filenames:
        path = os.path.join(IMAGE_PATH, 'screenshots', fname)
        h = _file_dhash(path)
        if h is not None:
            hashes.append((fname, h))
    if game_id is not None:
        hashes.extend(removed_hashes(game_id))
    return hashes


_REMOVED_LABEL = 'a screenshot the user removed'


def remember_removed(game_id, path):
    """Keep the look of a screenshot the user is deleting (PASS-59-222).
    Call before the file goes. An unreadable file is not remembered."""
    from services.database import execute
    h = compute_dhash(path)
    if h is not None:
        execute("INSERT OR IGNORE INTO removed_screenshots (game_id, dhash) VALUES (?, ?)",
                (game_id, format(h, 'x')))


def removed_hashes(game_id):
    """[(label, hash_int)] for each screenshot the user removed from the game."""
    from services.database import query
    return [(_REMOVED_LABEL, int(r['dhash'], 16)) for r in query(
        "SELECT dhash FROM removed_screenshots WHERE game_id = ?", (game_id,))]


def is_visual_duplicate(new_path, existing_hashes, threshold=10):
    """Check whether `new_path` is a visual duplicate of any existing hash.

    Returns (True, matching_filename) or (False, None). The Hamming distance
    between two 64-bit dHashes typically sits around 0-3 for identical
    images, 10-20 for similar-but-different, and 25+ for unrelated.
    """
    return _find_match(compute_dhash(new_path), existing_hashes, threshold)


def _find_match(new_hash, existing_hashes, threshold=10):
    if new_hash is None:
        return False, None
    for fname, h in existing_hashes:
        distance = bin(new_hash ^ h).count('1')
        if distance <= threshold:
            return True, fname
    return False, None


def keep_screenshot_if_unique(local_path, filename, existing_hashes, source_label=''):
    """Post-download dedup check.

    If `local_path` is a visual duplicate of an entry in `existing_hashes`:
    delete the file and return False. Otherwise: append the new (filename,
    hash) pair to `existing_hashes` and return True.

    `source_label` is used only in the "skipping duplicate" log message.
    """
    new_hash = compute_dhash(local_path)
    is_dup, match = _find_match(new_hash, existing_hashes)
    if is_dup:
        prefix = f"{source_label} " if source_label else ""
        logger.info(f"Skipping duplicate {prefix}screenshot {filename} (visually matches {match})")
        try:
            os.remove(local_path)
        except OSError:
            pass
        return False
    # PASS-59-52: an unhashable image must not enter the list — a None
    # there makes every later comparison raise TypeError.
    if new_hash is not None:
        existing_hashes.append((filename, new_hash))
    return True


# -----------------------------------------------------------------------------
# Screenshot addresses already fetched for a game (PASS-59-412, migration 055)
# -----------------------------------------------------------------------------

# Query parameters that carry an account, never stored: ScreenScraper puts the
# user's name and password in every media address.
_URL_SECRET_PARAMS = frozenset({
    'devid', 'devpassword', 'ssid', 'sspassword', 'softname',
    'api_key', 'apikey', 'key', 'token', 'access_token', 'client_id', 'client_secret',
})

JUDGED_OUTCOMES = ('kept', 'duplicate', 'refused')


def screenshot_url_key(url):
    """`url` as stored: without its account parameters or fragment."""
    parts = urlsplit(url or '')
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
             if k.lower() not in _URL_SECRET_PARAMS]
    return urlunsplit(parts._replace(query=urlencode(query), fragment=''))


def _real_game_id(game_id):
    """The id when it can name a games row; None for the wishlist's 'w12'."""
    if isinstance(game_id, int) and not isinstance(game_id, bool):
        return game_id
    return None


def judged_screenshot_urls(game_id):
    """{url key: (outcome, filename)} for each screenshot address a scrape
    already downloaded or judged for the game. {} when none, or unreadable."""
    gid = _real_game_id(game_id)
    if gid is None:
        return {}
    from services.database import query
    try:
        rows = query("SELECT url, outcome, filename FROM screenshot_sources "
                     "WHERE game_id = ?", (gid,))
    except Exception as e:
        logger.warning(f"Could not read the screenshot addresses of game {gid}: {e}")
        return {}
    return {r['url']: (r['outcome'], r['filename']) for r in rows}


def forget_duplicate_verdicts(game_id):
    """Drop the game's "duplicate" verdicts. A Full Re-scrape rebuilds the
    screenshot list, so the shot each one matched may no longer be on it."""
    gid = _real_game_id(game_id)
    if gid is None:
        return
    from services.database import execute
    try:
        execute("DELETE FROM screenshot_sources WHERE game_id = ? AND outcome = 'duplicate'",
                (gid,))
    except Exception as e:
        logger.warning(f"Could not reset the screenshot verdicts of game {gid}: {e}")


def remember_screenshot_urls(game_id, judged):
    """Record [(url, outcome, filename)] for the game, replacing an earlier
    verdict on the same address. Nothing is kept for an id with no game, and a
    failure to record never stops the scrape."""
    gid = _real_game_id(game_id)
    rows = [(gid, screenshot_url_key(url), outcome, filename, gid)
            for url, outcome, filename in judged or () if url and outcome in JUDGED_OUTCOMES]
    if gid is None or not rows:
        return
    from services.database import execute_many
    try:
        execute_many("""
            INSERT INTO screenshot_sources (game_id, url, outcome, filename)
            SELECT ?, ?, ?, ? WHERE EXISTS (SELECT 1 FROM games WHERE id = ?)
            ON CONFLICT (game_id, url) DO UPDATE SET
                outcome = excluded.outcome, filename = excluded.filename,
                judged_at = datetime('now')
        """, rows)
    except Exception as e:
        logger.warning(f"Could not record the screenshot addresses of game {gid}: {e}")
