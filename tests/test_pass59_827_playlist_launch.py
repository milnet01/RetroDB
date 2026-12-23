"""PASS-59-827: an emulator that opens no .m3u is handed the playlist's first
disc; one that opens it gets the playlist.
"""
from pathlib import Path

import pytest

from services import launch_resolver
from tests.test_launch_resolver import tmpdb  # noqa: F401  (fixture)
from tests.test_player_launch import playerdb  # noqa: F401  (fixture)


def _playlist(folder, *entries):
    (folder / 'Game').mkdir()
    for n in (1, 2):
        (folder / 'Game' / f'Game (Disc {n}).bin').write_bytes(b'x')
    m3u = folder / 'Game.m3u'
    m3u.write_text(''.join(f'{e}\n' for e in entries))
    return m3u


ENTRIES = ('Game/Gone.bin', 'Game/Game (Disc 1).bin', 'Game/Game (Disc 2).bin')


@pytest.mark.parametrize('binary', ['pcsx2-qt', 'rpcs3', 'cemu', 'PPSSPPSDL'])
def test_a_standalone_without_playlists_gets_the_first_disc(tmp_path, binary):
    m3u = _playlist(tmp_path, *ENTRIES)
    got = launch_resolver._content_path({'binary_name': binary}, '', m3u)
    assert got == tmp_path / 'Game' / 'Game (Disc 1).bin'


@pytest.mark.parametrize('core', ['neocd', 'ppsspp', 'yabasanshiro'])
def test_a_core_without_playlists_gets_the_first_disc(tmp_path, core):
    m3u = _playlist(tmp_path, *ENTRIES)
    got = launch_resolver._content_path(
        {'binary_name': 'retroarch'}, f'/cores/{core}_libretro.so', m3u)
    assert got == tmp_path / 'Game' / 'Game (Disc 1).bin'


@pytest.mark.parametrize('emu,core', [
    ({'binary_name': 'duckstation-qt'}, ''),
    ({'binary_name': 'dolphin-emu'}, ''),
    ({'binary_name': 'retroarch'}, '/cores/mednafen_saturn_libretro.so'),
])
def test_an_emulator_with_playlists_gets_the_playlist(tmp_path, emu, core):
    m3u = _playlist(tmp_path, *ENTRIES)
    assert launch_resolver._content_path(emu, core, m3u) == m3u


def test_a_playlist_with_no_disc_on_hand_is_left_as_it_is(tmp_path):
    m3u = _playlist(tmp_path, 'Game/Gone.bin')
    assert launch_resolver._content_path({'binary_name': 'rpcs3'}, '', m3u) == m3u


def test_the_launch_passes_the_disc(tmpdb):  # noqa: F811
    folder = Path(tmpdb['rom_file']).parent
    m3u = _playlist(folder, *ENTRIES)
    db = tmpdb['conn']
    db.execute("UPDATE games SET rom_path = ? WHERE id = 1", (str(m3u),))
    db.execute("UPDATE emulators SET binary_name = 'pcsx2-qt' WHERE id = 1")
    db.commit()
    ctx = launch_resolver.resolve_launch_context(game_id=1)
    assert ctx.argv[-1] == str(folder / 'Game' / 'Game (Disc 1).bin')


def test_a_disc_outside_the_scan_folders_is_refused(tmpdb, tmp_path):  # noqa: F811
    folder = Path(tmpdb['rom_file']).parent
    outside = tmp_path / 'evil.bin'
    outside.write_bytes(b'x')
    m3u = folder / 'Evil.m3u'
    m3u.write_text(f'{outside}\n')
    db = tmpdb['conn']
    db.execute("UPDATE games SET rom_path = ? WHERE id = 1", (str(m3u),))
    db.execute("UPDATE emulators SET binary_name = 'pcsx2-qt' WHERE id = 1")
    db.commit()
    with pytest.raises(launch_resolver.LaunchResolutionError, match='outside'):
        launch_resolver.resolve_launch_context(game_id=1)


def test_the_built_in_player_passes_the_disc_too(playerdb, monkeypatch):  # noqa: F811
    folder = Path(playerdb['rom_file']).parent
    m3u = _playlist(folder, *ENTRIES)
    playerdb['conn'].execute("UPDATE games SET rom_path = ? WHERE id = 1", (str(m3u),))
    playerdb['conn'].commit()
    # The fixture's system is psx; its core stands in for one with no playlists.
    monkeypatch.setattr(launch_resolver, '_NO_PLAYLIST_CORES', ('mednafen_psx_',))
    ctx = launch_resolver.resolve_launch_context(game_id=1)
    assert str(folder / 'Game' / 'Game (Disc 1).bin') in ctx.argv
    assert str(m3u) not in ctx.argv


# --- PASS-59-828: PCSX2 opens no .cue, but opens the .bin it names -----------

def _cue_disc(folder, track='Game.bin'):
    (folder / 'Game.bin').write_bytes(b'x')
    cue = folder / 'Game.cue'
    cue.write_text(f'FILE "{track}" BINARY\n  TRACK 01 MODE2/2352\n')
    return cue


def test_pcsx2_gets_the_bin_of_a_cue(tmp_path):
    cue = _cue_disc(tmp_path)
    emu = {'binary_name': 'pcsx2-qt'}
    assert launch_resolver._content_path(emu, '', cue) == tmp_path / 'Game.bin'
    m3u = tmp_path / 'Game.m3u'
    m3u.write_text('Game.cue\n')
    assert launch_resolver._content_path(emu, '', m3u) == tmp_path / 'Game.bin'


def test_a_cue_with_no_track_on_hand_is_left_as_it_is(tmp_path):
    cue = _cue_disc(tmp_path, 'Gone.bin')
    assert launch_resolver._content_path({'binary_name': 'pcsx2-qt'}, '', cue) == cue


@pytest.mark.parametrize('emu,core', [
    ({'binary_name': 'duckstation-qt'}, ''),
    ({'binary_name': 'retroarch'}, '/cores/pcsx2_libretro.so'),
])
def test_other_emulators_get_the_cue(tmp_path, emu, core):
    cue = _cue_disc(tmp_path)
    assert launch_resolver._content_path(emu, core, cue) == cue
