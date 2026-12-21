"""PASS-59-775: Duplicate Finder keeps the scan's folder and method across a
page restore and the re-scan after a delete; the Method box starts from the
saved setting; a name-only scan says so before a delete.
"""

import re

import pytest

from tests._util import read_source
from tests.test_pass59_rom_tools import pages  # noqa: F401 — the page-render fixture


def _page():
    return read_source('templates/duplicate_finder.html')


def test_scan_is_saved_with_the_session_and_restored_into_the_form():
    src = _page()
    assert 'SessionState.save({ taskId: scanTaskId, scan: lastScan })' in src
    restore = src[src.index('function restoreScan'):src.index('function startScan')]
    assert 'fillScanForm(lastScan)' in restore


def test_rescan_after_delete_uses_the_scans_own_settings():
    src = _page()
    delete = src[src.index('async function deleteUnselected'):src.index('function resetUI')]
    assert 'runScan(lastScan || readScanForm())' in delete
    assert 'startScan()' not in delete


def test_name_scan_delete_confirmation_warns_about_contents():
    src = _page()
    delete = src[src.index('async function deleteUnselected'):src.index('function resetUI')]
    assert "lastScan.method === 'name'" in delete
    assert 'may not be exact copies' in delete


@pytest.mark.parametrize('saved', ['hash', 'name', 'both'])
def test_method_box_starts_from_the_saved_setting(pages, saved):
    html = pages('/tools/duplicate-finder', {'duplicate_method': saved})
    box = html.split('id="scanMethod"')[1].split('</select>')[0]
    chosen = re.search(r'<option value="(\w+)"\s+selected', box)
    assert chosen and chosen.group(1) == saved
