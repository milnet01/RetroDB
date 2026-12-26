"""PASS-55-4: a bulk scrape works on several games at once."""
import threading
from unittest.mock import patch

import pytest

from services.jobs import bulk_scrape
from tests._bulk_scrape_fixtures import bulk_scrape_persistence_patches, make_memory_db

GAMES = list(range(1, 9))


class _Services:
    """Stands in for one game's scrape: each waits until it is let go."""

    def __init__(self):
        self.lock = threading.Condition()
        self.begun, self.let_go, self.most = [], set(), 0
        self.under_way = 0
        self.fails = set()

    def scrape(self, _job, game_id, game_dict, title, mode, enabled, match, count, stamp, no_match):
        with self.lock:
            self.begun.append(game_id)
            self.under_way += 1
            self.most = max(self.most, self.under_way)
            self.lock.notify_all()
            self.lock.wait_for(lambda: game_id in self.let_go, 10)
            self.under_way -= 1
        if game_id in self.fails:
            raise ValueError('broken')
        stamp(game_id)
        count('success_count', game_id)

    def finish(self, *game_ids):
        with self.lock:
            self.let_go.update(game_ids)
            self.lock.notify_all()

    def wait_begun(self, number):
        with self.lock:
            assert self.lock.wait_for(lambda: len(self.begun) >= number, 5), self.begun


@pytest.fixture
def run(monkeypatch):
    services = _Services()
    game = lambda game_id: {'id': game_id, 'title': f'Game {game_id}'}
    monkeypatch.setattr(bulk_scrape.BulkScrapeJob, '_scrape_game',
                        lambda job, *args: services.scrape(job, *args))
    monkeypatch.setattr(bulk_scrape.BulkScrapeJob, '_fetch_game', staticmethod(game))
    monkeypatch.setattr(bulk_scrape.BulkScrapeJob, '_skip_game',
                        staticmethod(lambda *_args: False))
    monkeypatch.setattr(bulk_scrape.BulkScrapeJob, '_finish_worker', lambda job: None)
    with bulk_scrape_persistence_patches(make_memory_db()), \
         patch('scraper.scraper_manager.load_scraper_settings', return_value={}), \
         patch('scraper.scraper_manager.get_match_settings', return_value={'mode': 'off'}):
        job = bulk_scrape.BulkScrapeJob()
        job.game_ids, job.running = list(GAMES), True
        thread = threading.Thread(target=job._run_scrape, daemon=True)
        yield job, services, thread
        services.finish(*GAMES)
        job.cancel()
        thread.join(10)
        assert not thread.is_alive()


def test_three_games_are_scraped_at_once_and_never_more(run):
    job, services, thread = run
    thread.start()
    services.wait_begun(bulk_scrape.GAMES_AT_ONCE)
    assert services.begun and set(services.begun) == {1, 2, 3}
    services.finish(*GAMES)
    thread.join(10)
    assert services.most == bulk_scrape.GAMES_AT_ONCE == 3
    assert sorted(services.begun) == GAMES
    assert (job.success_count, job.completed, job.running) == (8, True, False)


def test_a_run_ends_only_when_its_last_game_has(run):
    job, services, thread = run
    thread.start()
    services.finish(*[g for g in GAMES if g != 2])
    services.wait_begun(len(GAMES))
    thread.join(0.3)
    assert thread.is_alive() and not job.completed
    services.finish(2)
    thread.join(10)
    assert job.completed and job.success_count == 8


def test_cancel_starts_no_more_games_and_keeps_the_place(run):
    """The games not counted are the end of the list, as a hand-off expects."""
    job, services, thread = run
    thread.start()
    services.wait_begun(3)
    job.cancel()
    services.finish(*GAMES)
    thread.join(10)
    assert sorted(services.begun) == [1, 2, 3]
    assert job.success_count == 3


def test_a_paused_run_begins_no_game_that_was_waiting(run):
    job, services, thread = run
    thread.start()
    services.wait_begun(3)
    job.pause()
    services.finish(1, 2, 3)
    thread.join(0.5)
    assert sorted(services.begun) == [1, 2, 3]
    job.resume()
    services.wait_begun(4)


def test_a_broken_game_counts_as_failed_and_the_rest_go_on(run):
    job, services, thread = run
    services.fails = {2, 5}
    services.finish(*GAMES)
    thread.start()
    thread.join(10)
    assert (job.success_count, job.failed_count) == (6, 2)


def test_a_run_resumes_from_the_first_game_not_ended():
    under_way = bulk_scrape._GamesUnderWay(done=10, success=7, failed=2, skipped=1)
    start = {'current': 10, 'success': 7, 'failed': 2, 'skipped': 1}
    assert under_way.resume_point() == start
    under_way.ended(11, 'success_count')
    under_way.ended(12, None)
    assert under_way.resume_point() == start           # game 10 is still under way
    under_way.ended(10, 'failed_count')
    assert under_way.resume_point() == {'current': 13, 'success': 8, 'failed': 3, 'skipped': 1}


def test_the_timing_line_reaches_the_scraping_log():
    """PASS-59-129's line was written to a logger no category collected."""
    from log_manager import CATEGORY_LOGGERS
    from services import apply_progress
    assert apply_progress.logger.name in CATEGORY_LOGGERS['scraping']
