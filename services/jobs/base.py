# =============================================================================
# RETRODB - Background Job Services: Shared Base
# =============================================================================
# Contains shared helpers used by all job types:
# - _get_conn(): SQLite connection factory for background threads
# - _get_ra_credentials(): RA API credential lookup
# - _download_psn_trophy_image(): PSN trophy image downloader
# - persist_job_start/progress/complete: Crash recovery persistence
# =============================================================================

import sqlite3
import logging
import os
import json
import time
import re
import threading
import requests
from datetime import datetime, timezone

import config

from services.log_redactor import redact

# Get logger
logger = logging.getLogger(__name__)

# Set when a SIGTERM/SIGINT is received so background loops can short-circuit
# their inner `time.sleep`s and exit cleanly.  Job classes are encouraged to
# poll `shutdown_requested.is_set()` alongside their own `cancelled` flag.
shutdown_requested = threading.Event()


def request_shutdown(timeout=5.0):
    """Cancel all running job singletons and wait briefly for their worker
    threads to flush state before the process exits.

    Called from the SIGTERM/SIGINT handler installed in app.py.  Importing
    inside the function to avoid a circular dependency at module load.

    Args:
        timeout: Total seconds to wait for worker threads to drain.
    """
    shutdown_requested.set()

    # Lazy import — avoid pulling the singleton module at base import time.
    try:
        from services import jobs as _jobs_pkg
    except Exception as e:
        logger.warning(f"Shutdown: could not import jobs package: {e}")
        return

    # webp_migrate_job is left out on purpose: a restart marks it interrupted
    # and running it again is safe (docs/specs/jobs.md §8).
    candidates = [
        getattr(_jobs_pkg, 'bulk_scrape_job', None),
        getattr(_jobs_pkg, 'ra_sync_job', None),
        getattr(_jobs_pkg, 'ra_refresh_job', None),
        getattr(_jobs_pkg, 'psn_refresh_job', None),
        getattr(_jobs_pkg, 'museum_generate_job', None),
        getattr(_jobs_pkg, 'image_resize_job', None),
        getattr(_jobs_pkg, 'steam_sync_job', None),
        getattr(_jobs_pkg, 'xbox_sync_job', None),
        getattr(_jobs_pkg, 'alt_titles_backfill_job', None),
        getattr(_jobs_pkg, 'hltb_bulk_job', None),
        getattr(_jobs_pkg, 'museum_images_job', None),
        getattr(_jobs_pkg, 'ai_fill_bulk_job', None),
        getattr(_jobs_pkg, 'ss_region_repair_job', None),
        getattr(_jobs_pkg, 'mobygames_catch_up_job', None),
        getattr(_jobs_pkg, 'mame_names_job', None),
        getattr(_jobs_pkg, 'player_cores_job', None),
        getattr(_jobs_pkg, 'box_build_job', None),
    ]

    cancelled = 0
    for j in candidates:
        if j is None:
            continue
        try:
            if getattr(j, 'running', False) and hasattr(j, 'cancel'):
                j.cancel()
                cancelled += 1
        except Exception as e:
            logger.warning(f"Shutdown: cancel({type(j).__name__}) raised: {e}")

    if cancelled:
        logger.info(f"Shutdown: requested cancel on {cancelled} running job(s); waiting up to {timeout}s to drain")

    # Wait for worker threads to actually exit so persist_job_complete fires
    # before the process is reaped.
    deadline = time.monotonic() + timeout
    for j in candidates:
        if j is None:
            continue
        thread = getattr(j, '_thread', None)
        if thread is None or not thread.is_alive():
            continue
        remaining = max(0.0, deadline - time.monotonic())
        if remaining <= 0:
            break
        thread.join(timeout=remaining)


def _get_conn():
    """Get a SQLite connection with WAL mode and busy timeout for background threads.

    Sibling of services.database.get_db() and scraper.base_scraper.get_scraper_conn();
    see get_db() for what the three share.
    """
    from services.database import configure_connection
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    configure_connection(conn, busy_timeout_ms=30000, wal=True)
    # 0x10002 = enable per-connection statistics tracking for long-lived
    # connections.  A later PRAGMA optimize (no args) will ANALYZE any
    # tables whose stats went stale during this connection's lifetime.
    # See https://sqlite.org/pragma.html#pragma_optimize
    try:
        conn.execute("PRAGMA optimize=0x10002")
    except sqlite3.OperationalError:
        pass  # older SQLite builds without the 0x10002 mask — safe to skip
    return conn


