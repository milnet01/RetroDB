"""Batch 19 (2026-12-07 review): settings, launch and import route slips, and
two faster pages.

PASS-59-452: A14#8, A14#9, A14#10, A14#11, A14#19 (close-findings-review-code-bugs-perf.json)
PASS-59-570: L08-C05, C08, C09, C10, C11, C13 (close-findings-readability-delivery.json)
PASS-59-583: L09-C02, L09-C09, L15-C04
PASS-59-676 / 709: VD-L31 (logo table), VD-L32 (Box Regions); VD-L33 is in
test_pass54_media_integrity.py.
"""
import logging
import os
import stat

import pytest

import config


def _post(client, csrf, url, **kw):
    return client.post(url, headers={'X-CSRF-Token': csrf}, **kw)


# --- A14#8: a broken body is a bad request, not a server error ---------------

@pytest.mark.parametrize('url', ['/api/settings', '/api/settings/logging'])
def test_settings_save_refuses_broken_json_with_400(admin_test_client, url):
    client, csrf = admin_test_client()
    resp = _post(client, csrf, url, data='{not json', content_type='application/json')
    assert resp.status_code == 400
    assert resp.get_json()['success'] is False


# --- A14#9: a failed read is logged ------------------------------------------

def test_backup_list_failure_is_logged(admin_test_client, monkeypatch, caplog):
    client, _ = admin_test_client()
    # Only the backup folder "exists": os.path is shared, and Babel looks up
    # translation files through it when the error reply is rendered.
    real_exists = os.path.exists
    monkeypatch.setattr('routes.settings.os.path.exists',
                        lambda p: 'backup' in str(p).lower() or real_exists(p))

    def broken(_p):
        raise OSError('disk gone')
    monkeypatch.setattr('routes.settings.os.listdir', broken)
    with caplog.at_level(logging.ERROR, logger='routes.settings'):
        resp = client.get('/api/backups')
    assert resp.status_code == 500
    assert 'disk gone' in caplog.text


# --- A14#10: a refused cancel, pause or resume is not a success --------------

@pytest.mark.parametrize('action', ['cancel', 'pause', 'resume'])
def test_region_job_refusal_answers_409(admin_test_client, action):
    from services.jobs import ss_region_repair_job
    assert not ss_region_repair_job.running
    client, csrf = admin_test_client()
    resp = _post(client, csrf, f'/api/maintenance/ss-region-repair/{action}', json={})
    assert resp.status_code == 409
    assert resp.get_json()['success'] is False


# --- A14#11: the scraper settings read carries the success flag --------------

def test_scraper_settings_read_has_success_flag(admin_test_client):
    client, _ = admin_test_client()
    data = client.get('/api/scraper-settings').get_json()
    assert data['success'] is True
    assert 'priority' in data and 'enabled' in data


# --- A14#19: the log pages keep refusing a stranger with one decorator -------

@pytest.mark.parametrize('path', ['/logs', '/scrape-logs', '/api/logs/files',
                                  '/api/scrape-logs/files'])
def test_log_routes_refuse_a_stranger(anon_client, assert_sign_in_refused, path):
    assert_sign_in_refused(anon_client.get(path), path)


# --- L08-C05: a save through /api/settings takes effect at once --------------

def test_general_settings_save_applies_logging_and_paths(admin_test_client, monkeypatch):
    import app as app_module
    import log_manager
    import settings_manager
    client, csrf = admin_test_client()
    monkeypatch.setattr(settings_manager, 'update_settings', lambda changes: list(changes))
    monkeypatch.setattr('routes.settings.get_rom_path', lambda: '/roms/now')
    calls = []
    monkeypatch.setattr(log_manager, 'setup_all_logging', lambda: calls.append(1))
    monkeypatch.setitem(app_module.app.config, 'ROM_PATH', '/roms/before')
    logging_value = settings_manager.DEFAULT_SETTINGS['logging']
    resp = _post(client, csrf, '/api/settings', json={'logging': logging_value})
    assert resp.status_code == 200, resp.get_json()
    assert calls == [1]
    assert app_module.app.config['ROM_PATH'] == '/roms/now'


# --- L08-C08: a made-up role is refused, not silently ignored ----------------

def test_user_update_refuses_an_unknown_role(admin_test_client):
    from services.database import execute, query
    uid = execute("INSERT INTO users (username, password_hash, role, is_active) "
                  "VALUES ('b19-role', 'x', 'viewer', 1)")
    try:
        client, csrf = admin_test_client()
        resp = _post(client, csrf, f'/api/users/{uid}/update', json={'role': 'wizard'})
        assert resp.status_code == 422
        assert query("SELECT role FROM users WHERE id = ?", (uid,), one=True)['role'] == 'viewer'
    finally:
        execute("DELETE FROM users WHERE id = ?", (uid,))


# --- L08-C09: re-saving a mapping returns that mapping's id ------------------

