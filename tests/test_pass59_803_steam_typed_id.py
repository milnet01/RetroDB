"""PASS-59-803: a saved Steam key works with a Steam ID typed on the import
page, and never with another account's saved ID."""
import json
import sqlite3
from types import SimpleNamespace

import pytest

import config
from scraper import scrape_steam

MEMBER = {'id': 9803, 'username': 'steam-803', 'role': 'viewer'}
ADMIN = {'id': 9804, 'username': 'steam-803-admin', 'role': 'admin'}


@pytest.fixture
def fetch(admin_test_client, monkeypatch, tmp_path):
    """fetch(user, saved_key, saved_id, body) -> (status, [(key, id) asked for])."""
    import app  # noqa: F401  (builds the throwaway DB's schema)
    shared = tmp_path / 'scraper_settings.json'
    shared.write_text(json.dumps(
        {'api_keys': {'steam_api_key': 'SHAREDKEY', 'steam_id': '999'}}))
    monkeypatch.setattr(config, 'SCRAPER_SETTINGS_FILE', str(shared))
    used = []
    monkeypatch.setattr(scrape_steam, 'get_owned_games',
                        lambda key, sid: used.append((key, sid)) or [])
    conn = sqlite3.connect(config.DB_PATH)

    def run(user, saved_key, saved_id, body):
        conn.execute("INSERT OR IGNORE INTO users (id, username, role) VALUES (?, ?, ?)",
                     (user['id'], user['username'], user['role']))
        conn.execute("INSERT OR REPLACE INTO user_settings (user_id, steam_api_key, steam_id) "
                     "VALUES (?, ?, ?)", (user['id'], saved_key, saved_id))
        conn.commit()
        client, csrf = admin_test_client(user=user)
        reply = client.post('/api/steam/fetch-library', json=body,
                            headers={'X-CSRF-Token': csrf})
        assert 'OWNKEY' not in reply.get_data(as_text=True)
        return reply.status_code, used

    yield run
    for user in (MEMBER, ADMIN):
        conn.execute("DELETE FROM user_settings WHERE user_id = ?", (user['id'],))
        conn.execute("DELETE FROM users WHERE id = ?", (user['id'],))
    conn.commit()
    conn.close()


def test_a_member_with_a_key_and_no_saved_id_uses_the_typed_id(fetch):
    _, used = fetch(MEMBER, 'OWNKEY', '', {'steam_id': '123'})
    assert used == [('OWNKEY', '123')]


def test_a_member_with_a_key_and_no_id_at_all_is_asked_for_the_id(fetch):
    status, used = fetch(MEMBER, 'OWNKEY', '', {})
    assert status == 400 and used == []


def test_an_admin_with_only_a_key_uses_it_with_the_typed_id(fetch):
    _, used = fetch(ADMIN, 'OWNKEY', '', {'steam_id': '123'})
    assert used == [('OWNKEY', '123')]


def test_an_admin_with_only_a_key_and_no_typed_id_keeps_the_shared_pair(fetch):
    _, used = fetch(ADMIN, 'OWNKEY', '', {})
    assert used == [('SHAREDKEY', '999')]


# PASS-59-816 -- a key typed with no ID
def test_an_admins_own_key_is_not_paired_with_the_shared_id(fetch):
    status, used = fetch(ADMIN, 'OWNKEY', '', {'steam_api_key': 'TYPEDKEY'})
    assert status == 400 and used == []


def test_a_key_replacing_the_shared_one_keeps_the_shared_id(fetch):
    _, used = fetch(ADMIN, '', '', {'steam_api_key': 'TYPEDKEY'})
    assert used == [('TYPEDKEY', '999')]


@pytest.mark.parametrize('user', [MEMBER, ADMIN])
def test_a_typed_key_uses_the_callers_own_saved_id(fetch, user):
    _, used = fetch(user, '', '555', {'steam_api_key': 'TYPEDKEY'})
    assert used == [('TYPEDKEY', '555')]


@pytest.mark.parametrize('saved_key, message', [
    ('OWNKEY', 'Steam ID not saved. Add it under Settings → My Profile.'),
    ('', 'Steam credentials not configured'),
])
def test_one_games_sync_says_when_only_the_id_is_missing(fetch, saved_key, message):
    fetch(MEMBER, saved_key, '', {})
    from services.jobs.platform_sync import steam_account_problem
    assert steam_account_problem(MEMBER['id'], 'Steam credentials not configured') == message


# PASS-59-816 -- what a sync says when only the ID is missing
EDITOR = {'id': 9805, 'username': 'steam-803-editor', 'role': 'editor'}


@pytest.fixture
def steam_game():
    conn = sqlite3.connect(config.DB_PATH)
    sid = conn.execute("INSERT INTO systems (name, folder) VALUES ('Steam 803', 'steam803')"
                       ).lastrowid
    gid = conn.execute("INSERT INTO games (system_id, title, rom_path, steam_app_id) "
                       "VALUES (?, 'Steam 803', '/roms/steam-803', '5970803')", (sid,)).lastrowid
    conn.commit()
    yield gid
    conn.execute("DELETE FROM games WHERE id = ?", (gid,))
    conn.execute("DELETE FROM systems WHERE id = ?", (sid,))
    conn.execute("DELETE FROM users WHERE id = ?", (EDITOR['id'],))
    conn.execute("DELETE FROM user_settings WHERE user_id = ?", (EDITOR['id'],))
    conn.commit()
    conn.close()


ACCOUNTS = [
    # caller, their key, install-wide key, where the message sends them
    (EDITOR, 'OWNKEY', '', 'Settings → My Profile'),
    (ADMIN, '', 'SHAREDKEY', 'Settings → Scraping'),
]


def _account(fetch, tmp_path, user, own_key, shared_key):
    (tmp_path / 'scraper_settings.json').write_text(json.dumps(
        {'api_keys': {'steam_api_key': shared_key, 'steam_id': ''}}))
    fetch(user, own_key, '', {})


@pytest.mark.parametrize('user, own_key, shared_key, place', ACCOUNTS)
def test_one_games_sync_names_where_the_id_is_saved(
        fetch, admin_test_client, steam_game, tmp_path, user, own_key, shared_key, place):
    _account(fetch, tmp_path, user, own_key, shared_key)
    client, csrf = admin_test_client(user=user)
    reply = client.post(f'/api/steam-achievements/sync/{steam_game}',
                        headers={'X-CSRF-Token': csrf})
    assert reply.status_code == 400
    assert reply.get_json()['error'] == f'Steam ID not saved. Add it under {place}.'


@pytest.mark.parametrize('user, own_key, shared_key, place', ACCOUNTS)
def test_the_bulk_sync_names_where_the_id_is_saved(
        fetch, monkeypatch, steam_game, tmp_path, user, own_key, shared_key, place):
    from services.jobs import platform_sync
    _account(fetch, tmp_path, user, own_key, shared_key)
    monkeypatch.setattr(platform_sync, '_fill_from_steam_store', lambda game: None)
    monkeypatch.setattr(platform_sync, 'shutdown_requested',
                        SimpleNamespace(wait=lambda s: None))
    for name in ('persist_job_start', 'persist_job_progress', 'persist_job_complete'):
        monkeypatch.setattr(platform_sync, name, lambda *a, **k: None)
    job = platform_sync.SteamSyncJob()
    job._user_id, job.running = user['id'], True
    job._run_sync()
    assert job.get_status()['note'] == (
        f'Steam ID not saved (add it under {place}): only store details were filled.')
