"""PASS-59-628: names in the Library scripts say what the code does."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _src(rel):
    return (ROOT / rel).read_text(encoding='utf-8')


def test_select_all_is_named_for_every_match():
    js = _src('static/js/all-games-controller.js')
    assert 'selectAllVisible' not in js
    assert 'window.selectAllMatching = () => selectAllMatching();' in js
    # Both Library pages draw the select tools from one shared macro.
    html = _src('templates/_macros/library_controls.html')
    assert 'data-on-click="selectAllMatching"' in html
    assert 'selectAllVisible' not in html


def test_bulk_scrape_flag_is_not_named_like_a_timer():
    js = _src('static/js/bulk-scrape.js')
    assert 'pollingInterval' not in js
    assert 'isPollRegistered' in js


def test_with_timeout_does_not_shadow_t():
    js = _src('static/js/utils.js')
    assert not re.search(r'const t = setTimeout', js)


def test_card_relayout_timer_name_and_fallback_constant():
    js = _src('static/js/all-games-controller.js')
    assert '_imageRelayoutTimer' not in js
    assert '_cardRelayoutTimer' in js
    # the fallback card span is written once, as a named constant
    assert len(re.findall(r'\b296\b', js)) == 1
    assert 'MASONRY_FALLBACK_SPAN = 296' in js


def test_no_dead_uninitialised_guard():
    js = _src('static/js/all-games-controller.js')
    assert 'if (!cfg) return' not in js
