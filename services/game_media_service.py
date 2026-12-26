# =============================================================================
# RETRODB - Game Media Service
# =============================================================================
# File upload / removal / path resolution helpers for the manual game-edit
# flow. Extracted from routes/games.py so the POST /game/<id> handler can read
# as high-level business logic rather than ~100 lines of inline filesystem
# manipulation.
# =============================================================================

import io
import logging
import os
import re
import tempfile

import config
from services.media_paths import video_dir
from services.security import safe_path

logger = logging.getLogger(__name__)


# Pass 45.6 — Pillow decompression-bomb cap (see services/image_utils.py
# for the full motivation). Set once at module import so every Image.open
# below — currently `_validate_image_bytes` — inherits the limit and
# raises `Image.DecompressionBombError` instead of OOM-killing the worker.
try:
    from PIL import Image as _PIL_Image
    _PIL_Image.MAX_IMAGE_PIXELS = getattr(config, 'IMAGE_MAX_PIXELS', None) or 64_000_000
    del _PIL_Image
except ImportError:
    pass

ALLOWED_IMAGE_EXT = frozenset({'jpg', 'jpeg', 'png', 'gif', 'webp'})
ALLOWED_VIDEO_EXT = frozenset({'mp4', 'webm', 'ogg'})

# Per-type upload size ceilings (bytes). Sit under the global
# MAX_CONTENT_LENGTH (config.MAX_UPLOAD_BYTES) to reject oversize single files
# before they clobber disk. Videos use config.MAX_VIDEO_SIZE.
MAX_IMAGE_SIZE = 10 * 1024 * 1024  # 10 MB

# Matches video extensions but is checked by extension on the caller; we
# don't probe video containers here.
_VIDEO_EXT = ALLOWED_VIDEO_EXT


def _validate_image_bytes(raw: bytes) -> bool:
    """Decode the uploaded bytes with Pillow and run verify() to catch
    content-type spoofs (e.g. .exe renamed to .jpg). Returns True if the
    bytes parse as a real image, False otherwise. Pillow is a hard runtime
    dependency already (used for screenshot dedup + standardization).
    """
    try:
        from PIL import Image
    except ImportError:
        # Pillow missing → skip the magic-byte check rather than blocking
        # uploads entirely. In practice Pillow is always installed.
        logger.warning("Pillow not installed — skipping image magic-byte validation")
        return True
    try:
        from services.image_utils import ALLOWED_IMAGE_FORMATS
        with Image.open(io.BytesIO(raw), formats=ALLOWED_IMAGE_FORMATS) as im:
            im.verify()
        return True
    except Image.DecompressionBombError as e:
        # Pass 45.6 — log decompression-bomb attempts at warning so admins
        # see them in the security log, not just a generic verify-failed
        # line. The cap is set at module import via Image.MAX_IMAGE_PIXELS.
        logger.warning(f"Image upload rejected: decompression bomb ({e})")
        return False
    except Exception as e:
        logger.warning(f"Image upload rejected by PIL.verify(): {e}")
        return False


def image_dir(subdir):
    """Absolute path to a per-type image subdirectory (boxart, fanart, ...)."""
    return os.path.join(config.IMAGE_PATH, subdir)


def _media_candidate(filename, media_type):
    """(path a stored media filename names, the root it was joined to)."""
    # Validate against the root actually joined to. A frozen build puts
    # STATIC_PATH in the read-only bundle and IMAGE_PATH beside the launcher,
    # so checking an IMAGE_PATH candidate for containment in STATIC_PATH is
    # always False and remove_media_file silently no-ops on every image.
    if media_type == 'video':
        base = os.path.dirname(video_dir())
        if not filename.startswith('/') and not filename.startswith('videos/'):
            candidate = os.path.join(video_dir(), filename)
        else:
            candidate = os.path.join(base, filename.lstrip('/'))
    else:
        from services.image_utils import media_folder
        subdir = media_folder(media_type)  # boxart, boxart_3d, boxart_back, fanart, game_logos
        if not filename.startswith('/') and not filename.startswith('images/'):
            base = config.IMAGE_PATH
            candidate = os.path.join(base, subdir, filename)
        else:
            # Pass 59.72 -- "images/..." is relative to IMAGE_PATH's parent,
            # the writable tree, not to the bundle's STATIC_PATH.
            base = os.path.dirname(config.IMAGE_PATH)
            candidate = os.path.join(base, filename.lstrip('/'))
    return candidate, base


