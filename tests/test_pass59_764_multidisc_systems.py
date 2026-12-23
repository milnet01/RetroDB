"""PASS-59-764: the Multi-Disc Organizer looks in every disc-based system, and
a .gdi or .cue counts with its tracks as one disc.
"""
import pytest

from routes import reports
from services.game_utils import DISC_SYSTEM_FOLDERS

# Systems the organizer does not offer: RetroDB sets up no emulator for them, or
# (psp) one with no playlist support.
NOT_OFFERED = ('tg-cd', 'neogeocdjp', 'amigacd32',
               'cdtv', 'cdi', 'atarijaguarcd', 'jaguarcd', 'fmtowns', 'psp', 'xbox',
               'xbox360')


# same_cdi lists m3u; the rest are segacd and saturn under other folder names.
@pytest.mark.parametrize('folder', ('cdimono1', 'megacd', 'megacdjp', 'saturnjp'))
def test_a_system_whose_core_opens_a_playlist_is_scanned(folder):
    assert folder in DISC_SYSTEM_FOLDERS


@pytest.mark.parametrize('folder', NOT_OFFERED)
def test_a_system_with_no_m3u_evidence_is_not_organized(folder):
    assert folder not in DISC_SYSTEM_FOLDERS


def _gdi_disc(folder, number):
    tracks = [f'Game (Disc {number}) (Track {t}).bin' for t in (1, 2)]
    for name in tracks:
        (folder / name).write_bytes(b'x')
    lines = [f'{t} 0 4 2352 "{name}" 0' for t, name in enumerate(tracks, 1)]
    (folder / f'Game (Disc {number}).gdi').write_text('2\n' + '\n'.join(lines) + '\n')


def test_a_folder_of_two_gdi_discs_lists_two_discs(tmp_path):
    game = tmp_path / 'Game'
    game.mkdir()
    _gdi_disc(game, 1)
    _gdi_disc(game, 2)
    found = reports._folders_without_playlist('dreamcast', str(tmp_path))
    assert [(g['disc_count'], g['files']) for g in found] == [
        (2, ['Game (Disc 1).gdi', 'Game (Disc 2).gdi'])]


def test_one_disc_with_its_tracks_is_not_a_multi_disc_game(tmp_path):
    game = tmp_path / 'Game'
    game.mkdir()
    _gdi_disc(game, 1)
    assert reports._folders_without_playlist('dreamcast', str(tmp_path)) == []
