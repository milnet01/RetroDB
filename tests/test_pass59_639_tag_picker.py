"""PASS-59-639: the seven tag pickers (genre, modes, save type, controller,
game structure, perspective, dimension) are one shared TagPicker, used by the
edit pop-up (game-modals.js) and the game page's edit window, so a fix lands
in all of them. Review ids L22-F04, L27-F04, L27-F07."""
import json
import re

import pytest

from tests._util import read_source
from tests.test_pass59_63_js import _node, needs_node

MODALS = read_source('static/js/game-modals.js')
PAGE = read_source('templates/game_detail.html')

_KINDS = ['genre', 'modes', 'save_type', 'controller', 'game_structure', 'perspective', 'dimension']


def test_game_page_keeps_no_copy_of_the_pickers():
    for name in ('selectedGenres', 'selectedModes', 'selectedSaveTypes', 'selectedControllers',
                 'selectedGameStructures', 'selectedPerspectives', 'selectedDimensions',
                 'fetchDropdownOptions', 'renderGenreTags', 'loadControllerDropdown',
                 'loadControllerOptions', 'editControllerSupport'):
        assert name not in PAGE, name
    assert PAGE.count('TagPicker.forPage(') >= 8


def test_page_actions_named_by_the_edit_markup_still_exist():
    markup = read_source('templates/_modals/edit_modal.html')
    for name in set(re.findall(r'data-on-(?:change|keypress)="(add\w+)"', markup)):
        assert f'function {name}(' in PAGE, name


def test_modal_has_one_chip_builder_and_no_per_kind_copies():
    assert MODALS.count("document.createElement('span')") >= 1
    assert MODALS.count('class TagPicker') == 1
    assert MODALS.count('static chip(') == 1
    for kind in _KINDS:
        assert MODALS.count(f"key: '{kind}'") == 1, kind
    assert 'genreOptions' not in MODALS
    assert 'updateGenreDropdown() {' not in MODALS


_SETUP = r"""
load('static/js/utils.js');
load('static/js/game-modals.js');
// The stand-in DOM has no select helpers; add the two the picker uses.
El.prototype.replaceChildren = function (...n) { this.children = []; n.forEach(c => this.appendChild(c)); };
Object.defineProperty(El.prototype, 'firstElementChild', {get() { return this.children[0] || null; }});
ctx.tField = v => v;
const asked = [];
g('API').get = async (url) => {
  asked.push(url);
  if (url.includes('/controllers')) return {success: true,
    default_controllers: [{name: 'Pad'}], controllers: [{name: 'Pad'}, {name: 'Stick'}]};
  return {success: true, options: [{value: 'Action'}, {value: 'RPG'}, {value: 'Puzzle'}]};
};
function build(ids) {
  const [c, h, d] = ids;
  const box = make('div');
  make('div', {id: c}, box);
  make('input', {id: h}, box);
  const sel = make('select', {id: d}, box);
  make('option', {value: ''}, sel);
  return sel;
}
const names = e => e.children.map(x => x.children.length ? x.label + ':' + x.children.map(o => o.value).join('|') : x.value);
"""


@needs_node
@pytest.mark.parametrize('scope', ['page', 'modal'])
def test_one_picker_adds_removes_and_redraws_in_both_scopes(scope):
    got = _node(_SETUP + f"""
const T = g('TagPicker');
const picker = T.get('{scope}', 'genre');
const sel = build(picker.kind['{scope}']);
const c = document.getElementById(picker.containerId);
const h = document.getElementById(picker.hiddenId);
picker.init('Action');
await_ = picker.load();
""" + r"""
Promise.resolve().then(() => 0).then(() => 0).then(() => {
  const r = {};
  r.start = {hidden: h.value, chips: c.children.map(x => x.dataset.value), opts: names(sel)};
  sel.value = 'rpg';            // a chosen option, any case
  sel.value = 'RPG'; picker.addFromDropdown();
  picker.add('action');         // already there, other case: no second chip
  r.added = {hidden: h.value, chips: c.children.map(x => x.dataset.value), opts: names(sel), prompt: sel.value};
  picker.remove('ACTION');
  r.removed = {hidden: h.value, chips: c.children.map(x => x.dataset.value), opts: names(sel)};
  r.asked = asked;
  out(r);
});
""")
    assert got['start'] == {'hidden': 'Action', 'chips': ['Action'], 'opts': ['', 'RPG', 'Puzzle']}
    assert got['added'] == {'hidden': 'Action, RPG', 'chips': ['Action', 'RPG'],
                            'opts': ['', 'Puzzle'], 'prompt': ''}
    assert got['removed'] == {'hidden': 'RPG', 'chips': ['RPG'], 'opts': ['', 'Action', 'Puzzle']}
    assert got['asked'] == ['/api/dropdown-options/genre']


@needs_node
def test_controller_picker_groups_defaults_and_skips_chosen():
    got = _node(_SETUP + r"""
const T = g('TagPicker');
const picker = T.get('page', 'controller');
const sel = build(picker.kind.page);
picker.init('Stick');
picker.ensureLoaded({systemId: 7});
Promise.resolve().then(() => 0).then(() => 0).then(() => {
  const first = names(sel);
  picker.ensureLoaded({systemId: 7});     // already loaded: not asked again
  out({first, asked});
});
""")
    assert got['first'] == ['', '★ System Defaults:Pad']
    assert got['asked'] == ['/api/systems/7/controllers']


@needs_node
def test_no_system_means_no_controller_request():
    got = _node(_SETUP + r"""
const picker = g('TagPicker').get('modal', 'controller');
build(picker.kind.modal);
g('GameEditModal').loadControllerDropdown(undefined);
out({asked});
""")
    assert got == {'asked': []}


@needs_node
def test_modal_methods_the_markup_and_tests_name_exist():
    names_ = ['Genre', 'Modes', 'SaveType', 'Controller', 'GameStructure', 'Perspective', 'Dimension']
    ones = ['Genre', 'Mode', 'SaveType', 'Controller', 'GameStructure', 'Perspective', 'Dimension']
    got = _node(_SETUP + f"""
const M = g('GameEditModal');
const want = [];
for (const n of {json.dumps(names_)}) want.push('load'+n+'Dropdown', 'update'+n+'Dropdown', 'init'+n+'Tags');
for (const n of {json.dumps(ones)}) want.push('add'+n, 'remove'+n);
out(want.filter(k => typeof M[k] !== 'function'));
""")
    assert got == []
