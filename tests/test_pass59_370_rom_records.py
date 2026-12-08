"""PASS-59-370 — ROM tools and renames keep files and game records in step.

Review 2026-12-07 (lanes A10, A11, A13). A tool that deletes, converts or
renames a file must leave the game row pointing at a file that exists, or
Clean Missing ROMs later deletes the game with its metadata.

No chdman runs: subprocess calls are stubbed. A "locked database" is a
trigger that aborts the one UPDATE the test needs to fail.
"""
import os

import pytest

from tests.test_pass59_rom_tools import rom_client  # noqa: F401
from tests.test_pass59_119_rom_tools import _fake_chdman, _inline_threads
from tests.test_pass59_237_disc_files import _cue
from tests._versions_util import vdb  # noqa: F401


def _path(vdb, gid):  # noqa: F811
    row = vdb.conn.execute('SELECT rom_path FROM games WHERE id = ?', (gid,)).fetchone()
    return row[0] if row else None


@pytest.fixture
def lock_row(vdb):  # noqa: F811
    """lock_row(game_id, column): every UPDATE of that column on that game
    fails, as it would on a locked database."""
    made = []

    def lock(game_id, column='rom_path'):
        name = f'p370_lock_{len(made)}'
        vdb.conn.execute(f"CREATE TRIGGER {name} BEFORE UPDATE OF {column} ON games "
                         f"WHEN OLD.id = {int(game_id)} "
                         "BEGIN SELECT RAISE(ABORT, 'database is locked'); END")
        vdb.conn.commit()
        made.append(name)
    yield lock
    for name in made:
        vdb.conn.execute(f'DROP TRIGGER IF EXISTS {name}')
    vdb.conn.commit()


# --- A10#2: duplicate delete when the kept copy is a game too ---------------

@pytest.fixture
def dup_pair(rom_client, vdb):  # noqa: F811
    import routes.tools as tools
    post, roms = rom_client
    a, b = roms / 'Game (USA).sfc', roms / 'Game (Europe).sfc'
    for f in (a, b):
        f.write_bytes(b'same')
    task_id = 'dup-59370'
    tools._rom_tool_tasks[task_id] = {
        'task_id': task_id, 'task_type': 'duplicate_scan', 'status': 'completed',
        'results': {'groups': [{'files': [{'path': str(a)}, {'path': str(b)}]}]},
        'logs': []}

    def delete():
        return post('/api/rom-tools/duplicate-finder/delete',
                    {'task_id': task_id, 'files': [str(a)]}).get_json()['results']
    yield delete, a, b
    tools._rom_tool_tasks.pop(task_id, None)


def test_duplicate_delete_merges_the_game_into_the_kept_copy(dup_pair, vdb):  # noqa: F811
    delete, a, b = dup_pair
    gone = vdb.game('Game', rom_path=str(a), publisher='Nintendo')
    kept = vdb.game('Game', rom_path=str(b))
    vdb.conn.execute("INSERT INTO user_game_status (user_id, game_id, status, set_by) "
                     "VALUES (1, ?, 'completed', 'hand')", (gone,))
    vdb.conn.commit()
    try:
        results = delete()
        assert (results['deleted'], results['failed']) == (1, 0), results
        assert not a.exists() and b.exists()
        assert _path(vdb, gone) is None
        row = vdb.conn.execute('SELECT rom_path, publisher FROM games WHERE id = ?',
                               (kept,)).fetchone()
        assert tuple(row) == (str(b), 'Nintendo')
        status = vdb.conn.execute('SELECT status FROM user_game_status WHERE game_id = ?',
                                  (kept,)).fetchone()
        assert status and status[0] == 'completed'
    finally:
        vdb.conn.execute('DELETE FROM user_game_status WHERE game_id IN (?, ?)', (gone, kept))
        vdb.conn.commit()


def test_duplicate_delete_keeps_the_file_when_the_game_cannot_follow(dup_pair, vdb):  # noqa: F811
    delete, a, b = dup_pair
    vdb.game('Game', rom_path=str(a))
    vdb.game('Game', rom_path=str(b), sid=vdb.sid2)   # another system: no merge
    results = delete()
    assert (results['deleted'], results['failed']) == (0, 1), results
    assert a.exists()


def test_duplicate_delete_keeps_the_file_when_the_database_fails(dup_pair, vdb, lock_row):  # noqa: F811
    delete, a, _b = dup_pair
    gid = vdb.game('Game', rom_path=str(a))
    lock_row(gid)
    results = delete()
    assert results['deleted'] == 0
    assert a.exists() and _path(vdb, gid) == str(a)


# --- A10#3: CHD convert over an existing .chd that is a game ----------------

