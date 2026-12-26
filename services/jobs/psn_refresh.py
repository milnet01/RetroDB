# =============================================================================
# RETRODB - PSN Trophy Refresh Job
# =============================================================================
# Bulk sync of individual PSN trophy data with rate limiting.
# =============================================================================

import threading
import time
import logging
from datetime import datetime
from services.log_redactor import redact

from services.jobs.checkpoint import sync_checkpoint
from services.jobs.platform_sync import N_, _say
from services.jobs.base import (
    _get_conn, _commit_with_retry,
    persist_job_start, persist_job_progress, persist_job_complete,
    resolve_terminal_status, shutdown_requested,
    acquire_job_singleton_lock, release_singleton_fd,
    pad_resume_game_ids, restore_progress_counts,
    try_acquire_singleton_or_warn,
)

logger = logging.getLogger(__name__)

# What stands where the current game's title does before the first game. Only
# these are translated: a game may be called what some button is.
_SIGNING_IN = N_('Starting PSN sync...')
_FETCHING = N_('Fetching game list from PSN...')
_PHASES = (_SIGNING_IN, _FETCHING, N_('Starting...'), N_('Resuming...'))
_NO_ANSWER = N_('PSN connection error. Check the log for details.')


class _SignInRefused(Exception):
    """create_psn_client's own message, which has a translation."""


class TrophyListTimeout(Exception):
    """The trophy list did not arrive in time; `fetched` titles had."""

    def __init__(self, fetched):
        super().__init__(fetched)
        self.fetched = fetched


