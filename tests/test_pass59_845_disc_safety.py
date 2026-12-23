"""PASS-59-845 — the ROM tools never lose a file or leave a broken playlist."""
import errno
import io
import threading
import time
import zipfile

import pytest

import routes.tools as tools
from services import disc_files, rom_rename
from tests.test_pass59_137_m3u_repoints_game import m3u  # noqa: F401
from tests.test_pass59_237_disc_files import dup_scan  # noqa: F401
from tests.test_pass59_840_folder_games import _delete
from tests.test_pass59_rom_tools import rom_client  # noqa: F401
from tests._versions_util import vdb  # noqa: F401


# --- one reader for every playlist line -------------------------------------

_LINES = [chr(0xfeff) + 'Game/d.chd', './Game/d.chd', '  Game/d.chd', 'Game\\d.chd']


@pytest.mark.parametrize('line', _LINES)
def test_a_renamed_folder_is_followed_however_the_line_is_written(tmp_path, line):
    m3u = tmp_path / 'Game.m3u'
    m3u.write_text(line + '\n', encoding='utf-8')
    rom_rename._rewrite_playlist(str(m3u), 'Game', 'New')
    assert disc_files.playlist_discs(str(m3u)) == [str(tmp_path / 'New' / 'd.chd')]


def test_a_backslash_line_names_its_disc(tmp_path):
    folder = tmp_path / 'Game'
    folder.mkdir()
    (folder / 'd.chd').write_bytes(b'x')
    m3u = tmp_path / 'Game.m3u'
    m3u.write_text('Game\\d.chd\n', encoding='utf-8')
    assert disc_files.playlists_naming(str(folder / 'd.chd')) == [str(m3u)]


# --- a .mds/.mdf pair is one disc -------------------------------------------

def test_an_mds_and_its_mdf_are_one_disc():
    from scraper.rom_tools import _drop_sheet_tracks
    names = ['Game (Disc 1).mds', 'Game (Disc 1).mdf', 'Alone.mdf']
    assert _drop_sheet_tracks(names, lambda _n: None) == [
        'Game (Disc 1).mds', 'Alone.mdf']


# --- Disk 2 comes before Disk 10 --------------------------------------------

def _archive(tmp_path, numbers):
    path = tmp_path / 'Game.zip'
    with zipfile.ZipFile(path, 'w') as zf:
        for n in numbers:
            zf.writestr(f'Game (Disk {n}).d64', b'x')
    return path


def _create(path):
    from scraper.rom_tools import ArchiveScanner, ROMToolsConfig
    return ArchiveScanner(ROMToolsConfig()).create_m3u_playlist(
        str(path), move_to_staging=False)


def test_an_extracted_playlist_lists_disks_in_number_order(tmp_path):
    result = _create(_archive(tmp_path, [1, 10, 2]))
    assert result['files'] == [f'Game/Game (Disk {n}).d64' for n in (1, 2, 10)]


def test_organizing_lists_disks_in_number_order(rom_client):  # noqa: F811
    post, roms = rom_client
    folder = roms / 'c64' / 'Game'
    folder.mkdir(parents=True)
    names = [f'Game (Disk {n}).d64' for n in (1, 2, 10)]
    for name in names:
        (folder / name).write_bytes(b'x')
    resp = post('/api/reports/organize-multidisc',
                {'system': 'c64', 'name': 'Game', 'files': names, 'in_folder': True})
    assert resp.get_json()['success'], resp.get_json()
    assert (roms / 'c64' / 'Game.m3u').read_text(encoding='utf-8').splitlines() == [
        f'Game/{n}' for n in names]


# --- a failed playlist write leaves nothing behind --------------------------

def test_a_full_disk_leaves_no_part_playlist_and_a_retry_works(tmp_path, monkeypatch):
    import scraper.rom_tools as rom_tools
    path = _archive(tmp_path, [1, 2])

    class FullDisk(io.StringIO):
        def write(self, _text):
            raise OSError(errno.ENOSPC, 'No space left on device')

    def full(name, mode='r', **kwargs):
        real = open(name, mode, **kwargs)
        if not str(name).endswith('.m3u'):
            return real
        real.close()
        return FullDisk()

    with monkeypatch.context() as broken:
        for module in (rom_tools, disc_files):
            broken.setattr(module, 'open', full, raising=False)
        assert _create(path)['success'] is False
    assert sorted(p.name for p in tmp_path.iterdir()) == ['Game.zip']
    assert _create(path)['success']


# --- no playlist when a disc has vanished -----------------------------------

@pytest.mark.parametrize('in_folder', [True, False])
def test_organizing_refuses_when_a_disc_has_vanished(rom_client, in_folder):  # noqa: F811
    post, roms = rom_client
    system = roms / 'c64'
    folder = system / 'Game'
    home = folder if in_folder else system
    home.mkdir(parents=True)
    (home / 'Game (Disk 1).d64').write_bytes(b'x')
    resp = post('/api/reports/organize-multidisc',
                {'system': 'c64', 'name': 'Game', 'in_folder': in_folder,
                 'files': ['Game (Disk 1).d64', 'Game (Disk 2).d64']}).get_json()
    assert resp['success'] is False and 'Game (Disk 2).d64' in resp['error']
    assert not (system / 'Game.m3u').exists()
    assert (home / 'Game (Disk 1).d64').exists()


# --- a sheet in the parent folder keeps its tracks --------------------------

