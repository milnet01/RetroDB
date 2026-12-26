"""PASS-59-505 (part b): behaviour tests for four page scripts.

Each script is run for real in Node, in a small fake page (a few elements that
keep their children, handlers and text) with stub globals: fetch, API, t(),
showNotification, showConfirm. The tests then click, type and press keys and
read what was sent and shown.

  - versions.js        link, unlink, AI summary, review-page link / reject
  - game-box-faces.js  import, replace confirm, remove confirm
  - manual-reader.js   open, page turns by key and swipe, close, failure
  - box-viewer.js      the box geometry it exports (the drawing itself is
                       WebGL and is only looked at by eye)
"""
import json
import shutil
import subprocess

import pytest

from tests._util import REPO_ROOT

NODE = shutil.which('node')
pytestmark = pytest.mark.skipif(NODE is None, reason='node not available')

_PRELUDE = r"""
const vm = require('vm'); const fs = require('fs');
class El {
  constructor(tag) {
    this.tagName = (tag || 'div').toUpperCase(); this.children = []; this.parentElement = null;
    this.dataset = {}; this.handlers = {}; this.hidden = false; this.disabled = false;
    this.checked = false; this.value = ''; this.textContent = ''; this.className = '';
    this.style = {}; this.attrs = {}; this.href = ''; this.type = '';
    const cls = new Set();
    this.classList = {add: (...c) => c.forEach(x => cls.add(x)),
      remove: (...c) => c.forEach(x => cls.delete(x)), contains: c => cls.has(c)};
  }
  set innerHTML(v) { this.children = []; }
  get innerHTML() { return ''; }
  addEventListener(type, fn) { (this.handlers[type] = this.handlers[type] || []).push(fn); }
  async fire(type, ev) {
    ev = Object.assign({prevented: false, preventDefault() { this.prevented = true; }}, ev || {});
    for (const fn of this.handlers[type] || []) await fn(ev);
    return ev;
  }
  _add(c) { if (typeof c === 'string') return; if (c.parentElement) c.remove(); c.parentElement = this; this.children.push(c); }
  appendChild(c) { this._add(c); return c; }
  append(...cs) { cs.forEach(c => this._add(c)); }
  replaceChildren(...cs) { this.children.forEach(c => { c.parentElement = null; }); this.children = []; cs.forEach(c => this._add(c)); }
  insertBefore(n, ref) { this._add(n); this.children.pop(); this.children.splice(this.children.indexOf(ref), 0, n); }
  remove() { if (this.parentElement) this.parentElement.children = this.parentElement.children.filter(c => c !== this); this.parentElement = null; }
  _all() { return this.children.flatMap(c => [c, ...c._all()]); }
  querySelectorAll(sel) {
    if (sel === 'input:checked') return this._all().filter(c => c.tagName === 'INPUT' && c.checked);
    throw new Error('unsupported selector ' + sel);
  }
  querySelector(sel) {
    const cls = sel.slice(1);
    return this._all().find(c => c.className.split(' ').includes(cls) || c.classList.contains(cls)) || null;
  }
  setAttribute(k, v) { this.attrs[k] = v; }
  removeAttribute(k) { delete this.attrs[k]; }
  focus() {}
  click() { return this.fire('click'); }
  getBoundingClientRect() { return {width: 200, height: 300}; }
}
const flush = async () => { for (let i = 0; i < 6; i++) await new Promise(r => setImmediate(r)); };
function page(ids) {
  const els = {};
  for (const [id, init] of Object.entries(ids)) { els[id] = Object.assign(new El(), init); }
  const loaded = [];
  const document = {readyState: 'loading', getElementById: id => els[id] || null,
    createElement: tag => new El(tag), addEventListener: (t, fn) => loaded.push(fn),
    querySelector: () => ({getAttribute: () => 'tok'})};
  return {els, document, ready: async () => { for (const fn of loaded) await fn(); await flush(); }};
}
const notes = [];
// The page scripts call the shared failMessage from utils.js: run the real one.
const failMessage = new Function('return ' + /function failMessage[\s\S]*?\n}/.exec(fs.readFileSync('static/js/utils.js', 'utf8'))[0])();
const baseCtx = {console, failMessage, setTimeout, URL, URLSearchParams, Number, AbortSignal, Promise, JSON, Array,
  t: (s, p) => s.replace(/\{(\w+)\}/g, (_m, k) => p[k]),
  tn: (one, many, n, p) => (n === 1 ? one : many).replace(/\{(\w+)\}/g, (m, k) => (p && k in p ? p[k] : k === 'n' || k === 'count' ? n : m)),
  showNotification: (msg, type) => notes.push([msg, type]), debounce: fn => fn};
function load(file, extra) {
  const ctx = Object.assign({}, baseCtx, extra);
  ctx.window = ctx; vm.createContext(ctx);
  return {ctx, run: src => vm.runInContext(src || fs.readFileSync(file, 'utf8'), ctx)};
}
"""