def _retry_on_locked(func, max_retries=3, base_delay=1.0):
    """Retry a function on 'database is locked' errors with exponential backoff."""
    for attempt in range(max_retries + 1):
        try:
            return func()
        except sqlite3.OperationalError as e:
            if 'locked' in str(e).lower() and attempt < max_retries:
                delay = base_delay * (2 ** attempt)
                logger.warning(f"DB locked (attempt {attempt+1}/{max_retries+1}), retrying in {delay:.1f}s")
                time.sleep(delay)
            else:
                raise


def _commit_with_retry(conn, max_retries=5, base_delay=0.5):
    """Commit a persistent connection with retry on 'database is locked'.

    Unlike _retry_on_locked (which wraps open/close connection cycles),
    this retries just the commit on a long-lived connection used by job loops.
    """
    for attempt in range(max_retries + 1):
        try:
            conn.commit()
            return
        except sqlite3.OperationalError as e:
            if 'locked' in str(e).lower() and attempt < max_retries:
                delay = base_delay * (2 ** attempt)
                logger.warning(f"Commit blocked (attempt {attempt+1}/{max_retries+1}), retrying in {delay:.1f}s")
                time.sleep(delay)
            else:
                raise


def may_control(owner_id, user):
    """PASS-59-118 — a per-user job's controls belong to its owner and admins."""
    return owner_id is None or user['role'] == 'admin' or owner_id == user['id']


# Status fields that name what the owner is doing, or quote what their own
# account's service answered.
_OWNER_FIELDS = ('current_game', 'current_npwr', 'current_system', 'error', 'note', 'notice')


def status_for_viewer(job, viewer_id):
    """A per-user job's status as `viewer_id` may see it: that it is running
    and how far it is, with the owner's fields blanked for anyone else."""
    status = job.get_status()
    owner = getattr(job, '_user_id', None)
    if owner is not None and owner != viewer_id:
        status.update({key: None for key in _OWNER_FIELDS if key in status})
    return status


def queue_for_viewer(items, viewer_id):
    """Waiting RA jobs, without the id of anyone but `viewer_id`."""
    return [{**item, 'user_id': item['user_id'] if item['user_id'] == viewer_id else None}
            for item in items]


def _get_ra_credentials(user_id=None):
    """Get RA credentials: `user_id`'s own account when set, else the global
    one via scraper_manager (falling back to config.py).

    PASS-59-118 — a job writing a user's progress rows must read that user's
    RA account, as `services.auth.get_user_ra_credentials` does for routes.
    """
    if user_id is not None:
        conn = _get_conn()
        try:
            row = conn.execute(
                "SELECT ra_username, ra_api_key FROM user_settings WHERE user_id = ?",
                (user_id,)).fetchone()
        finally:
            conn.close()
        if row and row['ra_username'] and row['ra_api_key']:
            return row['ra_username'], row['ra_api_key']
    from scraper.scraper_manager import get_api_key
    ra_api_key = get_api_key('ra_apikey', 'RETROACHIEVEMENTS_API_KEY')
    ra_username = get_api_key('ra_username', 'RETROACHIEVEMENTS_USERNAME')
    return ra_username, ra_api_key


def _download_psn_avatar(username, avatar_url):
    """Download a PSN profile avatar into static/images/avatars/.

    PSN's avatar CDN URLs require a browser-like request (the User-Agent on
    Python's default `requests` is blocked, and the URLs themselves are
    sometimes signed / short-lived). We mirror the image into the
    local static directory so the browser can serve it without needing
    outbound access to PSN and without leaking the user's real CDN URL
    across the wire.

    Args:
        username: PSN username — used as part of the output filename.
        avatar_url: Remote PSN avatar URL.

    Returns:
        str or None: Browser-relative path (e.g. "/static/images/avatars/
        psn_milnet.png?t=1234") on success, None on failure.
    """
    if not avatar_url or not username:
        return None

    safe_user = ''.join(c for c in username if c.isalnum() or c in ('-', '_')).lower()
    if not safe_user:
        return None

    ext_raw = avatar_url.rsplit('?', 1)[0].rsplit('.', 1)[-1].lower()
    ext = ext_raw if ext_raw in ('png', 'jpg', 'jpeg', 'webp', 'gif') else 'png'

    dest_dir = os.path.join(config.IMAGE_PATH, 'avatars')
    filename = f'psn_{safe_user}.{ext}'
    dest_path = os.path.join(dest_dir, filename)

    try:
        os.makedirs(dest_dir, exist_ok=True)
        # PSN CDN rejects the default python-requests UA.
        if _fetch_psn_image(avatar_url, dest_path, headers={'User-Agent': 'Mozilla/5.0 (RetroDB)'}):
            cache_bust = int(time.time())
            return f'/static/images/avatars/{filename}?t={cache_bust}'
    except Exception as e:
        logger.warning(f"Failed to download PSN avatar for {username}: {e}")
    return None


