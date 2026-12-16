"""PASS-59-626: Library card and filter rules live in one place each.

The score colour, achievement badges and rating columns are defined once in
static/js/game-modals.js (exported on window) and read by
static/js/all-games-controller.js; the toggle filters and Source labels are one
table / one function in the controller.
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parent.parent / 'static' / 'js'
MODALS = (JS / 'game-modals.js').read_text(encoding='utf-8')
CTRL = (JS / 'all-games-controller.js').read_text(encoding='utf-8')


def _func(src, name):
    m = re.search(r'^function %s\(.*?^}' % name, src, re.S | re.M)
    assert m, name
    return m.group(0)


def _node(script):
    out = subprocess.run(['node', '-e', script], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


@pytest.mark.skipif(not shutil.which('node'), reason='node not installed')
def test_shared_badge_helpers_behave():
    src = '\n'.join(_func(MODALS, n) for n in (
        'scoreBadgeClass', 'achievementPctClass', 'achievementBadgeHtml', 'trophyBadgesHtml'))
    got = _node(src + """
console.log(JSON.stringify({
  cls: [74.6, 74.4, 49.5, 49.4, 100].map(scoreBadgeClass),
  none: achievementBadgeHtml({}),
  ach: achievementBadgeHtml({achievement_total: 10, achievement_earned: 5, achievement_source: 'steam'}),
  trophies: trophyBadgesHtml({psn_total: 4, psn_earned: 4, rpcs3_total: 0}),
}));""")
    # judged on the rounded number the badge shows (the card did; the quick view did not)
    assert got['cls'] == ['score-good', 'score-mixed', 'score-mixed', 'score-bad', 'score-good']
    assert got['none'] == ''
    assert 'achievement-progress steam ach-good' in got['ach'] and '5/10 (50%)' in got['ach']
    assert 'achievement-progress psn ach-complete' in got['trophies'] and 'rpcs3' not in got['trophies']


def test_score_and_achievement_markup_written_once():
    for src in (MODALS, CTRL):
        assert not re.search(r">= 75 \?", src.replace(_func(MODALS, 'scoreBadgeClass'), ''))
    assert CTRL.count("'ach-complete'") == 0 and MODALS.count("'ach-complete'") == 1
    assert 'achievement-progress' not in CTRL
    assert MODALS.count('achievement-progress') == 3  # unified, PSN, RPCS3 inside the helpers
    assert 'window.scoreBadgeClass(' in CTRL and 'window.achievementBadgeHtml(' in CTRL


def test_rating_columns_defined_once():
    assert MODALS.count("esrb: 'esrb_rating'") == 1
    assert "esrb: 'esrb_rating'" not in CTRL
    assert 'window.RATING_COLUMNS = RATING_COLUMNS;' in MODALS
    assert '_RATING_COLUMNS' not in CTRL and '_MODAL_RATING_COLS' not in MODALS


def test_letter_jump_reuses_reset_and_fetch():
    assert re.search(r'filters\.letter = letter;\s+resetAndFetch\(\)\.then\(', CTRL)
    assert 'return fetched;' in _func_indented(CTRL, 'resetAndFetch')
    jump = CTRL[CTRL.index('filters.letter = letter;'):][:400]
    assert 'fetchGames(' not in jump and 'innerHTML' not in jump


def _func_indented(src, name):
    m = re.search(r'^    function %s\(.*?^    }' % name, src, re.S | re.M)
    assert m, name
    return m.group(0)


def test_toggle_filters_listed_once():
    assert 'const TOGGLE_FILTERS = [' in CTRL
    for key in ('ra_only', 'show_bonus', 'unscraped'):
        assert CTRL.count("key: '%s'" % key) == 1, key
        assert "filters.%s" % key not in CTRL, key
    for sel in ('.ra-filter-btn', '.bonus-filter-btn', '.unscraped-filter-btn'):
        assert CTRL.count(sel) == 1, sel


def test_source_labels_listed_once():
    assert CTRL.count("t('Steam Imports')") == 1
    assert 'function sourceFilterLabels()' in CTRL
    assert CTRL.count('sourceFilterLabels()') == 3  # definition + picker + tag


def test_meta_filter_buttons_share_one_builder():
    assert CTRL.count('class="meta-value meta-clickable"') == 1
    assert CTRL.count('metaFilterRow(') == 4  # the four meta rows


def test_filter_tag_remove_buttons_name_known_handlers():
    """The x on a toggle filter's tag must name a handler the page allows:
    main.js refuses a data-on-click name the source does not write out whole
    (services/action_names.py, PASS-59-276)."""
    from services.action_names import names_in
    names = names_in((JS / 'all-games-controller.js').read_text(encoding='utf-8'))
    for handler in ('toggleRAFilter', 'toggleBonusDiscFilter', 'toggleUnscrapedFilter'):
        assert f'AllGamesController.{handler}' in names, handler
