"""Faults the first full run on a real Windows PC showed in the app itself.
Each test fakes the Windows behaviour, so it holds on Linux too."""
import stat
import sys
from pathlib import Path

import pytest

# --- RetroArch keeps its files beside retroarch.exe --------------------------

@pytest.fixture
def windows_retroarch(tmp_path, monkeypatch):
    """(folder, exe) of a RetroArch installed as its Windows build does."""
    from services import launch_resolver
    folder = tmp_path / 'RetroArch-Win64'
    (folder / 'cores').mkdir(parents=True)
    exe = folder / 'retroarch.exe'
    exe.write_bytes(b'MZ')
    exe.chmod(exe.stat().st_mode | stat.S_IXUSR)
    settings = {'retroarch_binary': str(exe), 'retroarch_cores_dir': ''}
    monkeypatch.setattr(launch_resolver, 'get_setting',
                        lambda key, default=None: settings.get(key, default))
    monkeypatch.setattr('services.emulator_adapters.sys.platform', 'win32')
    return folder, exe


@pytest.mark.parametrize('cfg', [None, 'libretro_directory = ":\\cores"\n',
                                 'libretro_directory = "default"\n'])
def test_windows_retroarch_cores_are_found_beside_it(windows_retroarch, cfg):
    from services.launch_resolver import core_file
    folder, _exe = windows_retroarch
    if cfg:
        (folder / 'retroarch.cfg').write_text(cfg)
    assert core_file('x_libretro.dll') == folder / 'cores' / 'x_libretro.dll'


def test_windows_retroarch_cores_folder_named_in_its_cfg(windows_retroarch):
    from services.launch_resolver import core_file
    folder, _exe = windows_retroarch
    (folder / 'my cores').mkdir()
    (folder / 'retroarch.cfg').write_text('libretro_directory = ":\\my cores"\n')
    assert core_file('x_libretro.dll') == folder / 'my cores' / 'x_libretro.dll'


def test_windows_vice_pad_keys_go_in_retroarchs_own_config_folder(windows_retroarch):
    from services.launch_resolver import _vice_pad_defaults
    folder, exe = windows_retroarch
    (folder / 'retroarch.cfg').write_text('rgui_config_directory = ":\\config"\n')
    _vice_pad_defaults(str(exe), 'vice_x64sc_libretro.dll', Path('Game.d64'))
    options = folder / 'config' / 'VICE x64sc' / 'VICE x64sc.opt'
    assert 'vice_mapper_start = "RETROK_F1"\n' in options.read_text(encoding='utf-8')


def test_windows_retroarch_bios_is_looked_for_in_its_system_folder(
        windows_retroarch, tmp_path, monkeypatch):
    from services.emulator_adapters import bios_status
    folder, exe = windows_retroarch
    monkeypatch.setattr('config.BASE_DIR', str(tmp_path / 'base'))  # no real player profile
    (folder / 'retroarch.cfg').write_text('system_directory = ":\\system"\n')
    (folder / 'cores' / 'probe_libretro.info').write_text(
        'firmware_count = 1\nfirmware0_path = "scph5501.bin"\nfirmware0_opt = "false"\n')
    emu = {'is_retroarch': 1, 'binary_name': 'retroarch', 'binary_path_override': str(exe)}
    row = {'retroarch_core': 'probe_libretro.dll'}
    assert bios_status(emu, row)['state'] == 'missing'
    (folder / 'system').mkdir()
    (folder / 'system' / 'scph5501.bin').write_bytes(b'x')
    assert bios_status(emu, row)['state'] == 'ok'
