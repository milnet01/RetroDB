"""PASS-59-845: a queued scrape's saved row outlives the hand-off and recovery."""
import json
from types import SimpleNamespace

import pytest


def test_a_promoted_jobs_row_is_removed_after_its_worker_starts(monkeypatch):
    from services.jobs import bulk_scrape
    events = []
    monkeypatch.setattr(bulk_scrape, 'remove_queued_job', lambda _id: events.append('removed'))
    job = bulk_scrape.BulkScrapeJob()
    job._settle_displaced = lambda _d: False
    job._new_worker = lambda: SimpleNamespace(start=lambda: events.append('started'))
    job._finish_hand_off({'job_id': 'j', 'game_ids': [1], 'db_queue_id': 5}, {}, None)
    assert events == ['started', 'removed']


@pytest.fixture
def interrupted():
    import app  # noqa: F401 — builds the throwaway schema
    from services.jobs.base import _get_conn
    conn = _get_conn()
    conn.execute("DELETE FROM job_queue")
    conn.commit()

    def add(game_ids, current):
        when = f'2026-01-0{current + 1}'
        row = conn.execute(
            "INSERT INTO job_queue (job_type, status, params, progress, created_at, updated_at) "
            "VALUES ('bulk_scrape', 'interrupted', ?, ?, ?, ?)",
            (json.dumps({'system_id': 4, 'scrape_mode': 'fill_missing', 'game_ids': game_ids}),
             json.dumps({'current': current}), when, when)).lastrowid
        conn.commit()
        return row

    yield add
    conn.execute("DELETE FROM job_queue")
    conn.commit()
    conn.close()


def _offered():
    from services.jobs.base import get_recoverable_jobs
    return {j['id'] for j in get_recoverable_jobs()}


def test_two_selections_of_one_system_are_both_offered(interrupted):
    assert {interrupted([1, 2], 1), interrupted([3, 4], 0)} == _offered()


def test_a_list_inside_another_is_dismissed_for_the_larger(interrupted):
    whole = interrupted([1, 2, 3], 0)
    interrupted([None, 2, 3], 1)
    assert _offered() == {whole}
