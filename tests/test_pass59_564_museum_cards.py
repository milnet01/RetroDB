"""A controller card museum.js rebuilds matches the one the page draws, and
its limits come from one place. The real museum.js runs in Node against a
stand-in page."""
import json
import os
import shutil
import subprocess

import pytest

from tests._util import REPO_ROOT, read_source

NODE = shutil.which('node')

_HARNESS = r"""
const vm = require('vm');
const fs = require('fs');
function el(tag, cls) {
  const e = {tag, className: cls || '', attrs: {}, kids: [], dataset: {}, style: {}, textContent: '', value: ''};
  e.setAttribute = (k, v) => { e.attrs[k] = String(v); e[k] = String(v); };
  e.addEventListener = () => {};
  e.appendChild = k => { e.kids.push(k); return k; };
  e.append = (...k) => { e.kids.push(...k); };
  e.insertBefore = k => { e.kids.push(k); return k; };
  e.replaceChildren = (...k) => { e.kids = k; };
  e.remove = () => {};
  e.querySelector = sel => {
    for (const k of e.kids) {
      if (sel === '.' + k.className || sel === k.tag) return k;
      const deep = k.querySelector(sel);
      if (deep) return deep;
    }
    return null;
  };
  return e;
}
const card = el('div', 'museum-controller-card');
const box = el('div', 'museum-controller-image');
const name = el('h4', 'museum-controller-name');
name.textContent = 'Saturn Pad';
card.kids = [box, name];
const looked = [], notes = [];
const text = el('span');
const ticks = [1, 2, 3, 4].map(n => ({value: String(n), checked: true}));
const document = {
  addEventListener() {},
  createElement: tag => el(tag),
  getElementById: id => (id === 'museumCompareText' ? text : null),
  querySelector(sel) { looked.push(sel); return sel === '[data-controller-id="7"]' ? card : null; },
  querySelectorAll: sel => (sel.indexOf('input:checked') >= 0 ? ticks.filter(x => x.checked) : []),
};
const ctx = {document, window: {}, console,
  t: (s, p) => s.replace(/\{(\w+)\}/g, (m, k) => (p && k in p ? p[k] : m)),
  formatBytes: n => (n / 1048576) + ' MB',
  showNotification: m => notes.push(m), showConfirm: () => notes.push('confirm'),
  escapeHtml: s => s};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(process.argv[2], 'utf8'), ctx);
const out = {};
vm.runInContext("_updateControllerImage('7', 'saturn.webp')", ctx);
const img = box.querySelector('img');
out.alt = img.attrs.alt;
out.title = img.title || img.attrs.title || null;
out.buttons = box.querySelector('.museum-controller-image-actions').kids.map(b => b.type);
box.kids = [];
ctx._resetPlaceholder(7);
out.placeholder = box.querySelector('.museum-controller-image-actions').kids.map(b => b.type || null);
looked.length = 0;
for (const fn of ['_showControllerOverlay', '_removeControllerOverlay']) ctx[fn]('7"] , body', 'x');
out.lookups = looked;
const upload = size => {
  notes.length = 0;
  ctx.handleControllerUpload(7, {files: [{size}], dataset: {maxBytes: String(20 * 1048576)}, value: ''});
  return notes[0];
};
out.under = upload(15 * 1048576);
out.over = upload(21 * 1048576);
notes.length = 0;
ctx.toggleMuseumCompare(ticks[3]);
out.refusal = notes[0];
ticks[1].checked = false;
ctx.toggleMuseumCompare({value: '9', checked: false});
out.count = text.textContent;
console.log(JSON.stringify(out));
"""


@pytest.fixture(scope='module')
def page(tmp_path_factory):
    if NODE is None:
        pytest.skip('node not available')
    harness = tmp_path_factory.mktemp('museum') / 'harness.js'
    harness.write_text(_HARNESS)
    done = subprocess.run([NODE, str(harness), os.path.join(REPO_ROOT, 'static', 'js', 'museum.js')],
                          capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1])


def test_rebuilt_picture_is_named_after_the_controller(page):
    assert page['alt'] == 'Saturn Pad'
    assert page['title'] == 'saturn.webp'


def test_rebuilt_buttons_are_plain_buttons(page):
    assert page['buttons'] == ['button'] * 3
    assert page['placeholder'] == ['button'] * 2


def test_a_card_lookup_takes_whole_numbers_only(page):
    assert page['lookups'] == ['[data-controller-id="7"]'] * 2


def test_upload_limit_is_the_one_the_page_gives(page):
    assert page['under'] == 'confirm'
    assert page['over'] == 'Image must be under 20 MB'


def test_compare_messages_name_the_limit(page):
    assert page['refusal'] == 'You can compare up to 3 systems.'
    assert page['count'] == '2 of 3 systems ticked.'
    src = read_source('static/js/museum.js')
    assert 'up to three' not in src and 'of 3 systems' not in src


def test_the_page_gives_the_server_upload_limit():
    html = read_source('templates/museum/_parts/controllers.html')
    assert 'data-max-bytes="{{ config.MUSEUM_UPLOAD_MAX_BYTES' in html
