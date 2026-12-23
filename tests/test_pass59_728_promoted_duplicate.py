"""PASS-59-728: a job being swapped in counts in the duplicate check.

Between the swap reply and the background take-up it is neither running nor
queued, so a second start() for its system and mode was accepted."""
import threading

import pytest

from services.jobs import bulk_scrape


class _Alive:
    """An old worker that stays in its current game until released."""

    def __init__(self):
        self.release = threading.Event()

    def is_alive(self):
        return not self.release.is_set()

    def join(self, timeout=None):
        self.release.wait(timeout)


@pytest.mark.parametrize('action', ['swap', 'demote'])
def test_the_promoted_job_cannot_be_queued_again(monkeypatch, action):
    for name in ('remove_queued_job',):
        monkeypatch.setattr(bulk_scrape, name, lambda *a, **k: None)
    monkeypatch.setattr(bulk_scrape, 'persist_job_queued', lambda *a, **k: None)
    job = bulk_scrape.BulkScrapeJob()
    monkeypatch.setattr(job, '_get_system_name', lambda _sid: 'Sys')
    monkeypatch.setattr(job, '_new_worker', lambda: threading.Thread(target=lambda: None))
    old = _Alive()
    job.job_id, job.system_id, job.game_ids = 'a', 1, [None]
    job.running, job._thread = True, old
    job._queue.append({'job_id': 'b', 'game_ids': [None], 'system_id': 2,
                       'system_name': 'Sys', 'return_url': None,
                       'scrape_mode': 'fill_missing'})
    try:
        if action == 'swap':
            assert job.swap_with_running('b')['success']
        else:
            assert job.demote_running()['success']
        second = job.start([None], system_id=2)
        assert second['success'] is False, second
    finally:
        old.release.set()
        job.join_hand_off(10)
    assert job.job_id == 'b'
    assert job._promoted is None