def test_chd_convert_over_an_existing_game_finishes_the_run(rom_client, monkeypatch, vdb):  # noqa: F811
    import routes.tools as tools
    post, roms = rom_client
    monkeypatch.setattr(tools.shutil, 'which', lambda _p: '/usr/bin/chdman')
    _inline_threads(monkeypatch)
    _fake_chdman(monkeypatch)
    game_cue = _cue(roms / 'Game.cue', 'Game.bin')
    (roms / 'Game.chd').write_bytes(b'OLD')
    other_cue = _cue(roms / 'Other.cue', 'Other.bin')
    from_cue = vdb.game('Game', rom_path=str(game_cue), developer='Sega')
    chd = vdb.game('Game', rom_path=str(roms / 'Game.chd'))
    other = vdb.game('Other', rom_path=str(other_cue))
    resp = post('/api/rom-tools/chd-converter/convert',
                {'files': [str(game_cue), str(other_cue)], 'skip_existing': False,
                 'delete_originals': True, 'verify': True})
    task = tools._rom_tool_tasks[resp.get_json()['task_id']]
    assert task['status'] == 'completed', task['logs']
    assert task['results']['converted'] == 2
    assert _path(vdb, from_cue) is None
    assert _path(vdb, chd) == str(roms / 'Game.chd')
    assert vdb.conn.execute('SELECT developer FROM games WHERE id = ?', (chd,)).fetchone()[0] == 'Sega'
    assert _path(vdb, other) == str(roms / 'Other.chd')


# --- A10#8 and A10#11: what CHD conversion may delete -----------------------

def test_a_chd_is_never_converted_onto_itself(tmp_path, monkeypatch):
    from scraper.rom_tools import convert_one_to_chd
    _fake_chdman(monkeypatch)
    src = tmp_path / 'Game.chd'
    src.write_bytes(b'OLD')
    result = convert_one_to_chd(str(src), 'chdman', do_verify=True,
                                delete_original=True, skip_existing=False)
    assert result['status'] == 'failed'
    assert src.read_bytes() == b'OLD'


def test_chd_delete_never_takes_a_playlist_a_cue_names(tmp_path, monkeypatch):
    from scraper.rom_tools import convert_one_to_chd
    _fake_chdman(monkeypatch)
    (tmp_path / 'Game.bin').write_bytes(b'track')
    m3u = tmp_path / 'Game.m3u'
    m3u.write_text('Game.cue\n')
    cue = tmp_path / 'Game.cue'
    cue.write_text('FILE "Game.bin" BINARY\n  TRACK 01 MODE2/2352\n'
                   'FILE "Game.m3u" BINARY\n  TRACK 02 AUDIO\n')
    result = convert_one_to_chd(str(cue), 'chdman', do_verify=True, delete_original=True)
    assert result['status'] == 'success'
    assert not (tmp_path / 'Game.bin').exists()
    assert m3u.read_text() == 'Game.chd\n'


# --- A11#1 and A13#4: renames ------------------------------------------------

_RENAMES = {
    'reports': lambda post, gid, ext: post('/api/reports/rename-rom',
                                           {'game_id': gid, 'new_name': f'Renamed (USA){ext}'}),
    'scraped': lambda post, gid, _ext: post('/api/reports/rename-to-scraped', {'game_id': gid}),
    'game page': lambda post, gid, ext: post(f'/api/rename-rom/{gid}',
                                             {'new_filename': f'Renamed (USA){ext}'}),
}


@pytest.fixture
def psx(rom_client):  # noqa: F811
    post, roms = rom_client
    psx_dir = roms / 'psx'
    psx_dir.mkdir()
    (psx_dir / 'systeminfo.txt').write_text('Supported file extensions:\n.bin .cue .m3u\n')
    return post, psx_dir


@pytest.mark.parametrize('route', _RENAMES)
def test_a_rename_the_database_refuses_is_undone(psx, vdb, lock_row, route):  # noqa: F811
    post, psx_dir = psx
    rom = psx_dir / 'Game.bin'
    rom.write_bytes(b'x')
    gid = vdb.game('Renamed', rom_path=str(rom))
    lock_row(gid)
    resp = _RENAMES[route](post, gid, '.bin')
    assert resp.get_json()['success'] is False
    assert rom.exists()
    assert sorted(p.name for p in psx_dir.iterdir()) == ['Game.bin', 'systeminfo.txt']
    assert _path(vdb, gid) == str(rom)


@pytest.fixture
def playlist(psx, vdb):  # noqa: F811
    post, psx_dir = psx
    folder = psx_dir / 'Game'
    folder.mkdir()
    discs = [folder / f'Game (Disc {n}).bin' for n in (1, 2)]
    for d in discs:
        d.write_bytes(b'x')
    m3u = psx_dir / 'Game.m3u'
    m3u.write_text('Game/Game (Disc 1).bin\nGame/Game (Disc 2).bin\n')
    gid = vdb.game('Renamed', rom_path=str(m3u))
    disc_ids = [vdb.game(f'Renamed Disc {n}', rom_path=str(d)) for n, d in enumerate(discs, 1)]
    return post, psx_dir, gid, disc_ids


@pytest.mark.parametrize('route', ['reports', 'scraped'])
def test_playlist_rename_moves_its_disc_games(playlist, vdb, route):  # noqa: F811
    post, psx_dir, gid, disc_ids = playlist
    resp = _RENAMES[route](post, gid, '.m3u')
    assert resp.status_code == 200, resp.get_json()
    new_m3u = _path(vdb, gid)
    assert os.path.exists(new_m3u) and new_m3u != str(psx_dir / 'Game.m3u')
    for disc_id in disc_ids:
        disc = _path(vdb, disc_id)
        assert os.path.exists(disc), disc
        assert os.path.dirname(disc) == os.path.splitext(new_m3u)[0]


