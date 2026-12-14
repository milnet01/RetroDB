"""PASS-53-1 — the sidebar's global search on every signed-in page.

Pins the wiring the browser walk relies on: the combobox markup in
base.html, its script in the core bundle (loaded on every page), and the
Library reading the ?q= that "See all results" sends.
"""
import json

from tests._util import read_source, run_node_json


def test_signed_in_page_renders_the_search_combobox(admin_test_client):
    client, _csrf = admin_test_client()
    html = client.get('/help').get_data(as_text=True)
    assert 'id="globalSearch"' in html
    assert 'role="combobox"' in html
    assert 'aria-controls="globalSearchList"' in html
    assert 'id="globalSearchList"' in html and 'role="listbox"' in html


def test_search_script_is_in_the_core_bundle():
    build = read_source('build_js.py')
    core = build[build.index('CORE_ORDER = ['):]
    core = core[:core.index(']')]
    assert "'global-search.js'" in core


def _bundled_global_search():
    """The global-search part of the shipped core bundle (minified, so found by
    its own function names rather than a file marker)."""
    bundle = read_source('static/js/core.bundle.js')
    start = bundle.rindex('(function(){', 0, bundle.index('function matchSystems'))
    # The file's own IIFE closes first, then the bundler's wrapper around it.
    inner_end = bundle.index('})();', bundle.index('globalSearchStatus'))
    return bundle[start:bundle.index('})();', inner_end + 5) + 5]


def test_shipped_bundle_sends_enter_to_the_library_with_the_search():
    """PASS-59-480: runs the global search as it ships in core.bundle.js. Enter
    in the box opens /games?q=<text>, the address the Library reads."""
    script = (
        "const handlers = {}; const box = {addEventListener() {}};\n"
        "const mk = (id) => ({id, value: '', hidden: true, innerHTML: '', textContent: '',\n"
        "  addEventListener: (n, f) => { (handlers[id + ':' + n] = handlers[id + ':' + n] || []).push(f); },\n"
        "  setAttribute() {}, removeAttribute() {}, closest: () => box, querySelectorAll: () => []});\n"
        "const els = {globalSearch: mk('globalSearch'), globalSearchList: mk('globalSearchList'),\n"
        "  globalSearchStatus: mk('globalSearchStatus')};\n"
        "const window = {location: {href: ''}};\n"
        "const document = {readyState: 'complete', getElementById: (id) => els[id] || null,\n"
        "  addEventListener() {}};\n"
        + _bundled_global_search() + "\n"
        "els.globalSearch.value = ' zelda & link ';\n"
        "(handlers['globalSearch:keydown'] || []).forEach(f => f({key: 'Enter', preventDefault() {}}));\n"
        "console.log(JSON.stringify(window.location.href));\n")
    assert run_node_json(script) == '/games?q=zelda%20%26%20link'


def _run_library_q_reader(search):
    """Run the Library's ?q= block from all-games-controller.js against a
    stubbed page; return what it did."""
    src = read_source('static/js/all-games-controller.js')
    start = src.index('const urlParams = new URLSearchParams')
    end = src.index("} else if (urlParams.get('no_boxart')", start)
    script = (
        "const window = {location: {search: %s, pathname: '/games'}};\n"
        "const filters = {}; const searchInput = {value: ''}; const calls = [];\n"
        "const history = {replaceState: (...a) => calls.push(['replaceState', a[2]])};\n"
        "const keepSavedSort = () => calls.push(['keepSavedSort']);\n"
        "const saveState = () => calls.push(['saveState']);\n" % json.dumps(search)
        + src[start:end] + "}\n"
        "console.log(JSON.stringify({filters, box: searchInput.value, calls}));\n")
    return run_node_json(script)


def test_library_puts_q_from_the_address_in_its_search_box():
    got = _run_library_q_reader('?q=%20zelda%20')
    assert got['box'] == 'zelda' and got['filters'] == {'search': 'zelda'}
    # The parameter is dropped so a reload restores the saved state.
    assert ['replaceState', '/games'] in got['calls'] and ['saveState'] in got['calls']
    assert _run_library_q_reader('?q=') == {'filters': {}, 'box': '', 'calls': []}


def _run_focus_search(page):
    """Run focusSearch() from main.js on a stubbed page. page lists the
    page's inputs in document order as [id, class, type]."""
    src = read_source('static/js/main.js')
    body = src[src.index('function focusSearch()'):]
    body = body[:body.index('\n}\n') + 3]
    script = (
        "const page = %s.map(([id, cls, type]) => ({id, cls, type, focused: false,\n"
        "  focus() { this.focused = true; }, select() {}}));\n"
        "const matches = (sel, el) => sel.split(',').map(p => p.trim()).some(p => {\n"
        "  if (p === '.search-input') return el.cls === 'search-input';\n"
        "  if (p === 'input[type=\"search\"]') return el.type === 'search';\n"
        "  if (p === 'input[type=\"search\"]:not(#globalSearch)')\n"
        "    return el.type === 'search' && el.id !== 'globalSearch';\n"
        "  throw new Error('selector not modelled: ' + p); });\n"
        "const document = {getElementById: id => page.find(e => e.id === id) || null,\n"
        "  querySelector: sel => page.find(e => matches(sel, e)) || null};\n"
        % json.dumps(page) + body + "\n"
        "focusSearch();\n"
        "console.log(JSON.stringify(page.filter(e => e.focused).map(e => e.id)));\n")
    return run_node_json(script)


def test_slash_shortcut_prefers_the_pages_own_search_box():
    # The sidebar box comes first in the page, so only :not(#globalSearch)
    # and the fallback order keep it from taking the focus.
    assert _run_focus_search([['globalSearch', '', 'search'], ['pageBox', '', 'search']]) == ['pageBox']


def test_slash_shortcut_falls_back_to_the_global_search():
    assert _run_focus_search([['globalSearch', '', 'search']]) == ['globalSearch']