_NPWR_ID_RE = re.compile(r'[A-Za-z0-9_]+')


def is_valid_npwr_id(npwr_id):
    """True for a PSN title id such as NPWR12345_00: letters, digits, underscore.

    The id names a folder under the image path, so nothing that could climb
    out of it (a dot, a slash) is accepted (PASS-59-364).
    """
    return isinstance(npwr_id, str) and _NPWR_ID_RE.fullmatch(npwr_id) is not None


def _fetch_psn_image(url, dest_path, headers=None):
    """Download one PSN image to `dest_path`; True when a non-empty file landed.

    The URL comes from Sony's reply, so it goes through the SSRF gate (public
    hosts only, the address pinned, on every redirect), and the body stops at
    MAX_MEDIA_DOWNLOAD_BYTES. A refused or oversize download leaves no file
    behind (PASS-59-364).
    """
    from services.ssrf import BlockedURL, pinned_get
    max_bytes = getattr(config, 'MAX_MEDIA_DOWNLOAD_BYTES', 50 * 1024 * 1024)
    tmp_path = dest_path + '.part'
    try:
        with pinned_get(requests, url, timeout=15, headers=headers) as resp:
            if resp.status_code != 200:
                return False
            try:
                declared = int(resp.headers.get('Content-Length') or 0)
            except (TypeError, ValueError):
                declared = 0
            if declared > max_bytes:
                logger.warning(f"PSN image refused: declared {declared} bytes exceeds {max_bytes}")
                return False
            written = 0
            with open(tmp_path, 'wb') as f:
                for chunk in resp.iter_content(chunk_size=8192):
                    if not chunk:
                        continue
                    written += len(chunk)
                    if written > max_bytes:
                        logger.warning(f"PSN image aborted: more than {max_bytes} bytes")
                        return False
                    f.write(chunk)
            if written == 0:
                return False
        os.replace(tmp_path, dest_path)
        return True
    except BlockedURL as e:
        logger.warning(f"PSN image URL refused ({e})")
        return False
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


def _download_psn_trophy_image(npwr_id, image_url, trophy_id=None):
    """Download a PSN trophy image locally (thread-safe standalone version).

    Args:
        npwr_id: NPWR ID for the game (used as folder name)
        image_url: Remote CDN URL to download from
        trophy_id: If None, downloads game icon as ICON0.PNG.
                   If int, downloads trophy icon as TROP{NNN}.PNG.
    Returns:
        Filename on success, None on failure.
    """
    if not image_url or not is_valid_npwr_id(npwr_id):
        return None

    dest_dir = os.path.join(config.IMAGE_PATH, 'trophies', npwr_id)
    if trophy_id is not None:
        filename = f'TROP{int(trophy_id):03d}.PNG'
    else:
        filename = 'ICON0.PNG'

    dest_path = os.path.join(dest_dir, filename)

    # Skip if already downloaded; an empty file left by an older failed
    # download is fetched again (PASS-59-371).
    if os.path.exists(dest_path) and os.path.getsize(dest_path) > 0:
        return filename

    try:
        os.makedirs(dest_dir, exist_ok=True)
        if _fetch_psn_image(image_url, dest_path):
            return filename
    except Exception as e:
        logger.warning(f"Failed to download PSN trophy image {filename} for {npwr_id}: {e}")

    return None


# =============================================================================
# CROSS-PROCESS JOB SINGLETON LOCK (Pass 41.6.A)
# =============================================================================
#
# Each job class keeps an in-memory `self.running` flag that prevents
# concurrent starts within a single Python process. Multi-worker WSGI
# deployments (e.g. `gunicorn --workers 2`) have no cross-process guard:
# two workers can each run their own bulk-scrape against the same
# system simultaneously, doubling API load and racing on DB writes.
#
# `acquire_job_singleton_lock(name)` opens an `fcntl.flock(LOCK_EX |
# LOCK_NB)` advisory lock on a sentinel file in `job_locks/` beside the database file.
# A successful acquire returns the open file descriptor; the caller
# must keep the FD open for the lifetime of the run and pass it to
# `release_job_singleton_lock(fd)` from a `finally:` clause when done.
# A failed acquire returns `None` and the caller should refuse the
# `start()` request.
#
# The OS releases the lock automatically when the process dies (file
# descriptor closed by kernel), so a SIGKILL'd worker doesn't leave
# orphan locks. `flock` is process-scoped (not thread-scoped) — fine
# for our case where each job runs at most one worker thread per process.
#
# Linux/macOS only — fcntl is unavailable on Windows. RetroDB ships
# Linux containers as the deployment target; on Windows the helpers
# are no-ops (in-memory `self.running` remains the only guard).

