"""Batch 22 (2026-12-10) — core and database fixes (PASS-59-377, 438, 439,
453, 520, 524).

Every database write goes to a copy of the test database in tmp_path.
"""
import errno
import json
import os
import sqlite3
import threading
import time

import pytest

import config

REPLACEMENT = chr(0xFFFD)


@pytest.fixture
def tmp_db(tmp_path, monkeypatch):
    """A copy of the migrated test database, used by every connection."""
    path = tmp_path / 'retrodb.db'
    src = sqlite3.connect(config.DB_PATH)
    dst = sqlite3.connect(path)
    src.backup(dst)
    src.close()
    dst.close()
    monkeypatch.setattr(config, 'DB_PATH', str(path))
    return path


def _client(app_module, csrf='tok'):
    client = app_module.app.test_client()
    with client.session_transaction() as sess:
        sess['_csrf_token'] = csrf
    client.environ_base['HTTP_X_CSRF_TOKEN'] = csrf
    return client


# --- PASS-59-438: sign-in limits and account edits ----------------------------

def test_a_burst_of_simultaneous_wrong_passwords_gets_five_guesses(monkeypatch, setup_complete):
    """A01#6: the check and the count are one step, so parallel guesses
    cannot all pass the check before any is counted."""
    import app as app_module
    import routes.auth as auth_mod
    from services import security
    monkeypatch.setitem(app_module.app.config, 'TESTING', True)
    monkeypatch.setattr(auth_mod, 'query',
                        lambda *a, **k: {'id': 7, 'password_hash': 'h', 'role': 'admin'})

    def slow_wrong(_pw, _h):
        time.sleep(0.3)
        return False
    monkeypatch.setattr(auth_mod, 'verify_password', slow_wrong)
    security._login_attempts.pop('127.0.0.1', None)
    n = 8
    gate = threading.Barrier(n)
    codes = []

    def attempt():
        client = _client(app_module)
        gate.wait()
        codes.append(client.post('/api/login', json={'user_id': 7, 'password': 'x'}).status_code)
    threads = [threading.Thread(target=attempt) for _ in range(n)]
    try:
        for t in threads:
            t.start()
        for t in threads:
            t.join(10)
    finally:
        security._login_attempts.pop('127.0.0.1', None)
    assert sorted(codes) == [401] * 5 + [429] * 3, codes


def test_a_sign_in_that_is_not_a_guess_hands_its_attempt_back():
    from services import security
    ip = 'test-release'
    security._login_attempts.pop(ip, None)
    for _ in range(10):
        assert security.reserve_login_attempt(ip)
        security.release_login_attempt(ip)
    security._login_attempts.pop(ip, None)


def test_two_admins_demoting_each_other_at_once_leave_one_admin(tmp_db, monkeypatch, setup_complete):
    """A01#9: the count and the change share one write lock."""
    import app as app_module
    import routes.auth as auth_mod
    conn = sqlite3.connect(tmp_db)
    conn.execute("UPDATE users SET is_active = 0 WHERE role = 'admin'")
    ids = []
    for name in ('race-a', 'race-b'):
        ids.append(conn.execute(
            "INSERT INTO users (username, display_name, password_hash, role, is_active) "
            "VALUES (?, ?, 'h', 'admin', 1)", (name, name)).lastrowid)
    conn.commit()
    conn.close()

    # Hold each request after an admin count until both have counted: the
    # interleaving that let both pass before.
    gate = threading.Barrier(2, timeout=3)
    real_query = auth_mod.query

    def query_then_wait(sql, *a, **k):
        result = real_query(sql, *a, **k)
        if 'COUNT(*)' in sql and "role = 'admin'" in sql:
            try:
                gate.wait()
            except threading.BrokenBarrierError:
                pass
        return result
    monkeypatch.setattr(auth_mod, 'query', query_then_wait)
    monkeypatch.setattr(app_module, 'get_user_settings', lambda _uid: None)
    monkeypatch.setitem(app_module.app.config, 'TESTING', True)
    users = {i: {'id': i, 'username': f'u{i}', 'role': 'admin'} for i in ids}
    # Each thread signs in as one admin and demotes the other.
    local = threading.local()
    monkeypatch.setattr(app_module, 'get_current_user', lambda: local.user)
    codes = []

    def demote(me, other):
        local.user = users[me]
        client = _client(app_module)
        with client.session_transaction() as sess:
            sess['user_id'] = me
        codes.append(client.post(f'/api/users/{other}/update', json={'role': 'editor'}).status_code)
    threads = [threading.Thread(target=demote, args=(ids[0], ids[1])),
               threading.Thread(target=demote, args=(ids[1], ids[0]))]
    for t in threads:
        t.start()
    for t in threads:
        t.join(10)
    conn = sqlite3.connect(tmp_db)
    admins = conn.execute("SELECT COUNT(*) FROM users WHERE role = 'admin' AND is_active = 1").fetchone()[0]
    conn.close()
    assert admins == 1, codes
    assert sorted(codes) == [200, 403], codes


