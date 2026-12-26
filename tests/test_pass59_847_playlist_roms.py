"""PASS-59-847: a playlist of files its system reads is a game there, though the
system lists no .m3u (the tape sides of a ZX Spectrum game)."""
from pathlib import Path

import pytest

from routes import launch
from scraper import rom_tools, scan_roms
from services import disc_files, launch_resolver, rom_folder_check
from services.rom_scanner import rom_type_problem


@pytest.fixture
def spectrum(tmp_path):
    """make(entries, listed) -> the playlist, beside its folder of two sides."""
    def make(entries=('Game/Side A.tzx', 'Game/Side B.tzx'), listed='.tzx .zip'):
        folder = tmp_path / 'zxspectrum'
        (folder / 'Game').mkdir(parents=True)
        (folder / 'systeminfo.txt').write_text(f'Supported file extensions:\n{listed}\n')
        for name in ('Side A.tzx', 'Side B.tzx', '._Side A.tzx', 'notes.txt'):
            (folder / 'Game' / name).write_bytes(b'x')
        m3u = folder / 'Game.m3u'
        m3u.write_text(''.join(f'{e}\n' for e in entries))
        return m3u
    return make


def _scanned(m3u, types):
    return [name for _path, name in scan_roms._rom_entries(str(m3u.parent), False, types)]


def test_the_scan_the_report_and_play_all_take_it(spectrum):
    m3u = spectrum()
    root = str(m3u.parent.parent)
    assert _scanned(m3u, {'.tzx', '.zip'}) == ['Game.m3u']
    assert rom_folder_check.skipped_files(root) == []
    assert rom_type_problem(str(m3u), root) is None


@pytest.mark.parametrize('entries', [
    (), ('Game/notes.txt',), ('Game/Side A.tzx', 'Game/Gone.tzx')],
    ids=['names nothing', 'another type', 'a missing file'])
def test_any_other_playlist_is_still_skipped(spectrum, entries):
    m3u = spectrum(entries)
    root = str(m3u.parent.parent)
    assert _scanned(m3u, {'.tzx', '.zip'}) == []
    assert 'Game.m3u' in [p['filename'] for p in rom_folder_check.skipped_files(root)]
    assert rom_type_problem(str(m3u), root) is not None


def test_the_emulator_gets_the_first_real_file(spectrum):
    m3u = spectrum(('Game/._Side A.tzx', 'Game/Side A.tzx', 'Game/Side B.tzx'))
    got = launch_resolver._content_path({'binary_name': 'retroarch'}, '/cores/fuse_libretro.so', m3u)
    assert got == m3u.parent / 'Game' / 'Side A.tzx'


@pytest.mark.parametrize('listed,swaps', [('.tzx', False), ('.tzx .m3u', True)])
def test_next_disk_shows_only_where_the_emulator_got_the_list(spectrum, monkeypatch, listed, swaps):
    m3u = spectrum(listed=listed)
    monkeypatch.setattr(launch, 'query', lambda *a, **k: {
        'title': 'Game', 'rom_path': str(m3u), 'is_retroarch': 1, 'is_player': 0})
    handle = type('H', (), {'emulator_id': 1, 'game_id': 1, 'token': 't'})()
    assert launch._game_info(handle)['disk_swap'] is swaps


def test_a_mac_leftover_is_no_disc_and_its_line_stays(spectrum):
    m3u = spectrum(('Game/._Side A.tzx', 'Game/Side A.tzx'))
    assert [Path(p).name for p in disc_files.playlist_discs(str(m3u))] == ['Side A.tzx']
    new = m3u.parent / 'Game' / 'New.tzx'
    disc_files.rename_disc(str(m3u.parent / 'Game' / 'Side A.tzx'), str(new))
    assert m3u.read_text().splitlines() == ['Game/._Side A.tzx', 'Game/New.tzx']
    assert not rom_tools._is_rom_member('__MACOSX/._wario4.gba')
    assert rom_tools._is_rom_member('wario4.gba')
