"""PASS-59-845 batch G8: the launcher, the player's files and the cheat lists."""
import os
import subprocess
import sys
import zipfile
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from tests.test_launch_resolver import tmpdb  # noqa: F401 - fixture
from tests.test_player_launch import playerdb, _resolve  # noqa: F401 - fixtures


def _ctx(code, **kwargs):
    from services.launcher.base import LaunchContext
    return LaunchContext(game_id=1, emulator_id=1, binary=Path(sys.executable),
                         argv=[sys.executable, '-c', code], token='g8-stderr', **kwargs)


def test_the_emulators_error_output_is_not_a_pipe_retrodb_holds():
    from services.launcher.local import LocalLauncher
    launcher = LocalLauncher()
    launcher.launch(_ctx('import sys; sys.stderr.write("boom"); sys.exit(1)'))
    assert launcher._registry.get('g8-stderr').proc.stderr is None
    assert launcher.wait('g8-stderr', timeout_s=30).stderr_tail == 'boom'


def test_a_session_left_by_a_restart_is_settled(playerdb):  # noqa: F811
    from services import player
    done = subprocess.Popen([sys.executable, '-c', 'pass'])
    done.wait()
    run = playerdb['profile'] / 'run'
    run.mkdir(parents=True, exist_ok=True)
    (run / 'tok.cfg').write_text('cheevos_token = "x"\n')
    player.note_session(1, playerdb['rom_file'], 'tok', done.pid)
    assert player.settle_left_session() is False
    assert not (run / 'tok.cfg').exists()
    assert not (run / 'session.json').exists()


def test_a_player_still_running_after_a_restart_is_seen(playerdb):  # noqa: F811
    from services import player
    rom = str(playerdb['rom_file'])
    child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)', rom])
    try:
        (playerdb['profile'] / 'run').mkdir(parents=True, exist_ok=True)
        player.note_session(1, playerdb['rom_file'], 'tok', child.pid)
        assert player.settle_left_session() is True
    finally:
        child.kill()
        child.wait()


def test_core_options_retroarch_adds_are_not_the_users(playerdb):  # noqa: F811
    from services import player
    rom = playerdb['rom_file'].resolve()
    ctx = _resolve()
    opt = player._game_file(1, 'opt')
    opt.write_text('core_default = "a"\n')
    player.after_session(1, rom, ctx.token)
    assert not player.is_customised(1)
    ctx = _resolve()
    assert 'core_default = "a"' in opt.read_text()
    opt.write_text('core_default = "b"\n')
    player.after_session(1, rom, ctx.token)
    assert player._record(1)['user']['opt'] == {'core_default': 'b'}


def test_a_base_cfg_that_is_not_utf8_keeps_its_bytes(tmp_path):
    from services import player
    path = tmp_path / 'retroarch.cfg'
    path.write_bytes(b'folder = "caf\xe9"\n')
    player._set_keys(path, {'confirm_quit': 'false'})
    assert path.read_bytes() == b'folder = "caf\xe9"\nconfirm_quit = "false"\n'


def test_a_cheat_count_is_capped_and_repeats_are_switched_apart():
    from services import cheats
    text = ('cheats = 9999999999\ncheat0_desc = "Lives"\ncheat0_enable = false\n'
            'cheat1_desc = "Lives"\ncheat1_enable = false\n')
    assert [c['name'] for c in cheats.parse_cht(text)] == ['Lives', 'Lives (2)']
    written = cheats._set_cht(text, {'Lives (2)'})
    assert [c['enabled'] for c in cheats.parse_cht(written)] == [False, True]


def test_a_pack_with_no_cheat_files_keeps_the_old_one(tmp_path, monkeypatch):
    from services import cheats, player_cores
    monkeypatch.setattr('config.BASE_DIR', str(tmp_path))
    old = cheats.store_dir() / 'packs' / 'duckstation'
    old.mkdir(parents=True)
    (old / 'SLUS-00001.cht').write_text('x')

    def download(url, part, get=None):
        with zipfile.ZipFile(part, 'w') as zf:
            zf.writestr('moved/README.md', 'x')
    monkeypatch.setattr(player_cores, '_download', download)
    with pytest.raises(cheats.CheatError):
        cheats.download_pack('duckstation')
    assert (old / 'SLUS-00001.cht').is_file()


