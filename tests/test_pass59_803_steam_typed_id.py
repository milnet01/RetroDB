"""PASS-59-803: a saved Steam key works with a Steam ID typed on the import
page, and never with another account's saved ID."""
import json
import sqlite3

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