_JOB_LOCK_DIR = None


def _get_job_lock_dir():
    global _JOB_LOCK_DIR
    if _JOB_LOCK_DIR is not None:
        return _JOB_LOCK_DIR
    base = os.path.dirname(os.path.abspath(config.DB_PATH))
    _JOB_LOCK_DIR = os.path.join(base, 'job_locks')
    try:
        os.makedirs(_JOB_LOCK_DIR, exist_ok=True)
    except OSError as e:
        logger.warning(f"Could not create job-lock dir {_JOB_LOCK_DIR}: {e}")
    return _JOB_LOCK_DIR


def acquire_job_singleton_lock(job_name):
    """Pass 41.6.A — try to acquire a cross-process advisory lock for a
    given job name (e.g. 'bulk_scrape', 'ra_sync').

    Returns the open file descriptor on success, `None` on failure
    (another process is already running this job). The caller must keep
    the FD open for the duration of the run and pass it to
    `release_job_singleton_lock(fd)` in a `finally:` clause.

    On Windows / fcntl-unavailable platforms this is a no-op that always
    returns a sentinel `0` (treat as "acquired"); the in-memory
    `self.running` flag remains the only guard there.
    """
    try:
        import fcntl
    except ImportError:
        # Windows / non-POSIX: no advisory locking available.
        logger.debug(f"acquire_job_singleton_lock({job_name}): fcntl unavailable; falling back to in-memory guard only")
        return 0
    safe_name = ''.join(c for c in job_name if c.isalnum() or c in ('_', '-'))
    if not safe_name:
        return None
    lock_path = os.path.join(_get_job_lock_dir(), f'{safe_name}.lock')
    try:
        fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o644)
    except OSError as e:
        logger.warning(f"Could not open job-lock file {lock_path}: {e}")
        return None
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        logger.warning(f"Job '{job_name}' is already running on another worker; refusing concurrent start")
        os.close(fd)
        return None
    except OSError as e:
        # Some filesystems (NFS) don't support flock — treat as "no
        # cross-process guard available" and let the caller proceed.
        logger.warning(f"flock not supported on {lock_path}: {e}; in-memory guard only")
        os.close(fd)
        return 0
    return fd


def job_lock_held(job_name):
    """True when another run holds `job_name`'s singleton lock.

    For jobs that must not run beside a different job (PASS-49-7:
    image_resize and webp_migrate both rewrite the boxart tree)."""
    fd = acquire_job_singleton_lock(job_name)
    if fd is None:
        return True
    release_job_singleton_lock(fd)
    return False


def release_job_singleton_lock(fd):
    """Release the lock acquired by `acquire_job_singleton_lock`. Safe to
    call with `None` or the sentinel `0`."""
    if fd is None or fd == 0:
        return
    try:
        import fcntl
        fcntl.flock(fd, fcntl.LOCK_UN)
    except (ImportError, OSError):
        pass
    try:
        os.close(fd)
    except OSError:
        pass


def release_singleton_fd(job_obj, attr='_singleton_fd'):
    """Release the FD stored on `job_obj.<attr>` (if any) and clear the
    attribute. Idempotent — safe to call from multiple terminal-cleanup
    branches without re-releasing or AttributeError. Pass 41.6.A-extend
    helper used by every job class with cross-process lock support."""
    fd = getattr(job_obj, attr, None)
    if fd is not None:
        # Cleared first: once the lock is free a new start may store its own.
        setattr(job_obj, attr, None)
        release_job_singleton_lock(fd)


# =============================================================================
# RESUME-PATH HELPERS (Pass 38.8)
# =============================================================================
# What the `resume_from_params` methods share: pad the ID list with None
# placeholders for already-processed items, restore counts from progress,
# and acquire the singleton lock or log and bail.

def pad_resume_game_ids(resume_index, remaining_ids):
    """Prepend `resume_index` None placeholders to `remaining_ids`.

    The worker thread iterates the padded list by index, skipping Nones,
    so its `current_index` stays consistent with the original total
    rather than restarting from zero."""
    return [None] * resume_index + list(remaining_ids)


