"""Readability lane C: shared library controls, one system-type list, one ROM Tools heading.

Each pin reads template, CSS or JS source (the project's pattern for page
structure), and two render the Library and a console page to prove they
share their controls.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = ROOT / 'templates'


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding='utf-8')


def _page_templates():
    """Every template except the translated help manuals."""
    return [p for p in TEMPLATES.rglob('*.html') if not p.name.startswith('help.')]


def _flat(html: str) -> str:
    html = re.sub(r'<script[^>]*>.*?</script>', '', html, flags=re.S)
    return re.sub(r'>\s+<', '><', re.sub(r'\s+', ' ', html))


class _Obj(dict):
    __getattr__ = dict.get


@pytest.fixture
def pages(admin_test_client):
    """The Library page and a console page, rendered with stub data."""
    import app as app_module
    from flask import render_template, session
    admin_test_client()
    base = dict(total_games=5, total_roms=7, total_missing=2,
                filter_options={'arcade_category': ['x']}, user_settings={},
                bonus_count=1, available_letters=['A'])
    with app_module.app.test_request_context('/games'):
        session['user_id'] = 1
        library = render_template('all_games.html', systems=[_Obj(id=1, name='NES')], **base)
        console = render_template('system_games.html', ra_supported=True,
                                  system=_Obj(id=1, name='NES', system_type='Console'), **base)
    return _flat(library), _flat(console)


def _block(html: str, start: str, end: str) -> str:
    i = html.index(start)
    return html[i:html.index(end, i)]


class TestLibraryControlsShared:
    """L30-F03: both pages draw their controls from one macro file."""

    @pytest.mark.parametrize('name', ['all_games.html', 'system_games.html'])
    def test_page_holds_no_copy(self, name):
        src = _read(f'templates/{name}')
        for marker in ('id="alphabetNav"', 'filter-bar-new', 'id="bulkActionBar"',
                       'class="games-count-bar"', 'id="filterButtons"'):
            assert marker not in src, f'{name} still carries its own copy of {marker}'
        assert '_macros/library_controls.html' in src

    def test_rendered_controls_are_identical(self, pages):
        library, console = pages
        for start, end in (('<div class="alphabet-nav', '<div class="games-count-bar"'),
                           ('<div class="games-count-bar"', '<div class="games-grid-new"'),
                           ('<div class="filter-buttons"', '<div class="alphabet-nav'),
                           ('<div class="bulk-action-bar', '<div id="infiniteScrollTrigger"')):
            assert _block(library, start, end) == _block(console, start, end)

    def test_page_differences_are_parameters(self, pages):
        library, console = pages
        assert 'id="systemFilter"' in library and 'id="systemFilter"' not in console
        assert 'id="refreshRABtn"' in console and 'id="refreshRABtn"' not in library
        # The toggle filters carry aria-pressed on both pages (they differed).
        for html in pages:
            assert html.count('aria-pressed="false" data-on-click="toggle') >= 3


class TestOneSystemTypeList:
    """L30-F11: the type options live in one macro."""

    def test_only_the_macro_lists_the_types(self):
        holders = [p.name for p in _page_templates()
                   if 'value="Handheld"' in p.read_text(encoding='utf-8')
                   and p.name != 'system_type_options.html']
        assert holders == []

    def test_pages_render_every_type(self, pages):
        for html in pages:
            if 'id="systemTypeFilter"' in html:
                for kind in ('Console', 'Handheld', 'Computer', 'Arcade', 'Engine'):
                    assert f'<option value="{kind}">' in html


class TestSystemSelectStyleOnce:
    """L30-F12: .system-select-styled is defined in forms.css only."""

    def test_defined_once(self):
        assert '.system-select-styled {' in _read('static/css/components/forms.css')
        for p in _page_templates():
            assert not re.search(r'^\.system-select-styled \{', p.read_text(encoding='utf-8'), re.M), p.name


class TestRomToolsHeadingOnce:
    """L30-F14: the ROM Tools heading is one macro."""

    def test_no_page_spells_the_heading(self):
        holders = [p.name for p in _page_templates()
                   if 'Manage, organize, and optimize your ROM collection' in p.read_text(encoding='utf-8')
                   and p.name != 'nav_tabs.html']
        assert holders == []

    def test_every_headed_page_calls_the_macro(self):
        for name in ('archive_scanner', 'chd_converter', 'chd_verify', 'multi_disc_organizer',
                     'duplicate_finder', 'versions_review', 'duplicate_entries', 'ai_fill_bulk',
                     'mame_names', 'screenshot_dedup', 'screenshot_review', 'rom_tools_settings'):
            assert '{{ rom_tool_header() }}' in _read(f'templates/{name}.html'), name


class TestSystemsPage:
    """L30-F04, F15, F16: systems.html uses shared styles and named values."""

    def test_no_second_glitch_text(self):
        assert '.glitch-text {' not in _read('templates/systems.html')
        assert '.glitch-text {' in _read('static/css/pages/game-list.css')

    def test_glass_panel_override_is_scoped(self):
        src = _read('templates/systems.html')
        assert not re.search(r'^\.glass-panel \{', src, re.M)

    def test_masonry_spacing_comes_from_css(self):
        src = _read('templates/systems.html')
        assert 'const gap = 16' not in src
        assert 'span 310' not in src and 'gap : 310' not in src
        assert '--card-row-gap' in src and '--card-fallback-rows' in src

    def test_type_tile_built_once(self):
        assert _read('templates/systems.html').count('class="system-type-tag ${') == 1


class TestSmallRedundancies:
    def test_mame_names_hidden_rule_removed_because_reset_covers_it(self):
        assert '#mameNames [hidden]' not in _read('templates/mame_names.html')
        reset = _read('static/css/core/reset.css')
        assert re.search(r'\[hidden\]\s*\{\s*display:\s*none\s*!important', reset)

    def test_duplicates_page_has_its_own_class_names(self):
        for rel in ('templates/duplicate_entries.html', 'static/js/duplicate-entries.js'):
            assert 'version-' not in _read(rel), rel
        css = _read('static/css/features/review-groups.css')
        for cls in ('duplicate-groups', 'duplicate-group', 'duplicate-signals',
                    'duplicate-signal', 'duplicate-group-games', 'duplicate-file',
                    'duplicate-group-actions', 'duplicate-filter-row'):
            assert f'.{cls}' in css
