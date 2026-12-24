"""PASS-59-845: the player finds RetroArch's system (BIOS) folder where each
kind of RetroArch keeps it. Fakes stand in for Windows, macOS and Flatpak."""
import sys
from pathlib import Path

import pytest


@pytest.fixture
def box(tmp_path, monkeypatch):
    """(run, home): run(platform, binary) asks for the folder as that
    computer would."""
    from services import database, launch_resolver, player
    home = tmp_path / 'home'
    home.mkdir()
    monkeypatch.setattr(Path, 'home', classmethod(lambda cls: home))
    monkeypatch.setenv('HOME', str(home))
    monkeypatch.setattr(database, 'query', lambda *a, **k: {'id': 1})

    def run(platform, binary):
        monkeypatch.setattr(sys, 'platform', platform)
        monkeypatch.setattr(launch_resolver, '_resolve_binary', lambda *a: str(binary))
        try:
            return player._user_system_dir()
        finally:
            monkeypatch.setattr(sys, 'platform', 'linux')
    return run, home


def _cfg_file(folder, system_directory=None):
    folder.mkdir(parents=True, exist_ok=True)
    line = f'system_directory = "{system_directory}"\n' if system_directory else ''
    (folder / 'retroarch.cfg').write_text(line)


def test_windows_keeps_it_beside_retroarch(box, tmp_path):
    run, _home = box
    ra = tmp_path / 'RetroArch'
    exe = ra / 'retroarch.exe'
    assert run('win32', exe) == str(ra / 'system')
    _cfg_file(ra, ':\\bios')
    assert Path(run('win32', exe)) == ra / 'bios'


def test_macos_keeps_it_in_application_support(box):
    run, home = box
    base = home / 'Library/Application Support/RetroArch'
    binary = '/Applications/RetroArch.app/Contents/MacOS/RetroArch'
    assert run('darwin', binary) == str(base / 'system')
    _cfg_file(base / 'config', '~/bios')
    assert run('darwin', binary) == f'{home}/bios'


def test_flatpak_keeps_it_in_its_own_folder(box):
    run, home = box
    base = home / '.var/app/org.libretro.RetroArch/config/retroarch'
    binary = 'flatpak run org.libretro.RetroArch'
    assert run('linux', binary) == str(base / 'system')
    _cfg_file(base, '/var/config/retroarch/bios')
    assert run('linux', binary) == str(base / 'bios')


def test_a_native_linux_retroarch_is_as_before(box):
    run, home = box
    assert run('linux', '/usr/bin/retroarch') == str(home / '.config/retroarch/system')
    _cfg_file(home / '.config/retroarch', '~/bios')
    assert run('linux', '/usr/bin/retroarch') == f'{home}/bios'
