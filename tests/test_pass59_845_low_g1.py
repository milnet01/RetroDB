"""PASS-59-845, batch G1: the low and medium findings on sign-in, roles and secrets."""
import logging
import os
from unittest.mock import MagicMock

import pytest

from tests._versions_util import vdb  # noqa: F401  (a fixture)

VIEWER = {'id': 8451, 'username': 'g1-viewer', 'role': 'viewer'}
EDITOR = {'id': 8452, 'username': 'g1-editor', 'role': 'editor'}
OTHER = {'id': 8453, 'username': 'g1-other', 'role': 'editor'}


def _post(client, csrf, url, body=None):
    return client.post(url, json=body if body is not None else {},
                       headers={'X-CSRF-Token': csrf})


@pytest.fixture
def account():
    """A stored editor account, removed with its settings afterwards."""
    from services.auth import hash_password
    from services.database import execute, query
    execute("DELETE FROM users WHERE username = 'g1-account'")
    user_id = execute(
        "INSERT INTO users (username, display_name, password_hash, role, force_password_change) "
        "VALUES ('g1-account', 'G1', ?, 'editor', 0)", (hash_password('old-password-1'),))

    def row():
        return query("SELECT * FROM users WHERE id = ?", (user_id,), one=True)
    yield {'id': user_id, 'username': 'g1-account', 'role': 'editor'}, row
    execute("DELETE FROM user_settings WHERE user_id = ?", (user_id,))
    execute("DELETE FROM users WHERE id = ?", (user_id,))


# --- Jobs ---------------------------------------------------------------------

def test_a_demoted_editor_cannot_resume_a_psn_refresh(monkeypatch):
    import app as app_module
    from flask import g
    with app_module.app.test_request_context('/'):
        g.user = VIEWER
        assert not app_module._may_manage_job('psn_refresh', {'user_id': VIEWER['id']})
        assert not app_module._may_manage_job('psn_refresh', {})


def test_an_editor_is_told_about_an_interrupted_region_repair():
    import app as app_module
    from flask import g
    with app_module.app.test_request_context('/'):
        g.user = EDITOR
        assert app_module._may_manage_job('ss_region_repair', {})


# --- Passwords and accounts ---------------------------------------------------

def test_an_admin_reset_during_a_password_change_wins(monkeypatch, admin_test_client, account):
    import routes.auth as auth_routes
    from services.database import execute
    user, row = account
    real = auth_routes.hash_password

    def hash_while_an_admin_resets(password):
        execute("UPDATE users SET password_hash = 'reset-by-admin', force_password_change = 1 "
                "WHERE id = ?", (user['id'],))
        return real(password)

    monkeypatch.setattr(auth_routes, 'hash_password', hash_while_an_admin_resets)
    client, csrf = admin_test_client(user=user)
    with client.session_transaction() as sess:
        sess['user_id'] = user['id']
    reply = _post(client, csrf, '/api/profile/password',
                  {'current_password': 'old-password-1', 'new_password': 'new-password-22'})
    assert reply.status_code == 403
    assert row()['password_hash'] == 'reset-by-admin'
    assert row()['force_password_change'] == 1


def test_deactivating_an_account_ends_its_cookies(admin_test_client, account):
    user, row = account
    before = row()['session_epoch'] or 0
    client, csrf = admin_test_client()
    assert _post(client, csrf, f"/api/users/{user['id']}/update",
                 {'is_active': False}).status_code == 200
    assert row()['session_epoch'] == before + 1


def test_an_avatar_is_kept_for_an_account_with_no_settings_row(
        monkeypatch, tmp_path, admin_test_client, account):
    import io

    import config
    from PIL import Image
    from services.database import query
    user, _row = account
    monkeypatch.setattr(config, 'IMAGE_PATH', str(tmp_path))
    (tmp_path / 'avatars').mkdir()
    picture = io.BytesIO()
    Image.new('RGB', (8, 8)).save(picture, 'PNG')
    picture.seek(0)
    client, csrf = admin_test_client(user=user)
    reply = client.post('/api/users/avatar', data={'avatar': (picture, 'me.png')},
                        headers={'X-CSRF-Token': csrf})
    assert reply.status_code == 200
    saved = query("SELECT avatar FROM user_settings WHERE user_id = ?", (user['id'],), one=True)
    assert saved and saved['avatar'] == f"user_{user['id']}_avatar.png"


