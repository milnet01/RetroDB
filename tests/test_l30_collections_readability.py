"""L30 (lane B): the collections pages say each thing once.

Source pins read the templates and scripts; two render tests prove the shared
rating macro and the compare row state do what the pages need.
"""
import re

import jinja2

from services.game_utils import RATING_VALUES

from tests._util import REPO_ROOT, read_source

PAGES = ('tags', 'lists', 'wishlist', 'list_detail', 'compare_games')


def _tpl(name):
    return read_source(f'templates/{name}.html')


def _env():
    env = jinja2.Environment(loader=jinja2.FileSystemLoader(f'{REPO_ROOT}/templates'))
    env.globals['_'] = lambda s, **k: s
    env.globals['rating_values'] = RATING_VALUES
    return env


# --- L30-F01: one newest-search-wins helper, used by both search boxes -------
def test_latest_guard_is_shared_by_both_game_searches():
    assert 'function createLatestGuard' in read_source('static/js/utils.js')
    for page in ('list_detail', 'compare_games'):
        src = _tpl(page)
        assert 'createLatestGuard()' in src
        assert 'SearchSeq' not in src


def test_compare_search_error_path_also_ignores_an_old_reply():
    src = _tpl('compare_games')
    catch = src[src.index("console.error('Error searching:'") - 200:]
    assert 'isLatest()' in catch.split('console.error')[0]


# --- L30-F02: one source for the rating options ------------------------------
def test_rating_options_come_from_one_macro():
    for page in ('_bulk_edit_modal.html', '_modals/edit_modal.html'):
        src = _tpl(page[:-5])
        assert '_macros/rating_options.html' in src
        assert 'value="AO"' not in src


def test_bulk_and_single_editor_offer_the_same_esrb_and_pegi_options():
    tpl = _env().from_string(
        "{% from '_macros/rating_options.html' import rating_options %}"
        "{{ rating_options('esrb', 'AO') }}|{{ rating_options('pegi') }}")
    esrb, pegi = tpl.render().split('|')
    values = re.findall(r'value="([^"]*)"', esrb)
    assert values == ['EC', 'E', 'E10+', 'T', 'M', 'AO', 'RP']
    assert 'value="AO" selected' in esrb
    assert re.findall(r'value="([^"]*)"', pegi) == [f'PEGI {n}' for n in (3, 7, 12, 16, 18)]


# --- L30-F13: the Replace/Append switch is one macro, styled by a class ------
def test_append_switch_is_one_macro_without_inline_styles():
    src = _tpl('_bulk_edit_modal')
    assert src.count('class="bulk-append-toggle"') == 1
    assert 'append_toggle(' in src
    assert 'transform: scale(0.75)' not in src
    assert '.bulk-edit-mode-toggle' in read_source('static/css/pages/game-list.css')


# --- L30-F05: .form-control lives in one stylesheet --------------------------
def test_form_control_is_defined_in_forms_css_only():
    assert re.search(r'^\.form-control \{', read_source('static/css/components/forms.css'), re.M)
    for page in PAGES:
        assert not re.search(r'^\.form-control\b', _tpl(page), re.M), page


# --- L30-F06 / F08: shared failed-load, save-once and chosen-mark helpers ----
def test_shared_collection_helpers_exist_once():
    utils = read_source('static/js/utils.js')
    for name in ('showLoadFailure', 'saveOnce', 'markChosen'):
        assert f'function {name}' in utils
        assert f'window.{name} = {name};' in utils
        for page in ('tags', 'lists', 'wishlist'):
            assert f'function {name}' not in _tpl(page)


def test_all_three_pages_use_them_and_the_wishlist_gets_the_saving_guard():
    for page in ('tags', 'lists', 'wishlist'):
        src = _tpl(page)
        assert 'showLoadFailure(' in src
        assert 'saveOnce(' in src
        assert 'saveBtn.disabled = true' not in src
    tags = _tpl('tags')
    assert tags.count('markChosen(') == 1  # in markTagColour, the one place
    assert tags.count('markTagColour()') >= 3
    assert "querySelectorAll('.tag-color-swatch')" not in tags


