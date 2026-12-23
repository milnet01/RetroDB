"""PASS-59-710: the text three ROM Tools page scripts write is translatable."""
import pytest

from tests._util import read_source
from tests.test_pass59_823_expired_scan_results import _run, needs_node
from tests.test_pass59_rom_tools import pages  # noqa: F401 — the page-render fixture


def _script(name):
    source = read_source(f'templates/{name}.html')
    return source[source.index('{% block scripts %}'):]


@pytest.mark.parametrize('name, msgids', [
    ('duplicate_finder', ['{count} files', 'Wasted: {size}', 'Yes', 'No']),
    ('screenshot_dedup', ['Duplicates: {count}', 'Set {number}']),
    ('archive_scanner', [
        'No issues found yet. Run a scan to detect archive problems.',
        'ROM files / Total files', 'Corrupted', 'Multi-file', 'Unwanted', 'View',
        'Loading...', 'Error: {message}', 'Could not read archive', 'An error occurred']),
])
def test_page_script_wraps_its_text(name, msgids):
    script = _script(name)
    missing = [m for m in msgids if f"_('{m}')" not in script]
    assert not missing


@pytest.mark.parametrize('name, english', [
    ('duplicate_finder', ['} files<', 'Wasted: ${', 'String(recursive)']),
    ('screenshot_dedup', ['duplicate(s)', '>Set ']),
    ('archive_scanner', ['<p>No issues', '> View<', '>Loading...<', '>Error: ',
                         'result.type.toUpperCase', "'ROM files / Total files' :"]),
])
def test_page_script_has_no_bare_english(name, english):
    script = _script(name)
    assert not [e for e in english if e in script]


@needs_node
@pytest.mark.parametrize('path, act, left, label', [
    ('/tools/duplicate-finder',
     "duplicateGroups = [{name: 'g', count: 2, wasted: 1, files: [{name: 'a', path: 'a', size: 1}]}];"
     "renderDuplicateGroups();",
     "document.getElementById('duplicateGroups').innerHTML", '{count} files'),
    ('/tools/screenshot-dedup',
     "dedupGroups = [{game_title: 'g', system_name: 's', duplicate_sets: ["
     "{files: [{filename: 'a', size: 1}]}, {files: [{filename: 'b', size: 1}]}]}]; renderResults();",
     "document.getElementById('dedupResults').innerHTML", 'Set {number}'),
    ('/tools/archive-scanner',
     "scanResults = [{type: 'multi-file', path: 'a', timestamp: 'now'}]; updateResultsTable();",
     "document.getElementById('resultsBody').innerHTML", 'Multi-file'),
])
def test_the_result_lists_still_render(pages, path, act, left, label):
    assert label in _run(pages(path, {}), session={}, reply={}, act=act, left=left)['left']