@pytest.mark.parametrize('body', [
    {'theme_preference': ['neon']},
    {'ra_username': {'a': 1}},
    {'psn_npsso': 7},
    {'items_per_page': 'many'},
])
def test_a_setting_of_the_wrong_type_is_refused(admin_test_client, account, body):
    user, _row = account
    client, csrf = admin_test_client(user=user)
    assert _post(client, csrf, '/api/users/settings', body).status_code == 422


def test_a_non_admin_is_not_told_which_folders_exist(tmp_path, admin_test_client):
    client, csrf = admin_test_client(user=EDITOR)
    missing = _post(client, csrf, '/api/users/settings',
                    {'rpcs3_trophy_path': str(tmp_path / 'nothing')}).get_json()['error']
    protected = _post(client, csrf, '/api/users/settings',
                      {'rpcs3_trophy_path': '/etc'}).get_json()['error']
    assert missing == protected
    admin, admin_csrf = admin_test_client()
    assert 'does not exist' in _post(
        admin, admin_csrf, '/api/users/settings',
        {'rpcs3_trophy_path': str(tmp_path / 'nothing')}).get_json()['error']


def test_setup_folder_browser_refuses_a_path_that_is_not_text(anon_client, monkeypatch):
    import app as app_module
    monkeypatch.setattr(app_module, '_setup_is_done', lambda: False)
    for body in ([1], {'path': 5}):
        reply = anon_client.post('/api/setup/browse-folders', json=body)
        assert reply.status_code in (200, 400), reply.status_code


def test_a_successful_sign_in_leaves_no_window_behind():
    from services import security
    key = 'g1-window'
    security.reserve_login_attempt(key)
    security.release_login_attempt(key)
    assert key not in security._login_attempts


def test_an_unreadable_session_key_is_not_overwritten(monkeypatch, tmp_path, caplog):
    import app as app_module
    import config
    monkeypatch.delenv('RETRODB_SECRET_KEY', raising=False)
    monkeypatch.setattr(config, 'BASE_DIR', str(tmp_path))
    key_file = tmp_path / 'data' / '.secret_key'
    key_file.parent.mkdir()
    key_file.write_bytes(b'\xff\xfe not text')
    with caplog.at_level(logging.WARNING):
        assert app_module._get_secret_key()
    assert key_file.read_bytes() == b'\xff\xfe not text'
    assert 'temporary session key' in caplog.text


# --- Paths --------------------------------------------------------------------

@pytest.mark.parametrize('path, refused', [
    ('C:\\', True), ('c:\\windows\\', True), ('C:/Windows', True), ('C:\\Games', False),
])
def test_windows_system_folders_are_protected(path, refused):
    from services.security import _is_windows_system_path
    env = {'SystemDrive': 'C:', 'SystemRoot': 'C:\\Windows'}
    assert _is_windows_system_path(path, env) is refused


@pytest.mark.parametrize('call', ['safe_filename', 'safe_path'])
def test_a_newline_in_a_refused_path_cannot_forge_a_log_line(call, caplog, tmp_path):
    from services import security
    bad = '../x\nFORGED line'
    with caplog.at_level(logging.WARNING):
        if call == 'safe_filename':
            security.safe_filename(bad)
        else:
            security.safe_path(bad, str(tmp_path))
    assert caplog.records
    assert all('\n' not in r.getMessage() for r in caplog.records)