def _run(body):
    res = subprocess.run([NODE, '-e', '(async () => {' + _PRELUDE + body + '})().catch(e => { console.error(e.stack); process.exit(1); })'],
                         cwd=REPO_ROOT, capture_output=True, text=True, timeout=60)
    assert res.returncode == 0, res.stderr[-1500:]
    return json.loads(res.stdout.strip().splitlines()[-1])


# --------------------------------------------------------------------------
# versions.js
# --------------------------------------------------------------------------

_VERSIONS_SETUP = r"""
const calls = []; let reloads = 0; const fail = {};
const API = {
  get: async url => { calls.push(['GET', url]); if (fail.get) throw fail.get; return API.getData; },
  post: async (url, body, opts) => { calls.push(['POST', url, body, !!(opts && opts.signal)]); if (fail.post) throw fail.post; return API.postData; },
};
function start(ids) {
  const p = page(ids);
  const l = load('static/js/versions.js', {document: p.document, API,
    DOM: {keepFocus: (_parent, fn) => fn()}});
  l.ctx.window.location = {reload: () => { reloads++; }};
  l.run();
  return p;
}
const game = {section: {dataset: {gameId: '12', systemId: 'snes'}}};
"""


def test_unlink_posts_this_game_and_reloads():
    out = _run(_VERSIONS_SETUP + r"""
const p = start({versionsSection: game.section.dataset && {dataset: {gameId: '12', systemId: 'snes'}},
                 versionUnlinkBtn: {}});
await p.ready();
await p.els.versionUnlinkBtn.click(); await flush();
console.log(JSON.stringify({calls, notes, reloads}));
""")
    assert out['calls'] == [['POST', '/api/versions/unlink/12', None, False]]
    assert out['notes'] == [['Version unlinked.', 'success']]
    assert out['reloads'] == 1


def test_unlink_failure_shows_server_message_and_re_enables_button():
    out = _run(_VERSIONS_SETUP + r"""
fail.post = {status: 400, message: 'Not linked.'};
const p = start({versionsSection: {dataset: {gameId: '12', systemId: 'snes'}}, versionUnlinkBtn: {}});
await p.ready();
await p.els.versionUnlinkBtn.click(); await flush();
console.log(JSON.stringify({notes, reloads, disabled: p.els.versionUnlinkBtn.disabled}));
""")
    assert out['notes'] == [['Not linked.', 'error']]
    assert out['reloads'] == 0
    assert out['disabled'] is False


def test_search_then_link_sends_both_game_ids_and_hides_this_game():
    out = _run(_VERSIONS_SETUP + r"""
API.getData = {games: [{id: 12, title: 'Self'}, {id: 99, title: 'Other', version_count: 1},
                       {id: 98, title: 'Multi', version_count: 3}]};
const p = start({versionsSection: {dataset: {gameId: '12', systemId: 'snes'}},
                 versionLinkSearch: {value: ' ab '}, versionLinkResults: {}});
await p.ready();
await p.els.versionLinkSearch.fire('input'); await flush();
const rows = p.els.versionLinkResults.children;
const labels = rows.map(li => li.children[0].textContent);
const searchCalls = calls.slice();
API.postData = {};
await rows[0].children[1].click(); await flush();
console.log(JSON.stringify({searchCalls, labels, calls, reloads, notes}));
""")
    assert out['searchCalls'] == [['GET', '/api/games?system=snes&search=ab&per_page=20']]
    assert out['labels'] == ['Other', 'Multi (3 versions)']
    assert out['calls'][-1] == ['POST', '/api/versions/link', {'game_ids': [12, 99]}, False]
    assert out['notes'] == [['Versions linked.', 'success']]
    assert out['reloads'] == 1


