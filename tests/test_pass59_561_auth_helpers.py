# PASS-59-561: the session reset, the password rule and the last-admin rule
# each live in one place. These pin the shared helpers directly.

import os
import sqlite3
from pathlib import Path

import pytest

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


def _signed_in_client(app_module, admin_id):
    client = app_module.app.test_client()
    with client.session_transaction() as sess:
        sess['_csrf_token'] = 'tok'
    resp = client.post('/api/login', json={'user_id': admin_id, 'password': PASSWORD},
                       headers={'X-CSRF-Token': 'tok'})
    assert resp.status_code == 200
    return client, resp


def test_start_session_replaces_everything_and_returns_the_token(auth_env):
    app_module, _db, _admin = auth_env
    from flask import session
    from routes import auth as auth_routes
    from services.auth import session_stamp
    with app_module.app.test_request_context('/'):
        session['planted'] = 'attacker'
        session['_csrf_token'] = 'old'
        token = auth_routes._start_session(7, 'hash', 3)
        assert 'planted' not in session
        assert session['user_id'] == 7
        assert session['auth_stamp'] == session_stamp('hash', 3)
        assert session.permanent is True
        assert token == session['_csrf_token'] != 'old'
        assert len(token) == 64


def test_login_answers_with_the_token_the_session_holds(auth_env):
    app_module, _db, admin_id = auth_env
    client, resp = _signed_in_client(app_module, admin_id)
    with client.session_transaction() as sess:
        assert resp.get_json()['csrf_token'] == sess['_csrf_token']
        assert sess['user_id'] == admin_id


def test_change_password_rotates_the_session_through_the_helper(auth_env):
    app_module, _db, admin_id = auth_env
    client, _ = _signed_in_client(app_module, admin_id)
    with client.session_transaction() as sess:
        sess['planted'] = 'x'
        old_token = sess['_csrf_token']
    resp = client.post('/api/profile/password',
                       json={'current_password': PASSWORD, 'new_password': 'another long one'},
                       headers={'X-CSRF-Token': old_token})
    assert resp.status_code == 200
    with client.session_transaction() as sess:
        assert 'planted' not in sess
        assert resp.get_json()['csrf_token'] == sess['_csrf_token'] != old_token


def test_password_rule_is_one_helper(auth_env):
    app_module, _db, _admin = auth_env
    from routes import auth as auth_routes
    with app_module.app.test_request_context('/'):
        resp, status = auth_routes._password_too_short('x' * 11)
        assert status == 422
        assert resp.get_json()['field'] == 'password'
        assert auth_routes._password_too_short('x' * 12) is None
        # Counted as typed: spaces are characters.
        assert auth_routes._password_too_short(' ' * 12) is None


def test_every_password_route_applies_the_rule(auth_env):
    """The four routes in routes/auth.py that set a password; app.py's
    first-run setup checks MIN_PASSWORD_LENGTH itself."""
    app_module, db, admin_id = auth_env
    client, _ = _signed_in_client(app_module, admin_id)
    hdr = {'X-CSRF-Token': 'tok'}
    with client.session_transaction() as sess:
        hdr = {'X-CSRF-Token': sess['_csrf_token']}
    short = 'x' * 11
    for url, body in (
        ('/api/users/create', {'username': 'n', 'password': short}),
        (f'/api/users/{admin_id}/update', {'new_password': short}),
        ('/api/profile/password', {'current_password': PASSWORD, 'new_password': short}),
    ):
        resp = client.post(url, json=body, headers=hdr)
        assert resp.status_code == 422, url
        assert resp.get_json()['field'] == 'password', url
    # The forced change only answers an account flagged for one.
    with sqlite3.connect(db) as conn:
        conn.execute("UPDATE users SET force_password_change = 1 WHERE id = ?", (admin_id,))
    resp = client.post('/api/profile/force-change-password',
                       json={'new_password': short}, headers=hdr)
    assert resp.status_code == 422
    assert resp.get_json()['field'] == 'password'


def test_last_active_admin_rule(auth_env):
    app_module, db, admin_id = auth_env
    from routes import auth as auth_routes
    conn = sqlite3.connect(db)
    conn.row_factory = sqlite3.Row
    assert auth_routes._is_last_active_admin(conn, admin_id) is True
    conn.execute("INSERT INTO users (username, display_name, password_hash, role, is_active) "
                 "VALUES ('b', 'b', 'x', 'admin', 0)")
    second = conn.execute("SELECT id FROM users WHERE username = 'b'").fetchone()[0]
    assert auth_routes._is_last_active_admin(conn, second) is False
    conn.execute("UPDATE users SET is_active = 1 WHERE id = ?", (second,))
    assert auth_routes._is_last_active_admin(conn, admin_id) is False
    conn.close()


def test_delete_user_removes_every_avatar_the_upload_scheme_wrote(auth_env, monkeypatch, tmp_path):
    app_module, db, admin_id = auth_env
    import config
    from services import ra_sign_in
    monkeypatch.setattr(ra_sign_in, 'sign_out', lambda user_id: None)
    monkeypatch.setattr(config, 'IMAGE_PATH', str(tmp_path))
    avatars = Path(tmp_path) / 'avatars'
    avatars.mkdir()
    conn = sqlite3.connect(db)
    conn.execute("INSERT INTO users (username, display_name, password_hash, role) "
                 "VALUES ('victim', 'v', 'x', 'viewer')")
    victim = conn.execute("SELECT id FROM users WHERE username = 'victim'").fetchone()[0]
    conn.execute("INSERT OR IGNORE INTO user_settings (user_id) VALUES (?)", (victim,))
    conn.execute("UPDATE user_settings SET avatar = ? WHERE user_id = ?",
                 (f'user_{victim}_avatar.png', victim))
    conn.commit()
    conn.close()
    kept = f'user_{victim}_avatar.png'
    leftover = f'user_{victim}_avatar.jpg'
    (avatars / kept).write_bytes(b'x')
    (avatars / leftover).write_bytes(b'x')

    client, _ = _signed_in_client(app_module, admin_id)
    with client.session_transaction() as sess:
        hdr = {'X-CSRF-Token': sess['_csrf_token']}
    resp = client.post(f'/api/users/{victim}/delete', json={}, headers=hdr)
    assert resp.status_code == 200
    assert sorted(os.listdir(avatars)) == []
