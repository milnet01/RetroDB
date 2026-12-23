"""PASS-59-817: every pop-up window stays clear of a job notice."""

import re

from tests._util import read_source

ROOM = 'var(--toast-room, 0px)'
# Every full-window pop-up backdrop in the app's styles and templates.
OVERLAYS = ('.modal-overlay', '.modal', '.custom-modal', '.about-modal-overlay',
            '.game-detail-modal', '.game-edit-modal', '.gdm-lightbox', '.museum-lightbox',
            '.bulk-scrape-modal', '.filter-modal', '.archive-modal', '.batch-progress-modal',
            '.scrape-modal', '.rename-modal-overlay', '.avatar-picker-overlay',
            '.specs-modal', '.update-overlay')


def _rules():
    css = re.sub(r'/\*.*?\*/', '', read_source('static/css/components/modals.css'), flags=re.S)
    return re.findall(r'([^{}]+)\{([^{}]*)\}', css)


def _listed(selectors):
    return set(re.findall(r'\.[a-z][a-z-]*', selectors))


def test_every_pop_up_leaves_room_below():
    covered = set()
    for selectors, body in _rules():
        if 'padding-bottom' in body and ROOM in body:
            covered |= _listed(selectors)
    assert set(OVERLAYS) - covered == set()


def test_a_tall_dialog_is_capped_only_while_a_notice_shows():
    capped = [(s, b) for s, b in _rules() if 'max-height' in b and '#unifiedToastContainer' in s]
    assert capped, 'no dialog height cap'
    for selectors, body in capped:
        assert ':has(#unifiedToastContainer > *)' in selectors
        assert 'overflow-y: auto' in body


def test_a_long_dialog_scrolls_with_no_notice_too():
    """PASS-59-821"""
    scrolls = set()
    for selectors, body in _rules():
        if 'max-height: 90vh' in body and 'overflow-y: auto' in body and 'Toast' not in selectors:
            scrolls |= _listed(selectors)
    assert {'.custom-modal-content', '.scrape-modal-content', '.bulk-scrape-content'} <= scrolls
