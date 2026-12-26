# =============================================================================
# RETRODB - Bulk Scrape Job Manager
# =============================================================================
# Backend-driven bulk metadata scraping with queue support.
# =============================================================================

import itertools
import json
import threading
import time
import sqlite3
import logging
import config
from collections import deque
from datetime import datetime, timezone

from services import apply_progress
from scraper import service_limits
from services.jobs.base import (
    _get_conn, persist_job_start, persist_job_progress, persist_job_complete,
    persist_job_queued, remove_queued_job, resolve_terminal_status,
    acquire_job_singleton_lock, release_job_singleton_lock,
    pad_resume_game_ids, restore_progress_counts, shutdown_requested,
    try_acquire_singleton_or_warn,
)

logger = logging.getLogger(__name__)

# Full Re-scrape, and its variant that keeps media already on disk (PASS-59-133).
FULL_RESCRAPE_MODES = ('full_rescrape', 'full_rescrape_keep_media')

# How many games a run scrapes at once (PASS-55-4). A game's half minute is nearly
# all waiting on services. Each service still gets its calls at its own pace
# (service_limits), and a game takes about 10 seconds of MobyGames' turns, so
# more than three at once would only queue there.
GAMES_AT_ONCE = 3

# Every mode a run may have. An unknown one would skip the Fill Missing filter
# and scrape every game (PASS-59-364).
VALID_SCRAPE_MODES = ('fill_missing',) + FULL_RESCRAPE_MODES

# The fields whose gap makes Fill Missing scrape a game rather than skip it.
FILL_MISSING_FIELDS = (
    'description', 'publisher', 'developer', 'genre',
    'release_date', 'esrb_rating', 'pegi_rating',
    'boxart', 'boxart_3d', 'screenshots', 'fanart', 'game_logo',
    'players', 'modes',
)


def missing_fields(game):
    """The FILL_MISSING_FIELDS this game row has no value for."""
    return [field for field in FILL_MISSING_FIELDS if not game.get(field)]


# Fill Missing asks again about a game whose last scrape filled nothing only
# after this many days (user, 2026-12-08, PF02#7): its gap is likely one no
# source can fill. Other games wait the usual 24 hours.
NOTHING_NEW_COOLDOWN_DAYS = 30


def nothing_new_days(game):
    """Days since the game's last scrape when that scrape filled nothing;
    None when it filled something or no scrape is recorded. An AI Fill has a
    history entry of its own and is not a scrape."""
    try:
        history = json.loads(game.get('scrape_history') or '[]')
        last = next(entry for entry in reversed(history)
                    if entry.get('scrape_mode') not in ('ai_fill', 'ai_fill_partial'))
        # A scrape no source answered is no verdict on the game.
        if last.get('fields_filled') or not last.get('sources_used'):
            return None
        when = datetime.fromisoformat(last['timestamp'])
    except (ValueError, TypeError, KeyError, StopIteration, AttributeError):
        return None
    # A stored time is local unless it names its zone.
    now = datetime.now(timezone.utc) if when.tzinfo else datetime.now()
    return (now - when).total_seconds() / 86400


# Why a game was failed or skipped (PASS-59-338). The browser words each one
# (static/js/bulk-scrape-outcomes.js); `detail` carries an error's own text.
OUTCOME_REASONS = ('not_found', 'cooldown', 'nothing_new', 'all_filled', 'no_results',
                   'no_match', 'source_limit', 'no_updates', 'no_source', 'error')


def _outcomes_sql(sql, params=(), fetch=False, conn=None):
    """Run one statement on the outcome table. A caller that already holds a
    connection passes it (PASS-59-391); otherwise one is opened and closed."""
    own = conn is None
    try:
        if own:
            conn = _get_conn()
        cursor = conn.execute(sql, params)
        rows = cursor.fetchall() if fetch else None
        conn.commit()
        return rows
    except sqlite3.Error as e:
        # Losing the list must never stop a scrape.
        logger.warning(f"Bulk scrape outcome list: {e}")
        return [] if fetch else None
    finally:
        if own and conn:
            conn.close()


# The counts the status poll reads, kept until the list changes, so a poll
# every 2 s per open tab costs no connection (PASS-59-391). Keyed by database
# file: a different file is a different list. A game merge, delete or backup
# restore changes the table without record_outcome, so a count is also
# re-read once it is SUMMARY_MAX_AGE seconds old.
SUMMARY_MAX_AGE = 30
_summary_cache = None


def _drop_summary_cache():
    global _summary_cache
    _summary_cache = None


def clear_outcomes():
    """Empty the list: a fresh bulk scrape is starting."""
    _outcomes_sql("DELETE FROM bulk_scrape_outcomes")
    _drop_summary_cache()


def record_outcome(job_id, game_id, title, outcome, reason, detail=None, conn=None):
    """Note one failed or skipped game and why. The detail is redacted: it
    is often an exception's text, and viewers can read it (PASS-59-362)."""
    from services.log_redactor import redact
    if detail:
        detail = redact(str(detail))
    _outcomes_sql(
        "INSERT INTO bulk_scrape_outcomes (job_id, game_id, title, outcome, reason, detail, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        (job_id, game_id, title, outcome, reason, (detail or '')[:300] or None,
         datetime.now(timezone.utc).isoformat()), conn=conn)
    _drop_summary_cache()


def list_outcomes():
    """Every failed and skipped game of the latest bulk scrape, in order."""
    rows = _outcomes_sql(
        "SELECT game_id, title, outcome, reason, detail FROM bulk_scrape_outcomes ORDER BY id",
        fetch=True)
    return [dict(r) for r in rows]


def outcome_summary():
    """Counts, and the id of the job that began the list (a card's dismiss key)."""
    global _summary_cache
    cached = _summary_cache
    if (cached is not None and cached[0] == config.DB_PATH
            and time.monotonic() - cached[2] < SUMMARY_MAX_AGE):
        return dict(cached[1])
    rows = _outcomes_sql(
        "SELECT (SELECT job_id FROM bulk_scrape_outcomes ORDER BY id LIMIT 1) AS job_id,"
        " SUM(outcome = 'failed') AS failed, SUM(outcome = 'skipped') AS skipped"
        " FROM bulk_scrape_outcomes", fetch=True)
    row = dict(rows[0]) if rows else {}
    summary = {'job_id': row.get('job_id'), 'failed': row.get('failed') or 0,
               'skipped': row.get('skipped') or 0}
    if rows:  # an unreadable table (rows == []) is not cached
        _summary_cache = (config.DB_PATH, summary, time.monotonic())
    return dict(summary)


