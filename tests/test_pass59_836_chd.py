"""PASS-59-836: CHD conversion flushes the new file before a source goes."""
import errno
import os
import stat
from pathlib import Path

import pytest

from scraper import rom_tools


def _chdman(cmd, **_kw):
    if 'verify' not in cmd:
        Path(cmd[cmd.index('-o') + 1]).write_bytes(b'chd')
    return type('P', (), {'returncode': 0, 'stderr': '', 'stdout': ''})()


@pytest.fixture
def disc(tmp_path, monkeypatch):
    """A disc image and a record of each flush, rename and delete."""
    monkeypatch.setattr(rom_tools.subprocess, 'run', _chdman)
    src = tmp_path / 'Game.iso'
    src.write_bytes(b'disc')
    events = []
    fail = {}
    real_fsync, real_replace, real_unlink = os.fsync, os.replace, Path.unlink

    def fsync(fd):
        kind = 'folder' if stat.S_ISDIR(os.fstat(fd).st_mode) else 'file'
        events.append(f'flush {kind}')
        if kind in fail:
            raise OSError(fail[kind], 'simulated')
        real_fsync(fd)

    def replace(a, b):
        events.append('rename')
        real_replace(a, b)

    def unlink(self, *a, **k):
        if self == src:
            events.append('delete source')
        real_unlink(self, *a, **k)

    monkeypatch.setattr(os, 'fsync', fsync)
    monkeypatch.setattr(os, 'replace', replace)
    monkeypatch.setattr(Path, 'unlink', unlink)
    return type('D', (), {'src': src, 'chd': tmp_path / 'Game.chd',
                          'events': events, 'fail': fail})


def _convert(disc):
    return rom_tools.convert_one_to_chd(
        str(disc.src), 'chdman', do_verify=True, delete_original=True)


def test_the_new_chd_and_its_folder_are_flushed_before_the_source_goes(disc):
    result = _convert(disc)

    assert result['status'] == 'success', result
    assert disc.events == ['flush file', 'rename', 'flush folder', 'delete source']


def test_a_chd_that_cannot_be_flushed_costs_nothing(disc):
    disc.chd.write_bytes(b'earlier')
    disc.fail['file'] = errno.EIO

    result = rom_tools.convert_one_to_chd(
        str(disc.src), 'chdman', do_verify=True, delete_original=True, skip_existing=False)

    assert result['status'] == 'failed', result
    assert disc.src.exists()
    assert disc.chd.read_bytes() == b'earlier'
    assert list(disc.src.parent.glob('*.part')) == []


def test_an_unflushed_folder_keeps_the_source(disc):
    disc.fail['folder'] = errno.EIO

    result = _convert(disc)

    assert result['status'] == 'success', result
    assert disc.src.exists() and disc.chd.exists()
    assert result['error'].startswith('original-delete failed:'), result


def test_a_filesystem_without_fsync_still_converts_and_deletes(disc):
    disc.fail.update(file=errno.EINVAL, folder=errno.EINVAL)

    result = _convert(disc)

    assert result['status'] == 'success' and not result['error'], result
    assert not disc.src.exists()