@pytest.mark.parametrize('route', ['reports', 'scraped'])
def test_playlist_rename_the_database_refuses_is_undone(playlist, vdb, lock_row, route):  # noqa: F811
    post, psx_dir, gid, disc_ids = playlist
    lock_row(gid)
    resp = _RENAMES[route](post, gid, '.m3u')
    assert resp.get_json()['success'] is False
    assert sorted(p.name for p in psx_dir.iterdir()) == ['Game', 'Game.m3u', 'systeminfo.txt']
    assert (psx_dir / 'Game.m3u').read_text() == 'Game/Game (Disc 1).bin\nGame/Game (Disc 2).bin\n'
    assert [_path(vdb, d) for d in disc_ids] == [
        str(psx_dir / 'Game' / f'Game (Disc {n}).bin') for n in (1, 2)]


# --- A13#7: a merge never makes a game its own parent -----------------------

def test_merge_never_makes_the_kept_game_its_own_parent(vdb):  # noqa: F811
    from services import duplicate_entries as de
    keep = vdb.game('Halo 2', rom_path='clz_import/xbox/Halo 2')
    gone = vdb.game('Halo 2', rom_path='psn_import/xbox/N1', parent_game_id=keep)
    assert de.merge(keep, [gone]) == 1
    row = vdb.conn.execute('SELECT parent_game_id FROM games WHERE id = ?', (keep,)).fetchone()
    assert row[0] is None


# --- A11#12: bulk edit writes statuses only with the rest -------------------

def _status(vdb, gid):  # noqa: F811
    row = vdb.conn.execute('SELECT status FROM user_game_status WHERE user_id = 1 AND game_id = ?',
                           (gid,)).fetchone()
    return row[0] if row else None


def test_bulk_edit_that_fails_leaves_statuses_alone(rom_client, vdb, lock_row):  # noqa: F811
    post, _roms = rom_client
    gid = vdb.game('Game')
    lock_row(gid, 'genre')
    try:
        resp = post('/api/games/bulk-edit',
                    {'game_ids': [gid], 'fields': {'completion_status': 'played', 'genre': 'RPG'}})
        assert resp.get_json()['success'] is False
        assert _status(vdb, gid) is None
    finally:
        vdb.conn.execute('DELETE FROM user_game_status WHERE game_id = ?', (gid,))
        vdb.conn.commit()


def test_bulk_edit_skips_a_game_that_is_gone(rom_client, vdb):  # noqa: F811
    post, _roms = rom_client
    gid = vdb.game('Game')
    missing = gid + 100000
    try:
        resp = post('/api/games/bulk-edit',
                    {'game_ids': [gid, missing], 'fields': {'completion_status': 'played'}})
        assert resp.status_code == 200, resp.get_json()
        assert _status(vdb, gid) == 'played'
        assert _status(vdb, missing) is None
    finally:
        vdb.conn.execute('DELETE FROM user_game_status WHERE game_id = ?', (gid,))
        vdb.conn.commit()


def test_bulk_edit_refuses_more_ids_than_select_all_reads(rom_client, vdb):  # noqa: F811
    # Past SQLite's parameter limit the existence check failed with a 500.
    post, _roms = rom_client
    gid = vdb.game('Game')
    resp = post('/api/games/bulk-edit',
                {'game_ids': [gid] + list(range(10**9, 10**9 + 40000)),
                 'fields': {'genre': 'RPG'}})
    assert resp.status_code == 400, resp.get_json()
    assert vdb.conn.execute('SELECT genre FROM games WHERE id = ?', (gid,)).fetchone()[0] is None


def test_duplicate_delete_keeps_the_game_when_the_file_cannot_go(rom_client, vdb):  # noqa: F811
    # A folder the server cannot write: the file stays, so its game must too.
    import routes.tools as tools
    post, roms = rom_client
    locked = roms / 'locked'
    locked.mkdir()
    a, b = locked / 'Game (USA).sfc', roms / 'Game (Europe).sfc'
    for f in (a, b):
        f.write_bytes(b'same')
    gone = vdb.game('Game', rom_path=str(a))
    kept = vdb.game('Game', rom_path=str(b))
    task_id = 'dup-59370-locked'
    tools._rom_tool_tasks[task_id] = {
        'task_id': task_id, 'task_type': 'duplicate_scan', 'status': 'completed',
        'results': {'groups': [{'files': [{'path': str(a)}, {'path': str(b)}]}]},
        'logs': []}
    locked.chmod(0o555)
    try:
        results = post('/api/rom-tools/duplicate-finder/delete',
                       {'task_id': task_id, 'files': [str(a)]}).get_json()['results']
    finally:
        locked.chmod(0o755)
        tools._rom_tool_tasks.pop(task_id, None)
    assert (results['deleted'], results['failed']) == (0, 1), results
    assert a.exists()
    assert _path(vdb, gone) == str(a) and _path(vdb, kept) == str(b)
