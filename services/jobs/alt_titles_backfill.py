# =============================================================================
# RETRODB - Alternate Titles Backfill Job
# =============================================================================
# Lightweight maintenance job that walks every scraped game, re-runs the
# unified scraper search to pull back regional / alternate titles, and merges
# them into games.alternate_titles. No media, no other metadata — just names.
#
# Uses scraper_manager.search_games() which already surfaces alt titles from
# IGDB (via alternative_names name + comment) and ScreenScraper (via regional noms) in
# its search results at no extra API cost.
#
# PASS-59-106 §4.5 — the same results carry each source's game id, so the job
# also fills games.igdb_id / games.screenscraper_id where empty: the regional-
# version suggestion signals. "Only empty" therefore means games missing alt
# titles OR either id, so one run fills the signals for an existing library.
# =============================================================================

import json
import logging
import threading
import time
from datetime import datetime, timezone

from scraper import service_limits
from services.jobs.base import (
    _get_conn, _commit_with_retry,
    persist_job_start, persist_job_progress, persist_job_complete,
    resolve_terminal_status,
    acquire_job_singleton_lock, release_singleton_fd,
)

logger = logging.getLogger(__name__)


def N_(message):
    """Mark a message for the catalog; it is translated when shown."""
    return message


# This many games in a row with no answer from either source, before any game
# has had one, means no source is answering; the run stops.
_SILENT_LIMIT = 20
_NO_ANSWER_MESSAGE = N_('No source answered for the first games, so the backfill was stopped. '
                        'Check the IGDB and ScreenScraper keys in Settings > Scraping.')
_STOPPED_MESSAGE = N_('IGDB and ScreenScraper are both stopped (limit reached, key refused or '
                      'not answering), so the backfill was stopped. Check Settings > Scraping.')


def configured_sources():
    """The services this job can ask that have keys saved and are switched on."""
    from scraper.scraper_manager import get_api_key, load_scraper_enabled
    from scraper import service_limits
    enabled = load_scraper_enabled()
    sources = []
    if enabled.get('igdb', True) and get_api_key('igdb_client_id', 'IGDB_CLIENT_ID') \
            and get_api_key('igdb_client_secret', 'IGDB_CLIENT_SECRET'):
        sources.append(service_limits.IGDB)
    if enabled.get('screenscraper', True) and get_api_key('screenscraper_username') \
            and get_api_key('screenscraper_password'):
        sources.append(service_limits.SCREENSCRAPER)
    return sources


