"""PASS-59-840 — name mode never groups two different games."""
import pytest

from tests.test_pass59_237_disc_files import _cue, dup_scan  # noqa: F401
from tests.test_pass59_rom_tools import rom_client  # noqa: F401
from tests._versions_util import vdb  # noqa: F401


def _delete(post, task_id, path):
    resp = post('/api/rom-tools/duplicate-finder/delete',
                {'task_id': task_id, 'files': [str(path)]})
    return resp.get_json()['results']


def _put(path, data=b'same'):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def test_name_mode_keeps_two_games_of_disc_gdi_apart(dup_scan):
    _post, roms, run = dup_scan
    for game in ('Game A', 'Game B'):
        folder = roms / 'dreamcast' / game
        _put(folder / 'track01.bin', game.encode())
        (folder / 'disc.gdi').write_text('1\n1 0 4 2352 track01.bin 0\n')
    assert run('name')[1] == []


def test_name_mode_keeps_one_name_on_two_systems_apart(dup_scan):
    _post, roms, run = dup_scan
    _put(roms / 'snes' / 'Aladdin (USA).zip', b'one')
    _put(roms / 'megadrive' / 'Aladdin (USA).zip', b'two')
    assert run('name')[1] == []


def test_name_mode_still_groups_copies_of_a_generic_name(dup_scan):
    _post, roms, run = dup_scan
    _put(roms / 'psx' / 'Game' / 'disc.iso', b'one')
    _put(roms / 'psx' / 'copy' / 'Game' / 'disc.iso', b'two')
    assert len(run('name')[1]) == 1


def test_delete_never_repoints_a_game_to_another_system(dup_scan, vdb):  # noqa: F811
    post, roms, run = dup_scan
    owned = _put(roms / 'snes' / 'Aladdin.zip')
    other = _put(roms / 'megadrive' / 'Aladdin.zip')
    gid = vdb.game('Aladdin', rom_path=str(owned))
    task_id, groups = run('hash')
    assert len(groups) == 1
    results = _delete(post, task_id, owned)
    assert results['deleted'] == 0, results
    assert owned.exists() and other.exists()
    row = vdb.conn.execute('SELECT rom_path FROM games WHERE id = ?', (gid,)).fetchone()
    assert row[0] == str(owned)
