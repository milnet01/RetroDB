"""PASS-59-388 (RA sync and queue) and PASS-59-586 (bulk AI Fill) fixes.

No network call is made: RA replies and AI answers are built by hand.
"""
import json
import threading
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from tests.test_pass59_trophy_dataloss import ra_db  # noqa: F401 — fixture
from tests.test_pass59_118_trophies import own_ra_account  # noqa: F401 — fixture
from tests.test_pass59_268_ra_queue import (  # noqa: F401 — fixtures and helpers
    jobs, _busy, _idle, _queued_rows, SYSTEM_ID)
from tests.test_ai_fill_bulk import db, _fresh_rate_limit, _game, _row, _run  # noqa: F401


# --- RA sync ---------------------------------------------------------------

def _run_ra_sync(monkeypatch, sys_id, get):
    import requests
    import scraper.scraper_manager as scraper_manager
    import services.jobs.ra_sync as ra_sync
    monkeypatch.setattr(scraper_manager, 'get_api_key',
                        lambda key, env: {'ra_apikey': 'k', 'ra_username': 'u'}[key])
    monkeypatch.setattr(requests.Session, 'get', get)
    # Old code called requests.get: give it the same reply (no network).
    monkeypatch.setattr(requests, 'get', lambda url, params=None, **k: get(None, url, params, **k))
    monkeypatch.setattr(ra_sync, 'shutdown_requested', SimpleNamespace(wait=lambda s: None),
                        raising=False)
    job = ra_sync.RASyncJob()
    job.system_id, job._user_id, job.running = sys_id, 1, True
    job._run_sync()
    return job


def _progress(conn, gid):
    return tuple(conn.execute(
        "SELECT earned_achievements, total_achievements FROM game_achievement_progress "
        "WHERE game_id = ? AND user_id = 1", (gid,)).fetchone())


def test_ra_200_without_counts_keeps_stored_progress(own_ra_account, monkeypatch):  # noqa: F811
    conn, sys_id, ids = own_ra_account
    conn.execute("UPDATE game_achievement_progress SET earned_achievements = 5, "
                 "total_achievements = 10 WHERE game_id = ? AND user_id = 1", (ids['ra'],))
    conn.commit()
    job = _run_ra_sync(monkeypatch, sys_id, lambda self, url, params=None, **k:
                       SimpleNamespace(status_code=200, json=lambda: {'Error': 'busy'}))
    assert _progress(conn, ids['ra']) == (5, 10)
    assert (job.success_count, job.failed_count) == (0, 2)


def test_ra_sync_skips_bonus_discs_and_reuses_one_session(own_ra_account, monkeypatch):  # noqa: F811
    conn, sys_id, ids = own_ra_account
    extra = conn.execute(
        "INSERT INTO games (system_id, title, rom_path, ra_game_id) "
        "VALUES (?, 'Third', '/roms/third.sfc', 753)", (sys_id,)).lastrowid
    conn.execute("UPDATE games SET is_bonus_disc = 1 WHERE id = ?", (ids['steam'],))
    conn.commit()
    asked, sessions = [], set()

    def get(self, url, params=None, **k):
        asked.append(params['g'])
        sessions.add(id(self))
        return SimpleNamespace(status_code=200, json=lambda: {
            'NumAchievements': 1, 'NumAwardedToUser': 0, 'Achievements': {}})

    try:
        _run_ra_sync(monkeypatch, sys_id, get)
    finally:
        conn.execute("DELETE FROM game_achievement_progress WHERE game_id = ?", (extra,))
        conn.execute("DELETE FROM games WHERE id = ?", (extra,))
        conn.commit()
    assert sorted(int(g) for g in asked) == [751, 753]
    assert len(sessions) == 1


# --- RA queue --------------------------------------------------------------

def test_submit_starts_once_then_queues(jobs, monkeypatch):  # noqa: F811
    from services import jobs as jobs_pkg
    from services.jobs import ra_queue
    state, started = jobs

    def start(*args, **kwargs):
        started.append(('refresh', args, kwargs))
        state['refresh'] = _busy()
        return {'success': True, 'job_id': 'r'}

    monkeypatch.setattr(jobs_pkg.ra_refresh_job, 'start', start)
    first = ra_queue.submit('refresh', SYSTEM_ID, 'SNES 268')
    second = ra_queue.submit('refresh', None, 'All Systems')
    assert first['result']['success'] and len(started) == 1
    assert second['queued']['position'] == 1


def test_a_new_request_does_not_jump_a_waiting_one(jobs, monkeypatch):  # noqa: F811
    from services.jobs import ra_queue
    state, started = jobs
    monkeypatch.setattr(ra_queue, 'start_next', lambda: None)  # the watcher stays idle
    state['sync'] = _busy()
    ra_queue.add('sync', SYSTEM_ID, 'SNES 268', user_id=1)
    state['sync'] = _idle()  # idle, but an entry still waits
    outcome = ra_queue.submit('refresh', None, 'All Systems')
    assert 'queued' in outcome and started == []
    assert [i['kind'] for i in ra_queue.items()] == ['sync', 'refresh']


