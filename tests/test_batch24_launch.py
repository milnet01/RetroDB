"""Batch 24 (launch and emulators, game page): PASS-59-447, 617, 643."""
import json
import os
import re
from pathlib import Path

import pytest
import requests

from tests.test_launch_resolver import tmpdb  # noqa: F401  (fixture)
from tests.test_player_launch import playerdb, _resolve  # noqa: F401  (fixture)
from tests.test_box_auto import make_game, images, _record  # noqa: F401  (fixtures)

ROOT = Path(__file__).resolve().parent.parent
REAL_REPLACE = os.replace


def _fail_moving(prefix):
    """os.replace that fails when the source's name starts with prefix."""
    def replace(src, dst):
        if Path(src).name.startswith(prefix):
            raise OSError('disk full')
        return REAL_REPLACE(src, dst)
    return replace


# --- A07#5 / L18-C01: a failed swap keeps what was there ----------------------

@pytest.fixture
def player_host(monkeypatch, tmp_path):
    import hashlib
    from services import player_install
    from tests.test_player_install import _Response
    monkeypatch.setattr('config.BASE_DIR', str(tmp_path / 'base'))
    monkeypatch.setattr('services.player.profile_dir', lambda: tmp_path / 'base' / 'data' / 'player')
    monkeypatch.setattr('services.player._user_system_dir', lambda: str(tmp_path / 'ra-system'))
    monkeypatch.setattr(player_install, 'host', lambda: 'linux')
    body = b'retroarch-archive'
    monkeypatch.setitem(player_install.DOWNLOADS, 'linux',
                        ('https://example.invalid/RetroArch.7z', hashlib.sha256(body).hexdigest()))
    monkeypatch.setattr(player_install, '_http_get', lambda url: _Response(body))
    return player_install


def test_a_failed_player_swap_keeps_the_old_install(player_host, monkeypatch):
    from tests.test_player_install import _fake_unpack
    pi = player_host
    monkeypatch.setattr(pi, '_unpack', _fake_unpack)
    first = pi.install()
    monkeypatch.setattr(os, 'replace', _fail_moving('.app-new-'))
    with pytest.raises(pi.InstallError):
        pi.install()
    assert pi.program() == first and first.is_file()


def test_a_failed_pack_swap_keeps_the_old_pack(tmp_path, monkeypatch):
    from services import cheats
    from tests.test_cheats_store import _serve, RA_CHT
    monkeypatch.setattr('config.BASE_DIR', str(tmp_path / 'base'))
    _serve(monkeypatch, tmp_path, {'Sony - PlayStation/Old (USA).cht': RA_CHT})
    cheats.download_pack('retroarch')
    _serve(monkeypatch, tmp_path, {'Sony - PlayStation/New (USA).cht': RA_CHT})
    monkeypatch.setattr(os, 'replace', _fail_moving('.retroarch-'))
    with pytest.raises(cheats.CheatError):
        cheats.download_pack('retroarch')
    assert (cheats.store_dir() / 'packs/retroarch/Sony - PlayStation/Old (USA).cht').is_file()
    assert sorted(p.name for p in (cheats.store_dir() / 'packs').iterdir()) == ['retroarch']


# --- L18-C03: a network failure fetching 7-Zip skips the archive ------------

def test_a_network_failure_fetching_7zip_skips_only_the_archive(tmp_path, monkeypatch):
    from services import cheats, player_install
    from tests.test_cheats_store import RA_CHT
    monkeypatch.setattr('config.BASE_DIR', str(tmp_path / 'base'))
    monkeypatch.setattr(player_install, 'host', lambda: 'linux')

    def offline(h, work):
        raise requests.ConnectionError('no network')
    monkeypatch.setattr(player_install, '_seven_zip', offline)
    src = tmp_path / 'src'
    (src / 'Sony - PlayStation').mkdir(parents=True)
    (src / 'cheat.7z').write_bytes(b'7z')
    (src / 'Sony - PlayStation' / 'Crash (USA).cht').write_text(RA_CHT)
    result = cheats.import_folder(str(src))
    assert result['copied']['retroarch'] == 1
    assert [s['file'] for s in result['skipped']] == [str(src / 'cheat.7z')]


# --- L18-C04: FBNeo .ini files import (the user, 2026-12-11) -----------------

FBNEO_INI = 'cheat "Infinite Lives"\ndefault 0\n0 "Disabled"\n1 "Enabled", 0, 0xFF0000, 0x09\n'


