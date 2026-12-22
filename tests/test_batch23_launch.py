"""Batch 23 (launch and emulators): PASS-59-406, 407, 444, 446, 666, 667, 720."""
import importlib.util
import stat
import sys
import threading
import time
from pathlib import Path
from urllib.error import HTTPError

import pytest

from tests.test_launch_resolver import tmpdb  # noqa: F401  (fixture)
from tests.test_emulator_autodetect import wiring, _defaults  # noqa: F401  (fixture)

ROOT = Path(__file__).resolve().parent.parent


def _exe(path):
    path.write_text('#!/bin/sh\n')
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path


# --- PASS-59-666: cheats for games named "The ..." --------------------------

@pytest.mark.parametrize('title, pack', [
    ('The Itchy and Scratchy Game', 'Itchy and Scratchy Game, The (USA)'),
    ('The Lion King', 'Lion King, The'),
    ("The Fairly OddParents! - Breakin' da Rules",
     "Fairly OddParents!, The - Breakin' da Rules (USA) (Code Breaker)"),
    ('The Legend of Zelda: A Link to the Past', 'Legend of Zelda, The - A Link to the Past (USA)'),
])
def test_a_leading_the_matches_a_pack_name_ending_in_the(title, pack):
    from services.cheats import normalise
    assert normalise(title) == normalise(pack)


def test_names_merely_starting_with_the_are_left_alone():
    from services.cheats import normalise
    assert normalise('Theme Park (Europe)') == 'theme park'
    assert normalise('Them, Thee') == 'them thee'


# --- PASS-59-407 (A07#14): a launcher script pairs with its own AppImage ----

def test_a_portable_script_pairs_with_the_appimage_named_like_it(tmp_path):
    from services.emulator_adapters import appimage_for
    _exe(tmp_path / 'DuckStation-x64.AppImage')
    own = _exe(tmp_path / 'pcsx2-v2.2.0-linux-x64.AppImage')
    script = _exe(tmp_path / 'pcsx2-portable.sh')
    assert appimage_for(script) == own


def test_a_script_with_one_appimage_beside_it_takes_that_one(tmp_path):
    from services.emulator_adapters import appimage_for
    only = _exe(tmp_path / 'Emulator.AppImage')
    assert appimage_for(_exe(tmp_path / 'start-portable.sh')) == only


def test_several_appimages_and_no_name_match_pair_with_none(tmp_path):
    from services.emulator_adapters import appimage_for
    _exe(tmp_path / 'DuckStation-x64.AppImage')
    _exe(tmp_path / 'pcsx2-v2.2.0.AppImage')
    assert appimage_for(_exe(tmp_path / 'other-portable.sh')) is None


# --- PASS-59-407 (A07#2): a portable RetroArch's own cores folder ------------

def _portable_retroarch(tmp_path, cores_line):
    app = _exe(tmp_path / 'RetroArch-Linux-x86_64.AppImage')
    home = tmp_path / 'RetroArch-Linux-x86_64.AppImage.home'
    cfg_dir = home / '.config' / 'retroarch'
    cfg_dir.mkdir(parents=True)
    (cfg_dir / 'retroarch.cfg').write_text(cores_line)
    cores = home / '.config' / 'retroarch' / 'cores'
    cores.mkdir()
    return app, cores


def test_core_file_reads_a_portable_retroarchs_cores_folder(tmp_path, monkeypatch):
    from services import launch_resolver
    app, cores = _portable_retroarch(tmp_path, 'libretro_directory = "~/.config/retroarch/cores"\n')
    settings = {'retroarch_binary': str(app), 'retroarch_cores_dir': ''}
    monkeypatch.setattr('services.launch_resolver.get_setting',
                        lambda key, default=None: settings.get(key, default))
    assert launch_resolver.core_file('x_libretro.so') == cores / 'x_libretro.so'


def test_the_cores_folder_setting_still_wins(tmp_path, monkeypatch):
    from services import launch_resolver
    app, _cores = _portable_retroarch(tmp_path, 'libretro_directory = "~/.config/retroarch/cores"\n')
    typed = tmp_path / 'typed'
    settings = {'retroarch_binary': str(app), 'retroarch_cores_dir': str(typed)}
    monkeypatch.setattr('services.launch_resolver.get_setting',
                        lambda key, default=None: settings.get(key, default))
    assert launch_resolver.core_file('x_libretro.so') == typed / 'x_libretro.so'


