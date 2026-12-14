"""PASS-59-476: settings, forced password change and scraper key masking are
tested through the real routes.

M1#4: POST /api/settings (unknown key, bad value, partial post, save).
M1#5: POST /api/profile/force-change-password against the real users table.
M1#9: GET /api/scraper-settings never sends a secret key to the browser.
"""
import json
import sqlite3

import pytest

import config
import settings_manager
import scraper.scraper_manager as sm
from services.auth import hash_password, session_stamp

CSRF = 'pass-59-476-csrf'


# --- M1#4: /api/settings ------------------------------------------------------

@pytest.fixture
def settings_client(tmp_path, monkeypatch):
    """A signed-in stub admin over a real settings manager and a throwaway file."""
    import app as app_module
    path = tmp_path / 'settings.json'
    path.write_text(json.dumps({'setup_completed': True, 'server_port': 5000,
                                'default_region': 'Europe'}))
    monkeypatch.setattr(settings_manager, 'SETTINGS_FILE', str(path))
    settings_manager._invalidate_cache()
    admin = {'id': 1, 'username': 'admin-stub', 'role': 'admin'}
    monkeypatch.setattr(app_module, 'get_current_user', lambda: admin)
    monkeypatch.setattr(app_module, 'get_user_settings', lambda _uid: None)
    monkeypatch.setitem(app_module.app.config, 'TESTING', True)
    client = app_module.app.test_client()
    with client.session_transaction() as sess:
        sess['user_id'] = 1
        sess['_csrf_token'] = CSRF
    yield client, path
    settings_manager._invalidate_cache()


def _post_settings(client, body):
    return client.post('/api/settings', headers={'X-CSRF-Token': CSRF}, json=body)


def _saved(path):
    return json.loads(path.read_text())


def test_unknown_settings_key_is_refused_and_nothing_is_saved(settings_client):
    client, path = settings_client
    resp = _post_settings(client, {'server_port': 6000, 'no_such_key': 1})
    assert resp.status_code == 400
    assert 'Unknown setting key: no_such_key' in resp.get_json()['error']
    assert _saved(path)['server_port'] == 5000
    assert 'no_such_key' not in _saved(path)


def test_bad_settings_value_is_refused_and_nothing_is_saved(settings_client):
    client, path = settings_client
    resp = _post_settings(client, {'server_port': 'not-a-port'})
    assert resp.status_code == 400
    assert "Invalid value for 'server_port'" in resp.get_json()['error']
    assert _saved(path)['server_port'] == 5000


def test_partial_settings_post_keeps_the_other_settings(settings_client):
    client, path = settings_client
    resp = _post_settings(client, {'server_port': 6000})
    body = resp.get_json()
    assert resp.status_code == 200
    assert body['success'] is True
    assert body['changed'] == ['server_port']
    saved = _saved(path)
    assert saved['server_port'] == 6000
    assert saved['default_region'] == 'Europe'
    assert saved['setup_completed'] is True


# --- M1#5: forced password change --------------------------------------------

OLD_PASSWORD = 'changeme-old-password'
NEW_PASSWORD = 'a-brand-new-password'


