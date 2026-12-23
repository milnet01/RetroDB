"""PASS-59-735: the PSN trophy searches match %, _ and \\ literally."""
import os
import sqlite3

import pytest


@pytest.fixture
def rows():
    import app  # noqa: F401 — builds the throwaway schema
    conn = sqlite3.connect(os.environ['RETRODB_DB_PATH'])
    conn.execute("INSERT OR IGNORE INTO users (id, username, password_hash, role) "
                 "VALUES (1, 'admin-stub', 'x', 'admin')")
    for i, title in enumerate(('Like735 100% Quest', 'Like735 1000 Quest')):
        conn.execute("INSERT INTO psn_games (npwr_id, user_id, title, platform) "
                     "VALUES (?, 1, ?, 'PS4')", (f'NPWR59735_0{i}', title))
    conn.execute("INSERT INTO systems (id, name, folder) VALUES (597350, 'L735', 'l735')")
    for title in ('Like735 100% Quest', 'Like735 1000 Quest'):
        conn.execute("INSERT INTO games (title, system_id, rom_path) VALUES (?, 597350, ?)",
                     (title, f'/l735/{title}'))
    conn.commit()
    yield
    conn.execute("DELETE FROM psn_games WHERE npwr_id LIKE 'NPWR59735%'")
    conn.execute("DELETE FROM games WHERE system_id = 597350")
    conn.execute("DELETE FROM systems WHERE id = 597350")
    conn.commit()
    conn.close()


@pytest.mark.parametrize('url,key', [
    ('/api/psn/games?search=Like735 100%25', 'games'),
    ('/api/psn/search-games?q=Like735 100%25', 'results'),
])
def test_a_percent_sign_is_matched_as_itself(rows, admin_test_client, url, key):
    client, _csrf = admin_test_client()
    found = client.get(url).get_json()[key]
    assert [g['title'] for g in found] == ['Like735 100% Quest']
