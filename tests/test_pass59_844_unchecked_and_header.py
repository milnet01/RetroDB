"""PASS-59-844 — a healthy archive or CLZ page is not refused."""
import logging
import subprocess
import zipfile

import pytest

from scraper.rom_tools import ArchiveScanner, ROMToolsConfig, create_task


def _scan(root, caplog):
    with caplog.at_level(logging.WARNING, logger='scraper.rom_tools'):
        results = ArchiveScanner(ROMToolsConfig()).scan_for_issues(
            str(root), create_task('archive_scan'),
            modes={'corrupted': True, 'multiFile': False, 'unwanted': False})
    warnings = [r for r in caplog.records if 'not checked' in r.getMessage()]
    return [i['relative_path'] for i in results['issues']], warnings


def _zip(path, damage=False):
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_STORED) as zf:
        zf.writestr('game.bin', b'payload' * 20)
    if damage:
        path.write_bytes(path.read_bytes().replace(b'payload', b'PAYLOAD', 1))


@pytest.mark.parametrize('failure', [FileNotFoundError('7z'),
                                     subprocess.TimeoutExpired('7z', 300)])
def test_untestable_archive_is_not_corrupt_and_warns_once(
        tmp_path, caplog, monkeypatch, failure):
    for name in ('a.7z', 'b.7z'):
        (tmp_path / name).write_bytes(b'x')

    def run(*args, **kwargs):
        raise failure
    monkeypatch.setattr(subprocess, 'run', run)

    issues, warnings = _scan(tmp_path, caplog)

    assert issues == []
    assert len(warnings) == 1


def test_zip_is_tested_without_unzip(tmp_path, caplog, monkeypatch):
    _zip(tmp_path / 'good.zip')
    _zip(tmp_path / 'bad.zip', damage=True)

    def run(*args, **kwargs):
        raise FileNotFoundError('unzip')
    monkeypatch.setattr(subprocess, 'run', run)

    issues, warnings = _scan(tmp_path, caplog)

    assert issues == ['bad.zip']
    assert warnings == []


def test_failing_test_is_still_corrupt(tmp_path, caplog, monkeypatch):
    (tmp_path / 'a.7z').write_bytes(b'x')
    monkeypatch.setattr(subprocess, 'run',
                        lambda cmd, **kw: subprocess.CompletedProcess(cmd, 2, b'', b''))

    issues, _warnings = _scan(tmp_path, caplog)

    assert issues == ['a.7z']


def test_clz_data_row_is_not_taken_for_a_header():
    from routes.clz_import import _clz_columns
    header = ['Platform', 'Title', 'Genre']
    columns, first = _clz_columns([header, ['SNES', 'Zelda', 'RPG']], None)
    assert first == 1
    later_page = [['SNES', 'Mario World', 'Platformer'], ['SNES', 'Title Fight', 'Platformer']]
    assert _clz_columns(later_page, columns) == (columns, 0)
