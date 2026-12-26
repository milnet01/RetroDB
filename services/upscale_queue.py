# =============================================================================
# RETRODB - Background upscaling of scraped images (PASS-59-130)
# =============================================================================
# A scrape runs inside upscale_later(): its small images are saved as
# downloaded, and the game is listed in `pending_upscales` once the apply
# ends. One background thread then upscales each listed game's images and
# removes the row. The list lives in the database, so work left at shutdown
# resumes on the next start. Contract: docs/specs/image-pipeline.md §5.1.
# =============================================================================

import contextlib
import logging
import os
import sqlite3
import threading
import time
from datetime import datetime, timezone

from services.security import safe_path

from services.image_utils import (
    _make_responsive_variants,
    defer_upscale,
    SaveFailed,
    standardize_downloaded_image,
)

logger = logging.getLogger(__name__)

# The per-game media columns whose small images a scrape leaves for this
# worker. Fanart is never standardized, and a logo is shown at its own size.
_MEDIA_FIELDS = ('boxart', 'boxart_3d', 'boxart_back', 'screenshots')

# How long the idle worker sleeps before looking at the table again. An
# enqueue in this process wakes it at once; this catches rows another process
# (a script run outside the server) added.
_IDLE_SECONDS = 60

_wake = threading.Event()
_started = False
_start_lock = threading.Lock()


def _connect():
    from scraper.base_scraper import get_scraper_conn
    return get_scraper_conn()


def enqueue(game_id):
    """List `game_id` for upscaling. A game already listed gets a fresh
    `queued_at`, so a worker part-way through it keeps the row."""
    stamp = datetime.now(timezone.utc).isoformat()
    try:
        conn = _connect()
        try:
            conn.execute(
                "INSERT OR REPLACE INTO pending_upscales (game_id, queued_at) VALUES (?, ?)",
                (game_id, stamp))
            conn.commit()
        finally:
            conn.close()
    except sqlite3.Error as e:
        logger.warning(f"Upscale queue: could not list game {game_id}: {e}")
        return
    _wake.set()


@contextlib.contextmanager
def upscale_later(game_id):
    """Defer upscaling for the images a scrape of `game_id` saves, and list
    the game for the background worker when the scrape ends."""
    token = defer_upscale.set(True)
    try:
        yield
    finally:
        defer_upscale.reset(token)
        enqueue(game_id)


@contextlib.contextmanager
def defer_for(image_type):
    """Defer upscaling for an `image_type` image saved inside the block,
    when the worker upscales that type (PASS-59-175: an Edit-form upload).
    Yields whether it deferred; the caller then enqueues the game once its
    row names the file."""
    if image_type not in _MEDIA_FIELDS:
        yield False
        return
    token = defer_upscale.set(True)
    try:
        yield True
    finally:
        defer_upscale.reset(token)


def pending_status(game_id=None):
    """(games still listed, whether `game_id` is one of them), for the
    PASS-59-153 indicator. (0, False) when the table cannot be read."""
    try:
        conn = _connect()
        try:
            count = conn.execute("SELECT COUNT(*) FROM pending_upscales").fetchone()[0]
            listed = game_id is not None and conn.execute(
                "SELECT 1 FROM pending_upscales WHERE game_id = ?", (game_id,)
            ).fetchone() is not None
        finally:
            conn.close()
    except sqlite3.Error as e:
        logger.warning(f"Upscale queue: could not read the list: {e}")
        return 0, False
    return count, listed


def _media_files(conn, game_id):
    """(path, image_type) for each media file `game_id` names."""
    import config
    row = conn.execute(
        f"SELECT {', '.join(_MEDIA_FIELDS)} FROM games WHERE id = ?", (game_id,)
    ).fetchone()
    if row is None:
        return []
    files = []
    for field in _MEDIA_FIELDS:
        folder = os.path.join(config.IMAGE_PATH, field)
        for name in (row[field] or '').split(','):
            name = name.strip()
            # A stored name must stay inside its folder (as PASS-59-238 has
            # the WebP job do); anything else is skipped, never rewritten.
            path = safe_path(os.path.join(folder, name), folder) if name else None
            if path:
                files.append((path, field))
    return files


def _still_named(conn, game_id, path):
    """Whether `game_id` still names `path` and the file is still there."""
    return os.path.exists(path) and any(p == path for p, _ in _media_files(conn, game_id))


def _identity(path):
    """What tells one file at `path` from a newer one written over it."""
    try:
        st = os.stat(path)
    except OSError:
        return None
    return (st.st_ino, st.st_size, st.st_mtime_ns)


