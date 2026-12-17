"""PASS-59-661 / 663: a shared style rule is written once, in its home file."""
import re
from pathlib import Path

CSS = Path(__file__).resolve().parent.parent / 'static' / 'css'


def _read(rel):
    return (CSS / rel).read_text(encoding='utf-8')


def _rule_files(selector):
    """Source CSS files that open a rule whose selector list is exactly `selector`."""
    pattern = re.compile(r'^' + re.escape(selector) + r'\s*\{', re.M)
    return sorted(str(p.relative_to(CSS)) for p in CSS.rglob('*.css')
                  if p.name != 'main.min.css' and pattern.search(p.read_text(encoding='utf-8')))


def test_each_shared_rule_has_one_home():
    homes = {
        '.filter-select': ['features/filters.css'],
        '.glass-panel': ['components/cards.css'],
        '.game-hero': ['features/game-cards.css'],
        '.modal-content': ['components/modals.css'],
        '.card-play-btn': ['pages/game-list.css'],
        '.game-boxart-placeholder': ['features/game-cards.css'],
    }
    for selector, expected in homes.items():
        assert _rule_files(selector) == expected, selector


def test_toast_position_belongs_to_the_script():
    assert 'positionContainer()' in _read('components/toasts.css')
    assert 'unified-toast-container' not in _read('layout/responsive.css')


def test_museum_rules_are_with_the_museum_views():
    assert '.museum-' not in _read('pages/pages.css')
    assert '.museum-progress {' in _read('pages/museum-views.css')
