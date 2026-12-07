"""PASS-59-360: first-run setup stays shut once it has been done.

settings.json alone decided whether setup was done, so a damaged or deleted
file reopened the unauthenticated wizard, and /api/setup then renamed the
admin and set a new password. Setup also accepted a request with no admin
password (leaving admin/admin), stripped the password it saved (so a
trailing space could never be typed again), and the bootstrap admin was
re-seeded whenever no admin row existed.
"""

import sqlite3

import pytest


def _make_db(path, users):
    conn = sqlite3.connect(path)
    conn.execute("""CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT UNIQUE,
        display_name TEXT, password_hash TEXT, role TEXT, is_active INTEGER DEFAULT 1,
        force_password_change INTEGER DEFAULT 0)""")
    conn.execute("CREATE TABLE user_settings (user_id INTEGER, timezone TEXT)")
    for username, role, fpc in users:
        conn.execute("INSERT INTO users (username, display_name, password_hash, role, "
                     "force_password_change) VALUES (?, ?, 'x', ?, ?)",
                     (username, username, role, fpc))
    conn.commit()
    conn.close()


def _users(path):
    conn = sqlite3.connect(path)
    try:
        return conn.execute("SELECT username, password_hash FROM users ORDER BY id").fetchall()
    finally:
        conn.close()


@pytest.fixture
def setup_env(monkeypatch, tmp_path):
    import app as app_module
    import settings_manager

    def _make(users, *, read_failed=False):
        db = tmp_path / 'retrodb.db'
        _make_db(db, users)
        monkeypatch.setattr(app_module.config, 'DB_PATH', str(db))
        monkeypatch.setattr(app_module.config, 'BASE_DIR', str(tmp_path))
        monkeypatch.setattr(app_module.config, 'ROM_PATH', '', raising=False)
        monkeypatch.setattr('app.atomic_write_json', lambda *a, **k: None)
        monkeypatch.setattr(settings_manager, 'load_settings', lambda: {})
        monkeypatch.setattr(settings_manager, 'save_settings', lambda s: True)
        monkeypatch.setattr(settings_manager, '_settings_read_failed', read_failed)
        client = app_module.app.test_client()
        with client.session_transaction() as sess:
            sess['_csrf_token'] = 'tok'
        return client, str(db)
    return _make


def _post_setup(client, **body):
    payload = {'license_accepted': True, 'admin_username': 'boss',
               'admin_password': 'abcdefghijkl'}
    payload.update(body)
    return client.post('/api/setup', json=payload, headers={'X-CSRF-Token': 'tok'})


def test_a_damaged_settings_file_does_not_reopen_setup(setup_env):
    client, db = setup_env([('admin', 'admin', 1)], read_failed=True)
    before = _users(db)
    resp = _post_setup(client)
    assert resp.status_code == 403, resp.get_json()
    assert _users(db) == before
    assert client.get('/setup').status_code == 302


def test_a_deleted_settings_file_does_not_reopen_setup(setup_env):
    """A finished install has an account whose password was chosen."""
    client, db = setup_env([('owner', 'admin', 0)])
    before = _users(db)
    resp = _post_setup(client)
    assert resp.status_code == 403, resp.get_json()
    assert _users(db) == before


def test_a_fresh_install_still_opens_setup(setup_env):
    client, db = setup_env([('admin', 'admin', 1)])
    resp = _post_setup(client)
    assert resp.status_code == 200, resp.get_json()
    assert _users(db)[0][0] == 'boss'


@pytest.mark.parametrize('missing', ['admin_username', 'admin_password'])
def test_setup_refuses_to_finish_without_an_admin_login(setup_env, missing):
    client, db = setup_env([('admin', 'admin', 1)])
    before = _users(db)
    resp = _post_setup(client, **{missing: ''})
    assert resp.status_code == 400, resp.get_json()
    assert _users(db) == before


def test_setup_keeps_the_password_exactly_as_typed(setup_env):
    from services.auth import verify_password
    client, db = setup_env([('admin', 'admin', 1)])
    resp = _post_setup(client, admin_password='  twelve chars  ')
    assert resp.status_code == 200, resp.get_json()
    stored = _users(db)[0][1]
    assert verify_password('  twelve chars  ', stored)


def test_bootstrap_admin_is_seeded_only_into_an_empty_install(monkeypatch, tmp_path):
    from services import database_init
    db = tmp_path / 'retrodb.db'
    _make_db(db, [('kid', 'viewer', 0)])
    monkeypatch.setattr(database_init.config, 'DB_PATH', str(db))
    database_init.ensure_user_tables()
    assert [u for u, _ in _users(db)] == ['kid']


def test_bootstrap_admin_is_seeded_into_an_empty_install(monkeypatch, tmp_path):
    from services import database_init
    db = tmp_path / 'retrodb.db'
    monkeypatch.setattr(database_init.config, 'DB_PATH', str(db))
    database_init.ensure_user_tables()
    assert [u for u, _ in _users(db)] == ['admin']