def resolve_media_path(filename, media_type):
    """Return the on-disk path for a stored media filename.

    Accepts bare filenames (e.g. "42_boxart.jpg"), STATIC-prefixed paths
    (e.g. "images/boxart/42_boxart.jpg"), and "videos/"-prefixed video paths.

    Pass 32.11: the returned path is always validated to live inside
    the media root (via services.security.safe_path). A scraper
    filename derived from a URL could otherwise contain `../...`, letting
    `remove_media_file` delete files outside the image root. Returns None
    if the resolved path escapes the root it was resolved against
    (IMAGE_PATH for images, its parent for container-relative images,
    the video folder's parent for video) -- these are separate trees in a frozen build.
    """
    if not filename:
        return None

    candidate, base = _media_candidate(filename, media_type)
    safe = safe_path(candidate, base)
    if safe is None:
        logger.warning(
            f"resolve_media_path rejected: {filename!r} (media_type={media_type}) "
            f"escapes its media root"
        )
        return None
    return safe


def remove_media_file(filename, media_type):
    """Delete a stored media file from disk, with the `-sm` / `-md` variants
    a boxart-family file carries; log-and-swallow OS errors."""
    if not filename:
        return
    path = resolve_media_path(filename, media_type)
    if not path:
        return
    # `path` is what a link points at: removing that is not removing what the
    # row names, so a linked entry is left alone (PASS-59-789's rule).
    if os.path.islink(_media_candidate(filename, media_type)[0]):
        return
    from services.image_utils import _RESPONSIVE_VARIANTS, _variant_path
    paths = [path] + [_variant_path(path, suffix)
                      for suffix, _w in _RESPONSIVE_VARIANTS.get(media_type, [])]
    for p in paths:
        if not os.path.exists(p):
            continue
        try:
            os.remove(p)
        except OSError as e:
            logger.warning(f"Could not delete {media_type} {p}: {e}")


def save_upload(file_storage, dest_dir, game_id, prefix, allowed_ext, image_type=None):
    """Persist an uploaded werkzeug FileStorage if present and valid.

    Validates extension, per-type size ceiling (MAX_IMAGE_SIZE for image
    uploads), and — for images — the magic bytes via Pillow so a renamed
    .exe in a .jpg file gets rejected before it hits disk.

    Args:
        file_storage: werkzeug FileStorage (from request.files.get(...)).
        dest_dir: absolute destination directory.
        game_id: game row id, used to namespace the output filename.
        prefix: filename discriminator (e.g. 'custom', 'custom_3d').
        allowed_ext: iterable of allowed lowercase extensions (no dots).
        image_type: image type ('boxart', 'boxart_3d', 'boxart_back', 'fanart', 'game_logo'). An
            image upload then goes through the scraper's pipeline: saved in
            the configured image format, resized, and given its `-sm` / `-md`
            versions (`finalize_upload`).

    Returns:
        str or None: saved filename (basename) on success, else None.
    """
    if not file_storage or not file_storage.filename:
        return None
    original = file_storage.filename
    ext = original.rsplit('.', 1)[-1].lower() if '.' in original else ''
    if ext not in allowed_ext:
        logger.warning(f"Upload rejected: {original} — extension '{ext}' not allowed")
        return None

    is_image = ext in ALLOWED_IMAGE_EXT
    if is_image:
        raw = file_storage.read()
        if len(raw) > MAX_IMAGE_SIZE:
            logger.warning(f"Upload rejected: {original} — {len(raw)} bytes exceeds {MAX_IMAGE_SIZE}")
            return None
        if not _validate_image_bytes(raw):
            return None
        os.makedirs(dest_dir, exist_ok=True)
        new_filename = f"{game_id}_{prefix}{_upload_extension(image_type, ext)}"
        # Pass 32.9: write via tmp + os.replace. On a mid-write OOM or I/O
        # error the destination path never exists in a truncated state.
        _atomic_write_bytes(os.path.join(dest_dir, new_filename), raw)
        if image_type:
            finalize_upload(os.path.join(dest_dir, new_filename), image_type)
    else:
        # Video branch — Pass 25.6. Reject oversize videos before
        # file_storage.save() writes them to disk. Prefer Content-Length
        # when present (avoids buffering the whole payload), fall back to
        # a streamed read with a byte budget so multipart bodies without
        # per-part Content-Length are still bounded.
        # Pass 32.9: stream to a tempfile next to the destination, then
        # os.replace. Mid-stream abort removes the tmp and never leaves a
        # truncated artifact at `dest`.
        max_video_size = getattr(config, 'MAX_VIDEO_SIZE', 50 * 1024 * 1024)
        declared = getattr(file_storage, 'content_length', 0) or 0
        if declared and declared > max_video_size:
            logger.warning(
                f"Video upload rejected: {original} — declared "
                f"{declared} bytes exceeds {max_video_size}"
            )
            return None
        os.makedirs(dest_dir, exist_ok=True)
        new_filename = f"{game_id}_{prefix}.{ext}"
        dest = os.path.join(dest_dir, new_filename)
        fd, tmp_path = tempfile.mkstemp(prefix='.upload_', dir=dest_dir)
        try:
            with os.fdopen(fd, 'wb') as out:
                remaining = max_video_size
                while True:
                    chunk = file_storage.stream.read(min(1024 * 1024, remaining + 1))
                    if not chunk:
                        break
                    if len(chunk) > remaining:
                        logger.warning(
                            f"Video upload rejected: {original} — streaming size "
                            f"exceeded {max_video_size} bytes"
                        )
                        out.close()
                        try:
                            os.remove(tmp_path)
                        except OSError:
                            pass
                        return None
                    out.write(chunk)
                    remaining -= len(chunk)
            # mkstemp makes the file owner-only; media is 0644, as atomic_io
            # writes it. A disk that refuses chmod keeps the upload, as there.
            try:
                os.chmod(tmp_path, 0o644)
            except OSError as e:
                logger.warning(f"Could not make {new_filename} readable: {e}")
            os.replace(tmp_path, dest)
        except Exception:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
            raise
    logger.info(f"Saved upload: {new_filename} to {dest_dir}")
    return new_filename


