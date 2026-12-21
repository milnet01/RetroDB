"""PASS-59-615: the unused legacy archive scan chain and dead page state are gone."""

from tests._util import read_source


def test_legacy_archive_scan_is_gone():
    from scraper.rom_tools import ArchiveScanner
    for name in ('scan', '_find_archives', '_process_archive', '_is_multi_disc'):
        assert not hasattr(ArchiveScanner, name), name
    assert hasattr(ArchiveScanner, 'scan_for_issues')


def test_batch_state_has_no_unread_fields():
    src = read_source('templates/archive_scanner.html')
    assert 'batchState.running' not in src
    assert 'type: null' not in src and "type: 'remove'" not in src and "type: 'm3u'" not in src


def test_chd_converter_has_no_unused_status_css():
    src = read_source('templates/chd_converter.html')
    for cls in ('status-converting', 'status-complete', 'status-error'):
        assert cls not in src
