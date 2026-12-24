"""PASS-59-845, jobs and platform syncs: medium findings of the December review.

No network call is made: every service reply is built by hand.
"""
import sqlite3
import time
from types import SimpleNamespace

import pytest

import config


def _conn():
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


@pytest.fixture
def library():
    """Add games under throwaway systems; everything is removed afterwards."""
    conn = _conn()
    systems, games = [], []

    def add(folder, title, **columns):
        name = f'845 {folder} {title}'
        system_id = conn.execute("INSERT INTO systems (name, folder) VALUES (?, ?)",
                                 (name, folder)).lastrowid
        systems.append(system_id)
        row = {'system_id': system_id, 'title': title, 'rom_path': f'/roms845/{title}', **columns}
        game_id = conn.execute(
            f"INSERT INTO games ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})",
            list(row.values())).lastrowid
        games.append(game_id)
        conn.commit()
        return game_id

    yield add
    conn.executemany("DELETE FROM games WHERE id = ?", [(i,) for i in games])
    conn.executemany("DELETE FROM systems WHERE id = ?", [(i,) for i in systems])
    conn.commit()
    conn.close()


@pytest.mark.parametrize('game_ids', [5, 'abc', [1, '2'], [True], {'1': 2}])
def test_bulk_scrape_start_takes_only_a_list_of_game_ids(admin_test_client, monkeypatch, game_ids):
    import routes.bulk_scrape as mod
    started = []
    monkeypatch.setattr(mod.bulk_scrape_job, 'start',
                        lambda *a, **k: started.append(a) or {'success': True})
    client, csrf = admin_test_client()
    reply = client.post('/api/bulk-scrape-job/start', json={'game_ids': game_ids},
                        headers={'X-CSRF-Token': csrf})
    assert (reply.status_code, started) == (400, [])


@pytest.mark.parametrize('module_name,class_name,sibling', [
    ('image_resize', 'ImageResizeJob', 'webp_migrate_job'),
    ('webp_migrate', 'WebPMigrateJob', 'image_resize_job'),
])
def test_image_jobs_stay_apart_without_file_locks(monkeypatch, module_name, class_name, sibling):
    """Windows has no flock, so only the other job's own flag can say it runs."""
    import importlib
    from services import jobs
    module = importlib.import_module(f'services.jobs.{module_name}')
    monkeypatch.setattr(module, 'acquire_job_singleton_lock', lambda _name: 0)
    monkeypatch.setattr(module, 'job_lock_held', lambda _name: False)
    monkeypatch.setattr(getattr(jobs, sibling), 'running', True)
    job = getattr(module, class_name)()
    job._worker = lambda *_a: None
    from flask import Flask
    from flask_babel import Babel
    app = Flask(__name__)
    Babel(app)
    with app.test_request_context('/'):
        assert job.start()['success'] is False
    assert job.running is False


@pytest.mark.parametrize('module_name,class_name,other', [
    ('ra_sync', 'RASyncJob', 'ra_refresh'),
    ('ra_refresh', 'RARefreshJob', 'ra_sync'),
])
def test_an_ra_job_on_another_worker_makes_this_one_wait(module_name, class_name, other):
    import importlib
    from services.jobs.base import acquire_job_singleton_lock, release_job_singleton_lock
    module = importlib.import_module(f'services.jobs.{module_name}')
    job = getattr(module, class_name)()
    job._run_sync = job._run_refresh = lambda: None
    held = acquire_job_singleton_lock(other)  # the other worker process
    try:
        reply = job.start(1, system_name='SNES')
        assert (reply['success'], reply.get('code')) == (False, 'busy')
        params = {'system_id': 1, 'system_name': 'SNES', 'game_ids': [1, 2], 'user_id': 1}
        assert job.resume_from_params(params, progress={'current': 1}) is False
        assert job.running is False
    finally:
        release_job_singleton_lock(held)
    assert job.start(1, system_name='SNES')['success'] is True
    from services.jobs.base import release_singleton_fd
    release_singleton_fd(job)


@pytest.fixture
def sync_quiet(monkeypatch):
    """A sync job's run with no saved job rows and no pacing."""
    from services.jobs import platform_sync
    for name in ('persist_job_start', 'persist_job_progress', 'persist_job_complete'):
        monkeypatch.setattr(platform_sync, name, lambda *a, **k: None)
    monkeypatch.setattr(platform_sync, 'shutdown_requested',
                        SimpleNamespace(wait=lambda *_a: None, is_set=lambda: False))
    return platform_sync