def test_ai_summary_posts_with_a_timeout_and_lists_the_differences():
    out = _run(_VERSIONS_SETUP + r"""
API.postData = {summary: {differences: ['Region', 'Title']}};
const p = start({versionsSection: {dataset: {gameId: '12', systemId: 'snes'}},
                 versionAiBtn: {}, versionsAiList: {}, versionsAiNone: {hidden: false},
                 versionsAiSummary: {hidden: true}});
await p.ready();
await p.els.versionAiBtn.click(); await flush();
console.log(JSON.stringify({calls, items: p.els.versionsAiList.children.map(li => li.textContent),
  none: p.els.versionsAiNone.hidden, shown: p.els.versionsAiSummary.hidden,
  busy: p.els.versionAiBtn.attrs, disabled: p.els.versionAiBtn.disabled}));
""")
    assert out['calls'] == [['POST', '/api/versions/ai-summary/12', {}, True]]
    assert out['items'] == ['Region', 'Title']
    assert out['none'] is True and out['shown'] is False
    assert out['busy'] == {} and out['disabled'] is False


_REVIEW = r"""
API.getData = {suggestions: [{signals: ['igdb_id', 'odd'], games: [
  {id: 1, title: 'A', rom_file: 'a.sfc'}, {id: 2, title: 'B', rom_file: 'b.sfc'},
  {id: 3, title: 'C', rom_file: 'c.sfc'}]}]};
const p = start({versionsReview: {}, versionSuggestions: {}, versionSuggestionsStatus: {},
                 versionSystem: {value: 'snes'}, versionFindBtn: {}});
await p.ready();
await p.els.versionFindBtn.click(); await flush();
const list = p.els.versionSuggestions;
const card = list.children[0];
const boxes = card.children[1].children.map(li => li.children[0].children[0]);
const [linkBtn, rejectBtn] = card.children[2].children;
const status = p.els.versionSuggestionsStatus;
"""


def test_review_page_links_only_the_ticked_games_and_drops_the_card():
    out = _run(_VERSIONS_SETUP + _REVIEW + r"""
const loadCalls = calls.slice(), chips = card.children[0].children.map(c => c.textContent);
const firstStatus = status.textContent;
boxes[2].checked = false;
API.postData = {};
await linkBtn.click(); await flush();
console.log(JSON.stringify({loadCalls, chips, firstStatus, calls, notes, left: list.children.length, status: status.textContent}));
""")
    assert out['loadCalls'] == [['GET', '/api/versions/suggestions?system_id=snes']]
    assert out['chips'] == ['Same IGDB game', 'odd']
    assert out['firstStatus'].startswith('1 suggested group.')
    assert out['calls'][-1] == ['POST', '/api/versions/link', {'game_ids': [1, 2]}, False]
    assert out['notes'] == [['Versions linked.', 'success']]
    assert out['left'] == 0
    assert out['status'].startswith('No suggestions.')


def test_review_page_needs_two_ticks_and_reject_sends_every_game():
    out = _run(_VERSIONS_SETUP + _REVIEW + r"""
boxes[1].checked = false; boxes[2].checked = false;
await linkBtn.click(); await flush();
const afterOne = {calls: calls.length, notes: notes.slice(), left: list.children.length};
API.postData = {};
await rejectBtn.click(); await flush();
console.log(JSON.stringify({afterOne, last: calls[calls.length - 1], notes, left: list.children.length}));
""")
    assert out['afterOne'] == {'calls': 1, 'notes': [['Tick at least two games.', 'warning']], 'left': 1}
    assert out['last'] == ['POST', '/api/versions/reject', {'game_ids': [1, 2, 3]}, False]
    assert out['notes'][-1] == ['Marked as not versions.', 'success']
    assert out['left'] == 0


