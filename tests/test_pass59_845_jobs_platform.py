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
