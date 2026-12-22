"""PASS-59-581: the controllers page keeps one maker list, one jump-letter rule
and one reload after a change. The page's own script is run in Node with stubs.
"""
import json
import re

import pytest

from tests._util import read_source, run_node_json
from tests.test_pass59_248_hardening import (  # noqa: F401 — fixture
    _drop_made_users, _make_user, _signed_in_client,
)

MAKERS = ['Nintendo', 'Sega', 'Sony', 'Atari', 'NEC', 'SNK', 'Microsoft',
          'Commodore', 'Mattel', 'Coleco', 'Bandai', 'Third Party', 'Other']


@pytest.fixture
def page(setup_complete, monkeypatch):  # noqa: F811
    import app as app_module
    monkeypatch.setitem(app_module.app.config, 'TESTING', True)
    client, _ = _signed_in_client(_make_user('pass59581-ed', role='editor'), '10.59.81.1')
    resp = client.get('/controllers')
    assert resp.status_code == 200
    return resp.get_data(as_text=True)


_STUBS = r"""
const vm = require('vm');
const els = {};
const el = () => ({value: '', innerHTML: '', style: {}, offsetWidth: 0, offsetHeight: 0,
  classList: {add() {}, remove() { ctx.scrollY = 7; }}, addEventListener() {}, appendChild() {},
  querySelectorAll: () => []});
const calls = [], scrolls = [], confirms = [];
const ctx = {console, setTimeout, clearTimeout,
  document: {getElementById: id => (els[id] = els[id] || el()), createElement: el,
             addEventListener() {}, querySelectorAll: () => []},
  addEventListener() {}, scrollY: 40, scrollTo: (x, y) => scrolls.push(y),
  requestAnimationFrame: fn => fn(), escapeHtml: s => String(s), actionArgs: () => '[]',
  t: s => s, showModal() {}, showConfirm: (_t, _m, cb) => confirms.push(cb),
  fetch: async (url, opts) => {
    calls.push(((opts && opts.method) || 'GET') + ' ' + url);
    if (!opts) ctx.scrollY = 0;  // rebuilding a list moves the page, as closing a dialog does
    return {ok: true, json: async () => ({success: true, systems: [], default_controllers: [],
      controllers: [{id: 1, name: 'Pad', manufacturer: 'Acme', system_names: []}]})};
  }};
ctx.window = ctx;
vm.createContext(ctx);
"""


def _run(page, body):
    script = next(s for s in re.findall(r'<script nonce="[^"]*">(.*?)</script>', page, re.S)
                  if 'function loadControllers' in s)
    return run_node_json(
        _STUBS + 'vm.runInContext(%s, ctx);\n' % json.dumps(script)
        + '(async () => {\n' + body + '\n})();')


def test_suggestions_are_offered_before_the_library_loads(page):
    datalist = page[page.index('<datalist id="manufacturerSuggestions">'):]
    datalist = datalist[:datalist.index('</datalist>')]
    assert re.findall(r'<option value="([^"]*)">', datalist) == MAKERS


def test_one_maker_list_feeds_the_icons_and_the_suggestions(page):
    out = _run(page, """
      ctx.updateManufacturerSuggestionsFromData([{manufacturer: 'Acme'}]);
      console.log(JSON.stringify({
        icons: %s.map(ctx.getManufacturerIcon),
        html: els.manufacturerSuggestions.innerHTML}));
    """ % json.dumps(MAKERS))
    assert [m for m, icon in zip(MAKERS, out['icons']) if icon == '📦'] == ['Other']
    assert sorted(re.findall(r'value="([^"]*)"', out['html'])) == sorted(MAKERS + ['Acme'])
    assert read_source('templates/controllers.html').count("'Commodore'") == 1


def test_one_rule_files_a_name_under_its_jump_letter(page):
    out = _run(page, """
      console.log(JSON.stringify(
        ['amiga', 'Zeebo', '3DO', '.hack', 'Éclair', 'ßeta', ''].map(ctx.jumpLetter)));
    """)
    assert out == ['A', 'Z', '#', '#', '#', '#', '#']


@pytest.mark.parametrize('action', [
    "els.newControllerName = Object.assign(el(), {value: 'Mouse'}); await ctx.addNewController();",
    "els.editControllerName = Object.assign(el(), {value: 'Mouse'});"
    " els.editControllerId = Object.assign(el(), {value: '1'}); await ctx.saveControllerChanges();",
    "await ctx.deleteController(1, 'Pad'); await confirms[0]();",
], ids=['add', 'save', 'delete'])
def test_a_change_reloads_both_lists_once_and_keeps_the_place(page, action):
    out = _run(page, action + """
      console.log(JSON.stringify({calls, scrolls}));
    """)
    reads = [c for c in out['calls'] if c.startswith('GET ')]
    assert sorted(reads) == ['GET /api/controllers', 'GET /api/systems']
    assert out['scrolls'] == [40]