def test_an_fbneo_ini_imports_and_a_settings_ini_does_not(tmp_path, monkeypatch):
    from services import cheats
    monkeypatch.setattr('config.BASE_DIR', str(tmp_path / 'base'))
    src = tmp_path / 'src'
    src.mkdir()
    (src / 'sf2.ini').write_text(FBNEO_INI)
    (src / 'settings.ini').write_text('[Main]\nKey = 1\n')
    result = cheats.import_folder(str(src))
    assert result['copied']['fbneo'] == 1
    assert (cheats.store_dir() / 'own/fbneo/sf2.ini').read_text() == FBNEO_INI
    assert [Path(s['file']).name for s in result['skipped']] == ['settings.ini']
    assert cheats._fbneo_file('/roms/fbneo/sf2.zip') == cheats.store_dir() / 'own/fbneo/sf2.ini'


# --- A07#9: the FBNeo copy never lands in the user's folder ------------------

def test_the_fbneo_copy_stays_out_of_the_users_folder(tmp_path, monkeypatch):
    from services import cheats, player, player_bios
    monkeypatch.setattr('config.BASE_DIR', str(tmp_path / 'base'))
    profile = tmp_path / 'profile'
    monkeypatch.setattr(player, 'profile_dir', lambda: profile)
    monkeypatch.setattr(player_bios, 'bios_folder', lambda: tmp_path / 'bios')
    user = tmp_path / 'user_system'
    (user / 'fbneo' / 'cheats').mkdir(parents=True)
    (user / 'fbneo' / 'cheats' / 'mine.ini').write_text('x')
    (profile / 'system').mkdir(parents=True)
    os.symlink(user / 'fbneo', profile / 'system' / 'fbneo')     # as prepare() links it
    own = cheats.store_dir() / 'own' / 'fbneo'
    own.mkdir(parents=True)
    (own / 'sf2.ini').write_text(FBNEO_INI)
    cheats._place_fbneo(7, Path('/roms/fbneo/sf2.zip'), profile / 'system')
    assert sorted(p.name for p in (user / 'fbneo' / 'cheats').iterdir()) == ['mine.ini']
    placed = profile / 'system' / 'fbneo' / 'cheats' / 'sf2.ini'
    assert placed.read_text() == FBNEO_INI
    assert (profile / 'system' / 'fbneo' / 'cheats' / 'mine.ini').is_file()   # still seen


# --- L18-F04: the FBNeo copy follows the system folder the launch chose ------

def test_the_fbneo_copy_goes_where_a_launch_without_its_bios_folder_reads(tmp_path, monkeypatch):
    from services import cheats, player, player_bios, player_cores
    monkeypatch.setattr('config.BASE_DIR', str(tmp_path / 'base'))
    user = tmp_path / 'user_system'
    user.mkdir()
    monkeypatch.setattr(player, 'profile_dir', lambda: tmp_path / 'profile')
    monkeypatch.setattr(player, '_user_system_dir', lambda: str(user))
    monkeypatch.setattr(player_bios, 'bios_folder', lambda: tmp_path / 'bios')
    monkeypatch.setattr(player_cores, 'fetch_info', lambda: False)

    def cannot_prepare(*_a, **_k):
        raise OSError('disk full')
    monkeypatch.setattr(player_bios, 'prepare', cannot_prepare)
    own = cheats.store_dir() / 'own' / 'fbneo'
    own.mkdir(parents=True)
    (own / 'sf2.ini').write_text(FBNEO_INI)
    player.launch_args({'id': 7, 'system_folder': 'fbneo'}, None, str(tmp_path / 'core.so'),
                       Path('/roms/fbneo/sf2.zip'), 'tok', core='fbneo')
    assert (user / 'fbneo' / 'cheats' / 'sf2.ini').read_text() == FBNEO_INI


# --- A07#11: a bad args_template is the user's error, not the server's -------

@pytest.mark.parametrize('template', ['-batch "{rom[x]}"', '-batch } "{rom}"'])
def test_a_bad_args_template_names_the_field(tmpdb, template):  # noqa: F811
    from services.launch_resolver import resolve_launch_context
    from services.launcher.base import LaunchResolutionError
    tmpdb['conn'].execute("UPDATE emulators SET args_template = ? WHERE name = 'DuckStation'",
                          (template,))
    tmpdb['conn'].commit()
    with pytest.raises(LaunchResolutionError, match='args_template'):
        resolve_launch_context(game_id=1)


# --- A07#7: a refused player launch writes nothing ---------------------------

def test_a_refused_player_launch_leaves_the_settings_alone(playerdb):  # noqa: F811
    from services.launcher.base import LaunchResolutionError
    playerdb['conn'].execute("UPDATE games SET launch_args_override = '\"unclosed'")
    playerdb['conn'].commit()
    with pytest.raises(LaunchResolutionError, match='launch_args_override'):
        _resolve()
    assert not (playerdb['profile'] / 'settings' / 'system' / 'psx.cfg').exists()


