"""PASS-59-782: background tool jobs say when a service is missing or down."""
import sqlite3
from unittest.mock import patch

import pytest

from scraper.base_scraper import SourceDown


# --- Backfill Alternate Titles --------------------------------------------

def _backfill_db(tmp_path, games):
    path = tmp_path / 'roms.db'
    conn = sqlite3.connect(path)
    conn.executescript("""
        CREATE TABLE systems (id INTEGER PRIMARY KEY, name TEXT, folder TEXT);
        CREATE TABLE games (id INTEGER PRIMARY KEY, title TEXT, system_id INTEGER,
                            rom_path TEXT, scraped INTEGER, alternate_titles TEXT,
                            igdb_id TEXT, screenscraper_id TEXT);
        INSERT INTO systems VALUES (1, 'SNES', 'snes');
    """)
    for n in range(games):
        conn.execute("INSERT INTO games VALUES (?, ?, 1, ?, 1, NULL, NULL, NULL)",
                     (n + 1, f'Game {n}', f'/roms/snes/g{n}.sfc'))
    conn.commit()
    conn.close()

    def connect():
        c = sqlite3.connect(path)
        c.row_factory = sqlite3.Row
        return c
    return connect


def _run_backfill(tmp_path, games, search):
    from services.jobs import alt_titles_backfill as backfill
    from services.jobs import base
    job = backfill.AltTitlesBackfillJob()
    results = []
    connect = _backfill_db(tmp_path, games)
    with patch.object(backfill, '_get_conn', side_effect=connect), \
         patch.object(base, '_get_conn', side_effect=connect), \
         patch.object(base, 'persist_job_start', return_value='p1'), \
         patch.object(base, 'persist_job_progress', return_value=None), \
         patch.object(base, 'persist_job_complete',
                      side_effect=lambda *a, **k: results.append((a, k))), \
         patch.object(base, 'release_singleton_fd'), \
         patch.object(backfill, 'configured_sources', return_value=['igdb']), \
         patch('scraper.scraper_manager.scraper_manager.search_games', side_effect=search):
        job.running = True
        job._worker(True)
    return job, results


def test_backfill_with_no_key_is_refused(monkeypatch):
    from services.jobs import alt_titles_backfill as backfill
    monkeypatch.setattr(backfill, 'configured_sources', lambda: [])
    assert backfill.AltTitlesBackfillJob().start() == {'success': False, 'error': 'no_source'}


def test_backfill_route_says_which_key_is_missing(admin_test_client, monkeypatch):
    from services.jobs import alt_titles_backfill as backfill
    monkeypatch.setattr(backfill, 'configured_sources', lambda: [])
    client, csrf = admin_test_client()
    resp = client.post('/api/maintenance/alt-titles-backfill/start', json={},
                       headers={'X-CSRF-Token': csrf})
    assert resp.status_code == 400
    assert 'IGDB' in resp.get_json()['error']


def test_backfill_stops_only_when_every_asked_source_is_stopped(tmp_path):
    from services.jobs import alt_titles_backfill as backfill
    asked = []
    with patch.object(backfill.service_limits, 'stopped', side_effect=lambda _s: len(asked) >= 3):
        job, results = _run_backfill(tmp_path, 40, lambda *a, **k: asked.append(a) or [])
    assert len(asked) == 3
    status = job.get_status()
    assert status['completed'] and 'both stopped' in status['error']
    (_args, kwargs), = results
    assert kwargs['status'] == 'failed' and kwargs['error']


def test_backfill_does_not_stop_on_empty_results(tmp_path):
    asked = []
    with patch('scraper.service_limits.stopped', return_value=False):
        job, results = _run_backfill(tmp_path, 40, lambda *a, **k: asked.append(a) or [])
    assert len(asked) == 40
    assert job.get_status()['error'] is None
    assert results[0][1]['status'] == 'completed'


