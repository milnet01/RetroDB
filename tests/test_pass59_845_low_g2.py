"""PASS-59-845, review batch G2: settings, logs, emulator files, the updater,
migration 007 and backup leftovers."""
import hashlib
import importlib.util
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import pytest

import config
import log_manager
import settings_manager
import updater_apply
from services import updater

ROOT = Path(__file__).resolve().parent.parent


# ---- settings routes ---------------------------------------------------------

def _post(client, csrf, url, **kw):
    return client.post(url, headers={'X-CSRF-Token': csrf}, **kw)


def test_reset_applies_live_and_asks_for_a_restart_for_a_changed_port(
        admin_test_client, monkeypatch):
    import app as app_module
    client, csrf = admin_test_client()
    state = {'setup_completed': True, 'server_port': 5999,
             'rpcs3_trophy_path': '/old/trophies'}
    monkeypatch.setattr(settings_manager, 'load_settings', lambda: dict(state))
    monkeypatch.setattr(settings_manager, 'save_settings',
                        lambda s: state.clear() or state.update(s) or True)
    monkeypatch.setitem(app_module.app.config, 'RPCS3_TROPHY_PATH', '/old/trophies')

    body = _post(client, csrf, '/api/settings/reset').get_json()

    assert body['restart_required'] is True
    assert app_module.app.config['RPCS3_TROPHY_PATH'] != '/old/trophies'


@pytest.mark.parametrize('url', [
    '/api/settings/browse-paths', '/api/normalize/apply',
    '/api/normalize/spellings', '/api/normalize/companies'])
def test_a_json_list_body_is_not_a_server_error(admin_test_client, url):
    client, csrf = admin_test_client()
    resp = _post(client, csrf, url, json=[1])
    assert resp.status_code < 500, resp.get_json()


def test_restore_is_refused_when_the_job_table_cannot_be_read(
        admin_test_client, monkeypatch, tmp_path):
    import routes.settings as rs
    client, csrf = admin_test_client()
    backup = tmp_path / 'roms_backup_x.db'
    backup.write_bytes(b'not a database')
    monkeypatch.setattr(rs, 'backups_dir', lambda: str(tmp_path))

    def locked():
        raise sqlite3.OperationalError('database is locked')
    monkeypatch.setattr(rs, 'get_db', locked)

    resp = _post(client, csrf, '/api/restore/roms_backup_x.db')

    assert resp.status_code == 500


# ---- logs --------------------------------------------------------------------

def test_a_broken_link_does_not_break_the_log_list(monkeypatch, tmp_path):
    monkeypatch.setattr(log_manager, 'LOGS_DIR', str(tmp_path))
    (tmp_path / 'scraping_2026-01-01.log').write_text('x')
    os.symlink(tmp_path / 'gone', tmp_path / 'rom_tools_2026-01-01.log')

    names = [f['filename'] for f in log_manager.get_log_files()]

    assert names == ['scraping_2026-01-01.log']


def test_start_up_prunes_old_logs(monkeypatch):
    import app as app_module
    calls = []
    monkeypatch.setattr(app_module.installer_core, 'create_directories', lambda *a: None)
    monkeypatch.setattr(log_manager, 'setup_all_logging', lambda: None)
    monkeypatch.setattr(log_manager, 'clear_old_logs', lambda *a: calls.append(a) or 0)

    app_module._prepare_folders(True)

    assert calls == [()]


# ---- emulator settings files -------------------------------------------------

@pytest.mark.parametrize('spec, before, after', [
    ({'section': 'EmuCore', 'key': 'Scale'},
     b'[EmuCore]\r\nScale = 1\r\nOther = 2\r\n',
     b'[EmuCore]\r\nScale = 3\r\nOther = 2\r\n'),
    ({'path': ['Video', 'Scale']},
     b'Video:\r\n  Aspect: 16:9\r\n',
     b'Video:\r\n  Aspect: 16:9\r\n  Scale: 3\r\n'),
])
def test_a_windows_style_file_keeps_its_line_endings(tmp_path, spec, before, after):
    from services import standalone_settings as ss
    path = tmp_path / 'emu.cfg'
    path.write_bytes(before)

    ss.write_lines(path, ss.write_value(ss._read_lines(path), spec, '3'))

    assert path.read_bytes() == after


def test_a_new_repeated_key_block_keeps_crlf():
    from services import standalone_settings as ss
    lines = ss.write_values(['[A]\r\n', 'x = 1'], 'Cheats', 'Enable', ['One'])
    assert ''.join(lines) == '[A]\r\nx = 1\r\n\r\n[Cheats]\r\nEnable = One\r\n'


# ---- setup, scraper settings -------------------------------------------------

@pytest.fixture
def setup_save(monkeypatch, tmp_path):
    import app as app_module
    from scraper import scraper_manager
    path = tmp_path / 'scraper_settings.json'
    monkeypatch.setattr(config, 'SCRAPER_SETTINGS_FILE', str(path))
    monkeypatch.setattr(scraper_manager, 'SCRAPER_SETTINGS_FILE', str(path))
    monkeypatch.setattr(settings_manager, 'load_settings', dict)
    monkeypatch.setattr(settings_manager, 'save_settings', lambda s: True)
    scraper_manager.invalidate_scraper_settings_cache()
    yield app_module._save_setup_settings, path, scraper_manager
    scraper_manager.invalidate_scraper_settings_cache()


def test_setup_keeps_an_unreadable_scraper_file(setup_save):
    save, path, _sm = setup_save
    path.write_text('{"api_keys": {"rawg": "kept"')

    assert save({'igdb_client_id': 'new'}, {})

    kept = list(path.parent.glob('scraper_settings.json.corrupt-*'))
    assert [p.read_text() for p in kept] == ['{"api_keys": {"rawg": "kept"']
    assert json.loads(path.read_text())['api_keys'] == {'igdb_client_id': 'new'}


def test_setup_save_drops_the_scraper_settings_cache(setup_save):
    save, path, sm = setup_save
    path.write_text('{}')
    assert sm.load_scraper_settings().get('api_keys', {}) == {}

    save({'rawg_key': 'fresh'}, {})

    assert sm.load_scraper_settings()['api_keys'] == {'rawg': 'fresh'}


def test_an_older_config_without_the_scraper_path_still_works(monkeypatch, tmp_path):
    from services.jobs import platform_sync
    monkeypatch.delattr(config, 'SCRAPER_SETTINGS_FILE')
    monkeypatch.setattr(config, 'BASE_DIR', str(tmp_path))

    assert platform_sync._shared_steam_credentials() == ('', '')


def test_an_empty_db_path_variable_means_the_default():
    env = {**os.environ, 'RETRODB_DB_PATH': ''}
    code = ('import runpy; print(runpy.run_path("config.example.py")["DB_PATH"])')
    out = subprocess.run([sys.executable, '-c', code], cwd=ROOT, env=env,
                         capture_output=True, text=True, check=True).stdout
    assert out.strip().endswith(os.path.join('database', 'roms.db'))


def test_a_minimum_match_score_of_zero_is_used(monkeypatch):
    from scraper import scraper_manager
    monkeypatch.setattr(scraper_manager, 'load_scraper_settings',
                        lambda: {'minimum_match_score': 0})
    assert scraper_manager.get_match_settings()['min_score'] == 0