class AltTitlesBackfillJob:
    """Bulk-fetch alternate titles for already-scraped games without re-scraping."""

    def __init__(self):
        self._lock = threading.Lock()
        self._thread = None
        self._singleton_fd = None
        self.reset()

    def reset(self):
        self.job_id = None
        self.running = False
        self.completed = False
        self.cancelled = False
        self.current_index = 0
        self.total_games = 0
        self.updated_count = 0
        self.no_new_alts_count = 0
        self.no_match_count = 0
        self.failed_count = 0
        self.alts_added = 0
        self.current_game = ""
        self.current_system = ""
        self.start_time = None
        self.error_message = None

    def shown_error(self):
        """The error text, in the reader's language where it is a marked message."""
        message = self.error_message
        if message not in (_NO_ANSWER_MESSAGE, _STOPPED_MESSAGE):
            return message
        from flask import has_request_context
        if not has_request_context():
            return message
        from flask_babel import gettext
        return gettext(message)

    def start(self, only_empty=True):
        """Start the backfill.

        Args:
            only_empty: If True (default), only process games that currently
                have no alternate_titles. If False, process every scraped game
                and merge new alts into existing lists.
        """
        if not configured_sources():
            return {'success': False, 'error': 'no_source'}
        with self._lock:
            if self.running:
                return {'success': False, 'error': 'Alt-titles backfill already running'}
            singleton_fd = acquire_job_singleton_lock('alt_titles_backfill')
            if singleton_fd is None:
                return {
                    'success': False,
                    'error': 'Alt-titles backfill is already running on another worker process.',
                }
            self.reset()
            self._singleton_fd = singleton_fd
            self.job_id = f"alt_titles_backfill_{int(time.time())}"
            self.running = True
            self.start_time = datetime.now(timezone.utc).isoformat()

        self._thread = threading.Thread(
            target=self._worker, args=(only_empty,), daemon=True,
        )
        self._thread.start()
        return {'success': True, 'job_id': self.job_id}

    def cancel(self):
        with self._lock:
            if self.running and not self.completed:
                self.cancelled = True
                return {'success': True}
            return {'success': False, 'error': 'No running backfill to cancel'}

    def get_status(self):
        with self._lock:
            percent = int((self.current_index / self.total_games * 100)) if self.total_games > 0 else 0
            return {
                'job_id': self.job_id,
                'running': self.running,
                'completed': self.completed,
                'cancelled': self.cancelled,
                'current': self.current_index,
                'total': self.total_games,
                'percent': percent,
                'updated': self.updated_count,
                'alts_added': self.alts_added,
                'no_new_alts': self.no_new_alts_count,
                'no_match': self.no_match_count,
                'failed': self.failed_count,
                'current_game': self.current_game,
                'current_system': self.current_system,
                'error': self.shown_error(),
            }

    def _worker(self, only_empty):
        persist_id = None
        try:
            from scraper.scraper_manager import scraper_manager
            from scraper.metadata_normalizer import merge_alt_titles
            from scraper.hybrid_scraper import source_game_id

            conn = _get_conn()
            c = conn.cursor()
            where_empty = ("AND (g.alternate_titles IS NULL OR g.alternate_titles = '' "
                           "OR g.alternate_titles = '[]' "
                           "OR g.igdb_id IS NULL OR g.screenscraper_id IS NULL)") if only_empty else ""
            c.execute(f"""
                SELECT g.id, g.title, g.alternate_titles,
                       s.name AS system_name, s.folder AS system_folder
                FROM games g
                JOIN systems s ON g.system_id = s.id
                WHERE g.scraped = 1
                  AND g.rom_path NOT LIKE 'clz_import/%'
                  {where_empty}
                ORDER BY g.id
            """)
            games = [dict(r) for r in c.fetchall()]
            conn.close()

            with self._lock:
                self.total_games = len(games)

            persist_id = persist_job_start('alt_titles_backfill', {
                'only_empty': only_empty,
                'total': len(games),
            })

            if not games:
                with self._lock:
                    self.completed = True
                    self.running = False
                release_singleton_fd(self)
                persist_job_complete(persist_id, status='completed')
                return

            write_conn = _get_conn()
            last_persist = time.time()
            asked_sources = configured_sources()
            silent_run = 0
            any_answer = False

            try:
                for i, game in enumerate(games):
                    with self._lock:
                        if self.cancelled:
                            break
                        # Every source this run asks is stopped: more games would
                        # only come back empty.
                        if asked_sources and all(service_limits.stopped(s) for s in asked_sources):
                            self.error_message = _STOPPED_MESSAGE
                            break
                        self.current_index = i + 1
                        self.current_game = game['title']
                        self.current_system = game.get('system_name') or ''

                    # Periodic progress persistence — Pass 41.6.B: snapshot
                    # job state under the lock, then release the lock before
                    # the persist call. persist_job_progress writes to SQLite
                    # (10–50ms typical, up to 30s under WAL contention) and
                    # blocked every status-poll request that took the same
                    # lock during the write window.
                    if time.time() - last_persist >= 15:
                        _commit_with_retry(write_conn)
                        with self._lock:
                            progress_payload = {
                                'current': i + 1, 'total': len(games),
                                'updated': self.updated_count,
                                'failed': self.failed_count,
                                'current_item': self.current_game,
                            }
                        persist_job_progress(persist_id, progress_payload)
                        last_persist = time.time()

                    try:
                        # Commit the previous game's writes before the network
                        # search: an open write transaction holds SQLite's one
                        # writer lock, and batching 25 games kept it across 25
                        # scraper round trips, stalling every other writer.
                        if write_conn.in_transaction:
                            _commit_with_retry(write_conn)

                        existing = []
                        if game.get('alternate_titles'):
                            try:
                                parsed = json.loads(game['alternate_titles'])
                                if isinstance(parsed, list):
                                    existing = parsed
                            except (ValueError, TypeError):
                                existing = []

                        # Unified search over IGDB and ScreenScraper, the two
                        # sources whose results carry alt titles, already
                        # sorted by score.
                        results = scraper_manager.search_games(
                            game['title'],
                            system_name=game.get('system_name'),
                            system_folder=game.get('system_folder'),
                            limit=5,
                            # Only these two carry alternate titles (PF02#3).
                            sources=('igdb', 'screenscraper'),
                        )

                        if not results:
                            silent_run += 1
                            with self._lock:
                                self.no_match_count += 1
                                if not any_answer and silent_run >= _SILENT_LIMIT:
                                    self.error_message = _NO_ANSWER_MESSAGE
                                    break
                            continue
                        any_answer = True
                        silent_run = 0

                        # Best-scored id per source, same score floor as the
                        # alt titles below; written only where empty.
                        found_ids = {}
                        for r in results:
                            src = r.get('source')
                            if src in ('igdb', 'screenscraper') and src not in found_ids \
                                    and r.get('score', 0) >= 100:
                                found_ids[src] = source_game_id(r)
                        if any(found_ids.values()):
                            write_conn.execute(
                                "UPDATE games SET igdb_id = COALESCE(igdb_id, ?), "
                                "screenscraper_id = COALESCE(screenscraper_id, ?) WHERE id = ?",
                                (found_ids.get('igdb'), found_ids.get('screenscraper'), game['id']),
                            )

                        # Take the best-scored result per source that also
                        # carries alt titles. Skip very-low-score matches that
                        # are likely wrong-game hits.
                        seen_sources = set()
                        new_alts = []
                        for r in results:
                            src = r.get('source') or ''
                            if not src or src in seen_sources:
                                continue
                            if r.get('score', 0) < 100:
                                # Below baseline — likely not the same game.
                                continue
                            alts = r.get('alternate_titles') or []
                            if not alts:
                                continue
                            seen_sources.add(src)
                            for a in alts:
                                if not isinstance(a, dict) or not a.get('title'):
                                    continue
                                new_alts.append({
                                    'title': a['title'],
                                    'region': a.get('region'),
                                    'source': src if src != 'thegamesdb' else 'tgdb',
                                })

                        if not new_alts:
                            with self._lock:
                                self.no_new_alts_count += 1
                            continue

                        merged = merge_alt_titles(existing, new_alts,
                                                  primary_title=game['title'])
                        added = len(merged) - len(existing)
                        # PASS-59-105: a run can also add regions to names
                        # already stored, so compare content, not length.
                        if merged == existing:
                            with self._lock:
                                self.no_new_alts_count += 1
                            continue

                        write_conn.execute(
                            "UPDATE games SET alternate_titles = ? WHERE id = ?",
                            (json.dumps(merged), game['id']),
                        )

                        with self._lock:
                            self.updated_count += 1
                            self.alts_added += added

                    except Exception as e:
                        logger.warning(f"Alt-titles backfill: failed for game {game['id']} ({game['title']}): {e}")
                        with self._lock:
                            self.failed_count += 1

                _commit_with_retry(write_conn)
            finally:
                write_conn.close()

            with self._lock:
                self.completed = True
                self.running = False
                final_status = resolve_terminal_status(self.cancelled)
                stop_error = self.error_message
                if stop_error:
                    final_status = 'failed'
                logger.info(
                    f"Alt-titles backfill done: {self.updated_count} games updated "
                    f"({self.alts_added} alt titles added), "
                    f"{self.no_new_alts_count} no new, {self.no_match_count} no match, "
                    f"{self.failed_count} failed"
                )
            release_singleton_fd(self)

            if persist_id:
                persist_job_complete(persist_id, status=final_status, error=stop_error)

        except Exception as e:
            logger.error(f"Alt-titles backfill error: {e}", exc_info=True)
            with self._lock:
                self.completed = True
                self.running = False
                self.error_message = str(e)
            release_singleton_fd(self)
            if persist_id:
                persist_job_complete(persist_id, status='failed', error=str(e))