# --- A07#15: the refusal names the folder holding the | ----------------------

def test_a_pipe_in_the_rom_folder_is_named(tmp_path, monkeypatch):
    from services import player
    from services.launcher.base import LaunchResolutionError
    monkeypatch.setattr('config.BASE_DIR', str(tmp_path / 'base'))
    rom = tmp_path / 'a|b' / 'game.bin'
    with pytest.raises(LaunchResolutionError) as e:
        player.launch_args({'id': 1, 'system_folder': 'psx'}, None, 'core.so', rom, 't')
    assert 'a|b' in str(e.value)


# --- L18-C06: DuckStation is portable with settings.ini alone ----------------

def test_a_settings_ini_beside_duckstation_makes_it_portable(tmp_path, monkeypatch):
    from services import ra_standalone as rs
    monkeypatch.setattr(rs, '_machine_key', lambda: b'machine')
    binary = tmp_path / 'DuckStation.AppImage'
    (tmp_path / 'settings.ini').write_text('[Main]\n')
    rec = {'username': 'player', 'token': 'TOKEN'}
    assert rs._token_for_file('duckstation-qt', rec, binary) == rs._duckstation_token('player', 'TOKEN', True)
    (tmp_path / 'settings.ini').unlink()
    assert rs._token_for_file('duckstation-qt', rec, binary) == rs._duckstation_token('player', 'TOKEN', False)


# --- L18-C07: no Scroll Lock hint where the player runs the game -------------

def test_no_keyboard_hint_when_the_player_stands_in(playerdb, monkeypatch):  # noqa: F811
    from services.launch_resolver import keyboard_core
    conn = playerdb['conn']
    conn.execute("UPDATE system_emulators SET is_default = 0")
    conn.execute("UPDATE system_emulators SET is_default = 1, retroarch_core = 'vice_x64sc_libretro.so' "
                 "WHERE emulator_id = 2")
    conn.commit()
    monkeypatch.setattr('services.launch_resolver._mapping_resolves', lambda emu, sys_emu: False)
    assert keyboard_core(1, None) is False
    monkeypatch.setattr('services.launch_resolver._mapping_resolves', lambda emu, sys_emu: True)
    assert keyboard_core(1, None) is True


# --- L22-C02: PS3 edition cases are solid plastic -----------------------------

def test_the_viewer_learns_whether_the_case_is_clear(make_game, images):  # noqa: F811
    from services import box_faces
    from services.box3d import build
    gid = make_game()
    build.build_for_game(gid)
    record = _record(gid)
    for name, clear in (('PS3 Blu-ray Case', True), ('PS3 Greatest Hits Case', False),
                        ('PS3 Platinum Case (PAL)', False), ('A case Slipcase added later', None)):
        record['case']['name'] = name
        assert box_faces.faces_for({'box_faces': json.dumps(record)})['clear_case'] is clear, name
    viewer = (ROOT / 'static/js/box-viewer.js').read_text(encoding='utf-8')
    assert "record.clear_case !== false" in viewer


# --- L22-C03: a relaunch goes through the main path ---------------------------

def test_a_relaunch_handles_a_core_download():
    src = (ROOT / 'static/js/game-launch.js').read_text(encoding='utf-8')
    # The retry hands its reply to the one function that handles installing.
    assert src.count('await finish(') == 2
    assert 'body2.data' not in src


# --- L22-C05 / L27-C03: play-time panels after save and clear ---------------

def test_clearing_play_time_drops_the_match_id_and_players():
    src = (ROOT / 'static/js/game-modals.js').read_text(encoding='utf-8')
    on_clear = src[src.index('onClear: function()'):]
    on_clear = on_clear[:on_clear.index('}\n    }')]
    assert 'hltb_id = null' in on_clear and 'hltb_players = null' in on_clear


def test_the_saved_play_time_panel_keeps_the_player_count():
    src = (ROOT / 'templates/game_detail.html').read_text(encoding='utf-8')
    confirm = src[src.index('async function confirmHLTB()'):src.index('function cancelHLTB()')]
    # The panel is the shared builder's (PASS-59-638); it keeps the count.
    assert 'HLTBManager.updateSavedDisplay(' in confirm
    modals = (ROOT / 'static/js/game-modals.js').read_text(encoding='utf-8')
    assert 'formatNumber(data.players)' in modals
    assert "Players who timed it: {count}" in modals