def test_user_settings_refuse_a_list_body_and_an_unknown_time_zone(admin_test_client):
    """A01#11."""
    client, csrf = admin_test_client()
    headers = {'X-CSRF-Token': csrf}
    resp = client.post('/api/users/settings', json=['timezone'], headers=headers)
    assert resp.status_code < 500, resp.status_code
    resp = client.post('/api/users/settings', json={'timezone': 'Mars/Olympus'}, headers=headers)
    assert resp.status_code == 422, resp.get_data(as_text=True)[:200]


def test_setup_refuses_the_root_folder_as_the_library(tmp_db, monkeypatch):
    """A01#3: the wizard checks folders as the Settings page does, before
    anything is saved."""
    import app as app_module
    monkeypatch.setitem(app_module.app.config, 'TESTING', True)
    monkeypatch.setattr(app_module, '_setup_is_done', lambda: False)
    saved = []
    monkeypatch.setattr(app_module.settings_manager, 'save_settings', lambda s: saved.append(s) or True)
    before = sqlite3.connect(tmp_db).execute("SELECT COUNT(*) FROM users").fetchone()[0]
    resp = _client(app_module).post('/api/setup', json={
        'license_accepted': True, 'admin_username': 'boss',
        'admin_password': 'a-long-password-1', 'rom_path': '/'})
    assert resp.status_code == 400, resp.get_data(as_text=True)[:200]
    assert not saved
    after = sqlite3.connect(tmp_db).execute("SELECT COUNT(*) FROM users").fetchone()[0]
    assert after == before


# --- PASS-59-439: start-up and file saves --------------------------------------

def test_user_table_bootstrap_takes_the_write_lock_before_its_first_probe(tmp_db, monkeypatch):
    """A02#10: the probes and the changes they decide run under one write
    lock, so a second copy starting at once cannot add the same column or
    seed a second admin. Two processes racing cannot be staged in a test;
    the statement order is what decides it."""
    from services import database_init
    statements = []
    real_connect = sqlite3.connect

    def traced_connect(*a, **k):
        conn = real_connect(*a, **k)
        conn.set_trace_callback(statements.append)
        return conn
    monkeypatch.setattr(database_init.sqlite3, 'connect', traced_connect)
    database_init.ensure_user_tables()
    first_lock = next(i for i, s in enumerate(statements) if s.strip().upper() == 'BEGIN IMMEDIATE')
    first_probe = next(i for i, s in enumerate(statements) if 'table_info' in s or 'CREATE TABLE' in s)
    assert first_lock < first_probe, statements[:6]


def test_a_disk_error_on_fsync_fails_the_save_and_keeps_the_old_file(tmp_path, monkeypatch):
    """A02#11."""
    from services import atomic_io
    target = tmp_path / 'settings.json'
    target.write_text('{"old": true}')

    def failing_fsync(_fd):
        raise OSError(errno.EIO, 'I/O error')
    monkeypatch.setattr(atomic_io.os, 'fsync', failing_fsync)
    with pytest.raises(OSError):
        atomic_io.atomic_write_json(str(target), {'new': True})
    assert json.loads(target.read_text()) == {'old': True}
    assert [p.name for p in tmp_path.iterdir()] == ['settings.json']


def test_a_filesystem_without_fsync_still_saves(tmp_path, monkeypatch):
    from services import atomic_io
    target = tmp_path / 'settings.json'

    def no_fsync(_fd):
        raise OSError(errno.EINVAL, 'Invalid argument')
    monkeypatch.setattr(atomic_io.os, 'fsync', no_fsync)
    atomic_io.atomic_write_json(str(target), {'new': True})
    assert json.loads(target.read_text()) == {'new': True}


# --- PASS-59-453: logs and backup lists ----------------------------------------

@pytest.fixture
def logs_dir(tmp_path, monkeypatch):
    import log_manager
    d = tmp_path / 'logs'
    d.mkdir()
    monkeypatch.setattr(log_manager, 'LOGS_DIR', str(d))
    return d


def test_a_log_read_error_does_not_show_the_server_path(logs_dir, monkeypatch):
    """A14#12."""
    import builtins
    import log_manager
    (logs_dir / 'system_2026-12-10.log').write_text('line\n')
    real_open = builtins.open

    def refusing_open(path, *a, **k):
        if str(path).startswith(str(logs_dir)):
            raise PermissionError(13, 'Permission denied', str(path))
        return real_open(path, *a, **k)
    monkeypatch.setattr(builtins, 'open', refusing_open)
    lines = log_manager.get_log_content('system_2026-12-10.log')
    assert lines and not any(str(logs_dir) in line for line in lines), lines


