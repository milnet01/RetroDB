# =============================================================================
# RETRODB - RetroAchievements Sync Job Manager
# =============================================================================
# Background sync of RetroAchievements user progress data.
# =============================================================================

import threading
import time
import sqlite3
import logging

from services.jobs.checkpoint import resume_rows, sync_checkpoint
from services.jobs.base import (
    _get_conn, _commit_with_retry, _get_ra_credentials,
    persist_job_start, persist_job_progress, persist_job_complete,
    resolve_terminal_status, shutdown_requested,
    acquire_job_singleton_lock, release_singleton_fd,
    job_lock_held, release_job_singleton_lock,
    pad_resume_game_ids, restore_progress_counts,
    try_acquire_singleton_or_warn,
)
from services.jobs.platform_sync import _upsert_ra_progress
from services.jobs.ra_queue import RA_BUSY_CODE
from services.log_redactor import redact

logger = logging.getLogger(__name__)


class RASyncJob:
    """Manages RetroAchievements sync jobs in background"""

    def __init__(self):
        self._lock = threading.Lock()
        self._thread = None
        self._singleton_fd = None
        self.reset()

    def reset(self):
        """Reset job state"""
        self.job_id = None
        self.system_id = None
        self.system_name = None
        self.running = False
        self.completed = False
        self.cancelled = False
        self.current_index = 0
        self.total_games = 0
        self.success_count = 0
        self.failed_count = 0
        self.skipped_count = 0
        self.current_game_title = ""
        self.error_message = None
        # A finished run's plain note (not a failure), such as "no games to sync".
        self.notice_message = None
        self._resume_game_ids = None  # Set by resume_from_params for proper resume
        self._preset_game_ids = None  # Set by start() when caller provides game IDs
        self._user_id = None  # Pass 31.2 — caller for per-user progress rows

    def get_status(self):
        """Get current sync status"""
        with self._lock:
            # Calculate percent for toast progress bar
            percent = int((self.current_index / self.total_games * 100)) if self.total_games > 0 else 0

            return {
                'job_id': self.job_id,
                'running': self.running,
                'completed': self.completed,
                'cancelled': self.cancelled,
                'current': self.current_index,
                'total': self.total_games,
                'percent': percent,
                'success': self.success_count,
                'failed': self.failed_count,
                'skipped': self.skipped_count,
                'current_game': self.current_game_title,
                'system_id': self.system_id,
                'system_name': self.system_name,
                'error': self.error_message,
                'notice': self.notice_message
            }

    def start(self, system_id, game_ids=None, system_name=None, user_id=None):
        """Start RA sync for a system (Pass 31.2 — user_id selects whose
        game_achievement_progress rows to upsert)."""
        with self._lock:
            if self.running:
                return {'success': False, 'code': RA_BUSY_CODE,
                        'error': 'Sync already running'}

            singleton_fd = acquire_job_singleton_lock('ra_sync')
            if singleton_fd is None:
                return {
                    'success': False,
                    'code': RA_BUSY_CODE,
                    'error': 'RA sync is already running on another worker process.',
                }

            # One RetroAchievements job at a time across workers too. Own lock
            # first, then the other's: two starts at once can both wait, never
            # both run.
            if job_lock_held('ra_refresh'):
                release_job_singleton_lock(singleton_fd)
                return {'success': False, 'code': RA_BUSY_CODE,
                        'error': 'Another RetroAchievements job is running.'}

            self.reset()
            self._singleton_fd = singleton_fd
            self.job_id = f"ra_sync_{int(time.time())}"
            self.system_id = system_id
            self.running = True
            self._user_id = user_id
            if game_ids is not None:
                self._preset_game_ids = game_ids

        # Use provided system name or look it up
        if system_name:
            self.system_name = system_name
        else:
            try:
                conn = _get_conn()
                c = conn.cursor()
                c.execute("SELECT name FROM systems WHERE id = ?", (system_id,))
                row = c.fetchone()
                self.system_name = row[0] if row else 'Unknown System'
                conn.close()
            except sqlite3.Error as e:
                logger.warning(f"Failed to get system name for RA sync: {e}")
                self.system_name = 'Unknown System'

        # Start background thread
        self._thread = threading.Thread(target=self._run_sync, daemon=True)
        self._thread.start()

        return {'success': True, 'job_id': self.job_id}

    def cancel(self):
        """Cancel the sync"""
        with self._lock:
            if self.running and not self.completed:
                self.cancelled = True
                return {'success': True}
            return {'success': False, 'error': 'No running sync to cancel'}

    def resume_from_params(self, params, progress=None):
        """Resume RA sync from persisted params after server restart.

        Uses persisted game_ids and progress to continue from where it left off,
        prepending None placeholders for already-processed items and restoring counts.
        """
        # RA Refresh shares the RetroAchievements account and rows: a resume
        # bypasses ra_queue, so it waits until the refresh ends (PASS-59-371).
        from services.jobs import ra_refresh_job
        refresh = ra_refresh_job.get_status()
        if refresh.get('running') and not refresh.get('completed'):
            logger.info("RA sync resume refused: an RA refresh is running")
            return False

        system_id = params.get('system_id')
        if not system_id:
            return False

        game_ids = params.get('game_ids')
        user_id = params.get('user_id')
        resume_index = progress.get('current', 0) if progress else 0

        # A pre-Pass-31 snapshot has no user_id; every per-user upsert would
        # then fail `user_id NOT NULL` (migration 009) while the job still
        # reported `completed`. Drop it, as psn_refresh and Xbox sync do.
        if not user_id:
            logger.info("RA sync resume skipped: params missing user_id (pre-Pass-31 snapshot)")
            return False

        # Refused before the old row is given up, so saved progress is kept.
        if not all(_get_ra_credentials(user_id)):
            logger.info("RA sync resume refused: RA API key or username not configured")
            return False

        if resume_index > 0 and game_ids:
            remaining_ids = game_ids[resume_index:]
            system_name = params.get('system_name', 'Unknown System')

            with self._lock:
                if self.running:
                    return False
                singleton_fd = try_acquire_singleton_or_warn('ra_sync')
                if singleton_fd is None:
                    return False
                if job_lock_held('ra_refresh'):
                    release_job_singleton_lock(singleton_fd)
                    return False
                self.reset()
                self._singleton_fd = singleton_fd
                self.job_id = f"ra_sync_{int(time.time())}_resume"
                self.system_id = system_id
                self.system_name = system_name
                self._user_id = user_id
                self._resume_game_ids = pad_resume_game_ids(resume_index, remaining_ids)
                self.running = True
                restore_progress_counts(self, resume_index, progress)

            self._thread = threading.Thread(target=self._run_sync, daemon=True)
            self._thread.start()

            logger.info(
                f"Resumed RA sync for {system_name}: {resume_index}/{len(game_ids)} done "
                f"({self.success_count}ok/{self.failed_count}fail/{self.skipped_count}skip), "
                f"continuing with {len(remaining_ids)} remaining"
            )
            return True

        # No progress data — start from scratch
        result = self.start(system_id, user_id=user_id)
        if result.get('success'):
            logger.info(f"Auto-resumed RA sync for system {system_id} (from start)")
        return result.get('success', False)

    def _run_sync(self):
        """Background sync thread"""
        import requests

        _last_persist_time = time.time()
        persist_id = None

        try:
            # Get RA credentials
            ra_username, ra_api_key = _get_ra_credentials(self._user_id)

            if not ra_api_key or not ra_username:
                with self._lock:
                    self.completed = True
                    self.running = False
                    self.error_message = "RA API key or username not configured"
                release_singleton_fd(self)
                return

            # Use pre-set game IDs from resume, preset from start(), or query from DB
            if self._resume_game_ids is not None:
                game_ids = self._resume_game_ids
                self._resume_game_ids = None

                conn = _get_conn()
                games = resume_rows(conn, """
                    SELECT id, title, ra_game_id FROM games
                    WHERE id IN ({ids})
                      AND ra_game_id IS NOT NULL AND ra_game_id != ''
                      AND (is_bonus_disc = 0 OR is_bonus_disc IS NULL)
                """, game_ids)
                conn.close()
            elif self._preset_game_ids is not None:
                preset_ids = self._preset_game_ids
                self._preset_game_ids = None

                conn = _get_conn()
                c = conn.cursor()
                placeholders = ','.join('?' * len(preset_ids))
                c.execute(f"""
                    SELECT id, title, ra_game_id FROM games
                    WHERE id IN ({placeholders}) AND ra_game_id IS NOT NULL AND ra_game_id != ''
                    AND (is_bonus_disc = 0 OR is_bonus_disc IS NULL)
                """, preset_ids)
                games = [dict(row) for row in c.fetchall()]
                conn.close()
            else:
                conn = _get_conn()
                c = conn.cursor()
                c.execute("""
                    SELECT id, title, ra_game_id FROM games
                    WHERE system_id = ? AND ra_game_id IS NOT NULL AND ra_game_id != ''
                    AND (is_bonus_disc = 0 OR is_bonus_disc IS NULL)
                """, (self.system_id,))
                games = [dict(row) for row in c.fetchall()]
                conn.close()

            with self._lock:
                self.total_games = len(games)

            # Persist job start for crash recovery (include game IDs + user_id
            # for resume; Pass 31.2 binds each upsert to the originating user).
            persist_id = persist_job_start('ra_sync', {
                'system_id': self.system_id,
                'system_name': self.system_name,
                'game_ids': [g['id'] if g is not None else None for g in games],
                'user_id': self._user_id,
            })

            if not games:
                with self._lock:
                    self.completed = True
                    self.running = False
                    self.notice_message = "No games with RA IDs in this system"
                release_singleton_fd(self)
                persist_job_complete(persist_id, status='completed', error=self.notice_message)
                return

            # Reuse a single connection for all DB writes; each game commits
            # as soon as it is saved (see the per-game commit below).
            ra_conn = _get_conn()
            # One connection to RA for the whole run, not one per game.
            ra_http = requests.Session()
            try:
                ra_cursor = ra_conn.cursor()

                for i, game in enumerate(games):
                    # Skip None placeholders (already-processed items from resume)
                    if game is None:
                        continue

                    with self._lock:
                        if self.cancelled:
                            break
                        self.current_index = i + 1
                        self.current_game_title = game['title']

                    progress, _last_persist_time = sync_checkpoint(
                        self, i, len(games), _last_persist_time)
                    if progress:
                        persist_job_progress(persist_id, progress)

                    try:
                        # Fetch user progress from RA API
                        ra_game_id = game['ra_game_id']
                        url = "https://retroachievements.org/API/API_GetGameInfoAndUserProgress.php"
                        params = {
                            'z': ra_username,
                            'y': ra_api_key,
                            'u': ra_username,
                            'g': ra_game_id
                        }

                        response = ra_http.get(url, params=params, timeout=30)
                        data = response.json() if response.status_code == 200 else None
                        if response.status_code == 200 and not (
                                isinstance(data, dict) and isinstance(data.get('NumAchievements'), int)
                                and isinstance(data.get('NumAwardedToUser'), int)
                                and 'Achievements' in data):
                            # A 200 with an error, empty or partial body lacks
                            # counts: writing zeros would wipe stored progress.
                            logger.warning(f"RA API sent no achievement counts for game {game['id']} (ra_game_id={game['ra_game_id']})")
                            with self._lock:
                                self.failed_count += 1
                        elif response.status_code == 200:

                            # Update game with achievement data
                            total_achievements = data.get('NumAchievements', 0)
                            earned = data.get('NumAwardedToUser', 0)

                            # Calculate points from individual achievements
                            achievements = data.get('Achievements', {})
                            if isinstance(achievements, dict):
                                achievements = list(achievements.values())
                            else:
                                achievements = list(achievements or [])
                            total_points = sum(int(a.get('Points', 0)) for a in achievements)
                            earned_points = sum(int(a.get('Points', 0)) for a in achievements
                                                if a.get('DateEarned') is not None)

                            # Update total count on games table
                            # The link was read when the run began: a game
                            # re-linked or cleared since takes nothing.
                            ra_cursor.execute(
                                "UPDATE games SET ra_achievement_count = ? "
                                "WHERE id = ? AND ra_game_id = ?",
                                (total_achievements, game['id'], game['ra_game_id']))
                            still_linked = ra_cursor.rowcount > 0

                            if still_linked:
                                _upsert_ra_progress(
                                    ra_cursor, game['id'], self._user_id, game['ra_game_id'],
                                    earned, total_achievements, earned_points, total_points,
                                    has_list=bool(achievements))
                            # Commit each game's writes immediately. Batching
                            # across games left prior successes uncommitted, so
                            # the NEXT game's except-branch rollback() discarded
                            # them while success_count had already counted them
                            # (silent data loss). Per-game commit also shortens
                            # the write-lock hold the batch was chasing.
                            _commit_with_retry(ra_conn)

                            with self._lock:
                                if still_linked:
                                    self.success_count += 1
                                else:
                                    self.skipped_count += 1
                        else:
                            logger.warning(f"RA API returned {response.status_code} for game {game['id']} (ra_game_id={game['ra_game_id']})")
                            with self._lock:
                                self.failed_count += 1

                    except Exception as e:
                        logger.error(f"Error syncing RA for game {game['id']}: {e}")
                        try:
                            ra_conn.rollback()
                        except Exception:
                            pass
                        with self._lock:
                            self.failed_count += 1

                    # Rate limit — Pass 40.10: shutdown-aware sleep.
                    shutdown_requested.wait(0.5)
            finally:
                ra_http.close()
                ra_conn.close()

            with self._lock:
                self.completed = True
                self.running = False
                _final_status = resolve_terminal_status(self.cancelled)
            release_singleton_fd(self)

            if persist_id:
                persist_job_complete(persist_id, status=_final_status)

        except Exception as e:
            logger.error(f"RA Sync error: {e}")
            with self._lock:
                self.completed = True
                self.running = False
                self.error_message = redact(str(e))
            release_singleton_fd(self)
            if persist_id:
                persist_job_complete(persist_id, status='failed', error=str(e))
