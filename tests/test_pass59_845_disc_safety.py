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
