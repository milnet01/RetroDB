"""PASS-59-657: the ROM Reports page keeps one copy of each shared thing."""
import re

from tests._util import read_source, run_node_json

PAGE = 'templates/reports.html'


def test_one_batch_runner_serves_both_tabs():
    src = read_source(PAGE)
    assert 'executeMismatchBatchRename' not in src
    assert src.count("getElementById('batchSuccessCount').textContent = success;") == 1
    # The Start button always runs the same handler; the run asks which tab.
    assert "setAttribute('data-on-click'" not in src


def _between(src, start, end):
    body = src[src.index(start):]
    return body[:body.index(end)]


def test_each_tab_renames_through_its_own_route_with_a_stale_check():
    src = read_source(PAGE)
    naming = _between(src, '    naming: {\n        title:', '\n    }')
    mismatch = _between(src, '    mismatch: {\n        title:', '\n    }')
    assert "url: '/api/reports/rename-rom'," in naming
    assert 'old_name: item.filename, new_name: item.suggested }' in naming
    assert "url: '/api/reports/rename-to-scraped'," in mismatch
    assert 'expected_name: item.suggested_name }' in mismatch
    assert "openBatchModal('naming')" in _between(src, 'function startBatchRename()', '\n}')
    assert "openBatchModal('mismatch')" in _between(src, 'function startMismatchBatchRename()', '\n}')


def test_a_system_gone_from_the_scan_goes_back_to_all_systems():
    src = read_source(PAGE)
    fill = ''.join(_between(src, f'function {name}(', '\n}\n') + '\n}\n'
                   for name in ('populateSystemFilters', 'fillSystemFilter'))
    out = run_node_json("""
      class Select {
        constructor() { this.options = [{value: ''}, {value: 'Gone'}]; this.selectedIndex = 1; }
        add(o) { this.options.push(o); }
        get value() { return (this.options[this.selectedIndex] || {value: ''}).value; }
        set value(v) { this.selectedIndex = this.options.findIndex(o => o.value === v); }
      }
      const els = {'filter-system': new Select(), 'filter-mismatch-system': new Select()};
      els['filter-mismatch-system'].options[1].value = 'NES';
      const document = {getElementById: id => els[id]};
      function Option(text, value) { this.value = value; }
      let allSystems = ['SNES', 'NES'];
      """ + fill + """
      populateSystemFilters();
      console.log(JSON.stringify(Object.values(els).map(e => [e.selectedIndex, e.value])));
    """)
    assert out == [[0, ''], [1, 'NES']]


def test_clear_switches_the_batch_buttons_off():
    body = _between(read_source(PAGE), 'function clearScanResults()', '\n}\n')
    assert "updateBatchCount('batchRenameBtn', 'batchCount', 0)" in body
    assert "updateBatchCount('mismatchBatchRenameBtn', 'mismatchBatchCount', 0)" in body


def test_no_fallback_for_the_old_cache_shape():
    assert not re.search(r'mismatch_type\b', read_source(PAGE))


def test_clear_restores_the_server_rendered_rows():
    src = read_source(PAGE)
    body = src[src.index('function clearScanResults()'):]
    body = body[:body.index('\n}\n')]
    assert 'EMPTY_ROWS' in body
    assert '<tr>' not in body and '<option' not in body
    assert '>All Systems</option>\'' not in src


def test_issue_list_matches_what_the_server_sends():
    src = read_source(PAGE)
    table = src[src.index('{% set issue_types = ['):]
    table = table[:table.index('] %}')]
    listed = re.findall(r"^\s*\('([a-z-]+)',", table, re.MULTILINE)
    sent = set(re.findall(r"found_issues\.append\('([a-z-]+)'\)",
                          read_source('routes/reports.py')))
    assert set(listed) == sent and len(listed) == len(sent)
    for key in listed:
        assert f'.issue-badge.{key} {{' in src
        # Named once, in the list: not again as an option, stat or label.
        assert f'value="{key}"' not in src and f'stat-{key}"' not in src


def test_default_sort_is_written_once():
    src = read_source(PAGE)
    assert src.count("column: 'filename', direction: 'asc'") == 1
    assert 'aria-sort="ascending"' not in src