@pytest.fixture
def forced_user(monkeypatch):
    """A real users row with force_password_change = 1, signed in by cookie."""
    import app as app_module
    monkeypatch.setattr('app.settings_manager.load_settings',
                        lambda: {'setup_completed': True, 'rom_path': '/tmp'})
    monkeypatch.setitem(app_module.app.config, 'TESTING', True)
    old_hash = hash_password(OLD_PASSWORD)
    conn = sqlite3.connect(config.DB_PATH)
    try:
        cur = conn.execute(
            "INSERT INTO users (username, password_hash, role, is_active, "
            "force_password_change) VALUES ('pass476-forced', ?, 'admin', 1, 1)",
            (old_hash,))
        uid = cur.lastrowid
        conn.execute("INSERT OR IGNORE INTO user_settings (user_id) VALUES (?)", (uid,))
        conn.commit()
        epoch = conn.execute("SELECT session_epoch FROM users WHERE id = ?",
                             (uid,)).fetchone()[0]
    finally:
        conn.close()

    def _client():
        client = app_module.app.test_client()
        with app_module.app.app_context():
            stamp = session_stamp(old_hash, epoch)
        with client.session_transaction() as sess:
            sess['user_id'] = uid
            sess['auth_stamp'] = stamp
            sess['_csrf_token'] = CSRF
        return client

    def _row():
        conn = sqlite3.connect(config.DB_PATH)
        try:
            return conn.execute("SELECT password_hash, force_password_change "
                                "FROM users WHERE id = ?", (uid,)).fetchone()
        finally:
            conn.close()

    yield _client, _row, old_hash, epoch
    conn = sqlite3.connect(config.DB_PATH)
    try:
        conn.execute("DELETE FROM user_settings WHERE user_id = ?", (uid,))
        conn.execute("DELETE FROM users WHERE id = ?", (uid,))
        conn.commit()
    finally:
        conn.close()


def _force(client, pw):
    return client.post('/api/profile/force-change-password',
                       headers={'X-CSRF-Token': CSRF}, json={'new_password': pw})


def test_forced_change_saves_the_hash_clears_the_flag_and_kills_the_old_session(forced_user):
    from services.auth import verify_password
    make_client, row, old_hash, epoch = forced_user
    old_cookie_client = make_client()
    resp = _force(make_client(), NEW_PASSWORD)
    assert resp.status_code == 200
    assert resp.get_json()['success'] is True
    new_hash, flag = row()
    assert flag == 0
    assert new_hash != old_hash
    assert verify_password(NEW_PASSWORD, new_hash)
    assert not verify_password(OLD_PASSWORD, new_hash)
    # The cookie from before the change no longer signs in.
    assert old_cookie_client.get('/api/settings').status_code == 401


def test_forced_change_with_a_short_password_changes_nothing(forced_user):
    make_client, row, old_hash, _epoch = forced_user
    resp = _force(make_client(), 'x' * 11)
    assert resp.status_code == 422
    assert row() == (old_hash, 1)


def test_forced_change_refused_when_not_forced(forced_user):
    make_client, row, old_hash, _epoch = forced_user
    conn = sqlite3.connect(config.DB_PATH)
    try:
        conn.execute("UPDATE users SET force_password_change = 0 WHERE username = 'pass476-forced'")
        conn.commit()
    finally:
        conn.close()
    resp = _force(make_client(), NEW_PASSWORD)
    assert resp.status_code == 400
    assert row() == (old_hash, 0)


# --- M1#9: scraper key masking -------------------------------------------------

def test_scraper_settings_read_never_sends_a_real_key(admin_test_client, tmp_path, monkeypatch):
    path = tmp_path / 'scraper_settings.json'
    path.write_text(json.dumps({
        'priority': ['igdb'], 'enabled': {'igdb': True},
        'api_keys': {'tgdb': 'REAL-KEY-1234', 'rawg': 'ab', 'mobygames_apikey': '',
                     'ra_username': 'plainuser'},
    }))
    monkeypatch.setattr(sm, 'SCRAPER_SETTINGS_FILE', str(path))
    sm.invalidate_scraper_settings_cache()
    try:
        client, _csrf = admin_test_client()
        resp = client.get('/api/scraper-settings')
        assert resp.status_code == 200
        raw = resp.get_data(as_text=True)
        keys = resp.get_json()['api_keys']
        assert keys['tgdb'] == '***1234'
        assert keys['rawg'] == '***'
        assert keys['mobygames_apikey'] == ''
        assert keys['ra_username'] == 'plainuser'
        assert 'REAL-KEY' not in raw
        # The read must not have masked the cached copy the scrapers use.
        assert sm.load_scraper_settings()['api_keys']['tgdb'] == 'REAL-KEY-1234'
    finally:
        sm.invalidate_scraper_settings_cache()
