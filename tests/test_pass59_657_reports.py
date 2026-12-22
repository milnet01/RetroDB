"""PASS-59-657: the ROM Reports page keeps one copy of each shared thing."""
import re

from tests._util import read_source

PAGE = 'templates/reports.html'


def test_one_batch_runner_serves_both_tabs():
    src = read_source(PAGE)
    assert 'executeMismatchBatchRename' not in src
    assert src.count("getElementById('batchSuccessCount').textContent = success;") == 1
    # The Start button always runs the same handler; the run asks which tab.
    assert "setAttribute('data-on-click'" not in src
    # Both rename routes are still reached.
    assert "url: '/api/reports/rename-rom'," in src
    assert "url: '/api/reports/rename-to-scraped'," in src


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
