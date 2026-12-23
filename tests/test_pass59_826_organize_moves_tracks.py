"""PASS-59-826: organizing loose discs moves a .cue or .gdi with all its
tracks, or refuses when that cannot be done without breaking a disc.
"""
import pytest

from routes import reports
from tests.test_pass59_rom_tools import rom_client  # noqa: F401

DISCS = ['Game (Disc 1)', 'Game (Disc 2)']


@pytest.fixture
def psx(rom_client):  # noqa: F811
    post, roms = rom_client
    (roms / 'psx').mkdir()

    def organize(files):
        return post('/api/reports/organize-multidisc',
                    {'system': 'psx', 'name': 'Game', 'files': files}).get_json()
    return organize, roms / 'psx'


def _cue(folder, disc, track):
    (folder / f'{disc}.cue').write_text(f'FILE "{track}" BINARY\n  TRACK 01 MODE2/2352\n')


def _set(folder):
    """Two loose discs whose tracks carry no disc number."""
    for disc, track in zip(DISCS, ('first.bin', 'second.bin')):
        (folder / track).write_bytes(b'x')
        _cue(folder, disc, track)
    return [f'{d}.cue' for d in DISCS]


def test_a_cue_takes_its_tracks_with_it(psx):
    organize, folder = psx
    assert organize(_set(folder))['success'] is True
    assert sorted(p.name for p in (folder / 'Game').iterdir()) == [
        'Game (Disc 1).cue', 'Game (Disc 2).cue', 'first.bin', 'noload.txt', 'second.bin']
    assert (folder.parent / 'psx' / 'Game.m3u').read_text() == (
        'Game/Game (Disc 1).cue\nGame/Game (Disc 2).cue\n')


def test_a_gdi_takes_its_tracks_with_it(psx):
    organize, folder = psx
    for n, disc in enumerate(DISCS, 1):
        (folder / f'track{n}.raw').write_bytes(b'x')
        (folder / f'{disc}.gdi').write_text(f'1\n1 0 0 2352 track{n}.raw 0\n')
    found = reports._loose_disc_games('psx', str(folder))
    assert [g['files'] for g in found] == [[f'{d}.gdi' for d in DISCS]]
    assert organize(found[0]['files'])['success'] is True
    assert (folder / 'Game' / 'track1.raw').exists() and (folder / 'Game' / 'track2.raw').exists()


def _refused(organize, folder, files):
    before = sorted(p.name for p in folder.iterdir())
    reply = organize(files)
    assert reply['success'] is False and reply['error']
    assert sorted(p.name for p in folder.iterdir()) == before


def test_a_missing_track_refuses_the_game(psx):
    organize, folder = psx
    files = _set(folder)
    (folder / 'second.bin').unlink()
    _refused(organize, folder, files)


def test_a_track_another_sheet_names_refuses_the_game(psx):
    organize, folder = psx
    files = _set(folder)
    _cue(folder, 'Other', 'first.bin')
    _refused(organize, folder, files)


def test_a_track_whose_sheet_stays_behind_refuses_the_game(psx):
    organize, folder = psx
    for disc in DISCS:
        (folder / f'{disc}.bin').write_bytes(b'x')
    _cue(folder, 'Game', 'Game (Disc 1).bin')
    _refused(organize, folder, [f'{d}.bin' for d in DISCS])


def test_an_existing_track_in_the_folder_is_not_written_over(psx):
    organize, folder = psx
    files = _set(folder)
    (folder / 'Game').mkdir()
    (folder / 'Game' / 'second.bin').write_bytes(b'kept')
    assert organize(files)['success'] is False
    assert (folder / 'Game' / 'second.bin').read_bytes() == b'kept'
    assert (folder / 'Game (Disc 1).cue').exists() and (folder / 'first.bin').exists()


def test_one_disc_and_its_tracks_is_not_offered(psx):
    _organize, folder = psx
    (folder / 'Game (Disc 1) (Track 1).bin').write_bytes(b'x')
    _cue(folder, 'Game (Disc 1)', 'Game (Disc 1) (Track 1).bin')
    assert reports._loose_disc_games('psx', str(folder)) == []


def test_a_missing_track_is_named_with_its_sheet(psx):
    organize, folder = psx
    files = _set(folder)
    (folder / 'second.bin').unlink()
    error = organize(files)['error']
    assert 'Game (Disc 2).cue' in error and 'second.bin' in error


def test_a_shared_track_is_named_with_the_other_sheet(psx):
    organize, folder = psx
    files = _set(folder)
    _cue(folder, 'Other', 'first.bin')
    error = organize(files)['error']
    assert 'Other.cue' in error and 'first.bin' in error


def test_a_sheet_naming_no_track_is_named(psx):
    organize, folder = psx
    files = _set(folder)
    (folder / 'Game (Disc 1).cue').write_text('REM empty\n')
    assert 'Game (Disc 1).cue' in organize(files)['error']


def test_a_sheet_with_a_byte_order_mark_is_organized(psx):
    organize, folder = psx
    files = _set(folder)
    for name in files:
        (folder / name).write_text((folder / name).read_text(), encoding='utf-8-sig')
    assert organize(files)['success'] is True


def test_tracks_linked_from_another_folder_move_with_their_sheet(psx, tmp_path):
    organize, folder = psx
    files = _set(folder)
    elsewhere = tmp_path / 'other-drive'
    elsewhere.mkdir()
    (folder / 'first.bin').rename(elsewhere / 'first.bin')
    (folder / 'first.bin').symlink_to(elsewhere / 'first.bin')
    assert organize(files)['success'] is True
    assert (folder / 'Game' / 'first.bin').read_bytes() == b'x'
