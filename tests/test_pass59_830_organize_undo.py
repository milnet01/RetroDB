"""PASS-59-830: when organizing fails partway, every file goes back and the
message says so."""
import errno
import io
import os
import shutil
import sqlite3

import pytest

from routes import reports
from services import disc_files
from services.database import execute, query
from tests.test_pass59_826_organize_moves_tracks import _set, psx  # noqa: F401
from tests.test_pass59_rom_tools import rom_client  # noqa: F401

DISK_ERROR = OSError(errno.EIO, 'Input/output error')


def _names(folder):
    return sorted(p.name for p in folder.iterdir())


@pytest.fixture
def third_move_fails(monkeypatch):
    real, calls = shutil.move, []

    def move(src, dst):
        calls.append(src)
        if len(calls) == 3:
            # A copy to another disk that stops halfway leaves a part file.
            with open(dst, 'wb') as f:
                f.write(b'pa')
            raise DISK_ERROR
        return real(src, dst)
    monkeypatch.setattr(reports.shutil, 'move', move)


def test_a_failed_move_puts_every_file_back(psx, third_move_fails):  # noqa: F811
    organize, folder = psx
    files = _set(folder)
    before = _names(folder)
    reply = organize(files)
    assert reply['success'] is False
    assert 'put back' in reply['error'] and 'Input/output error' in reply['error']
    assert _names(folder) == before
    assert (folder / 'first.bin').read_bytes() == b'x'


def test_a_game_follows_its_file_back(psx, third_move_fails):  # noqa: F811
    organize, folder = psx
    files = _set(folder)
    path = str(folder / files[0])
    system = execute("INSERT INTO systems (name, folder) VALUES ('Undo', 'undo-830')")
    execute("INSERT INTO games (title, system_id, rom_path) VALUES ('Undo me', ?, ?)",
            (system, path))
    organize(files)
    assert query("SELECT rom_path FROM games WHERE title = 'Undo me'",
                 one=True)['rom_path'] == path


def test_a_playlist_that_cannot_be_written_undoes_the_moves(psx, monkeypatch):  # noqa: F811
    organize, folder = psx
    files = _set(folder)
    before = _names(folder)

    class FullDisk(io.StringIO):
        def write(self, _text):
            raise OSError(errno.ENOSPC, 'No space left on device')

    def full(path, mode='r', **kwargs):
        real = open(path, mode, **kwargs)
        if not str(path).endswith('.m3u'):
            return real
        real.close()
        return FullDisk()
    monkeypatch.setattr(disc_files, 'open', full, raising=False)
    assert organize(files)['success'] is False
    assert _names(folder) == before


def test_a_name_the_library_cannot_hold_undoes_the_moves(psx):  # noqa: F811
    """A track name with a byte that is not UTF-8 cannot go into the database."""
    organize, folder = psx
    files = _set(folder)
    odd = os.fsdecode(b'Pok\xe9mon.bin')
    (folder / 'second.bin').rename(folder / odd)
    (folder / files[1]).write_bytes(b'FILE "Pok\xe9mon.bin" BINARY\n  TRACK 01 MODE2/2352\n')
    before = _names(folder)
    assert 'put back' in organize(files)['error']
    assert _names(folder) == before


def test_a_drive_that_stops_answering_is_not_called_put_back(psx, monkeypatch):  # noqa: F811
    organize, folder = psx
    files = _set(folder)
    real_move, real_lstat, calls = shutil.move, os.lstat, []

    def gone(path, *args, **kwargs):
        if str(path).startswith(str(folder)):
            raise DISK_ERROR
        return real_lstat(path, *args, **kwargs)

    def move(src, dst):
        calls.append(src)
        if len(calls) == 2:
            monkeypatch.setattr(reports.os, 'lstat', gone)
            raise DISK_ERROR
        return real_move(src, dst)
    monkeypatch.setattr(reports.shutil, 'move', move)
    error = organize(files)['error']
    monkeypatch.setattr(reports.os, 'lstat', real_lstat)
    assert 'Every file was put back' not in error
    assert files[0] in error


def test_a_file_stays_with_its_game_when_the_library_cannot_be_saved(
        psx, third_move_fails, monkeypatch):  # noqa: F811
    organize, folder = psx
    files = _set(folder)
    real = reports._point_game

    def locked(old, new):
        if os.path.dirname(old) != str(folder):
            raise sqlite3.OperationalError('database is locked')
        real(old, new)
    monkeypatch.setattr(reports, '_point_game', locked)
    assert files[0] in organize(files)['error']
    assert (folder / 'Game' / files[0]).exists()


def test_notes_in_noload_are_kept(psx):  # noqa: F811
    organize, folder = psx
    files = _set(folder)
    (folder / 'Game').mkdir()
    (folder / 'Game' / 'noload.txt').write_text('mine')
    assert organize(files)['success'] is True
    assert (folder / 'Game' / 'noload.txt').read_text() == 'mine'


def test_a_folder_that_was_there_stays_with_its_files(psx, third_move_fails):  # noqa: F811
    organize, folder = psx
    files = _set(folder)
    (folder / 'Game').mkdir()
    (folder / 'Game' / 'notes.txt').write_text('mine')
    organize(files)
    assert _names(folder / 'Game') == ['notes.txt']


def test_a_file_that_cannot_go_back_is_named(psx, monkeypatch):  # noqa: F811
    organize, folder = psx
    files = _set(folder)
    real = shutil.move
    stuck = files[0]

    def move(src, dst):
        if os.path.dirname(src) != str(folder) and os.path.basename(src) == stuck:
            raise DISK_ERROR
        if os.path.basename(src) == files[1]:
            raise DISK_ERROR
        return real(src, dst)
    monkeypatch.setattr(reports.shutil, 'move', move)
    error = organize(files)['error']
    assert stuck in error and 'Game' in error
    assert (folder / 'Game' / stuck).exists()