def _variants_missing(path, image_type):
    """Whether a small copy of this picture is absent or older than it."""
    from services.image_utils import _RESPONSIVE_VARIANTS, _variant_path
    try:
        sizes = _RESPONSIVE_VARIANTS.get(image_type)
        if not sizes:
            return False
        from PIL import Image
        source = os.path.getmtime(path)
        with Image.open(path) as opened:
            source_width = opened.size[0]
        for suffix, width in sizes:
            variant = _variant_path(path, suffix)
            wanted = source_width > width   # a source not wider gets no variant
            if wanted != os.path.exists(variant):
                return True                 # missing, or one to prune
            if wanted and os.path.getmtime(variant) < source:
                return True
    except Exception:  # noqa: BLE001 - when unsure, rebuild
        return True
    return False


def process_game(game_id, queued_at):
    """Standardize every image `game_id` names, then drop its row unless a
    newer scrape listed the game again meanwhile. An image the game stops
    naming part-way (a clear) is not saved, so no orphan file is written.

    The row stays, and False is returned, when a picture could not be saved
    or the game came to name another file while this ran."""
    started = time.monotonic()
    conn = _connect()
    done = True
    try:
        files = [(p, t) for p, t in _media_files(conn, game_id) if os.path.exists(p)]
        for path, image_type in files:
            # PASS-59-238 — the file must also be the one read: a scrape that
            # downloads a newer picture under the same name meanwhile wins.
            seen = _identity(path)

            def still_wanted(path=path, seen=seen):
                return (_identity(path) == seen
                        and _still_named(conn, game_id, path))
            try:
                standardize_downloaded_image(path, image_type, still_wanted,
                                             raise_errors=True)
                # Variants follow whatever file is there now, ours or newer.
                # Rebuilt only when the file changed or a variant is missing
                # (PASS-59-395): else two resize passes per cover, for nothing.
                if _still_named(conn, game_id, path) and (
                        _identity(path) != seen or _variants_missing(path, image_type)):
                    _make_responsive_variants(path, image_type)
            except SaveFailed as e:
                logger.warning(f"Upscale queue: {path} not saved, to be tried again: {e}")
                done = False
            except Exception as e:
                logger.warning(f"Upscale queue: {path} failed: {e}")
        # A file renamed meanwhile (the WebP job) has not been looked at yet.
        if any(os.path.exists(p) and (p, t) not in files
               for p, t in _media_files(conn, game_id)):
            done = False
        if done:
            conn.execute("DELETE FROM pending_upscales WHERE game_id = ? AND queued_at = ?",
                         (game_id, queued_at))
            conn.commit()
    finally:
        conn.close()
    logger.info(f"Upscale queue: game {game_id}, {len(files)} images, "
                f"{time.monotonic() - started:.1f}s")
    return done


def forget_cleared():
    """Drop the rows of games that no longer name any image to upscale (a
    clear or a delete), so the waiting count is right (PASS-59-163)."""
    blank = " AND ".join(f"COALESCE({f}, '') = ''" for f in _MEDIA_FIELDS)
    try:
        conn = _connect()
        try:
            conn.execute(
                "DELETE FROM pending_upscales WHERE game_id NOT IN "
                f"(SELECT id FROM games WHERE NOT ({blank}))")
            conn.commit()
        finally:
            conn.close()
    except sqlite3.Error as e:
        logger.warning(f"Upscale queue: could not drop cleared games: {e}")


def _next_row(skip=()):
    conn = _connect()
    try:
        return conn.execute(
            "SELECT game_id, queued_at FROM pending_upscales WHERE game_id NOT IN "
            f"({','.join('?' * len(skip))}) ORDER BY queued_at LIMIT 1", tuple(skip)
        ).fetchone()
    finally:
        conn.close()


def run_pending():
    """Process listed games until the table is empty. Returns how many ran."""
    done = 0
    kept = set()    # still listed after a pass: left for the next wake
    while True:
        row = _next_row(kept)
        if row is None:
            return done
        if not process_game(row['game_id'], row['queued_at']):
            kept.add(row['game_id'])
        done += 1


def start_upscale_worker():
    """Start the background worker. Idempotent within a process."""
    global _started
    with _start_lock:
        if _started:
            return
        _started = True

    def _loop():
        while True:
            _wake.clear()
            try:
                run_pending()
            except Exception as e:  # never let the daemon die on one bad game
                logger.error("Upscale queue tick failed: %s", e, exc_info=True)
            _wake.wait(_IDLE_SECONDS)

    threading.Thread(target=_loop, name="upscale-queue", daemon=True).start()
    logger.info("Upscale queue worker started")