def _parent_sheet(folder):
    (folder / 'Game').mkdir(parents=True)
    track = folder / 'Game' / 'Track 02.bin'
    track.write_bytes(b'audio')
    (folder / 'Game.cue').write_text('FILE "Game/Track 02.bin" BINARY\n',
                                     encoding='utf-8')
    return track


def test_a_sheet_in_the_folder_above_names_its_track(tmp_path):
    track = _parent_sheet(tmp_path)
    assert disc_files.sheets_naming(str(track)) == [str(tmp_path / 'Game.cue')]


@pytest.mark.parametrize('start, recursive', [('', True), ('Game', False)])
def test_the_duplicate_scan_leaves_a_parent_sheets_track_alone(
        dup_scan, start, recursive):  # noqa: F811
    post, roms, _run = dup_scan
    _parent_sheet(roms / 'psx')
    (roms / 'psx' / 'Game' / 'copy.bin').write_bytes(b'audio')
    task_id = post('/api/rom-tools/duplicate-finder/scan',
                   {'path': str(roms / 'psx' / start), 'method': 'hash',
                    'recursive': recursive}).get_json()['task_id']
    task = tools._rom_tool_tasks[task_id]
    for _ in range(200):
        if task['status'] != 'running':
            break
        time.sleep(0.02)
    assert task['status'] == 'completed' and task['results']['groups'] == []


# --- the game follows its playlist ------------------------------------------

@pytest.mark.parametrize('route', ['create-m3u', 'batch-create-m3u'])
def test_a_stale_game_on_the_playlist_path_does_not_orphan_the_archive_game(
        vdb, m3u, route):  # noqa: F811
    post, archive = m3u
    first, second = archive('One'), archive('Two')
    stale = vdb.game('Stale', rom_path=str(first.with_suffix('.m3u')))
    vdb.game('One', rom_path=str(first))
    two = vdb.game('Two', rom_path=str(second))
    paths = [first, second] if route == 'batch-create-m3u' else [first]
    body = ({'paths': [str(p) for p in paths]} if route == 'batch-create-m3u'
            else {'path': str(first), 'move_to_staging': True})
    post(route, body)
    rows = dict(vdb.conn.execute('SELECT id, rom_path FROM games').fetchall())
    assert rows[stale] == str(first.with_suffix('.m3u'))
    assert str(first) not in rows.values()
    if route == 'batch-create-m3u':
        assert rows[two] == str(second.with_suffix('.m3u'))


def test_a_batch_repoints_each_game_before_the_next_archive(vdb, m3u, monkeypatch):  # noqa: F811
    from scraper.rom_tools import ArchiveScanner
    post, archive = m3u
    first, second = archive('One'), archive('Two')
    one = vdb.game('One', rom_path=str(first))
    real, seen = ArchiveScanner.create_m3u_playlist, []

    def create(self, path, **kwargs):
        seen.append(vdb.conn.execute('SELECT rom_path FROM games WHERE id = ?',
                                     (one,)).fetchone()[0])
        return real(self, path, **kwargs)

    monkeypatch.setattr(ArchiveScanner, 'create_m3u_playlist', create)
    post('batch-create-m3u', {'paths': [str(first), str(second)]})
    assert seen == [str(first), str(first.with_suffix('.m3u'))]


# --- duplicate delete ---------------------------------------------------------

def test_two_deletes_at_once_keep_one_copy(dup_scan, monkeypatch):  # noqa: F811
    post, roms, run = dup_scan
    a, b = roms / 'a.sfc', roms / 'b.sfc'
    for f in (a, b):
        f.write_bytes(b'same')
    task_id = post('/api/rom-tools/duplicate-finder/scan',
                   {'path': str(roms), 'method': 'hash'}).get_json()['task_id']
    for _ in range(200):
        if tools._rom_tool_tasks[task_id]['status'] != 'running':
            break
        time.sleep(0.02)
    # Both requests reach the check together, unless one is held back.
    meet, real = threading.Barrier(2), tools._is_other_copy

    def check(kept, doomed):
        answer = real(kept, doomed)
        try:
            meet.wait(timeout=1)
        except threading.BrokenBarrierError:
            pass
        return answer

    monkeypatch.setattr(tools, '_is_other_copy', check)
    threads = [threading.Thread(target=_delete, args=(post, task_id, f)) for f in (a, b)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert [a.exists(), b.exists()].count(True) == 1


@pytest.mark.parametrize('changed', ['the kept copy', 'the deleted file', 'a kept track'])
def test_duplicate_delete_refuses_when_a_file_changed_since_the_scan(
        dup_scan, changed):  # noqa: F811
    post, roms, _run = dup_scan
    if changed == 'a kept track':
        files = []
        for name in ('a', 'b'):
            (roms / f'{name}.bin').write_bytes(b'whole disc')
            files.append(roms / f'{name}.cue')
            files[-1].write_text(f'FILE "{name}.bin" BINARY\n', encoding='utf-8')
        a, b = files
        target = roms / 'b.bin'
    else:
        a, b = roms / 'a.sfc', roms / 'b.sfc'
        for f in (a, b):
            f.write_bytes(b'whole game')
        target = b if changed == 'the kept copy' else a
    task_id = post('/api/rom-tools/duplicate-finder/scan',
                   {'path': str(roms), 'method': 'hash'}).get_json()['task_id']
    for _ in range(200):
        if tools._rom_tool_tasks[task_id]['status'] != 'running':
            break
        time.sleep(0.02)
    assert tools._rom_tool_tasks[task_id]['results']['groups']
    target.write_bytes(b'cut')
    results = _delete(post, task_id, a)
    assert (results['deleted'], results['failed']) == (0, 1)
    assert a.exists()
