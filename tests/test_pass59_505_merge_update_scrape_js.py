"""PASS-59-505 (part a): behaviour tests for three page scripts.

duplicate-entries.js (merge payload), updates.js (install confirmation and
the restart wait) and bulk-scrape.js (start payload) are run for real in Node
with stub globals, like test_pass59_241_silent_failures.py. Each test fails if
the script's matching behaviour is broken.
"""
import json
import os
import shutil
import subprocess

import pytest

from tests._util import REPO_ROOT

NODE = shutil.which('node')
needs_node = pytest.mark.skipif(NODE is None, reason='node not available')

_ANY = r"""
const any = new Proxy(function () {}, {
  get: (_t, k) => (k === 'then' ? undefined : any), apply: () => any, construct: () => any,
});
const drain = () => new Promise(r => setImmediate(r));
const vm = require('vm'); const fs = require('fs');
"""


def _run(script, *args):
    res = subprocess.run([NODE, '-e', _ANY + script, *args], cwd=REPO_ROOT,
                         capture_output=True, text=True, timeout=60)
    assert res.returncode == 0, res.stderr[-1500:]
    return json.loads(res.stdout.strip().splitlines()[-1])


# ---------------------------------------------------------------- duplicates

_DUP = r"""
class El {
  constructor(tag) { this.tag = tag; this.children = []; this.listeners = {}; this.dataset = {}; this.style = {}; }
  append(...n) { n.forEach(x => typeof x !== 'string' && this.children.push(x)); }
  appendChild(n) { this.children.push(n); return n; }
  addEventListener(ev, fn) { this.listeners[ev] = fn; }
  remove() {}
  focus() {}
  get parentElement() { return any; }
  set innerHTML(_v) { this.children = []; }
  querySelector(sel) {
    const walk = n => { if (n.tag === 'input' && n.checked) return n;
      for (const c of n.children) { const f = walk(c); if (f) return f; } return null; };
    return sel === 'input:checked' ? walk(this) : null;
  }
}
const byId = {duplicateEntries: new El('div'), duplicateGroups: new El('ul'),
  duplicateStatus: new El('p'), duplicateSystem: Object.assign(new El('select'), {value: ''}),
  duplicateFindBtn: new El('button')};
const posts = []; const confirms = [];
let ready;
const ctx = {console, URLSearchParams, Number,
  document: {getElementById: id => byId[id] || null, createElement: tag => new El(tag),
             addEventListener: (_e, fn) => { ready = fn; }},
  t: (s) => s, tn: (one, many, n, p) => (n === 1 ? one : many).replace(/\{(\w+)\}/g, (m, k) => (p && k in p ? p[k] : k === 'n' || k === 'count' ? n : m)),
  formatNumber: String, showNotification() {},
  showConfirm: (title, msg, cb) => confirms.push(cb),
  DOM: {keepFocus: (_p, fn) => fn()},
  API: {get: async () => ({groups: [{system: 'NES', suggested_keep: 10,
          games: [{id: 10, title: 'A', source: 'clz'}, {id: 11, title: 'B', source: 'steam'},
                  {id: 12, title: 'C', source: 'file', file: 'c.nes'}]}]}),
        post: async (url, body) => { posts.push([url, body]); return {}; }}};
ctx.window = ctx; vm.createContext(ctx);
vm.runInContext(fs.readFileSync('static/js/duplicate-entries.js', 'utf8'), ctx);
(async () => {
  ready(); byId.duplicateFindBtn.listeners.click(); await drain();
  const card = byId.duplicateGroups.children[0];
  const [games, , actions] = [card.children[1], 0, card.children[3]];
  const radios = games.children.map(li => li.children[0].children[0]);
  const [mergeBtn, rejectBtn] = actions.children;
  const out = {};
  const merge = async () => { mergeBtn.listeners.click(); const n = confirms.length;
    if (out.postsBeforeConfirm === undefined) out.postsBeforeConfirm = posts.length; confirms[n - 1](); await drain(); return posts[posts.length - 1]; };
  out.defaultMerge = await merge();
  radios.forEach(r => { r.checked = r.value === 12; });
  out.pickedMerge = await merge();
  rejectBtn.listeners.click(); await drain();
  out.reject = posts[posts.length - 1];
  out.groups = byId.duplicateGroups.children.length;
  console.log(JSON.stringify(out));
})();
"""


@needs_node
def test_merge_sends_the_ticked_entry_and_removes_the_rest():
    out = _run(_DUP)
    assert out['postsBeforeConfirm'] == 0, 'merge posted before the user confirmed'
    assert out['defaultMerge'] == ['/api/duplicate-entries/merge', {'keep_id': 10, 'remove_ids': [11, 12]}]
    assert out['pickedMerge'] == ['/api/duplicate-entries/merge', {'keep_id': 12, 'remove_ids': [10, 11]}]


@needs_node
def test_not_duplicates_sends_every_entry_of_the_group():
    out = _run(_DUP)
    assert out['reject'] == ['/api/duplicate-entries/reject', {'game_ids': [10, 11, 12]}]