def test_cancel_route_says_so_when_the_job_already_started(jobs, admin_test_client, monkeypatch):  # noqa: F811
    from services.jobs import ra_queue
    state, _started = jobs
    monkeypatch.setattr(ra_queue, 'start_next', lambda: None)
    state['sync'] = _busy()
    item = ra_queue.add('refresh', None, 'All Systems')
    monkeypatch.setattr(ra_queue, 'cancel', lambda item_id: False)  # it started meanwhile
    client, csrf = admin_test_client()
    reply = client.post(f'/api/ra-queue/{item["id"]}/cancel', headers={'X-CSRF-Token': csrf})
    assert reply.status_code == 404


def test_queue_add_writes_its_row_outside_the_lock(jobs, monkeypatch):  # noqa: F811
    import sys
    from services.jobs import ra_queue
    state, _started = jobs
    q_mod = sys.modules['services.jobs.ra_queue']
    monkeypatch.setattr(ra_queue, 'start_next', lambda: None)
    state['sync'] = _busy()
    held = []
    real = q_mod.persist_job_queued

    def persist(*a, **k):
        held.append(ra_queue._lock.locked())
        return real(*a, **k)

    monkeypatch.setattr(q_mod, 'persist_job_queued', persist)
    ra_queue.add('refresh', None, 'All Systems')
    assert held == [False]


def test_system_sync_route_does_not_jump_a_waiting_job(jobs, admin_test_client, monkeypatch):  # noqa: F811
    import os
    import sqlite3
    from services.jobs import ra_queue
    state, started = jobs
    monkeypatch.setattr(ra_queue, 'start_next', lambda: None)  # the watcher stays idle
    conn = sqlite3.connect(os.environ['RETRODB_DB_PATH'])
    gid = conn.execute("INSERT INTO games (system_id, title, rom_path, ra_game_id) "
                       "VALUES (?, 'Queue Jump', '/roms/qj.sfc', 9901)", (SYSTEM_ID,)).lastrowid
    conn.commit()
    try:
        state['refresh'] = _busy()
        ra_queue.add('refresh', None, 'All Systems')
        state['refresh'] = _idle()  # idle, but the refresh still waits
        client, csrf = admin_test_client()
        reply = client.post(f'/api/achievements/sync-system/{SYSTEM_ID}',
                            headers={'X-CSRF-Token': csrf}).get_json()
    finally:
        conn.execute("DELETE FROM games WHERE id = ?", (gid,))
        conn.commit()
        conn.close()
    assert reply.get('queued') is True and started == []
    assert [i['kind'] for i in ra_queue.items()] == ['refresh', 'sync']


# --- Bulk AI Fill ----------------------------------------------------------

def test_status_names_the_count_success_count(db):  # noqa: F811
    from services.jobs.ai_fill_bulk import AiFillBulkJob
    status = AiFillBulkJob().get_status()
    assert status['success_count'] == 0 and 'success' not in status


def test_status_reply_stays_a_success_with_nothing_filled(db, admin_test_client):  # noqa: F811
    client, _csrf = admin_test_client()
    body = client.get('/api/ai-fill-bulk/status').get_json()
    assert body['success'] is True and body['success_count'] == 0


def test_an_answer_with_nothing_new_is_recorded_and_not_asked_again(db, monkeypatch):  # noqa: F811
    gid = _game(db, 'Nothing New')
    status = _run(monkeypatch, db.sids[0], lambda t: {'units_sold': '0'})
    assert (status['skipped'], status['success_count'], status['total']) == (1, 0, 1)
    history = json.loads(_row(db, gid)['scrape_history'])
    assert history[-1]['scrape_mode'] == 'ai_fill' and history[-1]['fields_filled'] == []
    assert _run(monkeypatch, db.sids[0], lambda t: {'units_sold': '1'})['total'] == 0


def _entry(when):
    return json.dumps([{'scrape_mode': 'ai_fill', 'timestamp': when.isoformat()}])


def test_include_done_resume_skips_games_done_in_this_run(db):  # noqa: F811
    from services.jobs.ai_fill_bulk import games_to_fill
    start = datetime.now(timezone.utc)
    this_run = _game(db, 'This run', scrape_history=_entry(start + timedelta(minutes=1)))
    earlier = _game(db, 'Earlier', scrape_history=_entry(start - timedelta(days=3)))
    never = _game(db, 'Never')
    plain = {g['id'] for g in games_to_fill(db.conn, db.sids[0], None, True)}
    assert {this_run, earlier, never} <= plain
    resumed = {g['id'] for g in games_to_fill(db.conn, db.sids[0], None, True, start.isoformat())}
    assert resumed == {earlier, never}


def test_resume_passes_the_original_start_time(db, monkeypatch):  # noqa: F811
    from services.jobs.ai_fill_bulk import AiFillBulkJob
    job = AiFillBulkJob()
    seen = {}
    monkeypatch.setattr(job, 'start', lambda *a, **k: seen.update(k) or {'success': True})
    assert job.resume_from_params({'system_id': None, 'include_done': True,
                                   'started_at': '2026-12-12T01:00:00+00:00'})
    assert seen['since'] == '2026-12-12T01:00:00+00:00'