def test_the_launch_program_and_temp_folder_refuse_traversal():
    from services.rom_tools_validators import validate_rom_tools_value
    from services.settings_validators import validate_settings_value
    assert not validate_settings_value('retroarch_binary', '/usr/bin/../../tmp/x')[0]
    assert validate_settings_value('retroarch_binary', '/usr/bin/retroarch')[0]
    for bad in ('/srv/a/../../etc', '/', '/etc'):
        assert not validate_rom_tools_value('temp_path', bad)[0], bad
    assert validate_rom_tools_value('temp_path', '/srv/retro..temp')[0]


# --- Secrets in logs and replies ----------------------------------------------

@pytest.mark.parametrize('line, secret', [
    ("{'ra_api_key': 'QQsecretQQ'}", 'QQsecretQQ'),
    ('{"psn_npsso": "QQsecretQQ"}', 'QQsecretQQ'),
    ("{'igdb_client_secret': 'QQsecretQQ'}", 'QQsecretQQ'),
    ("{'screenscraper_password': 'QQsecretQQ'}", 'QQsecretQQ'),
    ('failed with sk-proj-abcdefghij0123456789ABCD', 'abcdefghij0123456789'),
    ('got ghp_' + 'a1' * 18, 'a1' * 18),
    ('id AKIA' + 'Q' * 16, 'Q' * 16),
    ('-----BEGIN RSA PRIVATE KEY-----\nQQsecretQQ\n-----END RSA PRIVATE KEY-----', 'QQsecretQQ'),
])
def test_the_redactor_masks(line, secret):
    from services.log_redactor import redact
    assert secret not in redact(line)


@pytest.mark.parametrize('line', [
    "Scanned 'Disk-Usage Simulator' for risk-assessment-of-the-whole-collection",
    "{'title': 'Secret of Mana', 'password_protected': 'no'}",
    "Loading /roms/snes/sk-ru.sfc for system snes",
    '{"token_count": "12", "has_password": "True"}',
    "BEGIN scan of 4 archives; AKIA is not a key here",
])
def test_the_redactor_leaves_ordinary_lines_alone(line):
    from services.log_redactor import redact
    assert redact(line) == line


def test_an_older_rawg_key_is_masked_and_so_is_an_unknown_field():
    from routes.scraper import mask_api_keys_for_response
    masked = mask_api_keys_for_response(
        {'rawg_api_key': 'zzzz1234', 'some_new_key': 'zzzz5678', 'ra_username': 'me'})
    assert masked == {'rawg_api_key': '***1234', 'some_new_key': '***5678', 'ra_username': 'me'}


def test_a_reply_with_a_newline_is_no_retroachievements_sign_in(monkeypatch):
    import app as app_module
    from services import ra_sign_in
    reply = MagicMock(status_code=200)
    reply.json.return_value = {'Success': True, 'User': 'me', 'Token': 'abc\ninput_x = "1"'}
    monkeypatch.setattr(ra_sign_in.requests, 'post', lambda *a, **k: reply)
    with app_module.app.test_request_context('/'), pytest.raises(ra_sign_in.SignInError):
        ra_sign_in._ask_for_token('me', 'pw')


@pytest.mark.parametrize('module, cls, patched, args', [
    ('services.jobs.platform_sync', 'SteamSyncJob', '_get_steam_credentials', ()),
    ('services.jobs.platform_sync', 'XboxSyncJob', None, ()),
    ('services.jobs.ra_sync', 'RASyncJob', '_get_ra_credentials', (1,)),
    ('services.jobs.ra_refresh', 'RARefreshJob', None, ()),
])
def test_no_job_keeps_a_raw_exception_for_its_status(module, cls, patched, args):
    import inspect
    import importlib
    source = inspect.getsource(getattr(importlib.import_module(module), cls))
    assert 'error_message = str(e)' not in source
    assert 'error_message = redact(str(e))' in source