def test_a_log_with_a_damaged_character_opens(logs_dir):
    """A14#13: not reported as missing."""
    import log_manager
    (logs_dir / 'system_2026-12-10.log').write_bytes(b'ok \xff\xfe bad\n')
    text = log_manager.get_full_log_content('system_2026-12-10.log')
    assert text is not None and 'ok' in text and 'bad' in text
    assert log_manager.get_log_content('system_2026-12-10.log') == [f'ok {REPLACEMENT * 2} bad\n']


def test_a_huge_log_shows_its_end_only(logs_dir):
    """A14#15."""
    import log_manager
    (logs_dir / 'system_2026-12-10.log').write_text(
        ''.join(f'line {i}\n' for i in range(20000)))
    text = log_manager.get_full_log_content('system_2026-12-10.log', max_bytes=1000)
    assert len(text) <= 1000 and text.endswith('line 19999\n')
    assert text.startswith('line ')


def test_old_logs_that_cannot_be_removed_are_logged(logs_dir, monkeypatch, caplog):
    """A14#14."""
    import log_manager
    old = logs_dir / 'system_2020-01-01.log'
    old.write_text('x')
    os.utime(old, (0, 0))

    def refuse(_path):
        raise PermissionError(13, 'Permission denied')
    monkeypatch.setattr(log_manager.os, 'remove', refuse)
    with caplog.at_level('WARNING'):
        assert log_manager.clear_old_logs(days=1) == 0
    assert 'system_2020-01-01.log' in caplog.text


def test_log_list_times_carry_their_offset(logs_dir):
    """A14#16: the modified time is UTC with its offset, like the file's date."""
    import log_manager
    (logs_dir / 'system_2026-12-10.log').write_text('x')
    (entry,) = log_manager.get_log_files()
    assert entry['modified'].endswith('+00:00'), entry['modified']


def test_backup_times_show_in_the_viewers_time_zone(tmp_db, admin_test_client, monkeypatch):
    """A14#17."""
    import app as app_module
    backups = tmp_db.parent / 'backups'
    backups.mkdir()
    f = backups / 'retrodb_backup_20260101_120000.db'
    f.write_bytes(b'x')
    os.utime(f, (1767268800, 1767268800))  # 2026-01-01 12:00:00 UTC
    client, csrf = admin_test_client()
    monkeypatch.setattr(app_module, 'get_user_settings', lambda _uid: {'timezone': 'Asia/Tokyo'})
    data = client.get('/api/backups').get_json()
    assert data['backups'][0]['date'] == '2026-01-01 21:00:00', data


# --- PASS-59-377: speed -----------------------------------------------------------

def test_last_scraped_follows_the_scrape_history(tmp_db):
    """PF01#5: kept by triggers, so the dashboard reads one indexed column.
    A manual entry is not a scrape, and malformed history never fails a write."""
    conn = sqlite3.connect(tmp_db)
    system = conn.execute("SELECT id FROM systems LIMIT 1").fetchone()
    if system is None:
        conn.execute("INSERT INTO systems (name, folder) VALUES ('T', 't')")
        system = conn.execute("SELECT id FROM systems LIMIT 1").fetchone()
    history = [{'timestamp': '2026-01-02T00:00:00', 'primary_source': 'igdb'},
               {'timestamp': '2026-05-05T00:00:00', 'primary_source': 'manual'}, 'junk']
    gid = conn.execute("INSERT INTO games (system_id, title, rom_path, scrape_history) "
                       "VALUES (?, 'T', '/x/t.rom', ?)", (system[0], json.dumps(history))).lastrowid
    read = lambda: conn.execute("SELECT last_scraped FROM games WHERE id = ?", (gid,)).fetchone()[0]
    assert read() == '2026-01-02T00:00:00'
    conn.execute("UPDATE games SET scrape_history = ? WHERE id = ?",
                 (json.dumps(history + [{'date': '2026-03-03', 'primary_source': 'rawg'}]), gid))
    assert read() == '2026-03-03'
    conn.execute("UPDATE games SET scrape_history = 'not json' WHERE id = ?", (gid,))
    assert read() is None
    plan = ' '.join(r[3] for r in conn.execute(
        "EXPLAIN QUERY PLAN SELECT id FROM games WHERE last_scraped IS NOT NULL "
        "ORDER BY last_scraped DESC LIMIT 5"))
    assert 'idx_games_last_scraped' in plan, plan
    conn.close()


def test_image_requests_skip_the_user_lookup(app_client, monkeypatch):
    """PF01#4: no sign-in queries for a picture, and a missing one gets a
    plain 404, not the page shell."""
    import app as app_module
    calls = []
    monkeypatch.setattr(app_module, 'get_current_user', lambda: calls.append(1))
    resp = app_client.get('/static/images/no-such-picture-batch22.png')
    assert resp.status_code == 404
    assert calls == []
    assert b'<html' not in resp.data.lower()
