"""PASS-59-638: the game page and the edit window share one play-time panel
builder and one sort-title builder, so a fix lands in both."""
import json
import pathlib
import shutil
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
MODALS = (ROOT / 'static/js/game-modals.js').read_text(encoding='utf-8')
PAGE = (ROOT / 'static/js/game-detail.js').read_text(encoding='utf-8')


def _confirm_body():
    return PAGE[PAGE.index('async function confirmHLTB()'):PAGE.index('function cancelHLTB()')]


def test_game_page_saved_panel_uses_the_shared_builder():
    body = _confirm_body()
    assert 'HLTBManager.updateSavedDisplay(' in body
    # No second copy of the panel markup.
    assert 'hltb-match-title' not in body
    assert 'hltb-time-row' not in body


def test_shared_panel_escapes_and_formats_players():
    start = MODALS.index('updateSavedDisplay(ctx, data) {')
    shared = MODALS[start:MODALS.index('cancel(ctx) {', start)]
    # The times are drawn by timeRowsHtml, which escapes every value.
    assert 'HLTBManager.timeRowsHtml(data)' in shared
    rows = MODALS[MODALS.index('timeRowsHtml(data) {'):start]
    assert 'escapeHtml(playTimeValue(String(value)))' in rows
    for field in ('main_story', 'main_extra', 'completionist', 'average'):
        assert f'data.{field}' in rows
    assert 'formatNumber(data.players)' in shared
    assert 'type="button" class="btn btn-sm btn-danger" data-hltb-clear' in shared


def test_one_sort_title_builder():
    assert MODALS.count('function sortTitleFor(') == 1
    assert 'sortTitleFor(' in PAGE
    assert 'romanMap' not in PAGE


@pytest.mark.skipif(shutil.which('node') is None, reason='node not installed')
def test_sort_title_lone_numeral_rule_runs():
    start = MODALS.index('function sortTitleFor(')
    end = MODALS.index('\n}\n', start) + 3
    cases = ['I Have No Mouth', 'Rocky V', 'V-Rally', 'X-Men', 'Final Fantasy VII', 'Game 3']
    js = MODALS[start:end] + f'\nconsole.log(JSON.stringify({json.dumps(cases)}.map(sortTitleFor)));'
    out = subprocess.run(['node', '-e', js], capture_output=True, text=True, check=True).stdout
    got = json.loads(out)
    assert got[0] == 'I Have No Mouth'
    assert got[1].endswith('05')
    assert got[2] == 'V-Rally' and got[3] == 'X-Men'
    assert got[4].endswith('07') and got[5] == 'Game 03'
