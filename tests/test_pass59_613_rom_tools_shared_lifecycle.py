"""PASS-59-613: the ROM Tools pages share one save/restore/expired-scan
lifecycle (SessionState.loadTask / expire) and one preview-confirm-fix flow.
"""

from tests._util import read_source

SCAN_PAGES = ('duplicate_finder', 'chd_converter', 'chd_verify',
              'screenshot_dedup', 'screenshot_review')


def test_shared_lifecycle_lives_in_rom_tools_js():
    js = read_source('static/js/rom-tools.js')
    assert 'loadTask()' in js and 'expire(resetPage)' in js
    assert "The last scan's results have expired" in js


def test_pages_use_it_and_keep_no_copy():
    for page in SCAN_PAGES:
        src = read_source(f'templates/{page}.html')
        assert 'SessionState.expire(' in src, page
        assert 'SessionState.loadTask()' in src, page
        assert 'have expired' not in src, page


def test_job_ids_are_named_for_their_job():
    assert 'convertTaskId' in read_source('templates/chd_converter.html')
    assert 'verifyTaskId' in read_source('templates/chd_verify.html')
    for page in ('chd_converter', 'chd_verify'):
        assert 'scanTaskId' not in read_source(f'templates/{page}.html')


def test_delete_function_names_what_it_deletes():
    for page in ('duplicate_finder', 'screenshot_dedup'):
        src = read_source(f'templates/{page}.html')
        assert 'deleteUnselected' in src and 'deleteSelected' not in src


def test_stop_restores_the_translated_label():
    src = read_source('templates/duplicate_finder.html')
    assert "</span> Start Scan'" not in src


def test_hub_tidy_up_cards_share_one_flow():
    src = read_source('templates/rom_tools_hub.html')
    assert src.count('function previewConfirmFix(') == 1
    assert src.count('/preview') == 5 and src.count('confirm: n => tn(') == 5
    assert src.count("typeof UnifiedToastController") == 1