def test_resaving_an_emulator_mapping_returns_its_own_id(admin_test_client):
    from services.database import execute
    sys_id = execute("INSERT INTO systems (name, folder) VALUES ('B19 Sys', 'b19sys')")
    emu_id = execute("INSERT INTO emulators (name, binary_name, args_template, is_retroarch, "
                     "enabled) VALUES ('B19 Emu', 'b19-none', '\"{rom}\"', 0, 1)")
    map_id = execute("INSERT INTO system_emulators (system_id, emulator_id, is_default) "
                     "VALUES (?, ?, 1)", (sys_id, emu_id))
    try:
        client, csrf = admin_test_client()
        resp = _post(client, csrf, '/api/system_emulators',
                     json={'system_id': sys_id, 'emulator_id': emu_id, 'extra_args': '-f'})
        assert resp.status_code == 201
        assert resp.get_json()['id'] == map_id
    finally:
        execute("DELETE FROM system_emulators WHERE id = ?", (map_id,))
        execute("DELETE FROM emulators WHERE id = ?", (emu_id,))
        execute("DELETE FROM systems WHERE id = ?", (sys_id,))


# --- L08-C10: a portable script that cannot run is not offered ---------------

def test_portable_script_that_cannot_run_is_not_reported(tmp_path):
    folder = tmp_path / 'RetroArch'
    folder.mkdir()
    app = folder / 'RetroArch-Linux-x86_64.AppImage'
    app.write_text('#!appimage')
    app.chmod(app.stat().st_mode | stat.S_IXUSR)
    (folder / 'retroarch-portable.sh').write_text('#!/bin/sh\n')  # not executable
    from routes.launch_settings import _detect_emulators
    found = _detect_emulators([tmp_path])['retroarch']
    assert found['has_portable_script'] is False
    assert found['preferred'].endswith('.AppImage')


# --- L08-C11: whoever may start a game may stop it --------------------------

@pytest.mark.parametrize('action', ['kill', 'disk-next'])
def test_stop_and_swap_follow_the_launch_permission(admin_test_client, monkeypatch, action):
    monkeypatch.setattr('routes.launch.get_setting',
                        lambda key, default=None: 'view' if key == 'launch_required_permission' else default)
    viewer = {'id': 1, 'username': 'b19-viewer', 'role': 'viewer'}
    client, csrf = admin_test_client(user=viewer)
    resp = _post(client, csrf, f'/api/launch/no-such-token/{action}', json={})
    # Past the permission check: the token is unknown.
    assert resp.status_code == 404
    monkeypatch.setattr('routes.launch.get_setting',
                        lambda key, default=None: 'launch' if key == 'launch_required_permission' else default)
    assert _post(client, csrf, f'/api/launch/no-such-token/{action}', json={}).status_code == 403


# --- L08-C13: every hop of a redirect chain must be https when asked ---------

def test_redirect_chain_refuses_a_plain_http_middle_hop(monkeypatch):
    from services import ssrf
    monkeypatch.setattr(ssrf.socket, 'getaddrinfo',
                        lambda host, *a, **k: [(2, 1, 6, '', ('93.184.216.34', 0))])
    hops = {'https://a.example/': 'http://b.example/', 'http://b.example/': 'https://c.example/'}

    class Reply:
        def __init__(self, url):
            self.status_code = 302 if url in hops else 200
            self.headers = {'Location': hops.get(url)}

        def __enter__(self):
            return self

        def __exit__(self, *_exc):
            return False

    asked = []

    class Session:
        def get(self, url, **_):
            asked.append(url)
            return Reply(url)

    with pytest.raises(ssrf.BlockedURL):
        with ssrf.pinned_get(Session(), 'https://a.example/', require_https=True):
            pass
    assert asked == ['https://a.example/']
    with ssrf.pinned_get(Session(), 'https://a.example/') as reply:
        assert reply.status_code == 200
    assert asked[-1] == 'https://c.example/'


# --- L09-C02: the museum log names the system --------------------------------

def test_museum_top_games_warning_names_the_system(monkeypatch, caplog):
    import app as app_module
    from routes import museum
    with app_module.app.test_request_context():
        with caplog.at_level(logging.WARNING, logger='routes.museum'):
            museum._get_top_games(424242, {'top_games': '{broken'})
    assert 'system_id=424242' in caplog.text


# --- L09-C09: a PSN game on an unknown console is checked against PS4 --------

def test_psn_game_on_unknown_console_finds_its_ps4_copy(monkeypatch):
    import app as app_module
    from flask import g
    from routes import platform_import
    from services.database import execute
    with app_module.app.test_request_context():
        g.user = {'id': 1, 'role': 'admin'}
        platform_import._build_psn_library_response([], from_api=True)  # makes the systems
        from services.database import query
        ps4 = query("SELECT id FROM systems WHERE folder = 'ps4'", one=True)['id']
        # Same title, no PSN id yet: only the title match, which needs the
        # console, can find it.
        gid = execute("INSERT INTO games (system_id, title, rom_path) "
                      "VALUES (?, 'B19 Odd Console', '')", (ps4,))
        try:
            reply = platform_import._build_psn_library_response([{
                'npwr_id': 'NPWRB19', 'title': 'B19 Odd Console', 'platform': 'PSPC',
                'icon_url': '', 'progress': 0}], from_api=True)
            games = reply.get_json()['games']
            assert games[0]['platform'] == 'ps4'
            assert games[0]['existing_game_id'] == gid
            assert games[0]['will_link'] is True
        finally:
            execute("DELETE FROM games WHERE id = ?", (gid,))


