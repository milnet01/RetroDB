"""PASS-59-644: the game page style sheet has one rule per thing, no empty or
dead rules, and headings that say what sits under them."""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGE = (ROOT / 'templates/game_detail.html').read_text(encoding='utf-8')
STYLE = (ROOT / 'static/css/pages/game-detail.css').read_text(encoding='utf-8')
FILTER = (ROOT / 'templates/_modals/filter_modal.html').read_text(encoding='utf-8')
SELECT = (ROOT / 'templates/_modals/select_filter_modal.html').read_text(encoding='utf-8')


def test_boxart_empty_is_defined_once():
    # PASS-59-224's spec names the class, so it stays: one rule, not two.
    assert len(re.findall(r'^\.game-boxart-empty \{', STYLE, re.M)) == 1
    rule = STYLE[STYLE.index('.game-boxart-empty {'):]
    rule = rule[:rule.index('}')]
    assert 'var(--bg-medium)' in rule and 'flex-direction: column' in rule
    assert 'font-size: 3rem' in rule


def test_no_empty_rules():
    assert not re.search(r'[^\n{};]+\{\s*(/\*[^*]*\*/\s*)*\}', STYLE)


def test_dead_legacy_rules_are_gone():
    for cls in ('game-layout', 'game-boxart-column', 'game-info-column',
                'quick-stats', 'stat-row', 'stat-label', 'stat-value',
                'boxart-empty-text'):
        assert '.' + cls not in STYLE
        assert cls not in PAGE


def test_headings_say_what_they_cover():
    assert 'legacy' not in STYLE.lower()
    assert 'for HLTB' not in STYLE
    assert '/* Screenshot Modal */' not in STYLE
    assert '/* Screenshot viewer and cover zoom' in STYLE


def test_filter_modal_comments_describe_the_real_list():
    assert 'platform filter' not in FILTER
    assert 'publisher, developer, genre or franchise' in FILTER
    assert 'similar-games filter' not in SELECT
    assert 'publisher, developer, genre or franchise' in SELECT
