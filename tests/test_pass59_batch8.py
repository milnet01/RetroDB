"""Batch 8 (PASS-59-668, 448, 451, 454, 456, 457): edit reachable on an
unscraped game, API error shapes, collection text caps, and buttons shown only
to roles that can use them.

Route tests use the throwaway schema conftest points RETRODB_DB_PATH at.
"""
import os
import sqlite3
from types import SimpleNamespace

import pytest

FOLDER = 'batch8'
VIEWER = {'id': 1, 'username': 'viewer-stub', 'role': 'viewer'}


@pytest.fixture
def db():
    import app  # noqa: F401 — builds the throwaway schema
    conn = sqlite3.connect(os.environ['RETRODB_DB_PATH'])
    conn.row_factory = sqlite3.Row
    conn.execute("INSERT OR IGNORE INTO users (id, username, password_hash, role) "
                 "VALUES (1, 'admin-stub', 'x', 'admin')")
    conn.execute("INSERT INTO systems (name, folder) VALUES ('Batch 8', ?)", (FOLDER,))
    sid = conn.execute("SELECT id FROM systems WHERE folder = ?", (FOLDER,)).fetchone()[0]
    gid = conn.execute(
        "INSERT INTO games (system_id, title, rom_path, scraped) VALUES (?, ?, ?, 0)",
        (sid, 'Unscraped Game', f'/nonexistent/{FOLDER}/Unscraped Game.zip')).lastrowid
    conn.commit()
    yield SimpleNamespace(conn=conn, sid=sid, gid=gid)
    conn.execute("DELETE FROM tags WHERE owner_id = 1")
    conn.execute("DELETE FROM lists WHERE owner_id = 1")
    conn.execute("DELETE FROM games WHERE system_id = ?", (sid,))
    conn.execute("DELETE FROM systems WHERE id = ?", (sid,))
    conn.commit()
    conn.close()


def _post(client, csrf, path, body):
    return client.post(path, json=body, headers={'X-CSRF-Token': csrf})


# --- PASS-59-448 -------------------------------------------------------------

@pytest.mark.parametrize('action', ['start', 'cancel'])
def test_hltb_bulk_refusal_answers_409(admin_test_client, monkeypatch, action):
    import routes.games_hltb as hltb
    monkeypatch.setattr(hltb.bulk_orchestrator, action,
                        lambda **_k: {'success': False, 'error': 'refused'})
    client, csrf = admin_test_client()
    resp = _post(client, csrf, f'/api/hltb/bulk/{action}', {})
    assert resp.status_code == 409
    assert resp.get_json()['success'] is False


def test_rename_of_missing_rom_does_not_echo_the_path(admin_test_client, db):
    client, csrf = admin_test_client()
    resp = _post(client, csrf, f'/api/rename-rom/{db.gid}', {'new_filename': 'New.zip'})
    assert resp.status_code == 404
    assert 'ROM file not found on disk' in resp.get_json()['error']
    assert '/nonexistent/' not in resp.get_data(as_text=True)


def test_rename_to_a_bad_name_is_422_with_field(admin_test_client, db):
    client, csrf = admin_test_client()
    resp = _post(client, csrf, f'/api/rename-rom/{db.gid}', {'new_filename': '../x.zip'})
    assert resp.status_code == 422
    assert resp.get_json()['field'] == 'new_filename'


def test_bad_completion_status_is_422_with_field(admin_test_client, db):
    client, csrf = admin_test_client()
    resp = _post(client, csrf, f'/api/game/{db.gid}/completion', {'status': 'nonsense'})
    assert resp.status_code == 422
    assert resp.get_json()['field'] == 'status'


def test_non_text_date_and_similar_games_are_dropped_not_500():
    from services.game_metadata_service import normalize_game_edit
    out = normalize_game_edit({'release_date': 2002, 'similar_games': 5})
    assert out['release_date'] is None
    assert out['similar_games'] is None


# --- PASS-59-451 -------------------------------------------------------------

def test_tag_name_longer_than_a_line_is_refused(admin_test_client, db):
    client, csrf = admin_test_client()
    resp = _post(client, csrf, '/api/tags', {'name': 'x' * 201})
    assert resp.status_code == 422
    assert resp.get_json()['field'] == 'name'
    assert _post(client, csrf, '/api/tags', {'name': 'x' * 200}).status_code in (200, 201)


def test_list_description_has_a_cap(admin_test_client, db):
    client, csrf = admin_test_client()
    resp = _post(client, csrf, '/api/lists', {'name': 'Batch 8', 'description': 'x' * 4001})
    assert resp.status_code == 422
    assert resp.get_json()['field'] == 'description'


# --- PASS-59-668 and 456 -----------------------------------------------------

EDIT_BUTTON = 'data-on-click="openEditModal"'
SELECT_BUTTON = 'id="bulkModeBtn"'


def test_unscraped_game_page_offers_edit_to_an_editor(admin_test_client, db):
    client, _ = admin_test_client()
    html = client.get(f'/game/{db.gid}').get_data(as_text=True)
    assert EDIT_BUTTON in html


def test_viewer_sees_no_edit_or_select(admin_test_client, db):
    client, _ = admin_test_client(user=VIEWER)
    assert EDIT_BUTTON not in client.get(f'/game/{db.gid}').get_data(as_text=True)
    assert SELECT_BUTTON not in client.get('/games').get_data(as_text=True)
    assert SELECT_BUTTON not in client.get(f'/system/{db.sid}').get_data(as_text=True)


def test_admin_still_sees_select(admin_test_client, db):
    client, _ = admin_test_client()
    assert SELECT_BUTTON in client.get('/games').get_data(as_text=True)
