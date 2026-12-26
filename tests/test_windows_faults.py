"""Faults the first full run on a real Windows PC showed in the app itself.
Each test fakes the Windows behaviour, so it holds on Linux too."""
import ntpath
import os
import re
import stat
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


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


# --- A file's name, out of a path with backslashes ---------------------------

def test_the_game_page_takes_the_file_name_from_a_windows_path(monkeypatch):
    import app as app_module
    file_name = app_module.app.jinja_env.filters['file_name']
    assert file_name(None) == ''
    assert file_name('/roms/psx/Game.cue') == 'Game.cue'
    monkeypatch.setattr(os.path, 'basename', ntpath.basename)
    assert file_name('D:\\ROMS\\psx\\Game.cue') == 'Game.cue'


def test_no_page_or_script_splits_a_path_at_forward_slashes_alone():
    """The server's paths hold backslashes on Windows; a page takes a name
    with the file_name filter, a script with split(/[\\\\/]/)."""
    pages = [*ROOT.glob('templates/**/*.html'),
             *(f for f in ROOT.glob('static/js/*.js') if 'bundle' not in f.name)]
    path_split = re.compile(r"path\.split\('/'\)")
    assert [f.name for f in pages if path_split.search(f.read_text(encoding='utf-8'))] == []


def test_duplicate_entries_show_the_file_name_of_a_windows_path(monkeypatch):
    from services import duplicate_entries
    rows = [{'id': 1, 'title': 'Halo', 'system_id': 1, 'system_name': 'PC',
             'rom_path': 'D:\\ROMS\\pc\\Halo.exe'},
            {'id': 2, 'title': 'Halo', 'system_id': 1, 'system_name': 'PC',
             'rom_path': 'steam_import/123'}]
    monkeypatch.setattr(duplicate_entries, 'query',
                        lambda sql, *a, **k: rows if 'FROM games' in sql else [])
    monkeypatch.setattr(os.path, 'basename', ntpath.basename)
    [group] = duplicate_entries.find_groups()
    assert [g['file'] for g in group['games']] == ['Halo.exe', '123']


# --- A ROM folder that is a whole drive --------------------------------------

def test_a_folder_is_inside_a_root_that_ends_with_the_separator():
    """'D:\\' on Windows, '/' here."""
    from routes import tools
    drive = os.path.abspath(os.sep)
    assert tools._inside_root(os.path.join(drive, 'psx'), drive)
    assert tools._inside_root(drive, drive)


# --- A program that is not installed -----------------------------------------

@pytest.fixture
def no_programs(tmp_path, monkeypatch):
    empty = tmp_path / 'no programs'
    empty.mkdir()
    monkeypatch.setenv('PATH', str(empty))


@pytest.fixture
def scanner():
    from scraper.rom_tools import ArchiveScanner, ROMToolsConfig
    return ArchiveScanner(ROMToolsConfig())


def _zip(path, *names):
    with zipfile.ZipFile(path, 'w') as zf:
        for name in names:
            zf.writestr(name, name)
    return str(path)


def test_a_zip_is_unpacked_where_unzip_is_missing(tmp_path, no_programs, scanner):
    pair = _zip(tmp_path / 'Pair é.zip', 'G (Disc 1).nds', 'G (Disc 2).nds')
    one = _zip(tmp_path / 'One ポ.zip', 'G.nds')
    assert scanner.create_m3u_playlist(pair, move_to_staging=False)['success'] is True
    assert scanner.unpack_game(one, {'.nds'}, lambda paths: None)['success'] is True
    assert (tmp_path / 'One ポ.nds').read_bytes() == b'G.nds'


def test_unpacking_without_unzip_keeps_the_size_limit_and_the_folder(tmp_path, no_programs):
    from scraper import rom_tools
    out = tmp_path / 'out'
    out.mkdir()

    def unpack(path, **limit):
        return rom_tools._run_extract(rom_tools._extract_command('.zip', path, out), out, **limit)

    big = unpack(_zip(tmp_path / 'big.zip', 'a' * 50), max_bytes=10)
    assert big.returncode != 0 and 'limit' in big.stderr and not list(out.iterdir())
    assert unpack(_zip(tmp_path / 'sly.zip', '../sly.nds')).returncode == 0
    assert not (tmp_path / 'sly.nds').exists()
    (tmp_path / 'bad.zip').write_bytes(b'not a zip')
    assert unpack(tmp_path / 'bad.zip').returncode not in (0, 1)


def test_a_missing_zip_is_named_and_the_kept_copy_is_let_go(tmp_path, no_programs, scanner):
    archive = _zip(tmp_path / 'G.zip', 'G.nds', 'readme.txt')
    settled = []
    reply = scanner.remove_files_from_archive(
        archive, ['readme.txt'], keep_copy=lambda path: lambda: settled.append(path))
    assert reply['success'] is False and 'zip is not installed' in reply['error']
    assert settled == [archive]
    assert sorted(p.name for p in tmp_path.iterdir()) == ['G.zip', 'no programs']


@pytest.mark.parametrize('ext, program', [('.7z', '7z'), ('.rar', 'unrar')])
def test_an_archive_is_not_called_unreadable_when_its_program_is_missing(
        tmp_path, no_programs, scanner, ext, program):
    archive = tmp_path / f'G{ext}'
    archive.write_bytes(b'x')
    replies = [scanner.get_archive_contents_detailed(str(archive)),
               scanner.create_m3u_playlist(str(archive)),
               scanner.unpack_game(str(archive), {'.nds'}, lambda paths: None)]
    if ext == '.7z':
        replies.append(scanner.remove_files_from_archive(str(archive), ['a']))
    for reply in replies:
        assert f'{program} is not installed' in reply['error']
    assert scanner._verify_archive(archive) is None
    assert f'{program} is not installed' in scanner._unchecked[0]


# --- What a program prints ---------------------------------------------------

def test_a_failed_check_is_seen_through_output_that_does_not_decode(tmp_path):
    """On Windows Python drops output it cannot decode, so a wrong checksum,
    which chdman reports with exit code 0, read as a good CHD."""
    from scraper.rom_tools import convert_one_to_chd
    fake = tmp_path / 'fake_chdman.py'
    fake.write_text(
        'import pathlib, sys\n'
        'if "-o" in sys.argv:\n'
        '    pathlib.Path(sys.argv[sys.argv.index("-o") + 1]).write_bytes(b"MComprHD")\n'
        'else:\n'
        '    sys.stderr.buffer.write(bytes([0x81, 0xff]) + b" Raw SHA1 in header = 0\\n")\n')
    if os.name == 'nt':
        chdman = tmp_path / 'chdman.bat'
        chdman.write_text(f'@"{sys.executable}" "{fake}" %*\n')
    else:
        chdman = tmp_path / 'chdman'
        chdman.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{fake}" "$@"\n')
        chdman.chmod(0o755)
    disc = tmp_path / 'psx' / 'Game.iso'
    disc.parent.mkdir()
    disc.write_bytes(b'x' * 2048)
    result = convert_one_to_chd(str(disc), str(chdman), system='psx', delete_original=True)
    assert result.get('verify_failed') is True, result
    assert 'SHA1 in header' in result['error']
    assert disc.exists()


def test_every_program_the_app_runs_is_read_as_utf_8():
    """text=True alone decodes with the Windows code page."""
    folders = ('routes', 'services', 'scraper')
    found = [f'{f.relative_to(ROOT)}:{n}' for folder in folders for f in (ROOT / folder).rglob('*.py')
             for n, line in enumerate(f.read_text(encoding='utf-8').splitlines(), 1)
             if re.search(r'\btext=True', line)]
    assert found == []