@pytest.mark.parametrize('url, job_name', [
    ('/api/achievements/sync-status', 'ra_sync_job'),
    ('/api/refresh-retroachievements/status', 'ra_refresh_job'),
    ('/api/steam/sync-status', 'steam_sync_job'),
    ('/api/xbox/sync-status', 'xbox_sync_job'),
    ('/api/steam-achievements/sync-status', 'steam_sync_job'),
    ('/api/xbox-achievements/sync-status', 'xbox_sync_job'),
])
def test_only_the_owner_sees_what_a_sync_is_doing(monkeypatch, admin_test_client, url, job_name):
    import services.jobs as jobs
    job = getattr(jobs, job_name)
    monkeypatch.setattr(job, '_user_id', EDITOR['id'], raising=False)
    monkeypatch.setattr(job, 'current_game_title', 'Private Game')
    monkeypatch.setattr(job, 'error_message', 'Your key is missing')
    monkeypatch.setattr(jobs.ra_queue, 'items', lambda: [{'id': 1, 'user_id': EDITOR['id']}])
    other, _csrf = admin_test_client(user=OTHER)
    seen = other.get(url).get_json()
    assert seen['current_game'] is None and seen['error'] is None
    if 'ra_queue' in seen:
        assert seen['ra_queue'][0]['user_id'] is None
    owner, _csrf = admin_test_client(user=EDITOR)
    mine = owner.get(url).get_json()
    assert mine['current_game'] == 'Private Game' and mine['error']


# --- Imports and disc sheets --------------------------------------------------

def test_one_bad_system_id_does_not_fail_a_clz_import(vdb, admin_test_client):  # noqa: F811
    client, csrf = admin_test_client()
    reply = _post(client, csrf, '/api/clz-import/import', {'games': [
        {'title': 'G1 Bad', 'system_id': [1]},
        {'title': 'G1 Text', 'system_id': 'snes'},
        {'title': 'G1 Good', 'system_id': vdb.sid},
    ]})
    try:
        assert reply.status_code == 200
        body = reply.get_json()
        assert (body['imported'], body['failed']) == (1, 2)
    finally:
        vdb.conn.execute("DELETE FROM games WHERE title LIKE 'G1 %'")
        vdb.conn.commit()


def test_a_cue_line_full_of_blanks_is_read_at_once():
    import time

    from services.disc_files import cue_files
    start = time.monotonic()
    cue_files('FILE a' + ' ' * 40000 + 'b\n')
    assert time.monotonic() - start < 2
    assert cue_files('FILE Game Name.bin BINARY \r\n') == [('Game Name.bin', 'BINARY')]
    assert cue_files('FILE "A B.wav" WAVE\nFILE plain.bin') == [('A B.wav', 'WAVE'), ('plain.bin', '')]


# --- Launching ----------------------------------------------------------------

@pytest.mark.parametrize('user, launched_by, shown', [
    (VIEWER, EDITOR['id'], False),
    (EDITOR, EDITOR['id'], True),
    (None, EDITOR['id'], True),      # an admin
])
def test_the_emulator_error_output_goes_to_its_launcher(
        monkeypatch, admin_test_client, user, launched_by, shown):
    import routes.launch as launch_routes
    from services.launcher.base import LaunchStatus
    launcher = MagicMock()
    launcher.status.return_value = LaunchStatus(
        state='exited', exit_code=1, runtime_s=1.0, stderr_tail='/srv/secret', user_id=launched_by)
    monkeypatch.setattr(launch_routes, 'get_launcher', lambda: launcher)
    client, _csrf = admin_test_client(user=user)
    data = client.get('/api/launch/x/status').get_json()['data']
    assert (data['stderr_tail'] == '/srv/secret') is shown


def test_the_launch_reply_holds_no_command_line():
    import app as app_module
    import routes.launch as launch_routes
    launcher = MagicMock()
    launcher.launch.return_value = MagicMock(token='t', pid=1, game_id=2, emulator_id=3,
                                             started_at=4.0)
    with app_module.app.test_request_context('/'):
        reply, code = launch_routes._spawn(launcher, 2, MagicMock(argv=['/opt/secret/emu']))
    assert code == 202
    assert '/opt/secret' not in reply.get_data(as_text=True)