# --- L30-F07: the default tag colour is the server's constant ----------------
def test_default_tag_colour_comes_from_the_route():
    assert "default_tag_colour=DEFAULT_TAG_COLOUR" in read_source('routes/collections.py')
    assert '#4cc9f0' not in _tpl('tags')


# --- L30-F09 / F24: priorities are listed once -------------------------------
def test_wishlist_priorities_are_listed_once():
    src = _tpl('wishlist')
    assert src.count("'Must Have'") == 1
    assert 'data-priority="1" data-on-click' not in src
    assert 'wishlist-item[data-priority=' not in src
    assert 'PRIORITY_LABELS[3]' not in src
    assert 'DEFAULT_PRIORITY' in src


# --- L30-F10: which statuses need scraping is one constant -------------------
def test_scrape_pending_statuses_are_one_constant():
    from services import wishlist_scraper as ws
    assert ws.SCRAPE_PENDING_STATUSES == ('unscraped', 'failed', 'no_match')
    assert "'unscraped', 'failed', 'no_match'" not in read_source('routes/collections.py')
    body = read_source('services/wishlist_scraper.py')
    assert body.count("'unscraped', 'failed', 'no_match'") == 1  # the constant itself
    assert "'unscraped', 'failed', 'no_match'" not in _tpl('wishlist')
    assert 'scrape_pending_statuses' in read_source('routes/collections.py')


# --- L30-F18 / F20 / F23: stale comments and a one-line helper ---------------
def test_tags_has_no_comment_promising_a_missing_helper():
    assert '// Escape HTML helper' not in _tpl('tags')


def test_wishlist_comment_finishes_and_trigger_helper_is_gone():
    src = _tpl('wishlist')
    assert '_wishlistTrapTrigger' not in src
    assert 'most replies match' not in src
    assert 'so only a changed one is drawn again' in src


# --- L30-F25: the compare row and its badge share one state ------------------
def test_compare_row_and_badge_share_one_state():
    src = _tpl('compare_games')
    start = src.index('{% for label, field in fields %}')
    html = _env().from_string(src[start:src.index('{% endfor %}', start) + len('{% endfor %}')]).render(
        fields=[('A', 'a'), ('B', 'b'), ('C', 'c'), ('D', 'd')],
        games=[{'a': 'x', 'b': 'x', 'c': 'x', 'd': ''}, {'a': 'x', 'b': 'y', 'c': '', 'd': ''}],
        display_field_value=lambda f, v: v)
    rows = re.findall(r'<tr class="([^"]*)">.*?match-badge (\w+)', html, re.S)
    assert rows == [('match', 'same'), ('diff', 'diff'), ('diff', 'diff'), ('', 'empty')]


def test_pages_render_with_the_shared_lists(admin_test_client):
    """The Jinja-built priority tabs, picker and tag colour reach the page."""
    client, _csrf = admin_test_client()
    wish = client.get('/wishlist')
    assert wish.status_code == 200
    html = wish.get_data(as_text=True)
    assert html.count('data-on-click="selectPriority"') == 5
    assert html.count('data-on-click="filterWishlist"') == 6  # All + five
    assert 'const SCRAPE_PENDING_STATUSES = ["unscraped", "failed", "no_match"]' in html
    tags = client.get('/tags')
    assert tags.status_code == 200
    assert 'const DEFAULT_TAG_COLOUR = "#4cc9f0"' in tags.get_data(as_text=True)


def test_no_page_calls_the_new_helpers_as_its_script_loads():
    """core.bundle.js loads with defer, after a template's own <script>, so a
    page that calls a utils.js helper at the top level of its script fails
    before the helper exists (compare's search box died this way)."""
    import re
    from pathlib import Path
    top_level_call = re.compile(
        r'^(?:const|let|var)\s+\w+\s*=\s*'
        r'(?:createLatestGuard|showLoadFailure|saveOnce|markChosen)\(',
        re.M)
    offenders = [
        str(p) for p in Path('templates').rglob('*.html')
        if top_level_call.search(p.read_text(encoding='utf-8'))
    ]
    assert offenders == []