def _extract_year_from_result(result):
    """Extract release year from a search result (handles all scraper formats)."""
    import re

    # IGDB: first_release_date is a Unix timestamp
    ts = result.get('first_release_date')
    if ts and isinstance(ts, (int, float)):
        try:
            from datetime import timezone
            return str(datetime.fromtimestamp(ts, tz=timezone.utc).year)
        except (OSError, ValueError, OverflowError):
            pass

    # TGDB/RAWG/ScreenScraper: release_date is a date string
    date_str = result.get('release_date') or result.get('released') or ''
    if date_str:
        m = re.search(r'(19|20)\d{2}', str(date_str))
        if m:
            return m.group(0)

    return None


# Pass 59.83 — a process-wide sequence, not the queue length: the running job
# (queue empty) and the first job queued in the same second both got `_0`.
_JOB_SEQ = itertools.count()


class _GamesUnderWay:
    """The games one run is scraping now, and the place it can resume from.

    Games start in list order but may end out of order. A run cut short is
    resumed from `resume_point`, which counts a game only once every game before
    it has ended too: resuming may repeat a finished game, never miss one."""

    def __init__(self, done, success, failed, skipped):
        self._slots = threading.Semaphore(GAMES_AT_ONCE)
        self._threads = []
        self._lock = threading.Lock()
        self._ended = {}    # place in the list -> the counter it went to
        self._done = done
        self._counts = {'success_count': success, 'failed_count': failed,
                        'skipped_count': skipped}

    def wait_for_slot(self):
        self._slots.acquire()

    def start(self, work, *args):
        """Scrape one game in the slot waited for; it is given back at the end."""
        def run():
            try:
                work(*args)
            finally:
                self._slots.release()
        # A daemon, as the run's own thread is: neither may hold up a shutdown.
        thread = threading.Thread(target=run, daemon=True, name='bulk-scrape-game')
        try:
            thread.start()
        except RuntimeError:  # no thread to be had: the caller counts it failed
            self._slots.release()
            raise
        self._threads = [t for t in self._threads if t.is_alive()] + [thread]

    def join(self):
        for thread in self._threads:
            thread.join()

    def ended(self, place, counter):
        """The game at this place in the list is done; `counter` may be None."""
        with self._lock:
            self._ended[place] = counter

    def resume_point(self):
        """The progress to save: every game before 'current' has ended."""
        with self._lock:
            while self._done in self._ended:
                counter = self._ended.pop(self._done)
                if counter:
                    self._counts[counter] += 1
                self._done += 1
            return {'current': self._done, 'success': self._counts['success_count'],
                    'failed': self._counts['failed_count'],
                    'skipped': self._counts['skipped_count']}