def test_a_cores_folder_that_is_not_there_falls_back(tmp_path, monkeypatch):
    from services import launch_resolver
    app, _cores = _portable_retroarch(tmp_path, 'libretro_directory = "~/gone"\n')
    settings = {'retroarch_binary': str(app), 'retroarch_cores_dir': ''}
    monkeypatch.setattr('services.launch_resolver.get_setting',
                        lambda key, default=None: settings.get(key, default))
    monkeypatch.setattr(launch_resolver, '_default_cores_dir', lambda: str(tmp_path / 'default'))
    assert launch_resolver.core_file('x_libretro.so') == tmp_path / 'default' / 'x_libretro.so'


def test_detect_offers_the_portable_cores_folder(tmp_path, monkeypatch):
    from routes import launch_settings
    app, cores = _portable_retroarch(tmp_path, 'libretro_directory = "~/.config/retroarch/cores"\n')
    monkeypatch.setattr(launch_settings, '_cores_chain', lambda: ())
    assert launch_settings._probe_cores_dir(str(app)) == str(cores)


# --- PASS-59-407 (A07#8): one rule for the default ---------------------------

def test_wiring_keeps_the_first_row_play_already_uses(wiring):  # noqa: F811
    """No row marked default: Play takes the lowest-id row, so wiring must
    not take the default from it while it resolves."""
    from routes.launch_settings import _wire_systems
    from services.database import execute
    execute("UPDATE system_emulators SET is_default = 0 WHERE system_id = ?", (wiring['sys'],))
    _wire_systems(wiring['duck'], [wiring['sys']])
    assert _defaults(wiring['sys']) == []


# --- PASS-59-667: the built-in player's BIOS check ---------------------------

def test_the_player_reports_missing_bios_files(tmp_path, monkeypatch):
    from services import emulator_adapters, player
    monkeypatch.setattr('config.BASE_DIR', str(tmp_path / 'base'))
    monkeypatch.setattr('services.player_bios.bios_folder', lambda: None)
    cores = player.profile_dir() / 'cores'
    cores.mkdir(parents=True)
    (cores / 'probe_libretro.so').write_text('')
    (cores / 'probe_libretro.info').write_text(
        'firmware_count = 2\n'
        'firmware0_path = "scph5501.bin"\nfirmware0_opt = "false"\n'
        'firmware1_path = "extra.bin"\nfirmware1_opt = "true"\n')
    system = tmp_path / 'system'
    system.mkdir()
    monkeypatch.setattr(player, '_user_system_dir', lambda: str(system))
    player_bin = _exe(tmp_path / 'retrodb-player')
    emu = {'is_player': 1, 'is_retroarch': 0, 'binary_name': 'retrodb-player',
           'binary_path_override': str(player_bin)}
    row = {'retroarch_core': 'probe_libretro.so'}

    status = emulator_adapters.bios_status(emu, row)
    assert status['state'] == 'missing'
    assert status['missing'] == ['scph5501.bin']
    (system / 'scph5501.bin').write_bytes(b'x')
    assert emulator_adapters.bios_status(emu, row)['state'] == 'ok'


