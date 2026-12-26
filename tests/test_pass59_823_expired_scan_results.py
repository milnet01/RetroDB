"""PASS-59-823: a ROM Tools page does not keep results its server has forgotten.

The page scripts run in Node against stand-ins for the DOM and the server.
"""
import json
import os
import re
import shutil
import subprocess

import pytest

from tests._util import REPO_ROOT, read_source
from tests.test_pass59_rom_tools import pages  # noqa: F401 — the page-render fixture

NODE = shutil.which('node')
needs_node = pytest.mark.skipif(NODE is None, reason='node not available')

_HARNESS = r"""
const vm = require('vm');
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const elements = {};
function element() {
  return {style: {}, dataset: {}, value: '', checked: false, innerHTML: '', textContent: '',
    classList: {add() {}, remove() {}, toggle() {}, contains: () => false},
    addEventListener() {}, appendChild() {}, setAttribute() {}, querySelectorAll: () => []};
}
const store = Object.assign({}, input.session);
const notices = [];
const ctx = {
  console, setTimeout, setInterval: () => 1, clearInterval() {},
  addEventListener() {},
  document: {addEventListener() {}, createElement: element,
    getElementById: id => (elements[id] = elements[id] || element()),
    querySelector: () => element(), querySelectorAll: () => []},
  sessionStorage: {getItem: k => store[k] || null, setItem: (k, v) => { store[k] = v; },
    removeItem: k => { delete store[k]; }},
  safeParseJSON: (k, fallback) => (store[k] ? JSON.parse(store[k]) : fallback),
  t: s => s, tn: (one, many) => many, formatNumber: String, formatBytes: String, escapeHtml: String,
  getThemedIcon: () => '', actionArgs: () => '',
  showNotification: message => notices.push(message), showModal() {},
  showConfirm: (title, message, yes) => { ctx.confirmed = yes(); },
  fetch: async () => ({json: async () => input.reply}),
  API: {get: async () => {
    if (input.taskStatus === 404) { const e = new Error('gone'); e.status = 404; throw e; }
    return {status: 'completed'};
  }},
};
ctx.window = ctx;
vm.createContext(ctx);
vm.runInContext(input.shared, ctx);
vm.runInContext(input.page, ctx);
(async () => {
  vm.runInContext(input.act, ctx);
  await ctx.confirmed;
  await new Promise(done => setTimeout(done, 20));
  process.stdout.write(JSON.stringify({notices, store,
    card: (elements.resultsCard || element()).style.display || '',
    left: vm.runInContext(input.left, ctx)}));
})().catch(e => { console.error(e.stack); process.exit(1); });
"""


def _run(html, **case):
    script = next(s for s in re.findall(r'<script nonce="[^"]*">(.*?)</script>', html, re.S)
                  if 'SessionState.setKey' in s)
    case.update(page=script, shared=read_source(os.path.join('static', 'js', 'rom-tools.js')))
    result = subprocess.run([NODE, '-e', _HARNESS], input=json.dumps(case), cwd=REPO_ROOT,
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr[-800:]
    return json.loads(result.stdout)


EXPIRED = "The last scan's results have expired. Start a new scan."
REFUSAL = {'success': False, 'expired': True, 'error': 'übersetzt'}


@needs_node
@pytest.mark.parametrize('path, setup, left', [
    ('/tools/duplicate-finder',
     "duplicateGroups = [{files: [{path: 'a'}, {path: 'b'}]}];", 'duplicateGroups.length'),
    ('/tools/screenshot-dedup',
     "dedupGroups = [{game_id: 1, duplicate_sets: [{files: [{filename: 'a'}]}]}];",
     'dedupGroups.length'),
])
def test_a_refused_delete_clears_the_results_and_asks_for_a_new_scan(pages, path, setup, left):
    out = _run(pages(path, {}), session={}, reply=REFUSAL, left=left,
               act=setup + "scanTaskId = 'gone'; deleteUnselected();")
    assert out['notices'] == [EXPIRED]
    assert out['left'] == 0
    assert out['card'] == 'none'


def _archive(html, task_status):
    saved = {'taskId': None, 'resultsTaskId': 't1', 'results': [{'path': 'a', 'type': 'unwanted'}]}
    return _run(html, session={'archiveScannerState': json.dumps(saved)}, taskStatus=task_status,
                reply={}, left='scanResults.length',
                act='updateResultsTable = updateStats = updateBatchButtons = '
                    'setBatchButtonsDisabled = () => {}; loadSessionState();')


@needs_node
def test_archive_rows_of_a_forgotten_scan_stay_and_the_page_says_so_once(pages):
    out = _archive(pages('/tools/archive-scanner', {}), 404)
    assert out['notices'] == ['These results are from an earlier scan. '
                              'Scan again if your files have changed.']
    assert out['left'] == 1
    assert json.loads(out['store']['archiveScannerState'])['resultsTaskId'] is None


@needs_node
def test_archive_rows_of_a_scan_the_server_still_has_stay(pages):
    out = _archive(pages('/tools/archive-scanner', {}), 200)
    assert out['notices'] == []
    assert out['left'] == 1


@pytest.mark.parametrize('url, body', [
    ('/api/rom-tools/duplicate-finder/delete', {'task_id': 'gone', 'files': []}),
    ('/api/rom-tools/screenshot-dedup/delete',
     {'task_id': 'gone', 'deletions': [{'game_id': 1, 'filename': 'a.png'}]}),
])
def test_the_expired_refusal_is_marked(admin_test_client, url, body):
    client, csrf = admin_test_client()
    resp = client.post(url, json=body, headers={'X-CSRF-Token': csrf})
    assert resp.status_code == 400
    assert resp.get_json()['expired'] is True
