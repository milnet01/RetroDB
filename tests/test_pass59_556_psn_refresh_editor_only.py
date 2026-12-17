"""PASS-59-556 (L31-F06): the PSN game page's single-game Refresh button shows
only to a user who can edit, like its playtime and link buttons. Every other
achievement and trophy game page already hides its editor-only buttons."""
import os
import sqlite3

import pytest

NPWR = 'NPWR59556_00'
VIEWER = {'id': 1, 'username': 'viewer-stub', 'role': 'viewer'}


@pytest.fixture
def psn_row():
    import app  # noqa: F401 — builds the throwaway schema
    conn = sqlite3.connect(os.environ['RETRODB_DB_PATH'])
    conn.execute("INSERT OR IGNORE INTO users (id, username, password_hash, role) "
                 "VALUES (1, 'admin-stub', 'x', 'admin')")
    conn.execute("DELETE FROM psn_games WHERE npwr_id = ?", (NPWR,))
    conn.execute("INSERT INTO psn_games (npwr_id, user_id, title, platform) "
                 "VALUES (?, 1, 'Viewer Quest', 'PS4')", (NPWR,))
    conn.commit()
    yield
    conn.execute("DELETE FROM psn_games WHERE npwr_id = ?", (NPWR,))
    conn.commit()
    conn.close()


def _page(admin_test_client, user=None):
    client, _csrf = admin_test_client(user=user)
    response = client.get(f'/psn-trophies/{NPWR}')
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert 'Viewer Quest' in html  # the real detail page, not a redirect
    return html


def test_a_viewer_does_not_see_the_refresh_button(psn_row, admin_test_client):
    assert 'id="refreshBtn"' not in _page(admin_test_client, VIEWER)


def test_an_editor_sees_the_refresh_button(psn_row, admin_test_client):
    assert 'id="refreshBtn"' in _page(admin_test_client)