def test_the_player_check_fetches_core_information_once(tmp_path, monkeypatch):
    """With no .info files yet, the check fetches them, at most once a run."""
    from services import emulator_adapters, player, player_cores
    monkeypatch.setattr('config.BASE_DIR', str(tmp_path / 'base'))
    monkeypatch.setattr('services.player_bios.bios_folder', lambda: None)
    monkeypatch.setattr(player_cores, '_info_tried', False, raising=False)
    (player.profile_dir() / 'cores').mkdir(parents=True)
    (player.profile_dir() / 'cores' / 'probe_libretro.so').write_text('')
    monkeypatch.setattr(player, '_user_system_dir', lambda: str(tmp_path))
    calls = []
    monkeypatch.setattr(player_cores, 'fetch_info', lambda: calls.append(1) or False)
    emu = {'is_player': 1, 'binary_name': 'retrodb-player'}
    row = {'retroarch_core': 'probe_libretro.so'}
    assert emulator_adapters.bios_status(emu, row)['state'] == 'unknown'
    assert emulator_adapters.bios_status(emu, row)['state'] == 'unknown'
    assert calls == [1]

    def fetched():
        player_cores.info_dir().mkdir(parents=True, exist_ok=True)
        (player_cores.info_dir() / 'probe_libretro.info').write_text(
            'firmware_count = 1\nfirmware0_path = "bios.bin"\nfirmware0_opt = "false"\n')
        return True
    monkeypatch.setattr(player_cores, '_info_tried', False)
    monkeypatch.setattr(player_cores, 'fetch_info', fetched)
    assert emulator_adapters.bios_status(emu, row)['missing'] == ['bios.bin']


# --- PASS-59-406 (PF06#5): a Flatpak mapping is checked once -----------------

def test_launch_checker_asks_flatpak_once_per_mapping(tmpdb, monkeypatch):  # noqa: F811
    from services import launch_resolver
    tmpdb['conn'].execute("UPDATE system_emulators SET is_default = (emulator_id = 2)")
    settings = {'retroarch_binary': 'flatpak run org.libretro.RetroArch',
                'retroarch_cores_dir': str(tmpdb['cores_dir'])}
    monkeypatch.setattr('services.launch_resolver.get_setting',
                        lambda key, default=None: settings.get(key, default))
    calls = []

    class _Done:
        returncode = 0

    monkeypatch.setattr(launch_resolver.subprocess, 'run',
                        lambda argv, **kw: calls.append(argv) or _Done())
    assert launch_resolver.launch_checker()(1, None) is True
    assert len(calls) == 1


# --- PASS-59-406 (PF06#12): the scan saves each console as it goes ----------

def test_the_scan_saves_each_console_before_the_next(tmp_path, monkeypatch):
    import sqlite3
    import scraper.scan_roms as scan_mod
    rom_root = tmp_path / 'roms'
    for folder, rom in (('aaa', 'One.bin'), ('bbb', 'Two.bin')):
        (rom_root / folder).mkdir(parents=True)
        (rom_root / folder / 'systeminfo.txt').write_text('Supported file extensions:\n.bin\n')
        (rom_root / folder / rom).write_bytes(b'')
    db = tmp_path / 'scan.db'
    setup = sqlite3.connect(db)
    setup.executescript(
        "CREATE TABLE systems (id INTEGER PRIMARY KEY, name TEXT, folder TEXT UNIQUE, logo TEXT);"
        "CREATE TABLE games (id INTEGER PRIMARY KEY, system_id INTEGER, title TEXT,"
        " rom_path TEXT UNIQUE, scraped INTEGER, created_at TEXT);")
    setup.close()
    monkeypatch.setattr(scan_mod.settings_manager, 'get_effective_path',
                        lambda *_a, **_k: str(rom_root))
    monkeypatch.setattr(scan_mod, 'get_scraper_conn', lambda: sqlite3.connect(db, timeout=0.1))
    monkeypatch.setattr('services.museum_seed.apply_museum_seed_at', lambda *_a: None)
    seen = {}
    real_parse = scan_mod.parse_systeminfo

    def parse_and_look(path):
        if path.endswith('bbb'):
            other = sqlite3.connect(db, timeout=0.1)
            seen['titles'] = [r[0] for r in other.execute('SELECT title FROM games')]
            other.execute("INSERT INTO systems (name, folder) VALUES ('x', 'written-meanwhile')")
            other.commit()
            other.close()
        return real_parse(path)

    monkeypatch.setattr(scan_mod, 'parse_systeminfo', parse_and_look)
    assert scan_mod.scan_roms() == 2
    assert seen['titles'] == ['One']


# --- PASS-59-444: the one-click launcher -------------------------------------