class PSNRefreshJob:
    """Background job for syncing individual PSN trophy data with rate limiting"""

    # PSN API rate limit protection: delay between games (seconds)
    RATE_LIMIT_DELAY = 2.5

    def __init__(self):
        self._lock = threading.Lock()
        self._thread = None
        self._singleton_fd = None
        self.reset()

    def reset(self):
        """Reset job state"""
        self.job_id = None
        self.npwr_ids = []
        self.running = False
        self.paused = False
        self.completed = False
        self.cancelled = False
        self.current_index = 0
        self.current_game_title = ""
        self.titles_fetched = 0  # while the trophy list downloads
        self.success_count = 0
        self.failed_count = 0
        self.skipped_count = 0
        self.current_npwr = None
        self.error_message = None
        self.return_url = None
        self.start_time = None
        # Store user credentials for background thread
        self._npsso = None
        # Pass 31.1 / 31.5 — the user on whose behalf the refresh runs. Every
        # psn_games / psn_trophies write scopes to this id so user B's refresh
        # can't overwrite user A's rows, and resume-from-params refuses to
        # silently pick up someone else's NPSSO.
        self._user_id = None

    def get_status(self):
        """Get current job status"""
        with self._lock:
            total = len(self.npwr_ids)
            processed = self.success_count + self.failed_count + self.skipped_count
            percent = int((processed / total * 100)) if total > 0 else 0
            current_game = self.current_game_title
            if current_game in _PHASES:
                current_game = _say(current_game)
                if self.current_game_title == _FETCHING and self.titles_fetched:
                    current_game += f' ({self.titles_fetched})'

            return {
                'job_id': self.job_id,
                'running': self.running,
                'paused': self.paused,
                'completed': self.completed,
                'cancelled': self.cancelled,
                'current': self.current_index,
                'processed': processed,
                'total': total,
                'percent': percent,
                'current_game': current_game,
                'current_npwr': self.current_npwr,
                'success': self.success_count,
                'failed': self.failed_count,
                'skipped': self.skipped_count,
                'error': _say(self.error_message),
                'return_url': self.return_url
            }

    def start(self, npwr_ids, npsso, return_url=None, user_id=None):
        """Start a new PSN trophy refresh job (Pass 31.1 — user_id required
        to scope every psn_games / psn_trophies write to the caller)."""
        if not npwr_ids:
            return {'success': False, 'error': _say(N_('No games to refresh'))}

        if not npsso:
            return {'success': False, 'error': _say(N_('PSN NPSSO not configured'))}

        if not user_id:
            return {'success': False, 'error': 'PSN refresh requires a caller user_id'}

        # Get the first game's title for immediate UI feedback
        first_game_title = None
        if npwr_ids:
            try:
                conn = _get_conn()
                c = conn.cursor()
                c.execute(
                    "SELECT title FROM psn_games WHERE npwr_id = ? AND user_id = ?",
                    (npwr_ids[0], user_id),
                )
                row = c.fetchone()
                if row:
                    first_game_title = row['title']
                conn.close()
            except Exception as e:
                logger.warning(f"Could not fetch first PSN game title: {e}")

        with self._lock:
            if self.running and not self.completed:
                return {'success': False, 'error': _say(N_('Sync already running'))}

            singleton_fd = acquire_job_singleton_lock('psn_refresh')
            if singleton_fd is None:
                return {
                    'success': False,
                    'error': 'PSN refresh is already running on another worker process.',
                }

            self.reset()
            self._singleton_fd = singleton_fd
            self.job_id = f"psn_refresh_{int(time.time())}"
            self.npwr_ids = npwr_ids
            self._npsso = npsso
            self._user_id = user_id
            self.return_url = return_url
            self.running = True
            self.start_time = datetime.now()
            self.current_game_title = first_game_title or 'Starting...'

        # Start background thread
        self._thread = threading.Thread(target=self._run_refresh, daemon=True)
        self._thread.start()

        return {
            'success': True,
            'job_id': self.job_id,
            'total': len(npwr_ids),
            'first_game': first_game_title
        }

    # This job is a process-wide singleton, so `self.running` alone does not
    # say WHOSE job is running. Until 2026-09-01 pause/resume/cancel checked
    # only that, and every control route is reachable by any signed-in role
    # -- so a read-only viewer could cancel the admin's running refresh.
    # self._user_id is already stored at start() precisely to identify the
    # owner; it was simply never compared against.
    #
    # caller_id=None preserves the internal callers (shutdown drain, resume
    # after restart), which act on behalf of the job rather than a request.
    def _owns(self, caller_id):
        """True when caller_id may control the running job."""
        return caller_id is None or self._user_id is None or self._user_id == caller_id

    _NOT_YOURS = {'success': False, 'error': 'That job belongs to another user'}

    def pause(self, caller_id=None):
        """Pause the current job"""
        with self._lock:
            if self.running and not self.completed:
                if not self._owns(caller_id):
                    return dict(self._NOT_YOURS)
                self.paused = True
                return {'success': True}
            return {'success': False, 'error': 'No running job to pause'}

    def resume(self, caller_id=None):
        """Resume the current job"""
        with self._lock:
            if self.running and self.paused:
                if not self._owns(caller_id):
                    return dict(self._NOT_YOURS)
                self.paused = False
                return {'success': True}
            return {'success': False, 'error': 'No paused job to resume'}

    def cancel(self, caller_id=None):
        """Cancel the current job"""
        with self._lock:
            if self.running and not self.completed:
                if not self._owns(caller_id):
                    return dict(self._NOT_YOURS)
                self.cancelled = True
                self.paused = False  # Unpause so the loop can exit
                return {'success': True}
            return {'success': False, 'error': 'No running job to cancel'}

    def resume_from_params(self, params, progress=None):
        """Resume PSN refresh from persisted params after server restart.

        Uses persisted npwr_ids, user_id, and progress to continue from where
        it left off.  Pass 31.5 — refuses to resume if the originating user is
        missing from the params (pre-31 jobs) or no longer has an NPSSO
        configured.  Picking an NPSSO from any user row (the old "first
        configured user wins" behavior) would silently resume user A's job
        under user B's credentials, which is exactly the cross-user leak
        this pass fixes.
        """
        npwr_ids = params.get('npwr_ids', [])
        if not npwr_ids:
            return False

        user_id = params.get('user_id')
        if not user_id:
            logger.warning(
                "Cannot auto-resume PSN refresh: job params predate Pass 31.5 "
                "(no user_id). Rerunning the sync manually re-binds it."
            )
            return False

        # Pass 31.5 — fetch the ORIGINATING user's NPSSO, not the first user
        # who happens to have one configured.
        try:
            conn = _get_conn()
            try:
                row = conn.execute(
                    "SELECT psn_npsso FROM user_settings "
                    "WHERE user_id = ? AND psn_npsso IS NOT NULL AND psn_npsso != ''",
                    (user_id,),
                ).fetchone()
                npsso = row['psn_npsso'] if row else ''
            finally:
                conn.close()
        except Exception:
            npsso = ''

        if not npsso:
            logger.warning(
                "Cannot auto-resume PSN refresh for user_id=%s: NPSSO no "
                "longer configured for that user (user may have been removed "
                "or rotated credentials).",
                user_id,
            )
            return False

        resume_index = progress.get('current', 0) if progress else 0
        return_url = params.get('return_url')

        if resume_index > 0:
            # Proper resume: prepend None placeholders for already-processed items
            remaining_ids = npwr_ids[resume_index:]

            with self._lock:
                if self.running and not self.completed:
                    return False

                singleton_fd = try_acquire_singleton_or_warn('psn_refresh')
                if singleton_fd is None:
                    return False

                self.reset()
                self._singleton_fd = singleton_fd
                self.job_id = f"psn_refresh_{int(time.time())}_resume"
                self.npwr_ids = pad_resume_game_ids(resume_index, remaining_ids)
                self._npsso = npsso
                self._user_id = user_id
                self.return_url = return_url
                self.running = True
                self.start_time = datetime.now()
                restore_progress_counts(self, resume_index, progress)
                self.current_game_title = 'Resuming...'

            self._thread = threading.Thread(target=self._run_refresh, daemon=True)
            self._thread.start()

            logger.info(
                f"Resumed PSN refresh for user {user_id}: {resume_index}/{len(npwr_ids)} done "
                f"({self.success_count}ok/{self.failed_count}fail/{self.skipped_count}skip), "
                f"continuing with {len(remaining_ids)} remaining"
            )
            return True

        # No progress data — start from scratch for the originating user.
        result = self.start(npwr_ids, npsso, return_url, user_id=user_id)
        if result.get('success'):
            logger.info(f"Auto-resumed PSN refresh with {len(npwr_ids)} games (from start)")
        return result.get('success', False)

    def _save_renewed_tokens(self):
        """Sony replaces the refresh token on each renewal, and signing in is
        the only other time it is saved. Nothing is written once the stored
        sign-in is no longer the one this run holds."""
        authenticator = getattr(self._psnawp, 'authenticator', None)
        tokens = getattr(authenticator, 'token_response', None)
        if not tokens or tokens.get('refresh_token') == self._refresh_token:
            return
        try:
            from services.psn_client import load_psn_tokens, save_psn_tokens
            stored = load_psn_tokens(self._user_id) or {}
            if stored.get('refresh_token') != self._refresh_token:
                return
            save_psn_tokens(tokens, user_id=self._user_id)
            self._refresh_token = tokens.get('refresh_token')
        except Exception as e:
            logger.warning(f"PSN refresh: renewed tokens not saved: {redact(str(e))}")

    def _run_refresh(self):
        """Background thread that runs the PSN trophy refresh"""
        self._psnawp = self._refresh_token = None
        try:
            self._refresh_trophies()
        finally:
            self._save_renewed_tokens()

    def _refresh_trophies(self):
        """The run itself."""
        # Persist job start for crash recovery (include npwr_ids + return_url +
        # user_id for resume; Pass 31.5 keeps the originating user bound to the
        # job so a restart can refuse to pick up someone else's NPSSO).
        persist_id = persist_job_start('psn_refresh', {
            'game_count': len(self.npwr_ids),
            'npwr_ids': list(self.npwr_ids),
            'return_url': self.return_url,
            'user_id': self._user_id,
        })
        _last_persist_time = time.time()

        try:
            # Authenticate via cached tokens or NPSSO
            try:
                from services.psn_client import create_psn_client
            except ImportError:
                with self._lock:
                    self.completed = True
                    self.running = False
                    self.error_message = N_('PSNAWP library not installed. Run: pip install psnawp')
                release_singleton_fd(self)
                persist_job_complete(persist_id, status='failed', error="PSNAWP library not installed")
                return

            try:
                logger.info("PSN refresh: authenticating with PSN API...")
                with self._lock:
                    self.current_game_title = _SIGNING_IN
                # PASS-59-118 — this thread has no request user, so name the
                # owner or the cached tokens are never found.
                psnawp, error = create_psn_client(self._npsso, user_id=self._user_id)
                if error:
                    raise _SignInRefused(error)
                self._psnawp = psnawp
                signed_in = getattr(getattr(psnawp, 'authenticator', None),
                                    'token_response', None)
                self._refresh_token = (signed_in or {}).get('refresh_token')
                client = psnawp.me()
                logger.info("PSN refresh: authentication successful")
            except Exception as e:
                logger.error("PSN refresh: sign-in failed: %s", redact(str(e)))
                with self._lock:
                    self.completed = True
                    self.running = False
                    self.error_message = str(e) if isinstance(e, _SignInRefused) else _NO_ANSWER
                release_singleton_fd(self)
                persist_job_complete(persist_id, status='failed', error=f"PSN authentication failed: {redact(str(e))}")
                return

            # Get trophy titles once (paginated — can be slow for large libraries)
            FETCH_TIMEOUT = 300  # 5 minutes max for trophy list fetch
            try:
                with self._lock:
                    self.current_game_title = _FETCHING
                logger.info("PSN refresh: fetching all trophy titles from PSN API...")

                try:
                    trophy_titles = self._fetch_trophy_titles(client, FETCH_TIMEOUT)
                except TrophyListTimeout as e:
                    with self._lock:
                        self.completed = True
                        self.running = False
                        self.error_message = _NO_ANSWER
                    release_singleton_fd(self)
                    persist_job_complete(persist_id, status='failed', error=f"Trophy list fetch timed out ({e.fetched} fetched)")
                    return

                # A cancel or shutdown during the fetch is not a failure, and
                # a shutdown stays offered for resume (PASS-59-390).
                if self.cancelled or shutdown_requested.is_set():
                    with self._lock:
                        self.completed = True
                        self.running = False
                        _final_status = resolve_terminal_status(self.cancelled)
                    release_singleton_fd(self)
                    persist_job_complete(persist_id, status=_final_status)
                    return

                if not trophy_titles:
                    logger.warning("PSN refresh: no trophy titles returned from API")
                    with self._lock:
                        self.completed = True
                        self.running = False
                        self.error_message = N_('No PSN Trophies Found')
                    release_singleton_fd(self)
                    persist_job_complete(persist_id, status='failed', error="No trophy titles found")
                    return

                logger.info(f"PSN refresh: fetched {len(trophy_titles)} trophy titles successfully")
            except Exception as e:
                logger.error(f"PSN refresh: failed to fetch trophy titles: {e}")
                import traceback
                logger.error(traceback.format_exc())
                with self._lock:
                    self.completed = True
                    self.running = False
                    self.error_message = _NO_ANSWER
                release_singleton_fd(self)
                persist_job_complete(persist_id, status='failed', error=f"Failed to fetch trophy titles: {redact(str(e))}")
                return

            logger.info(f"Starting PSN refresh job {self.job_id} with {len(self.npwr_ids)} games")

            # Open a single write connection for all DB updates (reduces lock contention)
            write_conn = _get_conn()
            try:
                for i, npwr_id in enumerate(self.npwr_ids):
                    # Skip None placeholders (already-processed items from resume)
                    if npwr_id is None:
                        continue

                    # Check for cancel
                    with self._lock:
                        if self.cancelled:
                            break
                        self.current_index = i + 1

                    progress, _last_persist_time = sync_checkpoint(
                        self, i, len(self.npwr_ids), _last_persist_time)
                    if progress:
                        # Commit first to release the write lock: saving progress
                        # opens its own connection (SQLite allows one writer).
                        _commit_with_retry(write_conn)
                        persist_job_progress(persist_id, progress)
                        self._save_renewed_tokens()

                    # Check for pause - wait until resumed (outside lock to avoid deadlock).
                    # Pass 40.10 — wait on shutdown_requested so a SIGTERM
                    # short-circuits the pause loop instead of leaving the
                    # daemon thread hanging until the next 0.2s tick.
                    while True:
                        with self._lock:
                            if not self.paused or self.cancelled:
                                break
                        if shutdown_requested.wait(0.2):
                            break

                    with self._lock:
                        if self.cancelled:
                            break

                    # Get game info from database (Pass 31.1 — per user)
                    try:
                        c = write_conn.cursor()
                        c.execute(
                            "SELECT id, title FROM psn_games WHERE npwr_id = ? AND user_id = ?",
                            (npwr_id, self._user_id),
                        )
                        psn_game = c.fetchone()

                        if not psn_game:
                            logger.debug(f"PSN refresh: skipping {npwr_id} — not found in psn_games table")
                            with self._lock:
                                self.skipped_count += 1
                            continue

                        psn_game = dict(psn_game)
                        with self._lock:
                            self.current_game_title = psn_game['title']
                            self.current_npwr = npwr_id
                    except Exception as e:
                        logger.warning(f"Error getting PSN game {npwr_id}: {e}")
                        with self._lock:
                            self.failed_count += 1
                        continue

                    # Find trophy title
                    target_title = trophy_titles.get(npwr_id)
                    if not target_title:
                        logger.debug(f"PSN refresh: skipping {npwr_id} ({psn_game['title']}) — no matching trophy title from API")
                        with self._lock:
                            self.skipped_count += 1
                        # No request was made, so no rate-limit wait (PASS-59-390).
                        continue

                    from services.psn_titles import PSNNoPlatformError
                    try:
                        # Sync trophies (similar to api_psn_sync_game logic)
                        trophies_synced = self._sync_game_trophies(
                            client, npwr_id, psn_game, target_title, write_conn
                        )

                        with self._lock:
                            self.success_count += 1

                        logger.info(f"PSN Refresh: Synced {trophies_synced} trophies for {psn_game['title']}")

                    except PSNNoPlatformError:
                        logger.info(f"PSN refresh: skipping {npwr_id} ({psn_game['title']}) — PSN lists no console for it")
                        with self._lock:
                            self.skipped_count += 1
                    except Exception as e:
                        logger.warning(f"Error syncing PSN trophies for {npwr_id} ({psn_game['title']}): {e}")
                        import traceback
                        logger.debug(traceback.format_exc())
                        try:
                            write_conn.rollback()
                        except Exception:
                            pass
                        with self._lock:
                            self.failed_count += 1

                    # Rate limit delay — Pass 40.10: shutdown-aware sleep.
                    shutdown_requested.wait(self.RATE_LIMIT_DELAY)
            finally:
                write_conn.close()

            with self._lock:
                self.completed = True
                self.running = False
                _final_status = resolve_terminal_status(self.cancelled)
                logger.info(f"PSN Refresh completed: {self.success_count} success, {self.failed_count} failed, {self.skipped_count} skipped")
            release_singleton_fd(self)

            persist_job_complete(persist_id, status=_final_status)

        except Exception as e:
            logger.error(f"PSN Refresh error: {e}")
            import traceback
            logger.error(traceback.format_exc())
            with self._lock:
                self.completed = True
                self.running = False
                self.error_message = redact(str(e))
            release_singleton_fd(self)
            persist_job_complete(persist_id, status='failed', error=redact(str(e)))

    def _fetch_trophy_titles(self, client, timeout):
        """{NPWR id: trophy title} for the account, fetched on its own thread
        so that a hung PSN API cannot hang the job.

        A cancel returns what had arrived. Raises TrophyListTimeout after
        `timeout` seconds, or the error the fetch itself raised.
        """
        titles = {}
        fetch_error = [None]  # mutable for closure
        fetch_count = [0]  # mutable counter for progress
        # Set on timeout. The abandoned thread then stops at its next title
        # and writes no more shared state.
        fetch_cancelled = threading.Event()

        def _fetch_titles():
            try:
                for t in client.trophy_titles():
                    if fetch_cancelled.is_set() or self.cancelled:
                        logger.info("PSN refresh: trophy title fetch cancelled")
                        break
                    titles[t.np_communication_id] = t
                    fetch_count[0] += 1
                    if fetch_count[0] % 25 == 0:
                        logger.info(f"PSN refresh: fetched {fetch_count[0]} trophy titles so far...")
                    # The timeout may have fired during this title: leave the
                    # status line to the job.
                    if fetch_cancelled.is_set():
                        break
                    with self._lock:
                        self.titles_fetched = fetch_count[0]
            except Exception as e:
                logger.error(f"PSN refresh: error during trophy title fetch after {fetch_count[0]} titles: {e}")
                fetch_error[0] = e

        fetch_thread = threading.Thread(target=_fetch_titles, daemon=True)
        fetch_thread.start()
        deadline = time.monotonic() + timeout
        # Short joins, so a cancel or shutdown does not wait out a hung API.
        while (fetch_thread.is_alive() and time.monotonic() < deadline
               and not self.cancelled and not shutdown_requested.is_set()):
            fetch_thread.join(timeout=min(0.5, max(0.0, deadline - time.monotonic())))

        if fetch_thread.is_alive() and (self.cancelled or shutdown_requested.is_set()):
            fetch_cancelled.set()
            return dict(titles)

        if fetch_thread.is_alive():
            # Not joined again: it is a daemon thread, and may be stuck on a
            # network read.
            fetch_cancelled.set()
            logger.error(f"PSN refresh: trophy list fetch timed out after {timeout}s (fetched {fetch_count[0]} so far); abandoned thread told to exit")
            raise TrophyListTimeout(fetch_count[0])

        if fetch_error[0]:
            raise fetch_error[0]
        return titles

    def _sync_game_trophies(self, client, npwr_id, psn_game, target_title, conn):
        """Sync one game's counts and trophies on the caller's persistent
        connection. The rules are the single-game sync's: one shared function
        (PASS-59-551)."""
        from services.psn_titles import save_psn_game_trophies
        return save_psn_game_trophies(client, npwr_id, psn_game, target_title,
                                      conn, self._user_id)