# ------------------------------------------------------------------- updates

_UPD = r"""
const mode = process.argv[1];
const posts = []; const confirms = []; const timers = []; const notes = [];
let reloads = 0; let appended = 0; let handler; const fetches = [];
const card = {addEventListener: (_e, fn) => { handler = fn; }, querySelector: () => any};
const ctx = {console, Date, t: s => s, showNotification: (m, ty) => notes.push(ty),
  showConfirm: (_t, _m, cb) => confirms.push(cb),
  setTimeout: fn => { timers.push(fn); return 1; }, clearTimeout() {},
  document: {readyState: 'complete', querySelector: sel => (sel === '[data-update-card]' ? card : null),
             createElement: () => any, body: {append: () => { appended++; }}, addEventListener() {}},
  location: {reload: () => { reloads++; }},
  fetch: async () => { const f = fetches.shift(); if (f === 'down') throw new Error('down'); return f; },
  API: {get: async () => ({current: '1.0', available: true, latest: {version: '2.0'}, can_install: true,
          job: {state: 'ready'}}),
        post: async (url) => { posts.push(url); if (mode === 'refuse') { const e = new Error('x'); e.data = {reason: 'busy'}; throw e; } return {}; }}};
ctx.window = ctx; vm.createContext(ctx);
vm.runInContext(fs.readFileSync('static/js/updates.js', 'utf8'), ctx);
const ok = v => ({ok: true, json: async () => ({version: v})});
(async () => {
  await drain();
  const btn = {dataset: {updateAction: 'install'}, disabled: false};
  handler({target: {closest: () => btn}}); await drain();
  const out = {postsBeforeConfirm: posts.length, confirms: confirms.length};
  confirms[0](); await drain();
  out.posts = posts.slice(); out.overlay = appended; out.timers = timers.length; out.notes = notes;
  out.btnDisabled = btn.disabled;
  if (mode === 'restart') {
    const tick = async () => { const fn = timers.shift(); if (fn) fn(); await drain(); };
    fetches.push(ok('1.0'));          // up, same version, never went down
    await tick(); out.reloadSameVersion = reloads;
    fetches.push('down');             // outage
    await tick(); out.reloadWhileDown = reloads;
    fetches.push(ok('1.0'));          // back
    await tick(); out.reloadAfterOutage = reloads;
  }
  console.log(JSON.stringify(out));
})();
"""


@needs_node
def test_install_asks_first_then_posts_and_shows_the_overlay():
    out = _run(_UPD, 'restart')
    assert out['confirms'] == 1 and out['postsBeforeConfirm'] == 0, 'install ran without asking'
    assert out['posts'] == ['/api/updates/install']
    assert out['overlay'] == 1 and out['timers'] == 1


@needs_node
def test_restart_wait_reloads_only_after_the_server_went_down_and_came_back():
    out = _run(_UPD, 'restart')
    assert out['reloadSameVersion'] == 0, 'reloaded before the server restarted'
    assert out['reloadWhileDown'] == 0
    assert out['reloadAfterOutage'] == 1, 'overlay stayed stuck after the server came back'


@needs_node
def test_refused_install_shows_error_and_no_overlay():
    out = _run(_UPD, 'refuse')
    assert out['overlay'] == 0 and out['timers'] == 0
    assert out['notes'] == ['error']
    assert out['btnDisabled'] is False


# --------------------------------------------------------------- bulk scrape

_BULK = r"""
const posts = []; const modals = [];
const ctx = {console, t: s => s, formatNumber: String, getThemedIcon: k => k,
  document: {addEventListener() {}, getElementById: () => null},
  showModal: (a, b) => modals.push(a), showNotification() {},
  API: {post: async (url, body) => { posts.push([url, body]); return {success: false, error: 'no'}; }},
  location: {href: 'http://x/games'}};
ctx.window = ctx; vm.createContext(ctx);
vm.runInContext(fs.readFileSync('static/js/bulk-scrape.js', 'utf8'), ctx);
(async () => {
  const C = ctx.BulkScrapeController;
  await C.start([]); const emptyPosts = posts.length;
  await C.start([4, 5], 7, 'full_rescrape_keep_media');
  await C.start([6]);
  console.log(JSON.stringify({emptyPosts, modals: modals.length, posts}));
})();
"""


@needs_node
def test_bulk_scrape_start_sends_ids_mode_and_system():
    out = _run(_BULK)
    assert out['emptyPosts'] == 0 and out['modals'] == 1
    url, body = out['posts'][0]
    assert url == '/api/bulk-scrape-job/start'
    assert body == {'game_ids': [4, 5], 'return_url': 'http://x/games',
                    'scrape_mode': 'full_rescrape_keep_media', 'system_id': 7}


@needs_node
def test_bulk_scrape_default_mode_only_fills_missing():
    out = _run(_BULK)
    body = out['posts'][1][1]
    assert body['scrape_mode'] == 'fill_missing'
    assert 'system_id' not in body
