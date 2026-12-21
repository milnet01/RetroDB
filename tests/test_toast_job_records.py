"""Toast job types: one record per type, and the card is drawn from one view.

Runs the real toast controller in Node.
"""
import json
import shutil
import subprocess

import pytest

from tests._util import REPO_ROOT

NODE = shutil.which('node')
needs_node = pytest.mark.skipif(NODE is None, reason='node not available')

_LOAD = r"""
const vm = require('vm'); const fs = require('fs');
function mkEl() {
  const q = {}; const cls = new Set();
  return {textContent: '', innerHTML: '', style: {setProperty() {}}, dataset: {},
    classList: {toggle(n, f) { f ? cls.add(n) : cls.delete(n); }},
    setAttribute() {}, insertAdjacentElement() {}, remove() {},
    querySelector(s) { return q[s] = q[s] || mkEl(); }, _q: q};
}
const ctx = {console, setInterval: () => 1, clearInterval(){}, setTimeout: () => 1, clearTimeout(){},
  Map, Set, JSON, Promise, Object, String, Number,
  localStorage: {getItem(){return null}, setItem(){}, removeItem(){}},
  document: {addEventListener(){}, hidden: false, documentElement: {getAttribute(){return 'cyberpunk'}}, readyState: 'complete', createElement: mkEl,
             querySelector(){return null}, getElementById(){return null}},
  showNotification(){}, t: s => s, addEventListener(){},
  Notifications: {announce(){}}, IS_EDITOR: true};
ctx.window = ctx; vm.createContext(ctx);
vm.runInContext(fs.readFileSync('static/js/toast-controller.js', 'utf8'), ctx);
const C = ctx.UnifiedToastController;
const types = vm.runInContext('Object.values(ToastTypes)', ctx);
%s
"""


def _run(body):
    res = subprocess.run([NODE, '-e', _LOAD % body], cwd=REPO_ROOT, capture_output=True,
                         text=True, timeout=60)
    assert res.returncode == 0, res.stderr[-1500:]
    return json.loads(res.stdout.strip().splitlines()[-1])


@needs_node
def test_every_job_type_has_its_own_stack_position_and_urls():
    got = _run("console.log(JSON.stringify(types.map(c => [c.id, c.priority, c.endpoint, c.cancelUrl])));")
    ids = [row[0] for row in got]
    assert 'box-build' in ids and len(ids) == len(set(ids))
    assert len({row[1] for row in got}) == len(got), 'two job types share a stack position'
    for job_id, _, endpoint, cancel_url in got:
        # ra-sync is the one job whose URLs end in sync-status / sync-cancel.
        assert endpoint.endswith('/status') or endpoint.endswith('/sync-status'), job_id
        assert cancel_url.endswith('/cancel') or cancel_url.endswith('/sync-cancel'), job_id


@needs_node
def test_polling_and_cancel_read_the_records():
    got = _run("""
C._burstPollAll = () => {};
C.startPolling();
const polled = [...C.pollingEndpoints.keys()];
const posted = [];
ctx.API = {post: async (u) => { posted.push(u); }, get: async () => ({paused: false})};
C._clearCancelled = () => {};
(async () => {
  for (const id of polled) await C.performCancel(id);
  await C.togglePause('psn-refresh'); await C.togglePause('image-resize');
  console.log(JSON.stringify({polled, posted}));
})();
""")
    assert 'box-build' in got['polled'] and 'ai-fill' in got['polled']
    assert '/api/maintenance/box-build/cancel' in got['posted']
    assert '/api/psn/bulk-refresh/pause' in got['posted']
    assert len(got['posted']) == len(got['polled']) + 1  # image-resize has no pause


@needs_node
def test_the_card_redraws_when_any_value_it_draws_changes():
    """The skip-if-unchanged check reads the values the card is written from,
    so a counter the card shows (bulk scrape's success_count, the processing
    position) cannot freeze it."""
    got = _run("""
const cfg = C.getTypeConfig('bulk-scrape');
const toast = mkEl();
const base = {running: true, percent: 10, total: 9, processing: 1, success_count: 0, failed: 0, skipped: 0};
const shown = (d) => { C.updateActiveToastContent(toast, 'bulk-scrape', cfg, d);
  return [toast.querySelector('[data-current]').textContent, toast.querySelector('[data-stat="success"]').textContent]; };
const out = [shown(base), shown({...base, processing: 2}), shown({...base, processing: 2, success_count: 1})];
console.log(JSON.stringify(out));
""")
    assert got == [['1', '0'], ['2', '0'], ['2', '1']]


@needs_node
def test_the_created_card_shows_each_types_stats():
    got = _run("""
const out = {};
for (const c of types) {
  out[c.id] = C.getActiveToastHTML(c.id, c, {running: true, success: 4, failed: 2, skipped: 1,
    upscaled: 7, downscaled: 3, current_game: 'G', current_npwr: 'NPWR1'});
}
console.log(JSON.stringify(out));
""")
    assert 'data-stat="upscaled">7' in got['image-resize']
    assert 'data-stat="failed">2' in got['box-build']
    assert 'found' in got['ra-refresh'] and 'data-stat="failed"' not in got['ra-refresh']
    assert 'NPWR1' in got['psn-refresh'] and 'NPWR1' not in got['ai-fill']
    assert 'data-stat' not in got['hltb-bulk']
    assert 'data-toast-action="pause"' in got['bulk-scrape']
    assert 'data-toast-action="pause"' not in got['ai-fill']


@needs_node
def test_a_job_that_ended_with_an_error_shows_stopped_not_complete():
    """PASS-59-782: the live card reads the error a finished job carries, so a
    run that stopped (service down) or failed is not titled Complete."""
    got = _run("""
const cfg = C.getTypeConfig('hltb-bulk');
const title = (d) => { const toast = mkEl(); C.updateActiveToastContent(toast, 'hltb-bulk', cfg, d);
  return [toast.querySelector('.toast-title').textContent, toast.querySelector('[data-subtitle]').textContent]; };
const done = {running: false, completed: true, percent: 100, total: 5, current: 3};
console.log(JSON.stringify([title(done), title({...done, error: 'Service is down'})]));
""")
    assert got[0][0].endswith('Complete')
    assert got[1] == [got[1][0], 'Service is down'] and got[1][0].endswith('Stopped')


@needs_node
def test_a_finished_job_with_only_a_notice_stays_complete_and_a_stopped_card_has_the_error_icon():
    """PASS-59-782 review: an RA sync with nothing to do carries a notice, not an
    error, so its card is Complete; a card that is Stopped shows the error icon."""
    got = _run("""
const cfg = C.getTypeConfig('ra-refresh');
const card = (d) => { const toast = mkEl(); C.updateActiveToastContent(toast, 'ra-refresh', cfg, d);
  return [toast.querySelector('.toast-title').textContent, toast.querySelector('[data-subtitle]').textContent,
          toast.querySelector('.toast-icon') ? toast.querySelector('.toast-icon').textContent : null]; };
const done = {running: false, completed: true, percent: 100, total: 0, current: 0};
console.log(JSON.stringify([card({...done, notice: 'Nothing to sync'}), card({...done, error: 'Down'}), card(done)]));
""")
    assert got[0][0].endswith('Complete') and got[0][1] == 'Nothing to sync'
    assert got[1][0].endswith('Stopped')
    assert got[1][2] != got[2][2]