def restore_progress_counts(job, resume_index, progress):
    """Inside-lock helper: write `current_index` + success/failed/skipped
    counts onto `job` from the persisted `progress` dict.

    Caller is responsible for holding `job._lock` and having already set
    `job.running = True` / `job.reset()`.  `progress=None` is treated as
    a fresh resume (all counts zero)."""
    job.current_index = resume_index
    job.success_count = progress.get('success', 0) if progress else 0
    job.failed_count = progress.get('failed', 0) if progress else 0
    job.skipped_count = progress.get('skipped', 0) if progress else 0


def try_acquire_singleton_or_warn(lock_name, kind='resume'):
    """Acquire the named cross-process job singleton lock or log a
    warning and return None if it's held by another worker.

    Centralises the "lock held by another worker process" warning
    string used identically across five resume paths."""
    singleton_fd = acquire_job_singleton_lock(lock_name)
    if singleton_fd is None:
        logger.warning(
            f"{lock_name} {kind} refused: lock held by another worker process"
        )
    return singleton_fd


# =============================================================================
# GAME-LIST JOB LOOP
# =============================================================================

def run_game_list_job(job, job_type, label, prepare, progress_counts, summary, log):
    """Run a job that handles a list of games one at a time, to its end.

    Call on the worker thread. `job` has `_lock`, `_singleton_fd`, `running`,
    `completed`, `cancelled`, `error_message`, `failed_count`, `total_games`,
    `current_index`, `current_game` and `current_system`.

    `prepare()` returns (games, params, handle_game, stop_reason). Each game is
    a dict with `id`, `title` and `system_name`; `params` is saved with the job.
    `handle_game(write_conn, game)` does one game and returns true to end the
    run. `stop_reason` is None, or is asked under the lock before each game for
    a message that ends the run. `progress_counts()` (under the lock) gives the
    job's own progress fields and `summary()` (under the lock) the closing log
    line. A run that ends with `job.error_message` set is saved as failed.
    """
    persist_id = None
    try:
        games, params, handle_game, stop_reason = prepare()

        with job._lock:
            job.total_games = len(games)

        persist_id = persist_job_start(job_type, {**params, 'total': len(games)})

        if not games:
            with job._lock:
                job.completed = True
                job.running = False
            release_singleton_fd(job)
            persist_job_complete(persist_id, status='completed')
            return

        write_conn = _get_conn()
        last_persist = time.time()

        try:
            for i, game in enumerate(games):
                with job._lock:
                    if job.cancelled:
                        break
                    message = stop_reason() if stop_reason else None
                    if message:
                        job.error_message = message
                        break
                    job.current_index = i + 1
                    job.current_game = game['title']
                    job.current_system = game.get('system_name') or ''

                # Pass 41.6.B — snapshot under the lock, persist outside:
                # the write can wait up to 30s on a busy database, and every
                # status poll takes the same lock.
                if time.time() - last_persist >= 15:
                    _commit_with_retry(write_conn)
                    with job._lock:
                        progress_payload = {
                            'current': i + 1, 'total': len(games),
                            **progress_counts(),
                            'current_item': job.current_game,
                        }
                    persist_job_progress(persist_id, progress_payload)
                    last_persist = time.time()

                try:
                    # Commit the previous game's write before this game's
                    # network lookup: an open write transaction holds SQLite's
                    # one writer lock and stalls every other writer.
                    if write_conn.in_transaction:
                        _commit_with_retry(write_conn)
                    if handle_game(write_conn, game):
                        break
                except Exception as e:
                    log.warning(f"{label}: failed for game {game['id']} ({game['title']}): {e}")
                    with job._lock:
                        job.failed_count += 1

            _commit_with_retry(write_conn)
        finally:
            write_conn.close()

        with job._lock:
            job.completed = True
            job.running = False
            stop_error = job.error_message
            final_status = 'failed' if stop_error else resolve_terminal_status(job.cancelled)
            log.info(summary())
        release_singleton_fd(job)

        if persist_id:
            persist_job_complete(persist_id, status=final_status, error=stop_error)

    except Exception as e:
        log.error(f"{label} error: {e}", exc_info=True)
        with job._lock:
            job.completed = True
            job.running = False
            job.error_message = redact(str(e))
        release_singleton_fd(job)
        if persist_id:
            persist_job_complete(persist_id, status='failed', error=str(e))


# =============================================================================
# JOB PERSISTENCE HELPERS (crash recovery)
# =============================================================================

