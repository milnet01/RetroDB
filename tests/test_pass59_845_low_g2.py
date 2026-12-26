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


# ---- launcher ----------------------------------------------------------------

def _launcher():
    spec = importlib.util.spec_from_file_location(
        'retrodb_launcher_g2', ROOT / 'scripts' / 'retrodb_launcher.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_launcher_probes_the_bound_address(monkeypatch):
    launcher = _launcher()
    monkeypatch.setattr(launcher, 'resolve_server_port', lambda **kw: 5000)
    monkeypatch.setattr(launcher.config, 'SERVER_HOST', '192.0.2.7')
    assert launcher.server_url() == 'http://192.0.2.7:5000'


def test_the_launcher_probe_ignores_a_proxy():
    """A proxy in the environment answering 502 is not a running server."""
    env = {**os.environ, 'http_proxy': 'http://127.0.0.1:9', 'no_proxy': ''}
    code = (
        'import http.server, sys, threading\n'
        'sys.path.insert(0, "scripts")\n'
        'import retrodb_launcher as l\n'
        'class H(http.server.BaseHTTPRequestHandler):\n'
        '    def do_GET(s):\n'
        '        s.send_response(200); s.end_headers()\n'
        '    def log_message(s, *a): pass\n'
        'srv = http.server.HTTPServer(("127.0.0.1", 0), H)\n'
        'threading.Thread(target=srv.serve_forever, daemon=True).start()\n'
        'l.server_url = lambda: f"http://127.0.0.1:{srv.server_port}"\n'
        'proxy_hits = l.is_running()\n'
        'srv.shutdown(); srv.server_close()\n'
        'print(proxy_hits)\n')
    out = subprocess.run([sys.executable, '-c', code], cwd=ROOT, env=env,
                         capture_output=True, text=True, check=True).stdout
    assert out.strip() == 'True'


# ---- updater helper ----------------------------------------------------------

def test_an_unknown_plan_version_says_why(monkeypatch, tmp_path):
    monkeypatch.setattr(updater_apply, '_restart_old', lambda plan, log: None)
    plan = {'plan_version': 99, 'status_path': str(tmp_path / 'status.json'),
            'log_path': str(tmp_path / 'update.log')}

    assert updater_apply.apply(plan) == 2

    status = json.loads((tmp_path / 'status.json').read_text())
    assert status['result'] == 'failed'
    assert '99' in status['reason']


def test_the_rollback_reason_is_written_before_the_old_version_starts():
    source = (ROOT / 'updater_apply.py').read_text(encoding='utf-8')
    failure = source[source.index("log(f'rolling back: {reason}')"):]
    assert failure.index('write_rolled_back(') < failure.index('_restart_old(')


def test_a_new_config_keeps_every_user_key(tmp_path):
    example, old, out = (tmp_path / n for n in ('example.py', 'config.py', 'new.py'))
    example.write_text('RPCS3_TROPHY_PATH = ""\nAPP_VERSION = "2.0.0"\n')
    old.write_text('RPCS3_TROPHY_PATH = "/trophies"\n'
                   'SCREENSCRAPER_USERNAME = "someone"\n'
                   'SCREENSCRAPER_PASSWORD = "pw"\n')

    updater_apply.merged_config(str(example), str(old), str(out))

    values = {}
    exec(out.read_text(), values)
    assert values['RPCS3_TROPHY_PATH'] == '/trophies'
    assert values['SCREENSCRAPER_USERNAME'] == 'someone'
    assert values['SCREENSCRAPER_PASSWORD'] == 'pw'
    assert values['APP_VERSION'] == '2.0.0'


# ---- updater, server side ----------------------------------------------------

@pytest.fixture
def sandbox(monkeypatch, tmp_path):
    monkeypatch.setattr(updater, '_base', lambda: str(tmp_path))
    monkeypatch.setattr(updater, '_check_cache', None)
    (tmp_path / 'data').mkdir()
    return tmp_path


class _Resp:
    def __init__(self, payload=None, status=200, links=None):
        self.status_code, self.payload, self.links = status, payload, links or {}

    def json(self):
        return self.payload


def _rel(tag):
    return {'tag_name': tag, 'draft': False, 'prerelease': False, 'assets': []}


def test_a_failed_install_frees_the_download_job(sandbox, monkeypatch):
    monkeypatch.setattr(updater.job, 'state', 'installing')
    (sandbox / 'data' / 'update_status.json').write_text(json.dumps(
        {'result': 'failed', 'reason': 'RetroDB did not stop', 'helper_pid': 1}))

    updater.last_result()

    assert updater.job.state == 'idle'


def test_signature_check_does_not_load_the_archive(monkeypatch, tmp_path):
    from sigstore.hashes import Hashed
    from sigstore.models import Bundle
    from sigstore.verify import Verifier
    seen = []

    class Fake:
        def verify_artifact(self, input_, bundle, identity):
            seen.append(input_)

    monkeypatch.setattr(Bundle, 'from_json', staticmethod(lambda text: object()))
    monkeypatch.setattr(Verifier, 'production', staticmethod(lambda **kw: Fake()))
    archive = tmp_path / 'a.zip'
    archive.write_bytes(b'retro' * 500000)

    updater.verify_signature(str(archive), b'{}', '9.0.0')

    assert isinstance(seen[0], Hashed)
    assert seen[0].digest == hashlib.sha256(archive.read_bytes()).digest()


def test_a_failed_check_keeps_the_known_update(sandbox, monkeypatch):
    monkeypatch.setattr(updater, '_http_get', lambda url, **kw: _Resp([_rel('v4.0.9')]))
    updater.check(force=True)
    monkeypatch.setattr(updater, '_http_get', lambda url, **kw: _Resp(status=500))

    result = updater.check(force=True)

    assert result['error'] == 'GitHub answered 500'
    assert result['release']['version'] == '4.0.9'


def test_the_web_release_is_found_on_a_later_page(sandbox, monkeypatch):
    second = 'https://api.github.com/repositories/1/releases?page=2'
    pages = {updater.RELEASES_URL: _Resp([_rel('v4.5.0')], links={'next': {'url': second}}),
             second: _Resp([_rel('v4.0.9')])}
    monkeypatch.setattr(updater, '_http_get', lambda url, **kw: pages[url])

    result = updater.check(force=True)

    assert result['release']['version'] == '4.0.9'
    assert result['desktop']['version'] == '4.5.0'


# ---- installer, release workflow ---------------------------------------------

def test_a_failed_config_copy_leaves_no_file(tmp_path):
    import installer_core
    dst = tmp_path / 'config.py'
    with pytest.raises(OSError):
        installer_core.copy_private(str(tmp_path / 'missing.py'), str(dst))
    assert not dst.exists()


@pytest.mark.skipif(shutil.which('bash') is None, reason='bash not available')
def test_the_release_refuses_a_tag_that_is_not_the_app_version(tmp_path):
    workflow = (ROOT / '.github' / 'workflows' / 'release.yml').read_text(encoding='utf-8')
    step = workflow[workflow.index('- name: Tag matches APP_VERSION'):]
    lines = step[step.index('run: |') :].splitlines()[1:]
    body = []
    for line in lines:
        if line.strip() and not line.startswith(' ' * 10):
            break
        body.append(line[10:])
    (tmp_path / 'config.example.py').write_text('APP_VERSION = "4.0.0"\n')

    def run(tag):
        return subprocess.run(['bash', '-e', '-c', '\n'.join(body)], cwd=tmp_path,
                              env={**os.environ, 'TAG': tag}).returncode

    assert run('v4.0.0') == 0
    assert run('v4.0.0-rc.1') == 0
    assert run('v4.0.1') != 0


# ---- migration 007, backup leftovers -----------------------------------------

def _psn_007():
    spec = importlib.util.spec_from_file_location(
        'm007', ROOT / 'services' / 'migrations' / 'scripts' / '007_psn_user_id.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_migration_007_passes_an_empty_legacy_table_without_an_admin():
    conn = sqlite3.connect(':memory:')
    conn.execute('CREATE TABLE games (id INTEGER PRIMARY KEY)')
    conn.execute('CREATE TABLE users (id INTEGER PRIMARY KEY, role TEXT)')
    conn.execute('CREATE TABLE psn_games (id INTEGER PRIMARY KEY, npwr_id TEXT UNIQUE)')
    conn.execute('CREATE TABLE psn_trophies (id INTEGER PRIMARY KEY, '
                 'psn_game_id INTEGER, trophy_id INTEGER)')

    _psn_007().apply(conn)

    assert 'user_id' in [r[1] for r in conn.execute('PRAGMA table_info(psn_games)')]
    assert 'user_id' in [r[1] for r in conn.execute('PRAGMA table_info(psn_trophies)')]


def test_a_new_backup_removes_old_partial_files(tmp_path):
    from services.database import backup_database
    src = tmp_path / 'live.db'
    sqlite3.connect(src).close()
    old = tmp_path / '.roms_backup_1.db.abc.partial'
    fresh = tmp_path / '.roms_backup_2.db.def.partial'
    old.write_text('left by a power cut')
    fresh.write_text('another backup still writing')
    os.utime(old, (time.time() - 7200,) * 2)

    backup_database(str(src), str(tmp_path / 'roms_backup_3.db'))

    assert not old.exists()
    assert fresh.exists()
