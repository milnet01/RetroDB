"""Regression pins for the PR #21 review follow-up: logo refresh roots,
bonus-disc unmark, and 400 (not 500) on a bad JSON body.
"""
import os
import sqlite3
from types import SimpleNamespace

import pytest

FOLDER = 'reviewfollowup'


@pytest.fixture
def db():
    import app  # noqa: F401 — builds the throwaway schema
    conn = sqlite3.connect(os.environ['RETRODB_DB_PATH'])
    conn.row_factory = sqlite3.Row
    conn.execute("INSERT INTO systems (name, folder) VALUES ('Review Followup', ?)", (FOLDER,))
    sid = conn.execute("SELECT id FROM systems WHERE folder = ?", (FOLDER,)).fetchone()[0]
    conn.commit()
    yield SimpleNamespace(conn=conn, sid=sid)
    conn.execute("DELETE FROM games WHERE system_id = ?", (sid,))
    conn.execute("DELETE FROM systems WHERE id = ?", (sid,))
    conn.commit()
    conn.close()


def _game(d, title, **cols):
    cols = {'rom_path': f'/roms/{FOLDER}/{title}.zip', **cols}
    cur = d.conn.execute(
        f"INSERT INTO games (system_id, title, {', '.join(cols)}) "
        f"VALUES (?, ?, {', '.join('?' * len(cols))})",
        (d.sid, title, *cols.values()))
    d.conn.commit()
    return cur.lastrowid


def _touch(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, 'wb').close()


@pytest.mark.parametrize('bundled', [False, True])
def test_refresh_logos_finds_imported_logo_first(db, admin_test_client, monkeypatch,
                                                 tmp_path, bundled):
    """An ES-DE logo imported under IMAGE_PATH is found, and wins over a bundled one."""
    import config
    image_path, static_path = tmp_path / 'user_images', tmp_path / 'bundle_static'
    monkeypatch.setattr(config, 'IMAGE_PATH', str(image_path))
    monkeypatch.setattr(config, 'STATIC_PATH', str(static_path))
    _touch(str(image_path / 'systems' / f'{FOLDER}.webp'))
    if bundled:
        _touch(str(static_path / 'images' / 'systems' / f'{FOLDER}.png'))
    from scraper import scrape_esde
    monkeypatch.setattr(scrape_esde, 'import_system_logos', lambda: 0)

    client, csrf = admin_test_client()
    resp = client.post('/api/refresh-system-logos', headers={'X-CSRF-Token': csrf})
    assert resp.status_code == 200, resp.get_data(as_text=True)[:300]
    logo = db.conn.execute("SELECT logo FROM systems WHERE id = ?", (db.sid,)).fetchone()['logo']
    assert logo == f'{FOLDER}.webp'


def test_refresh_logos_imports_from_esde_first(db, admin_test_client, monkeypatch, tmp_path):
    """PASS-59-311: the one logos button copies ES-DE's logos in, then records them."""
    import config
    from scraper import scrape_esde
    image_path = tmp_path / 'user_images'
    monkeypatch.setattr(config, 'IMAGE_PATH', str(image_path))
    monkeypatch.setattr(config, 'STATIC_PATH', str(tmp_path / 'bundle_static'))

    def fake_import():
        _touch(str(image_path / 'systems' / f'{FOLDER}.svg'))
        return 1
    monkeypatch.setattr(scrape_esde, 'import_system_logos', fake_import)

    client, csrf = admin_test_client()
    resp = client.post('/api/refresh-system-logos', headers={'X-CSRF-Token': csrf})
    assert resp.status_code == 200, resp.get_data(as_text=True)[:300]
    assert resp.get_json()['imported'] == 1
    logo = db.conn.execute("SELECT logo FROM systems WHERE id = ?", (db.sid,)).fetchone()['logo']
    assert logo == f'{FOLDER}.svg'


def test_unmark_bonus_disc_clears_parent(db, admin_test_client):
    parent = _game(db, 'Parent Game')
    bonus = _game(db, 'Parent Game (Bonus Disc)', is_bonus_disc=1, parent_game_id=parent)
    client, csrf = admin_test_client()
    resp = client.post('/api/bonus-discs/mark', json={'game_id': bonus, 'is_bonus': False},
                       headers={'X-CSRF-Token': csrf})
    assert resp.status_code == 200
    row = db.conn.execute("SELECT is_bonus_disc, parent_game_id FROM games WHERE id = ?",
                          (bonus,)).fetchone()
    assert (row['is_bonus_disc'], row['parent_game_id']) == (0, None)


@pytest.mark.parametrize('method,url', [
    ('post', '/api/update-system-type'),
    ('post', '/api/dropdown-options/region'),
    ('post', '/api/settings/paths'),
    ('post', '/api/controllers'),
    ('put', '/api/controllers/1'),
    ('post', '/api/systems/1/default-controllers'),
    ('post', '/api/systems/1/default-controller'),
    ('post', '/api/bonus-discs/link'),
    ('post', '/api/bonus-discs/mark'),
])
@pytest.mark.parametrize('body', [None, [1, 2], 'text'])
def test_non_object_json_body_is_400(admin_test_client, method, url, body):
    client, csrf = admin_test_client()
    kwargs = {'data': 'null', 'content_type': 'application/json'} if body is None else {'json': body}
    resp = getattr(client, method)(url, headers={'X-CSRF-Token': csrf}, **kwargs)
    assert resp.status_code == 400, resp.get_data(as_text=True)[:300]


@pytest.mark.parametrize('method,url,body,status,error', [
    ('post', '/api/update-system-type', {'system_id': 999999999, 'system_type': None}, 404,
     'System not found'),
    ('post', '/api/dropdown-options/region', {'value': None}, 400, 'Value is required'),
    ('post', '/api/controllers', {'name': None, 'manufacturer': None}, 400,
     'Controller name is required'),
    ('put', '/api/controllers/999999999',
     {'name': 'x', 'description': None, 'button_layout': None}, 404, 'Controller not found'),
])
def test_null_string_field_is_handled_not_500(admin_test_client, method, url, body, status,
                                              error):
    """A null text field gets the route's own answer: its status and, for a
    refusal, its error text (a renamed or blocked route would answer 404/405)."""
    client, csrf = admin_test_client()
    resp = getattr(client, method)(url, json=body, headers={'X-CSRF-Token': csrf})
    text = resp.get_data(as_text=True)[:300]
    assert resp.status_code == status, text
    data = resp.get_json()
    assert data['success'] is (error is None), text
    if error:
        assert data['error'] == error, text