def persist_job_start(job_type, params=None):
    """Record a new job starting in the job_queue table.

    Args:
        job_type: The job's name, such as 'bulk_scrape' or 'hltb_bulk'
        params: Optional dict of job-specific parameters (stored as JSON)

    Returns:
        int: The job_queue row ID, or None on failure.
    """
    try:
        def _do_insert():
            now = datetime.now(timezone.utc).isoformat()
            conn = _get_conn()
            try:
                c = conn.cursor()
                c.execute(
                    "INSERT INTO job_queue (job_type, status, progress, created_at, updated_at, params) "
                    "VALUES (?, 'running', ?, ?, ?, ?)",
                    (job_type, json.dumps({'current': 0, 'total': 0}), now, now,
                     json.dumps(params) if params else None)
                )
                row_id = c.lastrowid
                conn.commit()
                return row_id
            finally:
                conn.close()

        row_id = _retry_on_locked(_do_insert)
        logger.debug(f"Persisted job start: type={job_type}, id={row_id}")
        return row_id
    except Exception as e:
        logger.warning(f"Failed to persist job start: {e}")
        return None


def persist_job_progress(job_id, progress_dict, conn=None):
    """Update progress JSON for a running job.

    Args:
        job_id: The job_queue row ID returned by persist_job_start.
        progress_dict: Dict with progress info (current, total, current_item, etc.)
        conn: Optional persistent connection to reuse.  When provided, avoids
            the ~3-10 ms open+PRAGMA overhead on every progress tick inside a
            tight job loop.  The caller owns the connection lifecycle.
    """
    if job_id is None:
        return
    now = datetime.now(timezone.utc).isoformat()
    payload = (json.dumps(progress_dict), now, job_id)
    sql = "UPDATE job_queue SET progress = ?, updated_at = ? WHERE id = ?"

    if conn is not None:
        try:
            conn.execute(sql, payload)
            _commit_with_retry(conn, max_retries=5, base_delay=0.5)
        except Exception as e:
            logger.warning(f"Failed to persist job progress on shared conn: {e}")
        return

    try:
        def _do_update():
            fresh = _get_conn()
            try:
                fresh.execute(sql, payload)
                fresh.commit()
            finally:
                fresh.close()

        _retry_on_locked(_do_update, max_retries=5, base_delay=0.5)
    except Exception as e:
        logger.warning(f"Failed to persist job progress: {e}")


def get_interrupted_jobs():
    """Get jobs that were running when the server stopped.

    Returns list of dicts with id, job_type, params, progress.
    """
    try:
        conn = _get_conn()
        try:
            c = conn.cursor()
            c.execute("""
                SELECT id, job_type, params, progress
                FROM job_queue WHERE status = 'running'
                ORDER BY created_at ASC
            """)
            jobs = []
            for row in c.fetchall():
                jobs.append({
                    'id': row['id'],
                    'job_type': row['job_type'],
                    'params': json.loads(row['params']) if row['params'] else {},
                    'progress': json.loads(row['progress']) if row['progress'] else {}
                })
            return jobs
        finally:
            conn.close()
    except Exception as e:
        logger.warning(f"Failed to get interrupted jobs: {e}")
        return []


def mark_interrupted_job_failed(job_id):
    """Mark a specific interrupted job as failed (when resume isn't possible)."""
    try:
        conn = _get_conn()
        try:
            conn.execute(
                "UPDATE job_queue SET status = 'failed', error_message = 'Could not auto-resume after restart', "
                "completed_at = ? WHERE id = ?",
                (datetime.now(timezone.utc).isoformat(), job_id)
            )
            conn.commit()
        finally:
            conn.close()
    except Exception as e:
        logger.warning(f"Failed to mark job {job_id} as failed: {e}")


def mark_jobs_interrupted():
    """Mark all 'running', 'queued' and 'resuming' jobs as 'interrupted' at startup.

    Both running and queued jobs are orphaned after a server restart — the
    in-memory state (threads, queue) is lost.  Marking them all as
    'interrupted' lets the dashboard recovery banner show a clean, accurate
    list without stale duplicates accumulating across restarts.

    Returns list of dicts (id, job_type, status) for logging purposes.
    """
    try:
        conn = _get_conn()
        try:
            now = datetime.now(timezone.utc).isoformat()
            c = conn.cursor()
            c.execute("SELECT id, job_type, status FROM job_queue "
                      "WHERE status IN ('running', 'queued', 'resuming')")
            rows = c.fetchall()
            affected = []
            for row in rows:
                c.execute(
                    "UPDATE job_queue SET status = 'interrupted', updated_at = ? WHERE id = ?",
                    (now, row['id'])
                )
                affected.append({'id': row['id'], 'job_type': row['job_type'], 'status': row['status']})
            conn.commit()
            return affected
        finally:
            conn.close()
    except Exception as e:
        logger.warning(f"Failed to mark jobs interrupted: {e}")
        return []