def test_backfill_keeps_going_once_a_source_has_answered(tmp_path):
    answers = iter([[{'source': 'igdb', 'id': 1, 'score': 50}]] + [[]] * 39)
    asked = []
    job, results = _run_backfill(tmp_path, 40, lambda *a, **k: asked.append(a) or next(answers))
    assert len(asked) == 40
    assert job.get_status()['error'] is None
    assert results[0][1]['status'] == 'completed'


# --- Fix Box and Manual Regions -------------------------------------------

def _ss_games(count):
    return [{'id': n, 'title': f'G{n}', 'screenscraper_id': n, 'system_folder': 'snes'}
            for n in range(1, count + 1)]


def _run_repair(monkeypatch, lookup):
    from services.jobs import ss_region_repair as mod
    asked = []

    def ask(*a, **k):
        asked.append(a[0])
        return lookup(*a, **k)

    job = mod.SsRegionRepairJob()
    monkeypatch.setattr(mod, 'get_game_by_id', ask)
    monkeypatch.setattr(mod, 'get_system_id', lambda _f: 5)
    monkeypatch.setattr(job, '_candidates', lambda: _ss_games(10))
    monkeypatch.setattr(mod, 'persist_job_start', lambda *a, **k: None)
    job.recorded = []
    monkeypatch.setattr(mod, 'persist_job_complete',
                        lambda *a, **k: job.recorded.append(k))
    monkeypatch.setattr(mod, 'release_singleton_fd', lambda *_: None)
    job.running = True
    job._worker({'screenscraper_username': 'u', 'screenscraper_password': 'p'})
    return job, asked


def test_region_fix_stops_after_three_games_in_a_row_get_no_answer(monkeypatch):
    def down(*_a, **_k):
        raise SourceDown('down')
    job, asked = _run_repair(monkeypatch, down)
    assert asked == [1, 2, 3]
    status = job.get_status()
    assert status['service_down'] is True
    assert 'not answering' in status['error']
    assert status['failed'] == 3 and status['no_match'] == 0
    assert job.recorded[0]['status'] == 'failed' and 'not answering' in job.recorded[0]['error']


def test_region_fix_asks_for_the_outage_error_and_keeps_going_when_one_game_is_missing(monkeypatch):
    seen = {}

    def lookup(*_a, **k):
        seen.update(k)
        return None
    job, asked = _run_repair(monkeypatch, lookup)
    assert seen['raise_on_outage'] is True
    assert len(asked) == 10 and job.get_status()['error'] is None
    assert job.recorded[0]['status'] == 'completed'


@pytest.mark.parametrize('action,words', [('pause', 'not running'), ('resume', 'not paused'),
                                          ('cancel', 'not running')])
def test_region_fix_refusals_are_sentences(admin_test_client, action, words):
    client, csrf = admin_test_client()
    resp = client.post(f'/api/maintenance/ss-region-repair/{action}', json={},
                       headers={'X-CSRF-Token': csrf})
    assert resp.status_code == 409
    error = resp.get_json()['error']
    assert words in error and '_' not in error


def test_idle_line_reads_the_account_state(admin_test_client, monkeypatch):
    from services.jobs import ss_region_repair as mod
    client, _csrf = admin_test_client()
    monkeypatch.setattr(mod, 'has_account', lambda: True)
    page = client.get('/tools/box-regions').get_data(as_text=True)
    assert 'ScreenScraper account found' in page and 'Needs a ScreenScraper account' not in page
    monkeypatch.setattr(mod, 'has_account', lambda: False)
    page = client.get('/tools/box-regions').get_data(as_text=True)
    assert 'Needs a ScreenScraper account' in page
    hub = client.get('/tools/').get_data(as_text=True)
    assert 'Needs a ScreenScraper account' in hub


def test_get_game_by_id_raises_on_outage_only_when_asked(monkeypatch):
    from scraper import scrape_screenscraper as ss
    monkeypatch.setattr(ss, '_request_with_dev_fallback', lambda *a, **k: None)
    assert ss.get_game_by_id(1, 'u', 'p') is None
    with pytest.raises(SourceDown):
        ss.get_game_by_id(1, 'u', 'p', raise_on_outage=True)