def test_a_refused_steam_answer_is_a_failure_and_is_said(sync_quiet, library, monkeypatch):
    from scraper import scrape_steam
    game_id = library('steam', 'Refused Steam', steam_app_id='845001')
    monkeypatch.setattr(sync_quiet, '_get_steam_credentials', lambda **_k: ('key', 'id'))
    monkeypatch.setattr(sync_quiet, '_fill_from_steam_store', lambda game: None)
    monkeypatch.setattr(scrape_steam, 'get_owned_games', lambda *a: [])
    monkeypatch.setattr(scrape_steam, 'get_player_achievements', lambda *a, **k: None)
    job = sync_quiet.SteamSyncJob()
    job._user_id, job.running = 1, True
    job._resume_game_ids = [game_id]
    job._run_sync()
    assert (job.failed_count, job.skipped_count) == (1, 0)
    assert 'Could not get achievements from Steam' in (job.error_message or '')


def test_a_refused_xbox_answer_is_a_failure_and_is_said(sync_quiet, library, monkeypatch):
    from scraper import scrape_xbox
    game_id = library('xbox360', 'Refused Xbox', xbox_title_id='845002')
    monkeypatch.setattr(scrape_xbox, 'load_tokens',
                        lambda _user: {'api_key': 'key', 'xuid': '1'})
    monkeypatch.setattr(scrape_xbox, 'get_achievements', lambda *a, **k: None)
    monkeypatch.setattr(scrape_xbox, 'minutes_until_allowed', lambda _key: 0)
    job = sync_quiet.XboxSyncJob()
    job._user_id, job.running = 1, True
    job._resume_game_ids = [game_id]
    job._run_sync()
    assert (job.failed_count, job.skipped_count) == (1, 0)
    assert 'Could not get achievements from Xbox' in (job.error_message or '')


def test_one_failed_ra_console_list_does_not_fail_the_next(library, monkeypatch):
    from scraper import retroachievements, service_limits
    from services.jobs import ra_refresh
    snes = library('snes', 'RA Timeout')
    nes = library('nes', 'RA Next')
    asked = []

    def fetch(console_id):
        if service_limits.stopped(service_limits.RETROACHIEVEMENTS):
            return None
        asked.append(console_id)
        if len(asked) == 1:
            service_limits.stop(service_limits.RETROACHIEVEMENTS, 3,
                                service_limits.UNAVAILABLE)
            return None
        return [{'ID': 1}]

    service_limits.clear_stops()
    monkeypatch.setattr(retroachievements, 'fetch_ra_game_list', fetch)
    monkeypatch.setattr(ra_refresh, '_get_ra_credentials', lambda: ('user', 'key'))
    monkeypatch.setattr(ra_refresh, 'match_ra_game_for_file', lambda *a: (None, False))
    monkeypatch.setattr(ra_refresh, 'save_ra_link', lambda *a: 'none')
    for name in ('persist_job_start', 'persist_job_progress', 'persist_job_complete'):
        monkeypatch.setattr(ra_refresh, name, lambda *a, **k: None)
    job = ra_refresh.RARefreshJob()
    job.running = True
    job._resume_game_ids = [snes, nes]
    try:
        job._run_refresh()
    finally:
        service_limits.clear_stops()
    assert len(asked) == 2
    assert (job.failed_count, job.skipped_count) == (1, 1)


def test_a_ra_outage_is_not_waited_out_for_every_console(library, monkeypatch):
    """Two minutes for each of dozens of consoles would hold the queue for hours."""
    from scraper import retroachievements, service_limits
    from services.jobs import ra_refresh
    ids = [library(folder, f'RA Out {folder}') for folder in ('snes', 'nes', 'gba', 'n64', 'gb')]
    waits = []
    monkeypatch.setattr(ra_refresh.RARefreshJob, '_wait_out_ra_stop',
                        lambda self: waits.append(1) or True)
    monkeypatch.setattr(retroachievements, 'fetch_ra_game_list', lambda console_id: None)
    monkeypatch.setattr(ra_refresh, '_get_ra_credentials', lambda: ('user', 'key'))
    for name in ('persist_job_start', 'persist_job_progress', 'persist_job_complete'):
        monkeypatch.setattr(ra_refresh, name, lambda *a, **k: None)
    service_limits.clear_stops()
    job = ra_refresh.RARefreshJob()
    job.running = True
    job._resume_game_ids = ids
    job._run_refresh()
    assert job.failed_count == 5
    assert len(waits) == ra_refresh.OUTAGE_LISTS == 3