def test_review_page_failed_link_keeps_the_card_and_re_enables_buttons():
    out = _run(_VERSIONS_SETUP + _REVIEW + r"""
fail.post = {status: 409, message: 'Already linked.'};
await linkBtn.click(); await flush();
console.log(JSON.stringify({notes, left: list.children.length, a: linkBtn.disabled, b: rejectBtn.disabled}));
""")
    assert out['notes'] == [['Already linked.', 'error']]
    assert out['left'] == 1
    assert out['a'] is False and out['b'] is False


# --------------------------------------------------------------------------
# game-box-faces.js
# --------------------------------------------------------------------------

_FACES_SETUP = r"""
const calls = [], confirms = [], queue = [], records = [];
class FormData { constructor() { this.e = []; } append(k, v, n) { this.e.push([k, n || v]); } }
const fetchStub = async (url, opts) => {
  calls.push({url, method: opts.method, body: opts.body && opts.body.e});
  const r = queue.shift();
  return {status: r.status, json: async () => r.json};
};
const p = page({boxFacesImportBtn: {dataset: {gameId: '7'}}, boxFacesInput: {files: [{name: 'a.box.json'}], value: 'x'},
  boxFacesRemoveBtn: {dataset: {gameId: '7'}}, boxFacesHint: {hidden: true}, boxFacesStatus: {hidden: true},
  boxFacesCase: {}, boxFacesLabel: {}});
const l = load('static/js/game-box-faces.js', {document: p.document, fetch: fetchStub, FormData,
  showConfirm: (title, msg, ok) => confirms.push({title, msg, ok}), BoxViewer: {setRecord: r => records.push(r)}});
l.run(); await p.ready();
const input = p.els.boxFacesInput;
const OK = {status: 200, json: {success: true, data: {box_faces: {case: {name: 'Keep'}, source: 'auto'}}}};
"""


def test_import_posts_the_picked_files_and_shows_the_box():
    out = _run(_FACES_SETUP + r"""
queue.push(OK);
await input.fire('change'); await flush();
console.log(JSON.stringify({calls, value: input.value, notes, records, status: p.els.boxFacesStatus.hidden,
  label: p.els.boxFacesLabel.textContent, caseName: p.els.boxFacesCase.textContent,
  built: p.els.boxFacesRemoveBtn.dataset.built, hint: p.els.boxFacesHint.hidden}));
""")
    assert out['calls'] == [{'url': '/api/games/7/box-faces', 'method': 'POST',
                             'body': [['files', 'a.box.json']]}]
    assert out['value'] == ''
    assert out['notes'] == [['3D box imported.', 'success']]
    assert len(out['records']) == 1 and out['records'][0]['case']['name'] == 'Keep'
    assert out['status'] is False and out['hint'] is False
    assert out['label'] == '3D box built from the scans:' and out['built'] == '1'
    assert out['caseName'] == 'Keep'


def test_existing_box_asks_before_replacing_and_then_sends_replace():
    out = _run(_FACES_SETUP + r"""
queue.push({status: 409, json: {success: false, reason: 'exists'}});
await input.fire('change'); await flush();
const asked = confirms.map(c => c.title), noteCount = notes.length;
queue.push(OK);
confirms[0].ok(); await flush();
console.log(JSON.stringify({asked, noteCount, calls, notes}));
""")
    assert out['asked'] == ['Replace the 3D box?']
    assert out['noteCount'] == 0
    assert [c['body'] for c in out['calls']] == [[['files', 'a.box.json']],
                                                  [['files', 'a.box.json'], ['replace', '1']]]
    assert out['notes'] == [['3D box imported.', 'success']]