def get_recoverable_jobs():
    """Get deduplicated recoverable jobs, ordered by created_at ASC.

    For bulk_scrape, multiple records of the same work can accumulate across
    restarts; the extras are auto-dismissed so the dashboard stays clean.

    Returns list of dicts: id, job_type, status, params (parsed), progress (parsed), created_at.
    """
    try:
        conn = _get_conn()
        try:
            c = conn.cursor()
            c.execute("""
                SELECT id, job_type, status, params, progress, created_at
                FROM job_queue
                WHERE status = 'interrupted'
                ORDER BY created_at ASC
            """)
            all_jobs = []
            for row in c.fetchall():
                try:
                    all_jobs.append({
                        'id': row['id'],
                        'job_type': row['job_type'],
                        'status': row['status'],
                        'params': json.loads(row['params']) if row['params'] else {},
                        'progress': json.loads(row['progress']) if row['progress'] else {},
                        'created_at': row['created_at']
                    })
                except ValueError as e:
                    logger.warning(f"Unreadable saved job {row['id']} left out: {e}")

            # Deduplicate: for bulk_scrape, two records of one (system_id,
            # scrape_mode) are one piece of work only when their game lists
            # match, or one holds the other: a hand-picked selection carries
            # its system id too. The longer list is kept; of two equal lists,
            # the most progress, then the newest. A multi-system scrape
            # (system_id None) is never deduplicated.
            best = {}  # key -> [(job, its game ids)]
            dismiss_ids = []
            jobs = []

            for job in all_jobs:
                if job['job_type'] == 'bulk_scrape' and job['params'].get('system_id') is not None:
                    key = (job['params'].get('system_id'),
                           job['params'].get('scrape_mode', 'fill_missing'))
                    games = {g for g in job['params'].get('game_ids') or () if g is not None}
                    kept = best.setdefault(key, [])
                    twin = next((n for n, (_job, other) in enumerate(kept)
                                 if games <= other or other <= games), None)
                    if twin is None:
                        kept.append((job, games))
                        continue
                    prev, other = kept[twin]
                    rank = (len(games), job['progress'].get('current', 0), job['created_at'])
                    if rank > (len(other), prev['progress'].get('current', 0),
                               prev['created_at']):
                        dismiss_ids.append(prev['id'])
                        kept[twin] = (job, games)
                    else:
                        dismiss_ids.append(job['id'])
                else:
                    jobs.append(job)

            # Auto-dismiss duplicates
            if dismiss_ids:
                now = datetime.now(timezone.utc).isoformat()
                for did in dismiss_ids:
                    c.execute(
                        "UPDATE job_queue SET status = 'dismissed', completed_at = ?, updated_at = ? WHERE id = ?",
                        (now, now, did)
                    )
                conn.commit()
                logger.info(f"Auto-dismissed {len(dismiss_ids)} duplicate recoverable job(s)")

            # Merge: non-bulk_scrape jobs + deduplicated bulk_scrape jobs
            jobs.extend(job for kept in best.values() for job, _games in kept)
            jobs.sort(key=lambda j: j['created_at'])
            return jobs
        finally:
            conn.close()
    except Exception as e:
        logger.warning(f"Failed to get recoverable jobs: {e}")
        return []


def claim_recoverable_job(job_id):
    """Mark an interrupted job as being resumed. False when another request
    got there first, so two quick clicks start it once (PASS-59-243)."""
    conn = _get_conn()
    try:
        cur = conn.execute(
            "UPDATE job_queue SET status = 'resuming', updated_at = ? "
            "WHERE id = ? AND status = 'interrupted'",
            (datetime.now(timezone.utc).isoformat(), job_id))
        conn.commit()
        return cur.rowcount == 1
    finally:
        conn.close()


def release_recoverable_job(job_id):
    """Put a claimed job back on the dashboard when its resume failed."""
    conn = _get_conn()
    try:
        conn.execute("UPDATE job_queue SET status = 'interrupted' "
                     "WHERE id = ? AND status = 'resuming'", (job_id,))
        conn.commit()
    finally:
        conn.close()


def dismiss_job(job_id):
    """Dismiss an interrupted or queued job so it no longer appears on the dashboard."""
    try:
        conn = _get_conn()
        try:
            now = datetime.now(timezone.utc).isoformat()
            conn.execute(
                "UPDATE job_queue SET status = 'dismissed', completed_at = ?, updated_at = ? "
                "WHERE id = ? AND status IN ('interrupted', 'queued')",
                (now, now, job_id)
            )
            conn.commit()
        finally:
            conn.close()
    except Exception as e:
        logger.warning(f"Failed to dismiss job {job_id}: {e}")


