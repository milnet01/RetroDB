"""PASS-59-845 — the ROM tools never lose a file or leave a broken playlist."""
import errno
import io
import threading
import zipfile

import pytest

from services import disc_files, rom_rename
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
