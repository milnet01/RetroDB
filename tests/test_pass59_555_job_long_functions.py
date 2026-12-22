"""PASS-59-555: the museum job ends in one place; the PSN trophy list fetch is
its own step."""
import threading
from unittest.mock import patch

import pytest


def _run_museum(system_ids, provider):
    """Runs the museum worker; returns (job, every persist_job_complete call)."""
    import app  # noqa: F401 — builds the throwaway schema
    from scraper import scrape_ai
    from services.jobs import museum
    job = museum.MuseumGenerateJob()
    job.running = True
    done = []
    with patch.object(museum, 'persist_job_start', lambda *_a: 77), \
            patch.object(museum, 'persist_job_complete',
                         lambda _id, status='completed', error=None: done.append((status, error))), \
            patch.object(scrape_ai, 'get_active_provider', lambda: provider):
        job._worker(system_ids)
    return job, done


def test_a_run_with_no_systems_is_recorded_once():
    job, done = _run_museum([-1], None)
    assert done == [('completed', None)]
    assert job.completed and not job.running and job.error_message is None


@pytest.mark.parametrize('provider, message', [
    (None, 'No AI provider configured. Set up an AI provider in Settings.'),
    ({'provider': 'nobody', 'api_key': 'k', 'model': 'm'}, 'Unknown AI provider: nobody'),
])
def test_a_run_without_a_usable_provider_is_recorded_as_failed_once(provider, message):
    import app  # noqa: F401
    import sqlite3
    import os
    conn = sqlite3.connect(os.environ['RETRODB_DB_PATH'])
    conn.execute("INSERT OR IGNORE INTO systems (id, name, folder) VALUES (55501, 'SNES 555', 'snes')")
    conn.commit()
    try:
        job, done = _run_museum([55501], provider)
    finally:
        conn.execute("DELETE FROM systems WHERE id = 55501")
        conn.commit()
        conn.close()
    assert done == [('failed', message)]
    assert job.completed and not job.running and job.error_message == message


class _Title:
    def __init__(self, npwr):
        self.np_communication_id = npwr


class _Client:
    def __init__(self, titles):
        self._titles = titles

    def trophy_titles(self):
        return self._titles()


def test_trophy_titles_come_back_by_npwr_id():
    from services.jobs.psn_refresh import PSNRefreshJob
    a, b = _Title('NPWR1'), _Title('NPWR2')
    found = PSNRefreshJob()._fetch_trophy_titles(_Client(lambda: iter([a, b])), 5)
    assert found == {'NPWR1': a, 'NPWR2': b}


def test_a_trophy_fetch_error_is_raised():
    from services.jobs.psn_refresh import PSNRefreshJob

    def boom():
        raise ValueError('sony said no')

    with pytest.raises(ValueError, match='sony said no'):
        PSNRefreshJob()._fetch_trophy_titles(_Client(boom), 5)


def test_a_slow_trophy_fetch_times_out_with_the_count_so_far():
    from services.jobs.psn_refresh import PSNRefreshJob, TrophyListTimeout
    release = threading.Event()

    def slow():
        yield _Title('NPWR1')
        release.wait(5)

    try:
        with pytest.raises(TrophyListTimeout) as caught:
            PSNRefreshJob()._fetch_trophy_titles(_Client(slow), 0.2)
    finally:
        release.set()
    assert caught.value.fetched == 1