def persist_job_queued(job_type, params=None, progress=None):
    """Persist a queued job to the database (survives restarts).

    Same pattern as persist_job_start but with status='queued'. `progress`
    is how far a displaced job had got, so a resume continues from there.
    Returns the job_queue row ID, or None on failure.
    """
    try:
        def _do_insert():
            now = datetime.now(timezone.utc).isoformat()
            conn = _get_conn()
            try:
                c = conn.cursor()
                c.execute(
                    "INSERT INTO job_queue (job_type, status, progress, created_at, updated_at, params) "
                    "VALUES (?, 'queued', ?, ?, ?, ?)",
                    (job_type, json.dumps(progress or {'current': 0, 'total': 0}), now, now,
                     json.dumps(params) if params else None)
                )
                row_id = c.lastrowid
                conn.commit()
                return row_id
            finally:
                conn.close()

        row_id = _retry_on_locked(_do_insert)
        logger.debug(f"Persisted queued job: type={job_type}, id={row_id}")
        return row_id
    except Exception as e:
        logger.warning(f"Failed to persist queued job: {e}")
        return None


def remove_queued_job(job_id):
    """Remove a queued job from the database (when it starts running or is cancelled)."""
    if job_id is None:
        return
    try:
        def _do_delete():
            conn = _get_conn()
            try:
                conn.execute(
                    "DELETE FROM job_queue WHERE id = ? AND status = 'queued'",
                    (job_id,)
                )
                conn.commit()
            finally:
                conn.close()

        _retry_on_locked(_do_delete)
        logger.debug(f"Removed queued job: id={job_id}")
    except Exception as e:
        logger.warning(f"Failed to remove queued job {job_id}: {e}")


def sweep_old_job_history(retention_days=None):
    """Delete completed/failed/dismissed/cancelled jobs older than the
    retention window so `job_queue` doesn't grow unbounded.

    Active states (running, queued, resuming, interrupted) are never swept — only
    terminal states whose record is purely historical.

    Args:
        retention_days: Override the config default. <= 0 disables the sweep.

    Returns:
        int: Number of rows deleted, or 0 on failure / no-op.
    """
    if retention_days is None:
        retention_days = getattr(config, 'JOB_HISTORY_RETENTION_DAYS', 30)
    if retention_days is None or retention_days <= 0:
        return 0
    try:
        conn = _get_conn()
        try:
            c = conn.cursor()
            c.execute(
                "DELETE FROM job_queue "
                "WHERE status IN ('completed', 'failed', 'dismissed', 'cancelled') "
                "AND completed_at IS NOT NULL "
                # Stored as ISO with a T; datetime() puts both in one form.
                "AND datetime(completed_at) < datetime('now', ?)",
                (f'-{int(retention_days)} days',)
            )
            deleted = c.rowcount
            conn.commit()
            if deleted:
                logger.info(f"Pruned {deleted} job_queue row(s) older than {retention_days} days")
            return deleted or 0
        finally:
            conn.close()
    except Exception as e:
        logger.warning(f"Failed to sweep old job history: {e}")
        return 0


def resolve_terminal_status(cancelled):
    """Map a job's terminal state to the status column of `job_queue`.

    Distinguishes a user-initiated cancel ('cancelled' — final, not recoverable)
    from a SIGTERM/SIGINT during shutdown ('interrupted' — recoverable via the
    dashboard banner). Without this, Pass 19.2's graceful-shutdown path wrote
    'cancelled' for both, leaving in-flight jobs invisible to the startup
    sweep and silently dropping work.
    """
    if shutdown_requested.is_set():
        return 'interrupted'
    if cancelled:
        return 'cancelled'
    return 'completed'


def persist_job_complete(job_id, status='completed', error=None):
    """Mark a job as completed, failed, or cancelled.

    Args:
        job_id: The job_queue row ID returned by persist_job_start.
        status: Final status ('completed', 'failed', 'cancelled')
        error: Optional error message string. Redacted before it is saved: an
            exception's text can carry a request URL with a key in it
            (PASS-59-240).
    """
    if job_id is None:
        return
    if error:
        error = redact(error)
    try:
        def _do_complete():
            now = datetime.now(timezone.utc).isoformat()
            conn = _get_conn()
            try:
                conn.execute(
                    "UPDATE job_queue SET status = ?, completed_at = ?, error_message = ?, updated_at = ? WHERE id = ?",
                    (status, now, error, now, job_id)
                )
                conn.commit()
            finally:
                conn.close()

        _retry_on_locked(_do_complete)
        logger.debug(f"Persisted job complete: id={job_id}, status={status}")
    except Exception as e:
        logger.warning(f"Failed to persist job completion: {e}")