class BulkScrapeJob:
    """Manages bulk scrape jobs with queue support for multiple requests"""

    def __init__(self):
        self._lock = threading.Lock()
        self._thread = None
        self._queue = []  # Queue of pending jobs
        # Pass 41.6.A — cross-process advisory lock FD; None when no chain
        # is active. Acquired in start(), released in _start_next_queued()
        # when the queue empties.
        self._singleton_fd = None
        # Pass 59.43 — the worker swap/demote is replacing. Its exit must not
        # run the queue hand-off: the handler starts the promoted job itself.
        self._handoff_thread = None
        # True from a swap or demote's first step until the promoted job's
        # worker has started. A second one meanwhile queued the displaced
        # job twice and lost the first promoted job (PASS-59-243 review).
        self._handing_off = False
        self._handoff_runner = None  # a swap's background half (join_hand_off)
        # The job a hand-off holds between the queue and running, so the
        # duplicate check in start() still sees it (PASS-59-728).
        self._promoted = None
        self.reset()

    def reset(self):
        """Reset current job state (not the queue)"""
        # Each job gets a new token; a worker whose token is old belongs to
        # a job that was replaced and stops (PASS-59-243).
        self._run_token = getattr(self, '_run_token', 0) + 1
        self.job_id = None
        self.game_ids = []
        self.system_id = None
        self.system_name = None
        self.return_url = None
        self.scrape_mode = 'fill_missing'  # 'fill_missing' or one of FULL_RESCRAPE_MODES
        self.running = False
        self.paused = False
        self.cancelled = False
        self.completed = False
        self.current_index = 0
        self.current_game_title = ""
        self.success_count = 0
        self.failed_count = 0
        self.skipped_count = 0
        self.start_time = None
        self.end_time = None
        self.error_message = None
        self._recently_scraped = deque(maxlen=20)  # Ring buffer of recently scraped game IDs

    def _get_system_name(self, system_id):
        """Get system name from system_id, returns 'Multi-System' if None"""
        if system_id is None:
            return 'Multi-System'
        conn = None
        try:
            conn = _get_conn()
            c = conn.cursor()
            c.execute("SELECT name FROM systems WHERE id = ?", (system_id,))
            row = c.fetchone()
            return row[0] if row else 'Unknown System'
        except Exception as e:
            logger.warning(f"Failed to get system name for id {system_id}: {e}")
            return 'Unknown System'
        finally:
            if conn:
                conn.close()

    @staticmethod
    def _stamp_bulk_scraped(game_id, conn=None):
        """Update last_bulk_scraped timestamp for a game. A caller holding a
        connection passes it, so a run of skipped games opens none (PASS-59-391)."""
        own = conn is None
        try:
            if own:
                conn = _get_conn()
            conn.execute(
                "UPDATE games SET last_bulk_scraped = ? WHERE id = ?",
                (datetime.now(timezone.utc).isoformat(), game_id)
            )
            conn.commit()
        except Exception:
            pass  # Non-critical — don't let timestamp failures break the scrape
        finally:
            if own and conn:
                conn.close()

    def _no_match_counter(self, game_id, enabled):
        """Record a game nothing was found for; returns the counter it goes in.

        With a source stopped at its limit that is no verdict on the game, so it
        stays unstamped for the next run to ask again (PASS-59-215).
        """
        if any(enabled.get(source) and service_limits.stopped(source)
               for source in service_limits.SCRAPE_SOURCES):
            return 'skipped_count'
        self._stamp_bulk_scraped(game_id)
        return 'failed_count'

    def get_status(self):
        """Get current job status including queue info"""
        outcomes = outcome_summary()  # read outside the lock: a DB query
        with self._lock:
            total = len(self.game_ids)
            processed = self.success_count + self.failed_count + self.skipped_count
            # Which game number is currently being processed (1-indexed, capped at total)
            processing = min(processed + 1, total) if total > 0 else 0
            percent = int((processed / total * 100)) if total > 0 else 0

            # Build queue info
            queue_info = []
            for q in self._queue:
                partial = q.get('partial_progress')
                job_info = {
                    'job_id': q['job_id'],
                    'total': len(q['game_ids']),
                    'return_url': q.get('return_url', '/games'),
                    'system_id': q.get('system_id'),
                    'system_name': q.get('system_name', 'Multi-System')
                }
                # Include partial progress info if this job was previously running
                if partial:
                    job_info['has_partial'] = True
                    job_info['original_total'] = partial.get('original_total', len(q['game_ids']))
                    job_info['completed_before'] = partial.get('completed', 0)
                queue_info.append(job_info)

            return {
                'job_id': self.job_id,
                'running': self.running,
                'paused': self.paused,
                'cancelled': self.cancelled,
                'completed': self.completed,
                'current': self.current_index,
                'processed': processed,
                'processing': processing,
                'total': total,
                'percent': percent,
                'current_game': self.current_game_title,
                # Not 'success': the route spreads this dict into the response
                # envelope, and a count there overwrote its success flag
                # (Pass 59.75).
                'success_count': self.success_count,
                'failed': self.failed_count,
                'skipped': self.skipped_count,
                'return_url': self.return_url,
                'system_name': self.system_name,
                'error': self.error_message,
                'queue': queue_info,
                'queue_count': len(self._queue),
                'recently_scraped_ids': list(self._recently_scraped),
                # The games the latest run failed or skipped (PASS-59-338);
                # kept in the database, so a restart still has them.
                'outcomes': outcomes,
            }

    def start(self, game_ids, system_id=None, return_url=None, scrape_mode='fill_missing'):
        """Start a new bulk scrape job or queue it if one is running"""
        if scrape_mode not in VALID_SCRAPE_MODES:
            return {'success': False, 'error': f'Unknown scrape mode: {scrape_mode!r}'}
        # Get system name before acquiring lock (database access)
        system_name = self._get_system_name(system_id)

        # Get the first game's title for immediate UI feedback
        first_game_title = None
        if game_ids:
            try:
                conn = _get_conn()
                c = conn.cursor()
                c.execute("SELECT title FROM games WHERE id = ?", (game_ids[0],))
                row = c.fetchone()
                if row:
                    first_game_title = row['title']
                conn.close()
            except Exception as e:
                logger.warning(f"Could not fetch first game title: {e}")

        queued_job = queued_reply = None
        with self._lock:
            new_job_id = f"bulk_{int(time.time())}_{next(_JOB_SEQ)}"

            # Queue it behind a running job, and behind one that has just
            # ended whose queue hand-off still holds the singleton: starting
            # now would take the hand-off's place (A03#3).
            active = self.running and not self.completed
            if active or self._singleton_fd is not None:
                # Reject duplicate: same system + same mode already running
                if active and system_id is not None and system_id == self.system_id and scrape_mode == self.scrape_mode:
                    logger.info(f"Rejected duplicate bulk scrape for {system_name} (system_id={system_id}, mode={scrape_mode}) — already running")
                    return {
                        'success': False,
                        'error': f'A scrape for {system_name} is already running. Wait until it completes before starting another one for this system.'
                    }

                # Reject duplicate: same system + same mode already in queue
                promoted = [self._promoted] if self._promoted else []
                for q in [*self._queue, *promoted]:
                    if system_id is not None and q.get('system_id') == system_id and q.get('scrape_mode') == scrape_mode:
                        logger.info(f"Rejected duplicate bulk scrape for {system_name} (system_id={system_id}, mode={scrape_mode}) — already queued")
                        return {
                            'success': False,
                            'error': f'A scrape for {system_name} is already queued. Wait until it completes before starting another one for this system.'
                        }

                queued_job = {
                    'job_id': new_job_id,
                    'game_ids': game_ids,
                    'system_id': system_id,
                    'system_name': system_name,
                    'return_url': return_url,
                    'scrape_mode': scrape_mode
                }
                self._queue.append(queued_job)

                logger.info(f"Queued bulk scrape job {new_job_id} with {len(game_ids)} games for {system_name} (queue position: {len(self._queue)}, mode: {scrape_mode})")
                queued_reply = {
                    'success': True,
                    'queued': True,
                    'job_id': new_job_id,
                    'total': len(game_ids),
                    'queue_position': len(self._queue)
                }

            else:
                # No job running, start immediately. Pass 41.6.A — try the
                # cross-process advisory lock first. If another worker is
                # already running bulk_scrape (multi-worker WSGI deploy), the
                # acquire returns None and we refuse the start. Held FD lives
                # on `self._singleton_fd` for the whole queue-chain; released
                # in `_start_next_queued` when the queue empties.
                singleton_fd = acquire_job_singleton_lock('bulk_scrape')
                if singleton_fd is None:
                    return {
                        'success': False,
                        'error': 'A bulk scrape is already running on another worker process. Wait for it to complete or stop the other worker.',
                    }
                self._singleton_fd = singleton_fd

                self.reset()
                self.job_id = new_job_id
                self.game_ids = game_ids
                self.system_id = system_id
                self.system_name = system_name
                self.return_url = return_url
                self.scrape_mode = scrape_mode
                self.running = True
                self.start_time = datetime.now()
                # Set first game title immediately for UI feedback
                self.current_game_title = first_game_title
                self.current_index = 0
                worker = self._new_worker()

        if queued_reply is not None:
            # Saved so it survives a restart; outside the lock, because the
            # write retries while the database is busy (PASS-59-243).
            self._persist_queued_entry(queued_job)
            return queued_reply

        # A fresh run; jobs queued behind it add to its list. Outside the lock:
        # the write can wait 30s on a busy database.
        clear_outcomes()
        worker.start()

        return {
            'success': True,
            'queued': False,
            'job_id': self.job_id,
            'total': len(game_ids),
            'first_game': first_game_title,
            'system_name': system_name
        }

    def pause(self):
        """Pause the current job"""
        with self._lock:
            if self.running and not self.completed:
                self.paused = True
                return {'success': True}
            return {'success': False, 'error': 'No running job to pause'}

    def resume(self):
        """Resume the current job"""
        with self._lock:
            if self.running and self.paused:
                self.paused = False
                return {'success': True}
            return {'success': False, 'error': 'No paused job to resume'}

    def cancel(self):
        """Cancel the current job"""
        with self._lock:
            if self.running and not self.completed:
                self.cancelled = True
                self.paused = False  # Unpause so the loop can exit
                return {'success': True}
            return {'success': False, 'error': 'No running job to cancel'}

    # The queue rows are removed outside the lock: the write retries while
    # the database is busy, and status polls wait on the lock (A03#7).
    def cancel_queued(self, job_id):
        """Cancel a specific queued job"""
        with self._lock:
            i = next((i for i, q in enumerate(self._queue) if q['job_id'] == job_id), None)
            if i is None:
                return {'success': False, 'error': 'Queued job not found'}
            q = self._queue.pop(i)
        remove_queued_job(q.get('db_queue_id'))
        logger.info(f"Cancelled queued job {job_id}")
        return {'success': True}

    def cancel_all_queued(self):
        """Cancel all queued jobs"""
        with self._lock:
            dropped = list(self._queue)
            self._queue.clear()
        for q in dropped:
            remove_queued_job(q.get('db_queue_id'))
        logger.info(f"Cancelled {len(dropped)} queued jobs")
        return {'success': True, 'cancelled_count': len(dropped)}

    def promote_queued(self, job_id):
        """Move a queued job up in the queue (run sooner)"""
        with self._lock:
            for i, job in enumerate(self._queue):
                if job['job_id'] == job_id:
                    if i == 0:
                        # Already at front of queue
                        return {'success': True, 'message': 'Already next in queue'}
                    # Swap with previous job
                    self._queue[i], self._queue[i-1] = self._queue[i-1], self._queue[i]
                    logger.info(f"Promoted queued job {job_id} from position {i+1} to {i}")
                    return {'success': True}
            return {'success': False, 'error': 'Job not found in queue'}

    def demote_queued(self, job_id):
        """Move a queued job down in the queue (run later)"""
        with self._lock:
            for i, job in enumerate(self._queue):
                if job['job_id'] == job_id:
                    if i == len(self._queue) - 1:
                        # Already at back of queue
                        return {'success': True, 'message': 'Already last in queue'}
                    # Swap with next job
                    self._queue[i], self._queue[i+1] = self._queue[i+1], self._queue[i]
                    logger.info(f"Demoted queued job {job_id} from position {i+1} to {i+2}")
                    return {'success': True}
            return {'success': False, 'error': 'Job not found in queue'}

    def _one_hand_off_at_a_time(self, step, *args):
        """Run a swap or demote. The queue changes at once; waiting for the
        old worker to finish its game and starting the promoted job run in
        the background, so the request does not wait (PF02#9). Until that
        is done a second swap or demote is refused."""
        with self._lock:
            if self._handing_off:
                return {'success': False, 'error': 'A swap is already under way'}
            self._handing_off = True
        finish = None
        try:
            reply, finish = step(*args)
            return reply
        finally:
            if finish is None:
                with self._lock:
                    self._handing_off = False
            else:
                runner = threading.Thread(target=self._finish_hand_off,
                                          args=finish, daemon=True)
                self._handoff_runner = runner
                try:
                    runner.start()
                except RuntimeError:
                    # No thread to be had: finish here rather than leave the
                    # old worker stopped and the hand-off flag set.
                    self._handoff_runner = None
                    self._finish_hand_off(*finish)

    def join_hand_off(self, timeout=None):
        """Wait for the background half of a swap or demote to finish."""
        runner = self._handoff_runner
        if runner is not None:
            runner.join(timeout)

    def swap_with_running(self, job_id):
        """Swap a queued job with the currently running job"""
        return self._one_hand_off_at_a_time(self._swap_with_running, job_id)

    def demote_running(self):
        """Demote the running job to queue position 1 and start the next queued job"""
        return self._one_hand_off_at_a_time(self._demote_running)

    def _swap_with_running(self, job_id):
        with self._lock:
            if not self.running or self.completed:
                return {'success': False, 'error': 'No running job to swap'}, None
            queued_index = next((i for i, job in enumerate(self._queue)
                                 if job['job_id'] == job_id), None)
            if queued_index is None:
                return {'success': False, 'error': 'Queued job not found'}, None
            new_running_job = self._queue.pop(queued_index)
            logger.info(f"Swapping running job {self.job_id} with queued job {job_id}")
            finish = self._displace_running(new_running_job)
        return {'success': True, 'new_job_id': new_running_job['job_id']}, finish

    def _demote_running(self):
        with self._lock:
            if not self.running or self.completed:
                return {'success': False, 'error': 'No running job to demote'}, None
            if not self._queue:
                return {'success': False, 'error': 'No queued jobs to swap with'}, None
            new_running_job = self._queue.pop(0)
            logger.info(f"Demoting running job {self.job_id}, promoting {new_running_job['job_id']}")
            finish = self._displace_running(new_running_job)
        return {'success': True, 'new_job_id': new_running_job['job_id']}, finish

    def _displace_running(self, new_running_job):
        """Under the lock: put the running job at the front of the queue and
        stop its worker. Its game list is settled once the worker has
        stopped (_settle_displaced). Returns the arguments of
        _finish_hand_off."""
        displaced = {
            'job_id': self.job_id,
            'game_ids': self.game_ids[self.current_index:],
            'system_id': self.system_id,
            'system_name': self.system_name,
            'return_url': self.return_url,
            'scrape_mode': self.scrape_mode,
            'partial_progress': {'original_total': len(self.game_ids),
                                 'completed': self.current_index},
        }
        self._queue.insert(0, displaced)
        self._promoted = new_running_job
        self.cancelled = True
        self.paused = False
        old_thread = self._thread
        self._handoff_thread = old_thread
        return new_running_job, displaced, old_thread

    def _finish_hand_off(self, new_running_job, displaced, old_thread):
        try:
            # Wait for the old worker to leave its current game before the
            # new job's state is set: a worker that woke after reset() would
            # count the next game for the wrong job.
            if old_thread is not None and old_thread.is_alive():
                old_thread.join(timeout=60.0)
                if old_thread.is_alive():
                    logger.warning(
                        "Old bulk-scrape worker did not exit within 60s of cancel; "
                        "proceeding with the hand-off (it stops at its next check, "
                        "its run token being old)"
                    )
            with self._lock:
                keep = self._settle_displaced(displaced)
            if keep:
                # The displaced job waits in the queue; save it so a restart keeps it.
                self._persist_queued_entry(displaced)
            with self._lock:
                self._take_up(new_running_job)
                worker = self._new_worker()
            worker.start()
            # The promoted job leaves the queue here, not via
            # _start_next_queued, so drop its 'queued' job_queue row too — left
            # behind, a restart offers a scrape that had already run. Last, as
            # there: removed earlier, a restart during the wait loses it.
            remove_queued_job(new_running_job.get('db_queue_id'))
        finally:
            with self._lock:
                self._handing_off = False
                self._promoted = None

    def _settle_displaced(self, displaced):
        """Under the lock, once the old worker has stopped: the displaced job
        keeps only the games it did not finish. current_index is the game in
        progress, which the worker finishes before it stops, so the finished
        count decides (A03#8). False, and out of the queue, when none are left."""
        done = self.success_count + self.failed_count + self.skipped_count
        displaced['game_ids'] = self.game_ids[done:]
        displaced['partial_progress'] = {
            'original_total': len(self.game_ids),
            'completed': done,
            'success': self.success_count,
            'failed': self.failed_count,
            'skipped': self.skipped_count,
        }
        if displaced['game_ids']:
            return True
        self._queue = [q for q in self._queue if q is not displaced]
        return False

    def _take_up(self, job):
        """Under the lock: make a job taken from the queue the running one,
        with the progress it had if it was displaced before."""
        self.reset()
        self.job_id = job['job_id']
        self.game_ids = job['game_ids']
        self.system_id = job.get('system_id')
        self.system_name = job.get('system_name', 'Multi-System')
        self.return_url = job.get('return_url')
        self.scrape_mode = job.get('scrape_mode', 'fill_missing')
        self.running = True
        self.start_time = datetime.now()
        partial = job.get('partial_progress')
        if partial:
            # game_ids holds only the remaining games; placeholders keep the
            # original total.
            remaining_count = len(self.game_ids)
            completed_before = partial.get('completed', 0)
            if completed_before > 0:
                self.game_ids = pad_resume_game_ids(completed_before, self.game_ids)
            restore_progress_counts(self, completed_before, partial)
            logger.info(f"Restored partial progress for job {self.job_id}: "
                        f"{completed_before}/{partial.get('original_total', remaining_count)} done, "
                        f"continuing with {remaining_count} remaining")

    def resume_from_params(self, params, progress=None):
        """Resume a bulk scrape from persisted params after server restart.

        Follows the same pattern as _start_next_queued with partial_progress:
        uses persisted game_ids and progress to continue from where it left off,
        prepending None placeholders for already-processed items and restoring counts.
        """
        system_id = params.get('system_id')
        scrape_mode = params.get('scrape_mode', 'fill_missing')
        return_url = params.get('return_url')

        # Use persisted game_ids if available, fallback to re-query for old jobs
        game_ids = params.get('game_ids')
        if not game_ids:
            conn = _get_conn()
            try:
                if system_id:
                    games = conn.execute(
                        "SELECT id FROM games WHERE system_id = ? ORDER BY title",
                        (system_id,)
                    ).fetchall()
                else:
                    games = conn.execute("SELECT id FROM games ORDER BY title").fetchall()
            finally:
                conn.close()
            game_ids = [g['id'] for g in games]
        if not game_ids:
            return False

        # If we have progress with items already processed, do a proper resume
        resume_index = progress.get('current', 0) if progress else 0
        if resume_index > 0 and game_ids:
            system_name = params.get('system_name') or self._get_system_name(system_id)
            remaining_ids = game_ids[resume_index:]

            queued_job = None
            with self._lock:
                # If a job is already running, queue this one with partial progress
                # (happens when "Resume All" fires multiple requests in parallel),
                # or behind one whose queue hand-off is still to run, as start() does.
                if (self.running and not self.completed) or self._singleton_fd is not None:
                    new_job_id = f"bulk_{int(time.time())}_{next(_JOB_SEQ)}"
                    queued_job = {
                        'job_id': new_job_id,
                        'game_ids': remaining_ids,
                        'system_id': system_id,
                        'system_name': system_name,
                        'return_url': return_url,
                        'scrape_mode': scrape_mode,
                        'partial_progress': {
                            'original_total': len(game_ids),
                            'completed': resume_index,
                            'success': progress.get('success', 0),
                            'failed': progress.get('failed', 0),
                            'skipped': progress.get('skipped', 0)
                        }
                    }
                    self._queue.append(queued_job)
                    logger.info(
                        f"Queued interrupted bulk scrape for {system_name}: "
                        f"{resume_index}/{len(game_ids)} done, "
                        f"{len(remaining_ids)} remaining (queue position: {len(self._queue)})"
                    )

                else:
                    # Pass 48.4 — acquire the cross-process singleton before
                    # starting the worker. The post-restart resume path previously
                    # spawned `_run_scrape` without the flock that `start()` holds,
                    # so on a multi-worker deploy two workers could both resume the
                    # same interrupted job. Refuse (return False) if another worker
                    # already holds it.
                    singleton_fd = try_acquire_singleton_or_warn('bulk_scrape')
                    if singleton_fd is None:
                        return False
                    self.reset()
                    self._singleton_fd = singleton_fd
                    self.job_id = f"bulk_{int(time.time())}_resume"
                    self.game_ids = pad_resume_game_ids(resume_index, remaining_ids)
                    self.system_id = system_id
                    self.system_name = system_name
                    self.return_url = return_url
                    self.scrape_mode = scrape_mode
                    self.running = True
                    self.start_time = datetime.now()
                    restore_progress_counts(self, resume_index, progress)
                    worker = self._new_worker()

            if queued_job is not None:
                self._persist_queued_entry(queued_job)
                return True

            worker.start()

            logger.info(
                f"Resumed bulk scrape for {system_name}: {resume_index}/{len(game_ids)} done "
                f"({self.success_count}ok/{self.failed_count}fail/{self.skipped_count}skip), "
                f"continuing with {len(remaining_ids)} remaining"
            )
            return True

        # No progress or starting fresh — use normal start path
        result = self.start(game_ids, system_id, return_url=return_url, scrape_mode=scrape_mode)
        if result.get('success'):
            logger.info(f"Auto-resumed bulk scrape for system {system_id} with {len(game_ids)} games (fresh start)")
        return result.get('success', False)

    def _start_next_queued(self):
        """Start the next job from the queue (called after current job completes).

        Pass 41.6.A — when the queue is empty, releases the cross-process
        singleton FD held since the original `start()`. Subsequent
        `start()` calls will acquire a fresh lock.
        """
        with self._lock:
            # On shutdown the queued rows stay for mark_jobs_interrupted, so a
            # restart offers them back (PASS-59-371).
            if not self._queue or shutdown_requested.is_set():
                fd = getattr(self, '_singleton_fd', None)
                if fd is not None:
                    release_job_singleton_lock(fd)
                    self._singleton_fd = None
                return False

            next_job = self._queue.pop(0)
            self._take_up(next_job)
            logger.info(f"Starting queued job {self.job_id} with {len(self.game_ids)} games for {self.system_name} ({len(self._queue)} remaining in queue, mode: {self.scrape_mode})")
            worker = self._new_worker()

        worker.start()
        # Outside the lock: the write retries while the database is busy.
        remove_queued_job(next_job.get('db_queue_id'))
        return True

    def _persist_queued_entry(self, job):
        """Save a queued job so it survives a restart, with how far it had
        got if it was displaced, and give it its row id (PASS-59-243).
        Call outside the lock: the write retries while the database is busy."""
        partial = job.get('partial_progress') or {}
        done = partial.get('completed', 0)
        game_ids = [None] * done + list(job['game_ids'])
        progress = None
        if done:
            progress = {'current': done, 'total': len(game_ids),
                        'success': partial.get('success', 0),
                        'failed': partial.get('failed', 0),
                        'skipped': partial.get('skipped', 0)}
        row_id = persist_job_queued('bulk_scrape', {
            'game_ids': game_ids,
            'game_count': len(game_ids),
            'system_id': job.get('system_id'),
            'system_name': job.get('system_name'),
            'return_url': job.get('return_url'),
            'scrape_mode': job.get('scrape_mode', 'fill_missing'),
        }, progress=progress)
        with self._lock:
            if any(q is job for q in self._queue):
                job['db_queue_id'] = row_id
                return
        # Started or dropped while it was being saved.
        remove_queued_job(row_id)

    @staticmethod
    def _close_progress_conn(conn, optimize=False):
        """Close a worker's long-lived connection; None is allowed."""
        if conn is None:
            return
        if optimize:
            try:
                conn.execute("PRAGMA optimize")
            except sqlite3.Error:
                pass
        try:
            conn.close()
        except sqlite3.Error:
            pass

    def _forget_hand_off_thread(self):
        """Under the lock: a replaced worker on its way out drops the mark
        that swap or demote left on it."""
        if self._handoff_thread is threading.current_thread():
            self._handoff_thread = None

    def _finish_worker(self):
        """Run the queue hand-off as a worker exits — unless swap/demote is
        replacing this worker, in which case the handler starts the promoted
        job and a hand-off here would start a second worker (Pass 59.43)."""
        with self._lock:
            replaced = (self._handoff_thread is not None
                        and self._handoff_thread is threading.current_thread())
            if replaced:
                self._handoff_thread = None
        if not replaced:
            self._start_next_queued()

    def _start_worker(self):
        """Start the scrape thread for the job now set up."""
        with self._lock:
            thread = self._new_worker()
        thread.start()

    def _new_worker(self):
        """Under the lock, in the same hold that set the job up: make its
        scrape thread, for the caller to start after the lock. The thread
        carries that job's token and fields, so a swap made before it runs
        cannot hand it another job's (PASS-59-259), and a swap made before it
        starts waits for this thread, not the one that set the job up."""
        thread = threading.Thread(target=self._run_scrape, daemon=True)
        thread.scrape_job = (self._run_token, list(self.game_ids),
                             self.scrape_mode, self.job_id, self.system_id,
                             self.system_name, self.return_url)
        self._thread = thread
        return thread

    @staticmethod
    def _fetch_game(game_id):
        """One game's row with its system, or None when it is gone."""
        conn = _get_conn()
        c = conn.cursor()
        c.execute("""
            SELECT g.*, s.name as system_name, s.folder as system_folder
            FROM games g
            JOIN systems s ON g.system_id = s.id
            WHERE g.id = ?
        """, (game_id,))
        game = c.fetchone()
        conn.close()
        return dict(game) if game else None

    @staticmethod
    def _skip_game(game_id, game_dict, title, scrape_mode, count, stamp):
        """Skip a game this run has no reason to scrape; True when skipped."""
        # Check 24-hour bulk scrape cooldown (skip in full_rescrape mode).
        # All new timestamps are UTC-aware; treat pre-Pass-30 naive
        # strings as UTC so legacy rows don't trip the aware-vs-naive
        # TypeError on subtraction.
        if scrape_mode not in FULL_RESCRAPE_MODES:
            last_bulk = game_dict.get('last_bulk_scraped')
            if last_bulk:
                try:
                    last_dt = datetime.fromisoformat(last_bulk)
                    if last_dt.tzinfo is None:
                        last_dt = last_dt.replace(tzinfo=timezone.utc)
                    hours_ago = (datetime.now(timezone.utc) - last_dt).total_seconds() / 3600
                    if hours_ago < 24:
                        logger.info(f"Skipping {title} - bulk scraped {hours_ago:.1f}h ago (cooldown 24h)")
                        count('skipped_count', game_id, 'cooldown', title)
                        return True
                except (ValueError, TypeError):
                    pass  # Invalid timestamp, proceed with scrape

        # Check if should skip (fill_missing mode)
        if scrape_mode == 'fill_missing':
            missing = missing_fields(game_dict)
            if not missing:
                logger.info(f"Skipping {title} - all metadata fields populated")
                stamp(game_id)
                count('skipped_count', game_id, 'all_filled', title)
                return True
            days = nothing_new_days(game_dict)
            if days is not None and days < NOTHING_NEW_COOLDOWN_DAYS:
                logger.info(f"Skipping {title} - its last scrape {days:.0f} days ago "
                            f"found nothing new (cooldown {NOTHING_NEW_COOLDOWN_DAYS} days)")
                count('skipped_count', game_id, 'nothing_new', title)
                return True
            logger.info(f"Fill-missing for {title} - missing: {', '.join(missing)}")
        return False

    @staticmethod
    def _search_game(game_id, game_dict, title, match_settings):
        """Ask the sources about one game. Returns (results, search_title,
        searched_empty); the results carry the filename year bonus."""
        from scraper.scraper_manager import scraper_manager, passes_match_filter
        from services.game_utils import (
            arcade_search_title, is_arcade_set, derive_title_from_filename, get_system_type,
        )

        system_folder = game_dict.get('system_folder', '').lower()

        # Search for metadata
        system_name = game_dict.get('system_name', 'Unknown')
        # Search by the ROM filename, not the stored title: a wrong stored
        # title would otherwise be re-confirmed on every re-scrape.
        rom_path = game_dict.get('rom_path', '')
        search_title = title
        if is_arcade_set(system_folder):
            # An arcade file name says nothing; its title is MAME's own.
            search_title = arcade_search_title(title)
        elif rom_path:
            search_title = derive_title_from_filename(
                rom_path, get_system_type(system_folder) == 'computer')
        logger.info(f"Scraping: {search_title} for {system_name}")

        apply_progress.timing_start(f"{search_title} (game {game_id})")
        searched_empty = []
        with apply_progress.timed('search'):
            results = scraper_manager.search_games(
                search_title, system_name, system_folder,
                searched_empty=searched_empty,
                # MobyGames only when no other source matched well
                # (user, 2026-12-08, PF02#5).
                mobygames_when=lambda found: not any(
                    passes_match_filter(r, match_settings) for r in found))

        # --- Filename-hint disambiguation ---
        # When identical titles compete (e.g. two "Cabal" games on C64),
        # use the year from the ROM filename to pick the correct edition.
        if rom_path and results:
            from services.game_utils import extract_filename_hints
            hints = extract_filename_hints(rom_path)
            hint_year = hints.get('year')
            if hint_year:
                for r in results:
                    result_year = _extract_year_from_result(r)
                    if result_year and result_year == hint_year:
                        r['score'] = r.get('score', 0) + 50
                        logger.info(f"  Year-match bonus +50: '{r.get('name', '')}' ({r.get('source', '')}) year={result_year}")
        return results, search_title, searched_empty

    @staticmethod
    def _choose_match(sorted_results, enabled_scrapers):
        """The first result from a switched-on source, else the first result."""
        from services.game_metadata_service import _normalize_source
        for result in sorted_results:
            src = result.get('source', result.get('scraper', 'unknown'))
            if enabled_scrapers.get(_normalize_source(src), True):
                return result
        return sorted_results[0]

    @staticmethod
    def _secondary_sources(sorted_results, source, searched_empty, search_title):
        """The best result of each other source, so gap-filling reuses the
        matched ids instead of searching again, and a note of each source
        that found nothing, so it is not asked the same again (PF02#6)."""
        from services.game_metadata_service import _normalize_source
        secondary_sources = []
        seen_sources = {_normalize_source(source)}
        for r in sorted_results:
            r_src = _normalize_source(r.get('source', ''))
            if r_src not in seen_sources:
                seen_sources.add(r_src)
                # 'name' lets _pick_best_secondary match titles;
                # 'title_score' lets poor matches be filtered out.
                secondary_sources.append({
                    'source': r_src,
                    'id': r.get('id'),
                    'name': r.get('name', ''),
                    'title_score': r.get('title_score', 0),
                })
        secondary_sources += [{'source': src, 'id': None, 'searched_empty': search_title}
                              for src in searched_empty]
        return secondary_sources

    def _scrape_game(self, game_id, game_dict, title, scrape_mode, enabled_scrapers,
                     match_settings, count, stamp, no_match):
        """Search for one game, pick the best match and apply it, counting
        the outcome."""
        from scraper.scraper_manager import passes_match_filter
        from services.game_metadata_service import apply_hybrid_metadata_to_game

        system_folder = game_dict.get('system_folder', '').lower()
        results, search_title, searched_empty = self._search_game(
            game_id, game_dict, title, match_settings)

        if results:
            # Sort by score only — priority boost is already baked in
            sorted_results = sorted(results, key=lambda r: -r.get('score', 0))

            # Filter out results that don't pass the configured match filter
            sorted_results = [r for r in sorted_results if passes_match_filter(r, match_settings)]

            if not sorted_results:
                logger.warning(f"No results passed match filter ({match_settings['mode']} mode) for {title}")
                no_match(game_id, title, 'no_match')
                return

            best_match = self._choose_match(sorted_results, enabled_scrapers)

            source = best_match.get('source', best_match.get('scraper', 'tgdb'))
            source_id = best_match.get('id')

            logger.info(f"Selected {source} match: {best_match.get('name', 'Unknown')} (ID: {source_id})")

            secondary_sources = self._secondary_sources(
                sorted_results, source, searched_empty, search_title)

            # Apply hybrid metadata via the shared orchestrator.
            result = apply_hybrid_metadata_to_game(
                db_game_id=game_id,
                primary_source=source,
                primary_id=source_id,
                system_folder=system_folder,
                fill_gaps=True,
                force_overwrite=(scrape_mode in FULL_RESCRAPE_MODES),
                keep_media=(scrape_mode == 'full_rescrape_keep_media'),
                primary_data=best_match,
                automatic_pick=True,
                secondary_sources=secondary_sources,
            )

            if result.get('success') and not result.get('no_source'):
                filled = len(result.get('filled_fields', []))
                sources_used = ', '.join(result.get('sources_used', []))
                logger.info(f"Updated {title} with {filled} fields from {sources_used}")
                stamp(game_id)
                count('success_count', game_id)
            else:
                logger.info(f"No updates for {title}")
                stamp(game_id)
                count('skipped_count', game_id,
                       'no_source' if result.get('no_source') else 'no_updates', title)
        else:
            logger.info(f"No results for {title}")
            no_match(game_id, title, 'no_results')

    def _run_scrape(self):
        """Background thread that runs the actual scraping"""

        # Snapshot immutable job parameters at thread start — prevents corruption
        # if self is modified before this thread begins executing
        with self._lock:
            # A test may call this directly, with no thread from _start_worker.
            (_token, _game_ids, _scrape_mode, _job_id, _system_id, _system_name,
             _return_url) = getattr(threading.current_thread(), 'scrape_job', None) or (
                self._run_token, list(self.game_ids), self.scrape_mode, self.job_id,
                self.system_id, self.system_name, self.return_url)

        def _replaced():
            # Another job took over (a swap that stopped waiting for us).
            return self._run_token != _token

        def _count(field, game_id=None, reason=None, title=None, detail=None):
            # A replaced worker's game in flight counts for no job (PASS-59-259).
            with self._lock:
                if _replaced():
                    return
                setattr(self, field, getattr(self, field) + 1)
                if field == 'success_count' and game_id is not None:
                    self._recently_scraped.append(game_id)
            _counters[game_id] = field
            if reason:  # a failed or skipped game goes on the list (PASS-59-338)
                record_outcome(_job_id, game_id, title,
                               'failed' if field == 'failed_count' else 'skipped',
                               reason, detail, conn=_run_conn())

        def _stamp(game_id):
            # The run's own connection when on its thread, so a run of skipped
            # games opens none.
            conn = _run_conn()
            if conn is not None:
                self._stamp_bulk_scraped(game_id, conn)
            else:
                self._stamp_bulk_scraped(game_id)

        def _run_conn():
            # A connection serves only the thread that opened it.
            return _progress_conn if threading.current_thread() is _run_thread else None

        def _may_go_on():
            """Wait while paused; False once the run is cancelled or replaced."""
            while True:
                with self._lock:
                    if self.cancelled or _replaced():
                        return False
                    if not self.paused:
                        return True
                # Pass 48.4 — wait on shutdown_requested so a SIGTERM
                # short-circuits the pause loop instead of leaving the daemon
                # thread hanging until the next 0.2s tick (mirrors psn_refresh).
                if shutdown_requested.wait(0.2):
                    with self._lock:
                        return not (self.cancelled or _replaced())

        def _scrape_one(place, game_id, game_dict, title):
            """One game, on its own thread."""
            try:
                # Read per game, as the search does, so a source switched
                # off in Settings mid-run is off from the next game on.
                enabled_scrapers = load_scraper_settings().get('enabled', {})

                def _no_match(game_id, title, reason):
                    # A source at its limit turns "nothing found" into a skip.
                    field = self._no_match_counter(game_id, enabled_scrapers)
                    _count(field, game_id,
                           'source_limit' if field == 'skipped_count' else reason, title)

                self._scrape_game(game_id, game_dict, title, _scrape_mode,
                                  enabled_scrapers, match_settings,
                                  _count, _stamp, _no_match)
            except Exception as e:
                logger.error(f"Error scraping game {game_id}: {e}")
                _count('failed_count', game_id, 'error', title, str(e))
            finally:
                apply_progress.timing_end()
                _under_way.ended(place, _counters.pop(game_id, None))

        _run_thread = threading.current_thread()
        _counters = {}  # game id -> the counter it went to, until its game ends

        logger.info(f"Starting bulk scrape job {_job_id} with {len(_game_ids)} games")

        # Persist job start for crash recovery
        persist_id = persist_job_start('bulk_scrape', {
            'game_ids': _game_ids,
            'game_count': len(_game_ids),
            'system_id': _system_id,
            'system_name': _system_name,
            'return_url': _return_url,
            'scrape_mode': _scrape_mode
        })
        # A resumed run saves where it stands at once: interrupted again before
        # the first periodic save, it would otherwise restart its counts at 0.
        _restored = next((i for i, gid in enumerate(_game_ids) if gid is not None),
                         len(_game_ids))
        with self._lock:
            _under_way = _GamesUnderWay(_restored, self.success_count,
                                        self.failed_count, self.skipped_count)
        if _restored:
            persist_job_progress(persist_id, {**_under_way.resume_point(),
                                              'total': len(_game_ids)})
        _last_persist_time = time.time()
        _last_optimize_time = _last_persist_time

        # Long-lived connection for progress persistence: avoids opening a
        # fresh sqlite connection (and its PRAGMAs) on every ~10-item progress tick.
        # Closed in both the success and exception branches below.
        try:
            _progress_conn = _get_conn()
        except sqlite3.Error as e:
            logger.warning(f"Could not open persistent progress connection, falling back to per-tick opens: {e}")
            _progress_conn = None

        # Pre-fetch all game data in one query to avoid N individual DB connections
        valid_game_ids = [gid for gid in _game_ids if gid is not None]
        _prefetched_games = {}
        if valid_game_ids:
            try:
                conn = _get_conn()
                c = conn.cursor()
                for batch_start in range(0, len(valid_game_ids), 500):
                    batch = valid_game_ids[batch_start:batch_start + 500]
                    placeholders = ','.join('?' * len(batch))
                    c.execute(f"""
                        SELECT g.*, s.name as system_name, s.folder as system_folder
                        FROM games g
                        JOIN systems s ON g.system_id = s.id
                        WHERE g.id IN ({placeholders})
                    """, batch)
                    for row in c.fetchall():
                        _prefetched_games[row['id']] = dict(row)
                conn.close()
                logger.info(f"Pre-fetched {len(_prefetched_games)} games for bulk scrape")
            except sqlite3.Error as e:
                logger.warning(f"Pre-fetch failed, will fall back to per-game queries: {e}")

        try:
            # Inside the try, like the imports: a raise here used to kill the
            # thread with `running` still True, the job_queue row 'running'
            # and the singleton lock held (A03#10). Match settings are read
            # once, before the loop.
            from scraper.scraper_manager import load_scraper_settings, get_match_settings
            # The per-game code imports from this too; loaded here, a broken
            # module fails the job instead of every game in turn.
            import services.game_metadata_service  # noqa: F401
            match_settings = get_match_settings()

            for i, game_id in enumerate(_game_ids):
                # Check for cancel
                with self._lock:
                    if self.cancelled or _replaced():
                        logger.info(f"Bulk scrape cancelled at game {i+1}/{len(_game_ids)}")
                        break
                    self.current_index = i

                # Persist progress every 10 items or 30 seconds
                _now = time.time()
                if (i % 10 == 0 or _now - _last_persist_time >= 30) and i > 0:
                    persist_job_progress(persist_id, {
                        **_under_way.resume_point(), 'total': len(_game_ids),
                        'current_item': self.current_game_title,
                    }, conn=_progress_conn)
                    _last_persist_time = _now
                    # Periodic ANALYZE for stale-table stats on the long-lived
                    # connection.  Cheap after the 0x10002 hint in _get_conn().
                    if _progress_conn is not None and (_now - _last_optimize_time) >= 1800:
                        try:
                            _progress_conn.execute("PRAGMA optimize")
                            _last_optimize_time = _now
                        except sqlite3.Error:
                            pass

                if not _may_go_on():
                    break

                # Skip placeholder IDs (used for restored partial progress)
                if game_id is None:
                    continue

                # Fetch game info (use pre-fetched data, fall back to individual query)
                title = None  # an error before the lookup lists the game by id
                started = False
                try:
                    game_dict = _prefetched_games.get(game_id) or self._fetch_game(game_id)
                    if not game_dict:
                        logger.warning(f"Game {game_id} not found, skipping")
                        _count('skipped_count', game_id, 'not_found')
                        continue
                    title = game_dict.get('title', 'Unknown')

                    if self._skip_game(game_id, game_dict, title, _scrape_mode,
                                       _count, _stamp):
                        continue

                    _under_way.wait_for_slot()
                    # Paused or cancelled while it waited: this game has not begun.
                    if not _may_go_on():
                        break
                    with self._lock:
                        self.current_game_title = title
                    _under_way.start(_scrape_one, i, game_id, game_dict, title)
                    started = True

                except Exception as e:
                    logger.error(f"Error scraping game {game_id}: {e}")
                    _count('failed_count', game_id, 'error', title, str(e))
                finally:
                    if not started and game_id in _counters:
                        _under_way.ended(i, _counters.pop(game_id))

            _under_way.join()

            # Job complete — release prefetched data to free memory
            _prefetched_games.clear()

            # Checked and marked in one hold of the lock: a hand-off taking
            # over between the two would see its new job marked finished.
            with self._lock:
                replaced = _replaced()
                if not replaced:
                    self.completed = True
                    self.running = False
                    self.end_time = datetime.now()
                    _final_status = resolve_terminal_status(self.cancelled)
                    logger.info(f"Bulk scrape completed: {self.success_count} success, {self.failed_count} failed, {self.skipped_count} skipped")

            if replaced:
                # The job running now is another's: leave its state, the
                # queue and the hand-off alone (PASS-59-243).
                self._close_progress_conn(_progress_conn)
                persist_job_complete(persist_id, status='cancelled')
                with self._lock:
                    self._forget_hand_off_thread()
                logger.info(f"Replaced bulk scrape worker for {_job_id} stopped")
                return

            self._close_progress_conn(_progress_conn, optimize=True)
            _progress_conn = None

            persist_job_complete(persist_id, status=_final_status)

            # Game metadata changed en masse — drop dependent caches so the
            # next /games + /analytics load reflects the new genres, filter
            # options, rating distribution etc. instead of serving up to 60s
            # of stale filter dropdowns or 300s of stale analytics.
            try:
                from services.game_query import invalidate_filter_cache
                from services.analytics import invalidate_analytics_cache
                invalidate_filter_cache()
                invalidate_analytics_cache()
            except Exception as cache_err:
                logger.debug(f"Cache invalidation after bulk scrape failed: {cache_err}")

            # Start next queued job if any
            self._finish_worker()

        except Exception as e:
            logger.error(f"Bulk scrape error: {e}")
            _under_way.join()
            _prefetched_games.clear()
            self._close_progress_conn(_progress_conn)
            _progress_conn = None
            persist_job_complete(persist_id, status='failed', error=str(e))
            from services.log_redactor import redact
            with self._lock:   # one hold, as on the normal end
                replaced = _replaced()
                if replaced:
                    # Another job's state; leave it (PASS-59-243).
                    self._forget_hand_off_thread()
                else:
                    self.completed = True
                    self.running = False
                    self.error_message = redact(str(e))
            if replaced:
                return
            # Even on error, try to start the next queued job
            self._finish_worker()