def test_other_failures_show_the_error_and_do_not_ask():
    out = _run(_FACES_SETUP + r"""
queue.push({status: 409, json: {success: false, reason: 'other', error: 'Bad box.'}});
await input.fire('change'); await flush();
queue.push({status: 500, json: {}});
await input.fire('change'); await flush();
console.log(JSON.stringify({confirms: confirms.length, notes}));
""")
    assert out['confirms'] == 0
    assert out['notes'] == [['Bad box.', 'error'], ['The box file could not be imported.', 'error']]


def test_remove_confirms_with_the_right_words_then_deletes():
    out = _run(_FACES_SETUP + r"""
queue.push(OK); await input.fire('change'); await flush(); notes.length = 0;
await p.els.boxFacesRemoveBtn.click();
const c = confirms[0];
queue.push({status: 200, json: {success: true}});
await c.ok(); await flush();
await p.els.boxFacesRemoveBtn.click();
queue.push({status: 500, json: {}});
await confirms[1].ok(); await flush();
console.log(JSON.stringify({title: c.title, msg: c.msg, other: confirms[1].msg, calls: calls.slice(1), notes,
  records, status: p.els.boxFacesStatus.hidden}));
""")
    assert out['title'] == 'Remove the 3D box?'
    assert 'built box is deleted' in out['msg']
    assert 'Slipcase files are not touched' in out['other']
    assert [(c['method'], c['url']) for c in out['calls']] == [('DELETE', '/api/games/7/box-faces')] * 2
    assert out['notes'] == [['3D box removed.', 'success'], ['The 3D box could not be removed.', 'error']]
    assert out['records'][-1] is None
    assert out['status'] is True


# --------------------------------------------------------------------------
# manual-reader.js
# --------------------------------------------------------------------------

_READER_SETUP = r"""
let destroyed = 0, opened = null, rejectOpen = false;
const pdfDoc = {numPages: 5, destroy() { destroyed++; },
  getPage: async n => ({getViewport: ({scale}) => ({width: 100 * scale, height: 150 * scale}),
                        render: () => ({promise: Promise.resolve()})})};
const pdfjs = {GlobalWorkerOptions: {},
  getDocument: opts => { opened = opts; return {destroy() { destroyed++; },
    promise: rejectOpen ? Promise.reject(new Error('bad pdf')) : Promise.resolve(pdfDoc)}; }};
const p = page({manualReaderModal: {dataset: {pdfjsUrl: '/p.mjs', workerUrl: '/w.mjs', vendorUrl: '/v/'}},
  manualReaderStage: {}, manualReaderPage: {}, manualReaderPrev: {}, manualReaderNext: {}});
const src = fs.readFileSync('static/js/manual-reader.js', 'utf8');
if (!src.includes('import(ds.pdfjsUrl)')) throw new Error('import call moved');
const l = load('', {document: p.document, __import: async () => pdfjs, ManualReader: null,
  matchMedia: () => ({matches: true}), devicePixelRatio: 1,
  location: {href: 'http://h/game/1'}, debounce: fn => fn, addEventListener() {}});
l.run(src.replace('import(ds.pdfjsUrl)', '__import(ds.pdfjsUrl)'));
await p.ready();
const R = l.ctx.ManualReader, modal = p.els.manualReaderModal, stage = p.els.manualReaderStage;
const label = () => p.els.manualReaderPage.textContent;
const link = {href: 'http://h/m.pdf'};
const click = o => R.openFromLink(link, Object.assign({ctrlKey: false, metaKey: false, shiftKey: false, button: 0,
  prevented: false, preventDefault() { this.prevented = true; }}, o));
const key = async k => { const e = await modal.fire('keydown', {key: k}); await flush(); return e.prevented; };
"""


