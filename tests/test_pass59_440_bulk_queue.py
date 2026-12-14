"""PASS-59-440: bulk-scrape queue hand-offs stay correct and never freeze the page."""
import threading
import time
from unittest.mock import patch

import pytest

from services.jobs.bulk_scrape import BulkScrapeJob
from tests._bulk_scrape_fixtures import (
    bulk_scrape_persistence_patches, make_memory_db,
)


@pytest.fixture
def bulk():
    jobs = []
    with bulk_scrape_persistence_patches(make_memory_db()) as mod:
        yield mod, jobs
    for job in jobs:
        with job._lock:
            job._queue.clear()
            job.cancelled = True
        if job._thread is not None:
            job._thread.join(5)
        job.join_hand_off(5)


def _idle_worker(job):
    """Stands in for _run_scrape: does nothing, ends without a hand-off."""


def _worker_until_cancelled(job):
    while True:
        with job._lock:
            if job.cancelled:
                return
        threading.Event().wait(0.02)


def test_a_scrape_started_as_the_last_one_ends_is_queued(bulk):
    """A03#3: between a job ending and the queue hand-off, start() saw
    running False, reset the job and took over the hand-off's place."""
    _mod, jobs = bulk
    with patch.object(BulkScrapeJob, '_run_scrape', _idle_worker):
        job = BulkScrapeJob()
        jobs.append(job)
        job.start([100], system_id=1)
        with job._lock:          # the worker's end, before _finish_worker runs
            job.completed, job.running = True, False
        reply = job.start([100], system_id=1)
        assert reply['success'] and reply['queued'], reply
        assert job._start_next_queued()
        assert job.running and not job.completed


def _lock_free_during(job, name):
    """A stand-in for a database write that records whether the job lock
    was held while it ran."""
    held = []

    def write(*_a, **_k):
        free = job._lock.acquire(blocking=False)
        if free:
            job._lock.release()
        held.append((name, not free))
    return write, held


@pytest.mark.parametrize('action', ['cancel_queued', 'cancel_all_queued', 'start_next'])
def test_queue_rows_are_removed_outside_the_job_lock(bulk, action):
    """A03#7 / PF02#11: the write retries while the database is busy, and
    under the lock it froze status polls and the worker."""
    mod, jobs = bulk
    with patch.object(BulkScrapeJob, '_run_scrape', _idle_worker):
        job = BulkScrapeJob()
        jobs.append(job)
        job.start([100], system_id=1)
        job.start([200], system_id=2)
        queued = job._queue[0]['job_id']
        write, held = _lock_free_during(job, action)
        with patch.object(mod, 'remove_queued_job', side_effect=write):
            if action == 'cancel_queued':
                assert job.cancel_queued(queued)['success']
            elif action == 'cancel_all_queued':
                assert job.cancel_all_queued()['cancelled_count'] == 1
            else:
                with job._lock:
                    job.completed, job.running = True, False
                assert job._start_next_queued()
    assert held == [(action, False)]


def test_swap_replies_before_the_old_worker_finishes_its_game(bulk):
    """PF02#9: the swap waited up to 60 s for the old worker in the request."""
    _mod, jobs = bulk
    let_go = threading.Event()

    def slow_worker(job):
        _worker_until_cancelled(job)
        let_go.wait(10)          # still finishing its game

    with patch.object(BulkScrapeJob, '_run_scrape', slow_worker):
        job = BulkScrapeJob()
        jobs.append(job)
        job.start([100], system_id=1)
        job.start([200], system_id=2)
        promoted = job._queue[0]['job_id']
        replies = []
        t = threading.Thread(target=lambda: replies.append(job.swap_with_running(promoted)))
        t.start()
        t.join(1.0)
        try:
            assert replies and replies[0]['success'], 'the swap waited for the old worker'
        finally:
            let_go.set()
            t.join(5)
        job.join_hand_off(5)
        assert job.game_ids == [200]


def test_the_next_worker_is_known_before_its_queue_row_is_removed(bulk):
    """Review of PASS-59-440: the queue row is removed outside the lock, and
    a swap in that moment waited for the worker that had just ended, not the
    new one, which then ran beside the swapped-in job."""
    mod, jobs = bulk
    seen = []
    with patch.object(BulkScrapeJob, '_run_scrape', _idle_worker):
        job = BulkScrapeJob()
        jobs.append(job)
        job.start([100], system_id=1)
        ended = job._thread
        job.start([200], system_id=2)
        with job._lock:
            job.completed, job.running = True, False
        with patch.object(mod, 'remove_queued_job',
                          side_effect=lambda *_a: seen.append(job._thread is ended)):
            assert job._start_next_queued()
    assert seen == [False]


def test_a_resume_as_the_last_scrape_ends_is_queued(bulk):
    """Review of PASS-59-440: resume_from_params had the same gap as start()."""
    _mod, jobs = bulk
    with patch.object(BulkScrapeJob, '_run_scrape', _idle_worker):
        job = BulkScrapeJob()
        jobs.append(job)
        job.start([100], system_id=1)
        with job._lock:
            job.completed, job.running = True, False
        assert job.resume_from_params({'system_id': 2, 'game_ids': [200, 201]},
                                      {'current': 1, 'success': 1})
        assert [q['game_ids'] for q in job._queue] == [[201]]


@pytest.mark.parametrize('action', ['swap', 'demote'])
def test_the_game_in_flight_is_not_run_again_after_a_swap(bulk, action):
    """A03#8: the displaced job took game_ids[current_index:], and
    current_index is the game in progress, which the old worker finishes."""
    _mod, jobs = bulk

    def worker(job):
        with job._lock:
            job.current_index, job.success_count = 1, 1   # 100 done, 101 under way
        _worker_until_cancelled(job)
        with job._lock:
            job.success_count += 1                         # 101 finishes

    with patch.object(BulkScrapeJob, '_run_scrape', worker):
        job = BulkScrapeJob()
        jobs.append(job)
        job.start([100, 101, 102], system_id=1)
        while True:
            with job._lock:
                if job.current_index == 1:
                    break
            time.sleep(0.01)
        job.start([200], system_id=2)
        promoted = job._queue[0]['job_id']
        reply = job.swap_with_running(promoted) if action == 'swap' else job.demote_running()
        assert reply['success']
        job.join_hand_off(5)
        displaced = job._queue[0]
        assert displaced['game_ids'] == [102]
        assert displaced['partial_progress']['completed'] == 2
