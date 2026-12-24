"""PASS-59-845, ROM tools and the ROM scan: medium findings of the December review."""
import os
import sqlite3
import subprocess
import sys
import time
import zipfile
from types import SimpleNamespace

import pytest

import config
from scraper import rom_tools, scan_roms
from services.rom_scanner import RomPathNotConfigured


def _scanner():
    return rom_tools.ArchiveScanner(rom_tools.ROMToolsConfig())


@pytest.fixture
def rom_root(tmp_path, monkeypatch):
    """A ROM folder the scan reads; its games and new systems are removed after."""
    root = tmp_path / 'roms'
    root.mkdir()
    monkeypatch.setattr(scan_roms.settings_manager, 'get_effective_path',
                        lambda *_a: str(root))
    conn = sqlite3.connect(config.DB_PATH)
    had = {row[0] for row in conn.execute("SELECT id FROM systems")}
    yield root
    conn.execute("DELETE FROM games WHERE rom_path LIKE ?", (f'{root}%',))
    conn.executemany("DELETE FROM systems WHERE id = ?",
                     [row for row in conn.execute("SELECT id FROM systems")
                      if row[0] not in had])
    conn.commit()
    conn.close()


def _system(root, folder, *files):
    path = root / folder
    path.mkdir()
    (path / 'systeminfo.txt').write_text('Supported file extensions:\n.rom\n')
    for name in files:
        (path / name).write_bytes(b'x')
    return path


@pytest.mark.parametrize('name', ['Game.zip', 'Game.7z'])
def test_a_warning_from_unzip_or_7z_is_not_a_damaged_archive(tmp_path, monkeypatch, name):
    archive = tmp_path / name
    archive.write_bytes(b'x')
    monkeypatch.setattr(rom_tools.subprocess, 'run',
                        lambda cmd, **_k: SimpleNamespace(returncode=1))
    assert _scanner()._verify_archive(archive) is True


def test_a_playlist_is_made_when_unzip_only_warned(tmp_path, monkeypatch):
    archive = tmp_path / 'Warned.zip'
    with zipfile.ZipFile(archive, 'w') as zf:
        zf.writestr('Warned (Disc 1).iso', 'a')
        zf.writestr('Warned (Disc 2).iso', 'b')

    def unpack(cmd, folder, **_k):
        with zipfile.ZipFile(archive) as zf:
            zf.extractall(folder)
        return SimpleNamespace(returncode=1, stdout='', stderr='warning: stripped path')

    monkeypatch.setattr(rom_tools, '_run_extract', unpack)
    result = _scanner().create_m3u_playlist(str(archive), move_to_staging=False)
    assert result['success'], result
    assert (tmp_path / 'Warned.m3u').exists()


def test_an_oversized_archive_is_stopped_where_killpg_is_missing(tmp_path, monkeypatch):
    """Windows has neither os.killpg nor signal.SIGKILL."""
    monkeypatch.delattr(rom_tools.os, 'killpg', raising=False)
    script = ('import time, sys; open(sys.argv[1], "wb").write(bytes(100000)); '
              'time.sleep(20)')
    started = time.monotonic()
    result = rom_tools._run_extract(
        [sys.executable, '-c', script, str(tmp_path / 'big')], tmp_path, max_bytes=10)
    assert result.returncode == -9
    assert time.monotonic() - started < 10


def test_a_huge_cue_in_a_7z_is_not_read_whole(tmp_path, monkeypatch):
    tool = tmp_path / '7z'
    tool.write_text(f'#!{sys.executable}\n'
                    'import sys, time\n'
                    'sys.stdout.buffer.write(bytes(2 * 1024 * 1024))\n'
                    'sys.stdout.flush()\n'
                    'time.sleep(20)\n')
    tool.chmod(0o755)
    monkeypatch.setenv('PATH', f'{tmp_path}{os.pathsep}{os.environ["PATH"]}')
    started = time.monotonic()
    assert _scanner()._read_member_text(tmp_path / 'Game.7z', 'x.cue') is None
    assert time.monotonic() - started < 10


def test_a_small_cue_in_a_7z_is_still_read(tmp_path, monkeypatch):
    tool = tmp_path / '7z'
    tool.write_text(f'#!{sys.executable}\n'
                    'import sys\n'
                    'sys.stdout.write("FILE disc.bin BINARY")\n')
    tool.chmod(0o755)
    monkeypatch.setenv('PATH', f'{tmp_path}{os.pathsep}{os.environ["PATH"]}')
    text = _scanner()._read_member_text(tmp_path / 'Game.7z', 'x.cue')
    assert text == 'FILE disc.bin BINARY'


def test_an_unreadable_rom_folder_is_an_error_not_no_new_games(rom_root, monkeypatch):
    real = os.listdir

    def listdir(path):
        if str(path) == str(rom_root):
            raise PermissionError('denied')
        return real(path)

    monkeypatch.setattr(scan_roms.os, 'listdir', listdir)
    with pytest.raises(RomPathNotConfigured):
        scan_roms.scan_roms()


def test_a_system_the_scan_could_not_read_is_reported(rom_root, monkeypatch):
    _system(rom_root, 'zz845info', 'A.rom')
    ps3 = rom_root / 'ps3'
    ps3.mkdir()
    real_listdir, real_info = os.listdir, scan_roms.parse_systeminfo

    def listdir(path):
        if str(path) == str(ps3):
            raise PermissionError('denied')
        return real_listdir(path)

    def info(path):
        if str(path).endswith('zz845info'):
            raise PermissionError('denied')
        return real_info(path)

    monkeypatch.setattr(scan_roms.os, 'listdir', listdir)
    monkeypatch.setattr(scan_roms, 'parse_systeminfo', info)
    failed = []
    scan_roms.scan_roms(failed=failed)
    assert sorted(entry['folder'] for entry in failed) == ['ps3', 'zz845info']


def test_the_scan_does_not_hold_the_write_lock_while_it_walks(rom_root, monkeypatch):
    path = _system(rom_root, 'zz845lock', 'A.rom', 'B.rom')
    free = []

    def entries(*_a):
        yield str(path / 'A.rom'), 'A.rom'
        other = sqlite3.connect(config.DB_PATH, timeout=0)
        try:
            other.execute('BEGIN IMMEDIATE')
            other.rollback()
            free.append(True)
        except sqlite3.OperationalError:
            free.append(False)
        finally:
            other.close()
        yield str(path / 'B.rom'), 'B.rom'

    monkeypatch.setattr(scan_roms, '_rom_entries', entries)
    assert scan_roms.scan_roms() == 2
    assert free == [True]