def test_plain_click_opens_the_reader_and_modified_clicks_do_not():
    out = _run(_READER_SETUP + r"""
const evs = [{ctrlKey: true}, {metaKey: true}, {shiftKey: true}, {button: 1}].map(o => {
  const e = Object.assign({ctrlKey: false, metaKey: false, shiftKey: false, button: 0, prevented: false,
    preventDefault() { this.prevented = true; }}, o);
  R.openFromLink(link, e); return e.prevented;
});
await flush();
const untouched = {active: modal.classList.contains('active'), opened};
const ev = {ctrlKey: false, metaKey: false, shiftKey: false, button: 0, prevented: false, preventDefault() { this.prevented = true; }};
R.openFromLink(link, ev); await flush();
console.log(JSON.stringify({evs, untouched, prevented: ev.prevented, active: modal.classList.contains('active'),
  opened, worker: pdfjs.GlobalWorkerOptions.workerSrc, label: label(),
  prev: p.els.manualReaderPrev.disabled, next: p.els.manualReaderNext.disabled, sheets: stage.children.length}));
""")
    assert out['evs'] == [False] * 4
    assert out['untouched'] == {'active': False, 'opened': None}
    assert out['prevented'] is True and out['active'] is True
    assert out['opened'] == {'url': 'http://h/m.pdf', 'useWasm': False, 'wasmUrl': 'http://h/v/wasm/',
                             'cMapUrl': 'http://h/v/cmaps/', 'standardFontDataUrl': 'http://h/v/standard_fonts/'}
    assert out['worker'] == 'http://h/w.mjs'
    assert out['label'] == 'Page: 1 / 5'
    assert out['prev'] is True and out['next'] is False and out['sheets'] == 1


def test_keys_turn_pages_and_stop_at_the_ends():
    out = _run(_READER_SETUP + r"""
click(); await flush();
const seen = [];
for (const k of ['ArrowLeft', 'ArrowRight', 'PageDown', 'End', 'ArrowRight', 'PageUp', 'Home', 'x']) {
  const prevented = await key(k); seen.push([k, label(), prevented]);
}
console.log(JSON.stringify({seen, next: p.els.manualReaderNext.disabled}));
""")
    assert out['seen'] == [['ArrowLeft', 'Page: 1 / 5', True], ['ArrowRight', 'Page: 2 / 5', True],
                           ['PageDown', 'Page: 3 / 5', True], ['End', 'Page: 5 / 5', True],
                           ['ArrowRight', 'Page: 5 / 5', True], ['PageUp', 'Page: 4 / 5', True],
                           ['Home', 'Page: 1 / 5', True], ['x', 'Page: 1 / 5', False]]


def test_swipe_left_goes_forward_right_goes_back_and_short_swipes_do_nothing():
    out = _run(_READER_SETUP + r"""
click(); await flush();
const swipe = async (from, to) => { await stage.fire('pointerdown', {clientX: from});
  await stage.fire('pointerup', {clientX: to}); await flush(); return label(); };
console.log(JSON.stringify([await swipe(200, 100), await swipe(100, 70), await swipe(100, 160), await swipe(100, 160)]));
""")
    # left swipe 100px forward; 30px too short; right swipe back; right again at page 1 stays
    assert out == ['Page: 2 / 5', 'Page: 2 / 5', 'Page: 1 / 5', 'Page: 1 / 5']


def test_close_shuts_the_reader_and_keys_stop_working():
    out = _run(_READER_SETUP + r"""
click(); await flush();
await key('ArrowRight');
R.close();
const afterClose = {active: modal.classList.contains('active'), destroyed, sheets: stage.children.length};
await key('ArrowRight');
console.log(JSON.stringify({afterClose, label: label()}));
""")
    assert out['afterClose'] == {'active': False, 'destroyed': 1, 'sheets': 0}
    assert out['label'] == 'Page: 2 / 5'   # the key after close turned nothing


def test_a_manual_that_will_not_open_says_so():
    out = _run(_READER_SETUP + r"""
rejectOpen = true;
console.error = () => {}; l.ctx.console = {error() {}};
click(); await flush();
console.log(JSON.stringify({text: stage.children[0].textContent, active: modal.classList.contains('active')}));
""")
    assert out['text'].startswith('Could not open this manual.')
    assert out['active'] is True


# --------------------------------------------------------------------------
# box-viewer.js: the geometry it exports
# --------------------------------------------------------------------------

