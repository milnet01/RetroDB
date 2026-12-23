"""PASS-59-750: the PSN trophies page shows its sync controls only to an editor."""
import os
import sqlite3

import pytest

from routes import trophies

VIEWER = {'id': 1, 'username': 'viewer-stub', 'role': 'viewer'}
CONTROLS = ('data-on-click="syncTrophies"', 'id="psnBulkModeBtn"', 'id="psnBulkRefreshBtn"')


@pytest.fixture
def psn_row(monkeypatch):
    import app  # noqa: F401 — builds the throwaway schema
    monkeypatch.setattr(trophies, '_psn_setting', lambda key: 'stub')
    conn = sqlite3.connect(os.environ['RETRODB_DB_PATH'])
    conn.execute("INSERT OR IGNORE INTO users (id, username, password_hash, role) "
                 "VALUES (1, 'admin-stub', 'x', 'admin')")
    conn.execute("DELETE FROM psn_games WHERE user_id = 1")
    conn.commit()

    def add():
        conn.execute("INSERT INTO psn_games (npwr_id, user_id, title, platform) "
                     "VALUES ('NPWR59750_00', 1, 'Sync Quest', 'PS4')")
        conn.commit()
    yield add
    conn.execute("DELETE FROM psn_games WHERE user_id = 1")
    conn.commit()
    conn.close()


def _page(admin_test_client, user=None):
    client, _csrf = admin_test_client(user=user)
    response = client.get('/psn-trophies')
    assert response.status_code == 200
    return response.get_data(as_text=True)


@pytest.mark.parametrize('games', [False, True])
def test_a_viewer_sees_no_sync_control(psn_row, admin_test_client, games):
    if games:
        psn_row()
    html = _page(admin_test_client, VIEWER)
    assert not [c for c in CONTROLS if c in html]
    assert 'to fetch your trophy data' not in html


def test_an_editor_sees_the_sync_controls(psn_row, admin_test_client):
    psn_row()
    html = _page(admin_test_client)
    assert not [c for c in CONTROLS if c not in html]


def test_an_editor_with_no_trophies_sees_sync(psn_row, admin_test_client):
    assert 'data-on-click="syncTrophies"' in _page(admin_test_client)