def test_a_broken_mame_archive_skips_only_itself(tmp_path, monkeypatch):
    from services import cheats
    monkeypatch.setattr('config.BASE_DIR', str(tmp_path / 'base'))
    src = tmp_path / 'src'
    src.mkdir()
    (src / 'cheat.7z').write_bytes(b'x')

    def fail(archive):
        raise OSError('disk full')
    monkeypatch.setattr(cheats, '_import_mame', fail)
    assert [s['reason'] for s in cheats.import_folder(src)['skipped']][0] == 'disk full'


def test_an_entity_in_a_mame_file_drops_only_that_file():
    from services import cheats
    xml = b'<!DOCTYPE m [<!ENTITY a "b">]><mamecheat><cheat desc="&a;"/></mamecheat>'
    assert cheats._cheat_list(xml, 'x') == ([], [])


def test_an_oversized_list_is_a_reason_not_an_error(playerdb, monkeypatch):  # noqa: F811
    from services import cheats, player
    own = player._game_file(1, 'cht')
    own.parent.mkdir(parents=True, exist_ok=True)
    own.write_text('cheats = 0\n')
    monkeypatch.setattr(cheats, 'MAX_FILE_BYTES', 1)
    view = cheats._player_view({'id': 1, 'system_folder': 'psx', 'rom_path': 'crash.cue',
                                'title': 'Crash'}, {'cheats': [], 'reason': None})
    assert view['reason']


def test_cheats_are_not_saved_while_the_game_runs(monkeypatch):
    from services import cheats
    launcher = MagicMock()
    launcher.active.return_value = [MagicMock(game_id=1)]
    monkeypatch.setattr('services.launcher.get_launcher', lambda: launcher)
    with pytest.raises(cheats.CheatError, match='running'):
        cheats._player_save({'id': 1, 'system_folder': 'psx', 'rom_path': 'crash.cue'}, [], None)


def test_a_slow_flatpak_is_not_a_server_error(monkeypatch):
    from services import launch_resolver

    def slow(*a, **k):
        raise subprocess.TimeoutExpired('flatpak', 10)
    monkeypatch.setattr(launch_resolver, '_resolve_binary',
                        lambda *a: 'flatpak run org.libretro.RetroArch')
    monkeypatch.setattr(launch_resolver.shutil, 'which', lambda name: '/usr/bin/flatpak')
    monkeypatch.setattr(launch_resolver.subprocess, 'run', slow)
    assert launch_resolver._mapping_resolves({'enabled': 1}, None) is False


def test_a_folder_is_not_a_program(tmp_path):
    from services import launch_resolver
    from services.launcher.base import LaunchResolutionError
    with pytest.raises(LaunchResolutionError):
        launch_resolver._resolve_binary({'binary_path_override': str(tmp_path),
                                         'is_retroarch': 0}, None)


def test_a_macos_bundle_resolves_to_its_program(tmp_path):
    from services import launch_resolver
    program = tmp_path / 'Emu.app' / 'Contents' / 'MacOS' / 'Emu'
    program.parent.mkdir(parents=True)
    program.write_text('#!/bin/sh\n')
    program.chmod(0o755)
    (tmp_path / 'Emu.app' / 'Contents' / 'Info.plist').write_text(
        '<?xml version="1.0"?><plist version="1.0"><dict>'
        '<key>CFBundleExecutable</key><string>Emu</string></dict></plist>')
    assert launch_resolver._resolve_binary(
        {'binary_path_override': str(tmp_path / 'Emu.app'), 'is_retroarch': 0},
        None) == str(program)


