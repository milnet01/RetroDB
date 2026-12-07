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
        h = compute_dhash(path)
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