# --- L15-C04: a language whose catalog lands after its folder shows up -------

def test_language_list_sees_a_catalog_compiled_after_its_folder(tmp_path, monkeypatch):
    from services import i18n
    monkeypatch.setattr(i18n, 'TRANSLATIONS_DIR', str(tmp_path))
    monkeypatch.setattr(i18n, '_locale_cache', {})
    (tmp_path / 'de' / 'LC_MESSAGES').mkdir(parents=True)
    (tmp_path / 'de' / 'LC_MESSAGES' / 'messages.mo').write_bytes(b'')
    (tmp_path / 'xx' / 'LC_MESSAGES').mkdir(parents=True)  # catalog not compiled yet
    assert i18n.available_locales() == ['de', 'en']
    mtime = os.stat(tmp_path).st_mtime_ns
    (tmp_path / 'xx' / 'LC_MESSAGES' / 'messages.mo').write_bytes(b'')
    assert os.stat(tmp_path).st_mtime_ns == mtime  # the folder's time did not move
    assert i18n.available_locales() == ['de', 'en', 'xx']


# --- PASS-59-709 / VD-L31: one call says which logo files exist --------------

def test_logo_files_lists_each_systems_logo_and_hardware(admin_test_client, tmp_path, monkeypatch):
    from services.database import execute
    images = tmp_path / 'images'
    (images / 'systems').mkdir(parents=True)
    (images / 'systems' / 'b19logo.webp').write_bytes(b'x')
    bundled = tmp_path / 'static' / 'images' / 'hardware'
    bundled.mkdir(parents=True)
    (bundled / 'b19logo.png').write_bytes(b'x')
    monkeypatch.setattr(config, 'IMAGE_PATH', str(images))
    monkeypatch.setattr(config, 'STATIC_PATH', str(tmp_path / 'static'))
    sys_a = execute("INSERT INTO systems (name, folder) VALUES ('B19 A', 'b19logo')")
    sys_b = execute("INSERT INTO systems (name, folder) VALUES ('B19 B', 'b19none')")
    try:
        client, _ = admin_test_client()
        files = client.get('/api/systems/logo-files').get_json()['files']
        assert files['b19logo'] == {'logo': 'b19logo.webp', 'hardware': 'b19logo.png'}
        assert files['b19none'] == {'logo': None, 'hardware': None}
    finally:
        execute("DELETE FROM systems WHERE id IN (?, ?)", (sys_a, sys_b))


# --- VD-L32: Box Regions sends only the games changed since the last look ----

def test_region_job_reports_games_changed_after_a_count():
    from services.jobs.ss_region_repair import SsRegionRepairJob
    job = SsRegionRepairJob()
    job.job_id, job.changed_ids = 'run1', [5, 6, 7]
    assert job.changes_since('run1', 1) == ({6, 7}, 'run1', 3)
    assert job.changes_since('run0', 1)[0] is None
    assert job.changes_since('run1', 4)[0] is None
    assert job.changes_since('run1', None)[0] is None
    assert job.get_status()['changed_games'] == 3


def test_box_regions_changes_sends_new_cards_and_full_order(admin_test_client, monkeypatch):
    from services.jobs import ss_region_repair_job
    games = [{'id': i, 'title': f'Game {i}', 'region': None, 'boxart': None,
              'boxart_3d': None, 'manual': f'{i}_ss_manual_us.pdf',
              'system_name': 'B19', 'changes': [('manual', 'us')]} for i in (1, 2, 3)]
    monkeypatch.setattr('services.jobs.ss_region_repair.swapped_games',
                        lambda: [dict(g) for g in games])
    monkeypatch.setattr(ss_region_repair_job, 'job_id', 'runB19')
    monkeypatch.setattr(ss_region_repair_job, 'changed_ids', [1, 2, 3])
    client, _ = admin_test_client()
    html = client.get('/tools/box-regions/changes?run=runB19&after=2').get_data(as_text=True)
    assert html.count('class="region-fix-game"') == 1
    assert 'data-game-id="3"' in html
    assert 'data-order="1,2,3"' in html
    assert 'data-after="3"' in html
    whole = client.get('/tools/box-regions/changes').get_data(as_text=True)
    assert whole.count('class="region-fix-game"') == 3



# --- L08-C12: the sign-in refusal speaks the caller's language ---------------

def test_sign_in_refusal_is_translated(anon_client):
    resp = anon_client.get('/api/logs/files', headers={'Accept-Language': 'de'})
    assert resp.status_code == 401
    assert resp.get_json()['error'] == 'Anmeldung erforderlich'
