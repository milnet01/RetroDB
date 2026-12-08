"""PASS-59-370 — a picture file another game or a wishlist item still names
is never deleted for one game's sake.

Review 2026-12-07: the Edit form checked only the same column of other
games (A11#10), Delete Screenshot checked nothing (A11#11), and the WebP
migration never looked at the wishlist (A05#12).
"""
import os
import sqlite3

import pytest
from PIL import Image

from services.database import execute, query
from tests.test_pass59_175_edit_media import _post, _stored_boxart, edit_game  # noqa: F401
from tests.test_webp_migrate import webp_env  # noqa: F401


@pytest.fixture
def wishlist_row():
    made = []

    def add(**cols):
        names = ', '.join(['title', *cols])
        made.append(execute(f"INSERT INTO wishlist ({names}) VALUES ({', '.join('?' * (len(cols) + 1))})",
                            ('PASS-59-370 wish', *cols.values())))
        return made[-1]
    yield add
    for wid in made:
        execute("DELETE FROM wishlist WHERE id = ?", (wid,))


# --- A11#10: the Edit form's removal -------------------------------------------

def test_removed_boxart_kept_while_a_wishlist_item_shows_it(admin_test_client, edit_game,  # noqa: F811
                                                            wishlist_row):
    game_id, folder, row = edit_game
    client, csrf = admin_test_client()
    name, path = _stored_boxart(game_id, folder)
    wishlist_row(boxart=name)
    rv = _post(client, csrf, game_id, remove_boxart='1')
    assert rv.status_code == 200
    assert row()['boxart'] is None
    assert os.path.exists(path), 'the wishlist item lost its picture'


def test_removed_boxart_still_goes_when_nothing_else_names_it(admin_test_client, edit_game):  # noqa: F811
    game_id, folder, row = edit_game
    client, csrf = admin_test_client()
    _name, path = _stored_boxart(game_id, folder)
    rv = _post(client, csrf, game_id, remove_boxart='1')
    assert rv.status_code == 200
    assert not os.path.exists(path)


# --- A11#11: Delete Screenshot -------------------------------------------------

@pytest.fixture
def shot(tmp_path, monkeypatch, setup_complete):
    import config
    monkeypatch.setattr(config, 'IMAGE_PATH', str(tmp_path))
    (tmp_path / 'screenshots').mkdir()
    system_id = execute("INSERT INTO systems (name, folder) VALUES ('P370 Shots', 'p370shots')")
    gids = [execute("INSERT INTO games (title, system_id, rom_path) VALUES (?, ?, ?)",
                    (f'P370 Shot {n}', system_id, f'p370-{n}.bin')) for n in (1, 2)]
    name = f'{gids[0]}_ss1.png'
    Image.new('RGB', (40, 30), (n := 90, n, n)).save(tmp_path / 'screenshots' / name)
    execute("UPDATE games SET screenshots = ? WHERE id = ?", (name, gids[0]))
    yield gids, name, tmp_path / 'screenshots' / name
    for gid in gids:
        execute("DELETE FROM games WHERE id = ?", (gid,))
    execute("DELETE FROM systems WHERE id = ?", (system_id,))


def _delete_shot(admin_test_client, gid, name):
    client, csrf = admin_test_client()
    resp = client.post(f'/api/delete-screenshot/{gid}', json={'screenshot': name},
                       headers={'X-CSRF-Token': csrf})
    assert resp.status_code == 200, resp.get_data(as_text=True)[:300]


def test_deleted_screenshot_kept_while_another_game_names_it(shot, admin_test_client):
    (gid, other), name, path = shot
    execute("UPDATE games SET screenshots = ? WHERE id = ?", (name, other))
    _delete_shot(admin_test_client, gid, name)
    assert query("SELECT screenshots FROM games WHERE id = ?", (gid,), one=True)['screenshots'] is None
    assert path.exists(), 'the other game lost its screenshot'


def test_deleted_screenshot_kept_while_a_wishlist_item_names_it(shot, admin_test_client, wishlist_row):
    (gid, _other), name, path = shot
    wishlist_row(screenshots=name)
    _delete_shot(admin_test_client, gid, name)
    assert path.exists()


def test_deleted_screenshot_goes_when_nothing_else_names_it(shot, admin_test_client):
    (gid, _other), name, path = shot
    _delete_shot(admin_test_client, gid, name)
    assert not path.exists()


# --- A05#12: WebP migration -----------------------------------------------------

def test_webp_migration_keeps_an_original_a_wishlist_item_names(webp_env):  # noqa: F811
    from services.jobs.webp_migrate import _build_work_list, _migrate_one
    conn = sqlite3.connect(str(webp_env['db_path']))
    conn.execute("CREATE TABLE wishlist (id INTEGER PRIMARY KEY, title TEXT, boxart TEXT, "
                 "boxart_3d TEXT, screenshots TEXT, fanart TEXT, video TEXT, manual TEXT)")
    conn.execute("INSERT INTO wishlist (title, boxart) VALUES ('Wish', 'w.jpg')")
    conn.commit()
    conn.close()
    original = webp_env['write_image']('boxart', 'w.jpg', fmt='JPEG')
    game_id = webp_env['insert_game'](boxart='w.jpg')
    items, _ = _build_work_list()
    assert _migrate_one(items[0])[0] == 'converted'
    assert webp_env['read_game'](game_id)['boxart'] == 'w.webp'
    assert original.exists(), 'the wishlist item lost its picture'
