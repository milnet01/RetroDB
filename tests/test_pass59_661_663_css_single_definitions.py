"""PASS-59-661 / 663: a shared style rule is written once, in its home file."""
import re
from pathlib import Path

CSS = Path(__file__).resolve().parent.parent / 'static' / 'css'


def _read(rel):
    return (CSS / rel).read_text(encoding='utf-8')


def _rule_files(selector):
    """One entry per top-level rule whose selector list is exactly `selector`.

    A file listed twice holds two copies. Not seen: copies indented inside
    @media (breakpoint overrides are allowed there), copies that open a
    selector list, and template <style> blocks.
    """
    pattern = re.compile(r'^' + re.escape(selector) + r'\s*\{', re.M)
    return sorted(str(p.relative_to(CSS)) for p in CSS.rglob('*.css')
                  if p.name != 'main.min.css'
                  for _ in pattern.findall(p.read_text(encoding='utf-8')))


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
    toasts = _read('components/toasts.css')
    assert 'positionContainer()' in toasts
    assert not re.search(r'@media[^{]*\{[^@]*\.unified-toast-container', toasts)
    assert 'unified-toast-container' not in _read('layout/responsive.css')


def test_museum_rules_are_with_the_museum_views():
    assert '.museum-' not in _read('pages/pages.css')
    assert '.museum-progress {' in _read('pages/museum-views.css')
