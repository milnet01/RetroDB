"""PASS-59-548: resetting or clearing games keeps arcade titles, removes
media and runs as one step; the bonus-disc sweep respects existing discs.
(L05-C01, L05-C02, L14-C02, L14-C03, L14-C04.)"""
import os
import sqlite3

import pytest

import config
from services import game_cleanup
from services.game_utils import reset_game_title_from_filename
from tests.test_pass59_249_bonus_discs import discs  # noqa: F401  (a fixture)


def test_auto_link_leaves_a_game_with_its_own_bonus_discs_alone(discs):  # noqa: F811
    client, csrf, add, conn, sid = discs
    add('Saga')
    holder = add('Saga (Bonus Disc)')       # matches the pattern, but holds a disc
    add('Saga Extras', is_bonus_disc=1, parent_game_id=holder)
    reply = client.post(f'/api/bonus-discs/auto-link?system_id={sid}', headers={'X-CSRF-Token': csrf})
    assert reply.status_code == 200
    assert conn.execute("SELECT is_bonus_disc FROM games WHERE id = ?", (holder,)).fetchone()[0] in (0, None)


def test_a_parent_titled_with_an_en_dash_is_found(discs):  # noqa: F811
    client, _csrf, add, _conn, _sid = discs
    parent = add('Persona 2 – Eternal Punishment')
    disc = add('Persona 2 Eternal Punishment (Bonus Disc)')
    reply = client.get(f'/api/bonus-discs/potential-parents/{disc}')
    assert parent in [p['id'] for p in reply.get_json()['parents']]


@pytest.fixture
def arcade_game(admin_test_client):
    import app  # noqa: F401 — builds the throwaway schema
    conn = sqlite3.connect(os.environ['RETRODB_DB_PATH'])
    row = conn.execute("SELECT id FROM systems WHERE folder = 'mame'").fetchone()
    sid = row[0] if row else conn.execute(
        "INSERT INTO systems (name, folder) VALUES ('Arcade 548', 'mame')").lastrowid
    gid = conn.execute(
        "INSERT INTO games (system_id, title, rom_path, title_locked) VALUES (?, ?, ?, 0)",
        (sid, 'Dyger (Korea set 1)', '/roms/mame/dyger548.zip')).lastrowid
    conn.commit()
    yield conn, gid
    conn.execute("DELETE FROM games WHERE id = ?", (gid,))
    if not row:
        conn.execute("DELETE FROM systems WHERE id = ?", (sid,))
    conn.commit()
    conn.close()


def test_a_reset_keeps_an_arcade_title_and_locks_it(arcade_game):
    conn, gid = arcade_game
    assert reset_game_title_from_filename(gid) == 'Dyger (Korea set 1)'
    title, locked = conn.execute("SELECT title, title_locked FROM games WHERE id = ?", (gid,)).fetchone()
    assert (title, locked) == ('Dyger (Korea set 1)', 1)


@pytest.fixture
def library(admin_test_client):
    import app  # noqa: F401
    conn = sqlite3.connect(os.environ['RETRODB_DB_PATH'])
    conn.execute("INSERT INTO systems (name, folder) VALUES ('Test 548', 'p548_sys')")
    sid = conn.execute("SELECT id FROM systems WHERE folder = 'p548_sys'").fetchone()[0]
    made = []

    def add(rom_path, **cols):
        cols = {'system_id': sid, 'title': 'G548', 'rom_path': rom_path, **cols}
        gid = conn.execute(f"INSERT INTO games ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                           tuple(cols.values())).lastrowid
        conn.commit()
        made.append(gid)
        return gid
    yield conn, add
    conn.execute("DROP TRIGGER IF EXISTS t548")
    conn.execute("DELETE FROM games WHERE system_id = ?", (sid,))
    conn.execute("DELETE FROM systems WHERE id = ?", (sid,))
    conn.commit()
    conn.close()


def _boxart(name):
    path = os.path.join(config.IMAGE_PATH, 'boxart', name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as fh:
        fh.write(b'x')
    return path


def test_clearing_clz_imports_removes_their_pictures_and_refreshes_filters(library, monkeypatch):
    _conn, add = library
    path = _boxart('548_clz.png')
    add('clz_import/548', boxart='548_clz.png')
    refreshed = []
    monkeypatch.setattr('services.game_query.invalidate_filter_cache', lambda: refreshed.append(1))
    assert game_cleanup.clear_clz_imports()[0] >= 1
    assert not os.path.exists(path)
    assert refreshed


def test_removing_missing_roms_removes_their_pictures(library, tmp_path):
    _conn, add = library
    (tmp_path / 'still_here.bin').write_bytes(b'x')
    path = _boxart('548_missing.png')
    add(str(tmp_path / 'gone.bin'), boxart='548_missing.png')
    removed, _preview = game_cleanup.clean_missing_roms()
    assert removed >= 1
    assert not os.path.exists(path)


def test_a_failed_clz_clear_changes_nothing(library):
    conn, add = library
    clz = add('clz_import/548b')
    child = add('/roms/p548/child.iso', parent_game_id=clz, is_bonus_disc=1)
    conn.execute("CREATE TRIGGER t548 BEFORE DELETE ON games WHEN old.rom_path LIKE 'clz_import/%' "
                 "BEGIN SELECT RAISE(ABORT, 'refused'); END")
    conn.commit()
    with pytest.raises(sqlite3.Error):
        game_cleanup.clear_clz_imports()
    assert conn.execute("SELECT parent_game_id FROM games WHERE id = ?", (child,)).fetchone()[0] == clz
