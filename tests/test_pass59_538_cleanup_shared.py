"""PASS-59-538: removing a game, listing its media and reloading it each have
one shared copy (L05-F09, L14-F06, L07-F25, L05-F14, L14-F07)."""
import os
import sqlite3

import pytest

from services import game_cleanup, media_cleanup
from services.game_utils import derive_title_from_filename, reset_game_title_from_filename

COMPUTER_FILE = '/roms/p538_sys/Elite (1985)(Firebird).zip'


@pytest.fixture
def library(admin_test_client):
    import app  # noqa: F401 - builds the throwaway schema
    conn = sqlite3.connect(os.environ['RETRODB_DB_PATH'])
    conn.execute("INSERT INTO systems (name, folder, system_type) VALUES ('Test 538', 'p538_sys', 'computer')")
    sid = conn.execute("SELECT id FROM systems WHERE folder = 'p538_sys'").fetchone()[0]

    def add(rom_path, **cols):
        cols = {'system_id': sid, 'title': 'G538', 'rom_path': rom_path, **cols}
        gid = conn.execute(f"INSERT INTO games ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                           tuple(cols.values())).lastrowid
        conn.commit()
        return gid
    yield conn, add
    conn.execute("DELETE FROM games WHERE system_id = ?", (sid,))
    conn.execute("DELETE FROM systems WHERE id = ?", (sid,))
    conn.commit()
    conn.close()


def _spy(monkeypatch, module, calls):
    real = game_cleanup.delete_games_detached

    def spy(conn, ids):
        calls.append(list(ids))
        return real(conn, ids)
    monkeypatch.setattr(module, 'delete_games_detached', spy)


def test_the_delete_route_uses_the_shared_unlink_then_delete(library, admin_test_client, monkeypatch):
    conn, add = library
    parent = add('/roms/p538_sys/parent.zip')
    child = add('/roms/p538_sys/child.zip', parent_game_id=parent, is_bonus_disc=1)
    calls = []
    import routes.games_media as gm
    _spy(monkeypatch, gm, calls)
    client, csrf = admin_test_client()
    reply = client.delete(f'/api/delete-game/{parent}', headers={'X-CSRF-Token': csrf})
    assert reply.status_code == 200, reply.get_data(as_text=True)
    assert calls == [[parent]]
    row = conn.execute("SELECT parent_game_id, is_bonus_disc FROM games WHERE id = ?", (child,)).fetchone()
    assert tuple(row) == (None, 0)


def test_bulk_removals_use_the_shared_unlink_then_delete(library, monkeypatch):
    conn, add = library
    parent = add('clz_import/538')
    child = add('/roms/p538_sys/c.zip', parent_game_id=parent, is_bonus_disc=1)
    calls = []
    _spy(monkeypatch, game_cleanup, calls)
    game_cleanup.clear_clz_imports()
    assert [parent] in calls
    assert tuple(conn.execute("SELECT parent_game_id, is_bonus_disc FROM games WHERE id = ?",
                              (child,)).fetchone()) == (None, 0)


def test_media_queries_read_the_one_column_list():
    assert media_cleanup.GAMES_MEDIA_SQL.split(', ') == list(media_cleanup._GAMES_MEDIA_COLUMNS)
    assert media_cleanup.WISHLIST_MEDIA_SQL.split(', ') == list(media_cleanup._WISHLIST_MEDIA_COLUMNS)
    import inspect
    import routes.maintenance as maintenance
    src = inspect.getsource(maintenance)
    assert 'boxart_back, video, manual' not in src


def test_a_title_reset_follows_the_system_type_set_on_the_systems_page(library):
    conn, add = library
    assert (derive_title_from_filename(COMPUTER_FILE, True)
            != derive_title_from_filename(COMPUTER_FILE, False))
    gid = add(COMPUTER_FILE)
    assert reset_game_title_from_filename(gid) == derive_title_from_filename(COMPUTER_FILE, True)


def test_the_game_page_reloads_through_the_shared_loader():
    import routes.games as games
    from services.ai_fill import load_game
    assert games.load_game is load_game
