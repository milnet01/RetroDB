"""PASS-59-361: sign-in and sign-out hardening.

- /api/login was exempt from the CSRF check and read form posts, so another
  site could sign a household browser into an account of its choosing.
- Signing out only cleared the browser's copy of the session: a cookie
  copied before sign-out still worked for up to a week. Sign-out now bumps
  the account's session_epoch, which signs that account out everywhere
  (user, 2026-12-07).
- /logout was a GET, so a link or image on another site signed you out.
- A non-ASCII CSRF header raised TypeError in compare_digest (500, not 403).
- The last-admin guard also blocked deleting an inactive admin.
- Create-user stripped the password, so a trailing space could not be typed
  at sign-in.
- The forced-change page told every new user they had the default admin
  password.
"""

import sqlite3
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PASSWORD = 'correct horse battery'


@pytest.fixture
def auth_env(monkeypatch, tmp_path):
    import app as app_module
    import settings_manager
    from services import database_init
    from services.auth import hash_password

    db = tmp_path / 'retrodb.db'
    monkeypatch.setattr(app_module.config, 'DB_PATH', str(db))
    monkeypatch.setattr(database_init.config, 'DB_PATH', str(db))
    database_init.ensure_user_tables()
    conn = sqlite3.connect(db)
    conn.execute("UPDATE users SET username = 'boss', password_hash = ?, "
                 "force_password_change = 0", (hash_password(PASSWORD),))
    conn.commit()
    admin_id = conn.execute("SELECT id FROM users").fetchone()[0]
    conn.close()
    monkeypatch.setattr(settings_manager, 'load_settings',
                        lambda: {'setup_completed': True, 'rom_path': '/tmp'})
    monkeypatch.setitem(app_module.app.config, 'TESTING', True)
    return app_module, str(db), admin_id


def _client_with_token(app_module):
    client = app_module.app.test_client()
    with client.session_transaction() as sess:
        sess['_csrf_token'] = 'tok'
    return client


def _login(client, admin_id, **headers):
    return client.post('/api/login', json={'user_id': admin_id, 'password': PASSWORD},
                       headers=headers)


def test_login_needs_the_csrf_token(auth_env):
    app_module, _db, admin_id = auth_env
    client = _client_with_token(app_module)
    assert _login(client, admin_id).status_code == 403
    assert _login(client, admin_id, **{'X-CSRF-Token': 'tok'}).status_code == 200


def test_login_refuses_a_form_post(auth_env):
    app_module, _db, admin_id = auth_env
    client = _client_with_token(app_module)
    resp = client.post('/api/login', data={'user_id': admin_id, 'password': PASSWORD,
                                           '_csrf_token': 'tok'})
    assert resp.status_code in (400, 403, 415)
    assert client.get('/api/users').status_code in (302, 401)


def test_a_cookie_copied_before_sign_out_stops_working(auth_env):
    app_module, _db, admin_id = auth_env
    client = _client_with_token(app_module)
    assert _login(client, admin_id, **{'X-CSRF-Token': 'tok'}).status_code == 200
    with client.session_transaction() as sess:
        saved = dict(sess)
    assert client.get('/api/users').status_code == 200

    resp = client.post('/logout', headers={'X-CSRF-Token': saved['_csrf_token']})
    assert resp.status_code == 302

    with client.session_transaction() as sess:
        sess.clear()
        sess.update(saved)
    assert client.get('/api/users').status_code in (302, 401)


def test_sign_out_is_not_a_get(auth_env):
    app_module, _db, admin_id = auth_env
    client = _client_with_token(app_module)
    _login(client, admin_id, **{'X-CSRF-Token': 'tok'})
    assert client.get('/logout').status_code == 405
    assert client.get('/api/users').status_code == 200


def test_a_non_ascii_csrf_header_is_a_403_not_a_500(auth_env):
    app_module, _db, admin_id = auth_env
    client = _client_with_token(app_module)
    resp = client.post('/api/login', json={'user_id': admin_id, 'password': PASSWORD},
                       headers={'X-CSRF-Token': 'é'.encode().decode('latin-1')})
    assert resp.status_code == 403


def test_an_inactive_admin_can_be_deleted(auth_env, monkeypatch):
    app_module, db, admin_id = auth_env
    conn = sqlite3.connect(db)
    other = conn.execute("INSERT INTO users (username, display_name, password_hash, role, "
                         "is_active) VALUES ('old', 'old', 'x', 'admin', 0)").lastrowid
    conn.commit()
    conn.close()
    from services import ra_sign_in
    monkeypatch.setattr(ra_sign_in, 'sign_out', lambda _uid: None)
    client = _client_with_token(app_module)
    _login(client, admin_id, **{'X-CSRF-Token': 'tok'})
    with client.session_transaction() as sess:
        token = sess['_csrf_token']
    resp = client.post(f'/api/users/{other}/delete', headers={'X-CSRF-Token': token})
    assert resp.status_code == 200, resp.get_json()


def test_create_user_keeps_the_password_as_typed(auth_env):
    from services.auth import verify_password
    app_module, db, admin_id = auth_env
    client = _client_with_token(app_module)
    _login(client, admin_id, **{'X-CSRF-Token': 'tok'})
    with client.session_transaction() as sess:
        token = sess['_csrf_token']
    resp = client.post('/api/users/create', json={
        'username': 'kid', 'role': 'viewer', 'password': ' twelve chars '},
        headers={'X-CSRF-Token': token})
    assert resp.status_code == 200, resp.get_json()
    conn = sqlite3.connect(db)
    stored = conn.execute("SELECT password_hash FROM users WHERE username = 'kid'").fetchone()[0]
    conn.close()
    assert verify_password(' twelve chars ', stored)


def test_forced_change_page_does_not_claim_a_default_admin_password():
    text = (ROOT / 'templates' / 'force_change_password.html').read_text(encoding='utf-8')
    assert 'default admin password' not in text


def test_sign_out_link_is_a_post_form():
    text = (ROOT / 'templates' / 'base.html').read_text(encoding='utf-8')
    assert 'href="{{ url_for(\'auth.logout\') }}"' not in text
    assert 'action="{{ url_for(\'auth.logout\') }}"' in text


def test_fetch_wrapper_adds_the_token_only_for_this_site():
    text = (ROOT / 'templates' / 'base.html').read_text(encoding='utf-8')
    start = text.index('window.fetch = function')
    wrapper = text[start:start + 2500]
    assert 'location.origin' in wrapper
    assert 'instanceof Request' in wrapper