def _launcher():
    spec = importlib.util.spec_from_file_location(
        'retrodb_launcher_b23', ROOT / 'scripts' / 'retrodb_launcher.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_a_server_answering_with_an_error_is_running(monkeypatch):
    launcher = _launcher()

    def _err(*a, **k):
        raise HTTPError('http://localhost/health', 500, 'boom', {}, None)
    monkeypatch.setattr(launcher, 'urlopen', _err)
    assert launcher.is_running() is True


def test_a_server_that_dies_at_start_ends_the_wait(monkeypatch):
    launcher = _launcher()
    seen = {}

    class _Dead:
        returncode = 1

        def poll(self):
            return 1

    def _popen(argv, **kw):
        seen.update(kw)
        return _Dead()
    monkeypatch.setattr(launcher.subprocess, 'Popen', _popen)
    monkeypatch.setattr(launcher, 'is_running', lambda: False)
    monkeypatch.setattr(launcher, 'START_TIMEOUT', 30.0)
    started = time.monotonic()
    assert launcher.start_server() is False
    assert time.monotonic() - started < 5
    if sys.platform != 'win32':
        assert seen.get('start_new_session') is True


def test_start_bat_checks_python3_with_a_run_time_errorlevel():
    text = (ROOT / 'start.bat').read_text()
    block = text[text.index('python3 --version'):text.index('set PYTHON=python3')]
    assert '%errorlevel%' not in block
    assert 'if errorlevel 1' in block


def test_install_launcher_quotes_exec_and_escapes_sed(tmp_path):
    import shutil
    import subprocess
    bundle = tmp_path / 'my bundle & co | more'
    (bundle / 'packaging' / 'icons').mkdir(parents=True)
    shutil.copy(ROOT / 'packaging' / 'standalone' / 'install-launcher.sh', bundle)
    shutil.copy(ROOT / 'packaging' / 'RetroDB.desktop', bundle / 'packaging')
    (bundle / 'packaging' / 'icons' / 'retrodb-256.png').write_bytes(b'')
    _exe(bundle / 'retrodb')
    data = tmp_path / 'data'
    subprocess.run(['bash', str(bundle / 'install-launcher.sh')], check=True,
                   env={'PATH': '/usr/bin:/bin', 'HOME': str(tmp_path), 'XDG_DATA_HOME': str(data)},
                   capture_output=True)
    desktop = (data / 'applications' / 'RetroDB.desktop').read_text()
    assert f'Exec="{bundle}/retrodb"' in desktop
    assert f'Icon={bundle}/packaging/icons/retrodb-256.png' in desktop


# --- PASS-59-446: clean-up before the next launch; a steady grace timer -------

def test_a_second_exit_watcher_waits_for_the_clean_up():
    from services.launcher.local import LocalLauncher

    class _Gone:
        pid = 1
        stderr = None

        def poll(self):
            return 0

    launcher = LocalLauncher()
    done = []
    started = threading.Event()

    def slow_hook():
        started.set()
        time.sleep(0.4)
        done.append(1)
    launcher._registry.register(token='t', proc=_Gone(), game_id=1, emulator_id=1,
                                started_at=time.time(), on_exit=slow_hook)
    entry = launcher._registry.get('t')
    first = threading.Thread(target=launcher._mark_exited, args=(entry, time.time()))
    first.start()
    started.wait(2)
    launcher._mark_exited(entry, time.time())
    assert done == [1]
    first.join(2)


def test_a_clock_jump_does_not_cut_the_grace_short(monkeypatch):
    from services.launcher import local

    class _Slow:
        pid = 1
        stderr = None
        killed = False

        def poll(self):
            return 0 if self.killed else None

        def send_signal(self, sig):
            pass

        def kill(self):
            self.killed = True

        def wait(self, timeout=None):
            return 0

    launcher = local.LocalLauncher()
    proc = _Slow()
    launcher._registry.register(token='k', proc=proc, game_id=1, emulator_id=1,
                                started_at=time.time())
    real = time.time
    jump = [0.0]

    def jumping():
        jump[0] += 3600.0          # the wall clock leaps an hour each read
        return real() + jump[0]
    monkeypatch.setattr(local.time, 'time', jumping)
    started = time.monotonic()
    launcher.kill('k', timeout_s=0.5)
    assert time.monotonic() - started >= 0.4