def _upload_extension(image_type, ext):
    """The extension an uploaded image is stored under: the one a scraped
    image of `image_type` gets (config.IMAGE_FORMAT), so the pipeline
    re-encodes it the same way. No type keeps the upload's own."""
    if not image_type:
        return f'.{ext}'
    from services.image_utils import preferred_image_extension
    return preferred_image_extension(image_type, f'.{ext}')


def finalize_upload(path, image_type):
    """Run an uploaded image through the scraper's post-download pipeline:
    format matching its extension, size standardization and the responsive
    variants (services.image_utils.finalize_downloaded_image)."""
    try:
        from services.image_utils import finalize_downloaded_image
        finalize_downloaded_image(path, image_type)
    except Exception as e:
        logger.warning(f"Processing uploaded {image_type} {path} failed: {e}")


def _atomic_write_bytes(path, raw):
    """Write `raw` bytes to `path` atomically.

    Pass 45.5 — delegates to :func:`services.atomic_io.atomic_write_bytes`
    for its fsync, chmod-before-replace and parent-directory fsync. The video
    branch of save_upload does not use it: it streams to its own temp file and
    replaces without the fsyncs.
    """
    from services.atomic_io import atomic_write_bytes
    atomic_write_bytes(path, raw)


def save_screenshots(file_storages, game_id, existing_csv):
    """Append uploaded screenshots to the existing CSV list, skipping invalid
    extensions. Indexing continues from where the existing list left off.

    Each one goes through the scraper's pipeline (format, size), then the
    same perceptual-hash duplicate check scraped screenshots get: a shot
    that looks like one the game already has, or an earlier one in the same
    upload, is deleted and not listed.

    Returns (csv, duplicates): the new comma-separated filename list
    (including prior entries) and how many uploads were dropped as
    duplicates.
    """
    existing = [s.strip() for s in (existing_csv or '').split(',') if s.strip()]
    valid = [f for f in (file_storages or []) if f and f.filename]
    if not valid:
        return ','.join(existing), 0

    from scraper.image_dedup import get_existing_screenshot_hashes, keep_screenshot_if_unique

    ss_dir = image_dir('screenshots')
    os.makedirs(ss_dir, exist_ok=True)
    existing_hashes = get_existing_screenshot_hashes(existing)
    duplicates = 0
    # Derive the next index from the HIGHEST existing index, not the list
    # length. A gapped CSV (e.g. after stale-ref pruning removed `<id>_ss2`)
    # would make len()+1 reuse an in-use index, overwriting a screenshot on
    # disk and appending a duplicate filename to the CSV.
    max_idx = 0
    for s in existing:
        m = re.search(r'_ss(\d+)\.', s)
        if m:
            max_idx = max(max_idx, int(m.group(1)))
    next_idx = max_idx + 1
    for f in valid:
        original = f.filename
        ext = original.rsplit('.', 1)[-1].lower() if '.' in original else ''
        if ext not in ALLOWED_IMAGE_EXT:
            continue
        raw = f.read()
        if len(raw) > MAX_IMAGE_SIZE:
            logger.warning(f"Screenshot rejected: {original} — {len(raw)} bytes exceeds {MAX_IMAGE_SIZE}")
            continue
        if not _validate_image_bytes(raw):
            continue
        # A name already on disk may be another row's picture, kept when
        # this game dropped it, so it is never written over.
        while True:
            ss_filename = f"{game_id}_ss{next_idx}{_upload_extension('screenshots', ext)}"
            ss_path = os.path.join(ss_dir, ss_filename)
            if not os.path.exists(ss_path):
                break
            next_idx += 1
        # Pass 32.9: atomic write so a mid-save failure never leaves a
        # truncated screenshot visible at its final path.
        _atomic_write_bytes(ss_path, raw)
        finalize_upload(ss_path, 'screenshots')
        if not keep_screenshot_if_unique(ss_path, ss_filename, existing_hashes, 'uploaded'):
            duplicates += 1
            continue
        existing.append(ss_filename)
        next_idx += 1
        logger.info(f"Saved screenshot: {ss_filename}")
    return ','.join(existing), duplicates
