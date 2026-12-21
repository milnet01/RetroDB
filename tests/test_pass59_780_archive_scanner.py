"""PASS-59-780: Archive Scanner says plainly what it did."""
import zipfile

import scraper.rom_tools as rt


def _scanner():
    return rt.ArchiveScanner(rt.ROMToolsConfig())


def _zip(path, names):
    with zipfile.ZipFile(path, 'w') as zf:
        for n in names:
            zf.writestr(n, 'x')


def test_emptying_a_zip_reports_it_as_emptied_and_keeps_the_file(tmp_path):
    z = tmp_path / 'Game.zip'
    _zip(z, ['a.txt', 'b.txt'])
    result = _scanner().remove_files_from_archive(str(z), ['a.txt', 'b.txt'])
    assert result == {'success': True, 'removed_count': 2, 'archive_emptied': True}
    assert z.exists()


def test_a_partial_removal_is_not_called_emptied(tmp_path):
    z = tmp_path / 'Game.zip'
    _zip(z, ['a.txt', 'b.txt'])
    result = _scanner().remove_files_from_archive(str(z), ['a.txt'])
    assert result['success'] is True and 'archive_emptied' not in result


def test_a_broken_zip_is_still_unreadable(tmp_path):
    bad = tmp_path / 'Bad.zip'
    bad.write_bytes(b'not a zip')
    assert _scanner()._list_archive_contents(bad) is None


def test_a_failed_removal_gives_a_plain_reason(tmp_path, monkeypatch):
    lists = iter([['a.txt', 'b.txt'], ['a.txt', 'b.txt']])
    monkeypatch.setattr(rt.ArchiveScanner, '_list_archive_contents', lambda self, _p: next(lists))
    monkeypatch.setattr(rt.subprocess, 'run', lambda cmd, **_k: type(
        'R', (), {'returncode': 15, 'stdout': '', 'stderr': '\tzip error: Interrupted (aborting)'})())
    result = _scanner().remove_files_from_archive(str(tmp_path / 'Game.zip'), ['a.txt'])
    assert result['success'] is False
    assert 'zip error' not in result['error'] and 'Command Line' not in result['error']
    assert 'could not remove the files' in result['error']


PAGE = (__import__('pathlib').Path(__file__).resolve().parent.parent
        / 'templates' / 'archive_scanner.html').read_text()


def test_page_pins_for_the_scanner_messages():
    assert 'Clear Log' not in PAGE          # the button clears results, not a log
    assert 'data.removed_count > 0' in PAGE  # Batch Remove counts only changed archives
    assert 'batchOutcomeNotes()' in PAGE     # failed archives are named
