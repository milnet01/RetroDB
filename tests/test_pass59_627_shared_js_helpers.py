"""PASS-59-627: helpers the page scripts used to copy now exist once.

Source pins say a copy has not come back; the node run proves the shared
job poller and failMessage behave as the two job pages need.
"""
import json
import re
import shutil
import subprocess

import pytest

from tests._util import REPO_ROOT

NODE = shutil.which('node')
needs_node = pytest.mark.skipif(NODE is None, reason='node not available')


def _js(name):
    with open(f'{REPO_ROOT}/static/js/{name}', encoding='utf-8') as fh:
        return fh.read()


@pytest.mark.parametrize('name', ['ai-fill-bulk.js', 'versions.js', 'duplicate-entries.js', 'mame-names.js'])
def test_failmessage_is_not_copied_into_page_scripts(name):
    assert 'function failMessage' not in _js(name)
    assert 'function failMessage' in _js('utils.js')


def test_mame_names_shows_the_servers_start_error_through_the_shared_helper():
    src = _js('mame-names.js')
    assert 'err && err.status && err.message' not in src
    assert "failMessage(err, t('Could not start the run.'))" in src


def test_both_job_pages_use_the_one_poller():
    for name in ('ai-fill-bulk.js', 'mame-names.js'):
        src = _js(name)
        assert 'createJobPoller(' in src
        assert 'pollMisses' not in src


def test_api_verbs_share_one_request_path():
    src = _js('utils.js')
    assert src.count('throw await _apiHttpError(response)') == 1
    assert src.count('_logApiError(') == 2  # its definition and the one call


def test_namespace_lists_the_helpers_it_was_missing():
    src = _js('utils.js')
    for name in ('actionArgs', 'safeParseJSON', 'scrollMotion', 'failMessage', 'createJobPoller'):
        assert f'RetroDB.{name} = {name};' in src


def test_bulk_edit_loads_its_dropdowns_through_one_function():
    src = _js('bulk-edit.js')
    assert src.count('API.get(`/api/dropdown-options/') == 1
    assert src.count('async function loadDropdownOptions') == 1


def test_bulk_scrape_leaves_bulk_mode_in_one_place_and_trusts_getthemedicon():
    src = _js('bulk-scrape.js')
    assert src.count("typeof exitBulkMode === 'function'") == 1
    assert 'typeof getThemedIcon' not in src


def test_ra_refresh_toast_start_exists_once():
    both = _js('main.js') + _js('game-list.js')
    assert both.count("UnifiedToastController.showActiveToast('ra-refresh'") == 1


_RUN = r"""
const fs = require('fs');
const src = fs.readFileSync('static/js/utils.js', 'utf8');
const grab = n => new RegExp('function ' + n + '[\\s\\S]*?\\n}\\n').exec(src)[0];
const timers = [];
const log = {};
const setTimeout = (fn, ms) => { timers.push({fn, ms, live: true}); return timers.length - 1; };
const clearTimeout = id => { if (timers[id]) timers[id].live = false; };
let reply = () => ({running: true});
const API = {get: async () => { const r = reply(); if (r instanceof Error) throw r; return r; }};
eval(grab('failMessage') + grab('createJobPoller') + 'globalThis.F = failMessage; globalThis.P = createJobPoller;');
%s
"""


def _run(body):
    res = subprocess.run([NODE, '-e', _RUN % body], cwd=REPO_ROOT, capture_output=True, text=True, timeout=60)
    assert res.returncode == 0, res.stderr[-1500:]
    return json.loads(res.stdout.strip().splitlines()[-1])


@needs_node
def test_failmessage_prefers_the_servers_message():
    out = _run("""console.log(JSON.stringify([
      F(Object.assign(new Error('Busy.'), {status: 409}), 'x'), F(new Error('net'), 'x'), F(null, 'x')]));""")
    assert out == ['Busy.', 'x', 'x']


@needs_node
def test_poller_keeps_asking_while_running_then_reports_done_once():
    out = _run("""
    const seen = []; let n = 0;
    reply = () => ({running: ++n < 3});
    const poll = P({url: '/s', show: s => s.running, onMiss() {}, onGiveUp() {}, onDone: s => seen.push('done')});
    (async () => {
      await poll();
      for (let i = 0; i < 5; i++) { const t = timers.filter(x => x.live).pop(); if (!t) break; t.live = false; await t.fn(); }
      console.log(JSON.stringify({seen, delays: timers.map(x => x.ms)}));
    })();""")
    assert out == {'seen': ['done'], 'delays': [2000, 2000]}


@needs_node
def test_poller_slows_down_on_misses_and_gives_up_after_ten():
    out = _run("""
    let misses = 0, gaveUp = 0; reply = () => new Error('down');
    const poll = P({url: '/s', show: () => true, onMiss: () => { misses++; }, onGiveUp: () => { gaveUp++; }});
    (async () => {
      await poll();
      for (let i = 0; i < 12; i++) { const t = timers.filter(x => x.live).pop(); if (!t) break; t.live = false; await t.fn(); }
      console.log(JSON.stringify({misses, gaveUp, first: timers[0].ms, count: timers.length}));
    })();""")
    assert out == {'misses': 10, 'gaveUp': 1, 'first': 5000, 'count': 9}


@needs_node
def test_a_second_start_replaces_the_pending_poll_instead_of_doubling_it():
    out = _run("""
    reply = () => ({running: true});
    const poll = P({url: '/s', show: s => s.running, onMiss() {}, onGiveUp() {}});
    (async () => { await poll(); await poll();
      console.log(JSON.stringify({live: timers.filter(x => x.live).length})); })();""")
    assert out == {'live': 1}
