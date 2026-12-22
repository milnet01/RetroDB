# =============================================================================
# RETRODB - Picture lists for page templates
# =============================================================================
# The `srcset` string of a box picture, and the cached folder listing that
# builds it for a whole page of cards. image_utils writes the files.
# =============================================================================

import logging
import os
import time

from services.image_utils import ALLOWED_IMAGE_FORMATS, _RESPONSIVE_VARIANTS, _variant_path

logger = logging.getLogger(__name__)


def boxart_srcset(filename, sizes=None, image_type='boxart', existing=None):
    """Return a `srcset` string for a boxart filename, skipping missing variants.

    `filename` is the bare filename stored in the DB (e.g. `12_tgdb.webp`).
    `image_type` is the subdirectory under `static/images/` — `boxart` (default)
    or `boxart_3d`. The original plus each existing `-sm` / `-md` sibling is
    included so the browser can pick the smallest candidate that satisfies the
    rendered width. Returns an empty string when the original is missing.

    `existing` is an optional pre-computed set of filenames in the target
    directory (see `boxart_dir_listing()`). Supplying it lets the caller batch
    existence checks across many filenames — the function then skips the
    per-file `os.path.exists` calls and the PIL `Image.open` width read, using
    a conservative fallback (760 w) for the original's width descriptor.
    Without it, the function falls back to the per-file path used by the
    detail-page hero `<img>`.
    """
    import config

    if not filename:
        return ''

    boxart_dir = os.path.join(config.IMAGE_PATH, image_type)

    if existing is not None:
        if filename not in existing:
            return ''
        candidates = []
        for suffix, target_w in (sizes or _RESPONSIVE_VARIANTS.get(image_type, _RESPONSIVE_VARIANTS['boxart'])):
            variant_filename = os.path.basename(_variant_path(filename, suffix))
            if variant_filename in existing:
                candidates.append(f"/static/images/{image_type}/{variant_filename} {target_w}w")
        # Skip PIL open in batch mode — 500 PIL reads per request defeats the
        # whole point of grid-card srcset. The 760 fallback is a 7:10 boxart
        # ratio at the standardized 1080 height; the browser only picks the
        # original when DPR demands it.
        candidates.append(f"/static/images/{image_type}/{filename} 760w")
        return ', '.join(candidates) if candidates else ''

    original_path = os.path.join(boxart_dir, filename)
    if not os.path.exists(original_path):
        return ''

    candidates = []
    for suffix, target_w in (sizes or _RESPONSIVE_VARIANTS.get(image_type, _RESPONSIVE_VARIANTS['boxart'])):
        variant_filename = os.path.basename(_variant_path(filename, suffix))
        if os.path.exists(os.path.join(boxart_dir, variant_filename)):
            candidates.append(f"/static/images/{image_type}/{variant_filename} {target_w}w")

    # Width descriptor for the original: use actual pixel width when cheap to
    # read; otherwise fall back to a conservative upper bound (the
    # standardized target height of 1080 implies ~760 w for a 7:10 ratio).
    try:
        from PIL import Image
        with Image.open(original_path, formats=ALLOWED_IMAGE_FORMATS) as img:
            orig_w = img.size[0]
    except Image.DecompressionBombError as e:
        logger.warning(f"boxart_srcset: decompression bomb rejected for {original_path} ({e})")
        orig_w = 760
    except Exception:
        orig_w = 760
    candidates.append(f"/static/images/{image_type}/{filename} {orig_w}w")

    return ', '.join(candidates)


# PASS-59-376: a folder's listing is kept until the folder changes, so a
# library page does not list every box image on disk. Adding, removing or
# renaming a file changes the folder's mtime. A listing taken within two
# seconds of that mtime is not trusted: the filesystem clock is coarse
# enough that a second change in the same tick keeps the same mtime. Some
# filesystems (FAT, some network shares) never change a folder's mtime, so
# a listing is also taken again after a minute.
_LISTING_CACHE = {}
_LISTING_SETTLE_NS = 2_000_000_000
_LISTING_MAX_AGE_NS = 60_000_000_000


def _listing_until_folder_changes(directory):
    try:
        mtime = os.stat(directory).st_mtime_ns
    except OSError:
        _LISTING_CACHE.pop(directory, None)
        return set()
    now = time.time_ns()
    cached = _LISTING_CACHE.get(directory)
    if cached and cached[0] == mtime and now - cached[2] < _LISTING_MAX_AGE_NS:
        return cached[1]
    try:
        listing = frozenset(entry.name for entry in os.scandir(directory) if entry.is_file())
    except OSError:
        return set()
    if now - mtime > _LISTING_SETTLE_NS:
        _LISTING_CACHE[directory] = (mtime, listing, now)
    return listing


def boxart_dir_listing(image_type='boxart'):
    """Return the set of filenames in `static/images/<image_type>/`.

    Used by `build_game_card()` to batch-check boxart existence across many
    cards per request (one `os.scandir` instead of N `os.path.exists` + N
    `PIL.Image.open` calls). The listing is kept until the folder changes
    (`_listing_until_folder_changes`), and cached on `flask.g` for the
    lifetime of the request — call this once before a card-rendering loop and
    pass the returned set to `boxart_srcset(filename, existing=...)`.

    Returns an empty set if the directory is missing or unreadable, so callers
    can pass the result through unconditionally — `'' in empty_set` is `False`
    and `boxart_srcset` correctly returns `''` when the file is unknown.
    """
    import config

    cache_attr = f'_boxart_listing_{image_type}'
    try:
        from flask import g, has_request_context
        if has_request_context():
            cached = getattr(g, cache_attr, None)
            if cached is not None:
                return cached
    except Exception:
        pass    # no Flask: the listing is only not cached

    directory = os.path.join(config.IMAGE_PATH, image_type)
    listing = _listing_until_folder_changes(directory)

    try:
        from flask import g, has_request_context
        if has_request_context():
            setattr(g, cache_attr, listing)
    except Exception:
        pass

    return listing