def test_a_games_own_core_does_not_become_the_systems(monkeypatch):
    from services import player_cores
    from services.database import execute, query
    monkeypatch.setattr(player_cores, 'write_system_cfg', lambda *a: None)
    monkeypatch.setattr(player_cores, 'index', lambda: None)
    monkeypatch.setattr(player_cores, 'chosen_core', lambda *a: 'mednafen_psx_hw')
    player_id = player_cores.player_row()['id']
    system = execute("INSERT INTO systems (name, folder) VALUES ('G8 PSX', 'g8-psx')")
    try:
        player_cores.map_system(system, 'swanstation')
        row = query("SELECT retroarch_core FROM system_emulators WHERE system_id = ? "
                    "AND emulator_id = ?", (system, player_id), one=True)
        assert row['retroarch_core'] == player_cores.core_file_name('mednafen_psx_hw')
    finally:
        execute("DELETE FROM system_emulators WHERE system_id = ?", (system,))
        execute("DELETE FROM systems WHERE id = ?", (system,))


def test_a_reinstall_keeps_what_the_user_made(tmp_path):
    from services import player_install
    old, new = tmp_path / 'old', tmp_path / 'new'
    shots = old / 'data' / 'screenshots'
    shots.mkdir(parents=True)
    new.mkdir()
    (old / 'installed.json').write_text('{}')
    (shots / 'a.png').write_text('x')
    player_install._carry_over(old, new, 'data')
    assert (new / 'data' / 'screenshots' / 'a.png').read_text() == 'x'


def test_session_length_ignores_a_clock_change(monkeypatch):
    from services import play_sessions
    seen = []
    monkeypatch.setattr(play_sessions.game_status, 'record_session',
                        lambda *a: seen.append(a) or None)
    entry = MagicMock(user_id=1, save_check=None)
    entry.handle.started_at = 1000.0
    monkeypatch.setattr(play_sessions, '_achievement_earned', lambda *a: False)
    play_sessions.session_ended(entry, 1000.0 + 3600, seconds=30)
    assert seen[0][4] == 30


def test_core_information_is_not_retried_on_every_launch(tmp_path, monkeypatch):
    from services import player_cores
    calls = []
    monkeypatch.setattr(player_cores, 'info_dir', lambda: tmp_path)
    monkeypatch.setattr(player_cores, 'fetch_info', lambda: bool(calls.append(1)))
    monkeypatch.setattr(player_cores, '_info_failed_at', None)
    player_cores.fetch_info_backing_off()
    player_cores.fetch_info_backing_off()
    assert len(calls) == 1


def test_a_copy_that_will_not_stop_is_not_relaunched(monkeypatch):
    import app as app_module
    from tests.test_routes_launch import _make_authed_client
    monkeypatch.setitem(app_module.app.config, 'TESTING', True)
    client = _make_authed_client(app_module, monkeypatch, 'player')
    launcher = MagicMock()
    launcher.active.return_value = [MagicMock(token='t', game_id=1, emulator_id=1)]
    launcher.kill.return_value = MagicMock(state='running')
    monkeypatch.setattr('routes.launch.get_launcher', lambda: launcher)
    monkeypatch.setattr('routes.launch.launches_on_player', lambda gid: False)
    monkeypatch.setattr('routes.launch.get_setting',
                        lambda key, default=None: {'launch_concurrent_same_game':
                                                   'kill_and_relaunch'}.get(key, default))
    rv = client.post('/api/game/1/launch', headers={'X-CSRF-Token': 'test-csrf-token'})
    assert rv.status_code == 500
    launcher.launch.assert_not_called()


def test_updating_an_emulator_that_is_not_there_is_404(monkeypatch):
    import app as app_module
    from tests.test_routes_launch import _make_authed_client
    monkeypatch.setitem(app_module.app.config, 'TESTING', True)
    client = _make_authed_client(app_module, monkeypatch, 'admin')
    rv = client.put('/api/emulators/999999', json={'name': 'x'},
                    headers={'X-CSRF-Token': 'test-csrf-token'})
    assert rv.status_code == 404