_VIEWER_SETUP = r"""
const p = page({});
const l = load('static/js/box-viewer.js', {document: Object.assign(p.document, {readyState: 'complete'})});
l.run();
const BV = l.ctx.BoxViewer;
const C = {width_mm: 40, height_mm: 60, depth_mm: 10};
const norm = cs => { // Newell normal, unit length
  let x = 0, y = 0, z = 0;
  cs.forEach((a, i) => { const b = cs[(i + 1) % cs.length];
    x += (a[1] - b[1]) * (a[2] + b[2]); y += (a[2] - b[2]) * (a[0] + b[0]); z += (a[0] - b[0]) * (a[1] + b[1]); });
  const n = Math.hypot(x, y, z); return [x / n, y / n, z / n].map(v => Math.round(v));
};
"""


def test_a_plain_box_is_six_outward_faces_of_the_right_size():
    out = _run(_VIEWER_SETUP + r"""
const patches = BV.boxPatches(C, null);
const byFace = {};
for (const q of patches) byFace[q.face] = {normal: norm(q.corners), at: q.corners[0],
  min: [0, 1, 2].map(k => Math.min(...q.corners.map(c => c[k]))), max: [0, 1, 2].map(k => Math.max(...q.corners.map(c => c[k])))};
console.log(JSON.stringify(byFace));
""")
    assert sorted(out) == ['back', 'bottom', 'edge', 'front', 'spine', 'top']
    expect = {'front': [0, 0, 1], 'back': [0, 0, -1], 'spine': [-1, 0, 0],
              'edge': [1, 0, 0], 'top': [0, 1, 0], 'bottom': [0, -1, 0]}
    flip = None
    for face, n in expect.items():
        # every face has the same winding, and its plane sits on the box surface
        got = out[face]['normal']
        flip = flip or (got[0] * n[0] + got[1] * n[1] + got[2] * n[2])
        assert got == [flip * v for v in n], face
        axis = [i for i, v in enumerate(n) if v][0]
        half = [20, 30, 5][axis]
        assert out[face]['min'][axis] == out[face]['max'][axis] == half * sum(n), face
    assert out['front']['min'] == [-20, -30, 5] and out['front']['max'] == [20, 30, 5]


def test_case_names_pick_how_the_box_opens():
    out = _run(_VIEWER_SETUP + r"""
console.log(JSON.stringify(['PS2 Jewel Case', 'GBA Box', 'Atari 2600 Box', 'Cartridge Box', 'DVD Keep Case', '', null, undefined].map(n => BV.caseKind(n))));
""")
    assert out == ['jewel', 'carton', 'carton', 'carton', 'keep', 'keep', 'keep', 'keep']


def test_opening_a_keep_case_splits_every_patch_at_the_seam():
    out = _run(_VIEWER_SETUP + r"""
const hinge = {axis: 'y', pivot: [-20, 0, 0], at: 0, max: 170};
const parts = BV.splitShell(BV.boxPatches(C, null), hinge);
const lid = parts.filter(q => q.part === 'lid'), base = parts.filter(q => q.part === 'base');
const zs = ps => ps.flatMap(q => q.corners.map(c => c[2]));
const carton = BV.splitShell(BV.boxPatches(C, null), {axis: 'x', pivot: [0, 30, -5], at: 30, max: 115});
console.log(JSON.stringify({lidMin: Math.min(...zs(lid)), lidMax: Math.max(...zs(lid)),
  baseMin: Math.min(...zs(base)), baseMax: Math.max(...zs(base)), total: parts.length,
  cartonLid: carton.filter(q => q.part === 'lid').map(q => q.face), cartonBase: carton.filter(q => q.part === 'base').length}));
""")
    assert (out['lidMin'], out['lidMax']) == (0, 5)
    assert (out['baseMin'], out['baseMax']) == (-5, 0)
    assert out['total'] == 10      # front, back, spine, edge, top, bottom: front and back stay whole in one half
    assert out['cartonLid'] == ['top']
    assert out['cartonBase'] == 5