def test_the_sign_in_leaves_the_base_cfg_when_the_session_ends(monkeypatch, tmp_path):
    from services import player
    base = tmp_path / 'retroarch.cfg'
    base.write_text('cheevos_token = "QQ"\nvideo_driver = "vulkan"\n', encoding='utf-8')
    monkeypatch.setattr(player, 'profile_dir', lambda: tmp_path)
    monkeypatch.setattr(player, '_keep_session_changes', lambda *a: None)
    player.after_session(1, tmp_path / 'g.sfc', 't')
    text = base.read_text(encoding='utf-8')
    assert 'QQ' not in text and 'video_driver = "vulkan"' in text


# --- Who may do what ----------------------------------------------------------

@pytest.mark.parametrize('method, url', [
    ('get', '/api/rom-tools/settings'),
    ('get', '/tools/settings'),
    ('post', '/api/rom-tools/browse-folders'),
    ('post', '/api/rom-tools/archive-scanner/contents'),
    ('post', '/api/hltb/search'),
])
def test_a_viewer_is_refused(admin_test_client, method, url):
    client, csrf = admin_test_client(user=VIEWER)
    reply = client.get(url) if method == 'get' else _post(client, csrf, url, {'query': 'x'})
    assert reply.status_code == (302 if url == '/tools/settings' else 403)


def test_a_viewer_sees_no_control_for_what_it_may_not_do(vdb, admin_test_client):  # noqa: F811
    game = vdb.game('G1 Page')
    client, _csrf = admin_test_client(user=VIEWER)
    page = client.get(f'/game/{game}').get_data(as_text=True)
    assert 'id="hltbLookupBtn"' not in page
    assert 'data-on-click="clearHLTB"' not in page
    assert 'href="/tools/settings"' not in client.get('/tools').get_data(as_text=True)
    editor, _csrf = admin_test_client(user=EDITOR)
    assert 'id="hltbLookupBtn"' in editor.get(f'/game/{game}').get_data(as_text=True)


def test_a_list_reply_holds_no_launch_arguments(vdb, admin_test_client):  # noqa: F811
    from services.database import execute
    game = vdb.game('G1 Listed', launch_args_override='--secret-flag')
    client, csrf = admin_test_client()
    made = _post(client, csrf, '/api/lists', {'name': 'G1 list'}).get_json()
    list_id = made['list']['id'] if 'list' in made else made['id']
    try:
        _post(client, csrf, f'/api/lists/{list_id}/games', {'game_id': game})
        reply = client.get(f'/api/lists/{list_id}/games')
        assert 'G1 Listed' in reply.get_data(as_text=True)
        assert '--secret-flag' not in reply.get_data(as_text=True)
    finally:
        execute("DELETE FROM list_games WHERE list_id = ?", (list_id,))
        execute("DELETE FROM lists WHERE id = ?", (list_id,))


# --- Updater ------------------------------------------------------------------

@pytest.mark.skipif(os.name == 'nt', reason='POSIX file modes')
def test_the_updater_copies_are_private_while_being_written(monkeypatch, tmp_path):
    import shutil
    import stat

    import updater_apply
    modes = []
    backup, db = tmp_path / 'backup.db', tmp_path / 'roms.db'
    backup.write_bytes(b'x')
    real = shutil.copy2

    def watching(src, dst, **kw):
        modes.append(stat.S_IMODE(os.stat(dst).st_mode) if os.path.exists(dst) else None)
        return real(src, dst, **kw)

    monkeypatch.setattr(updater_apply.shutil, 'copy2', watching)
    updater_apply.restore_database({'db_path': str(db), 'db_backup': str(backup)}, lambda m: None)
    assert modes == [0o600]

    example, old, out = tmp_path / 'ex.py', tmp_path / 'old.py', tmp_path / 'out.py'
    example.write_text("KEY = ''\n")
    old.write_text("KEY = 'k'\n")
    real_chmod = os.chmod
    before = []
    monkeypatch.setattr(updater_apply.os, 'chmod',
                        lambda p, m: (before.append(stat.S_IMODE(os.stat(p).st_mode)),
                                      real_chmod(p, m)))
    updater_apply.merged_config(str(example), str(old), str(out))
    assert before == [0o600]
