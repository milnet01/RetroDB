"""PASS-59-778: Pause and Resume on CHD Converter, CHD Verify, Duplicate Finder,
Screenshot Dedup and Multi-Disc Organizer.

Server side: each of the four task types holds its worker while paused (the
task's own loop, not just the pause endpoint) and goes on when resumed.
Page side: each page carries the button and wires it to start, restore and end.
"""
import json
import shutil
import subprocess
import threading
import time

import pytest

from tests._util import REPO_ROOT, read_source
from tests.test_pass59_rom_tools import rom_client  # noqa: F401


def _wait(cond, timeout=5.0):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.02)
    return False


def _hold_and_release(monkeypatch, tools, post, start):
    """Start a task whose first loop pass finds it paused. Returns the task
    and the number of loop passes made while held, once released and ended."""
    parked = threading.Event()
    real_wait = tools._wait_if_paused

    def spy(task):
        if task.get('status') == 'paused':
            parked.set()
        return real_wait(task)
    monkeypatch.setattr(tools, '_wait_if_paused', spy)

    # Pause the moment the task exists, before its worker's first pass.
    real_start = tools._start_task

    def start_paused(*a, **k):
        task = real_start(*a, **k)
        task['status'] = 'paused'
        return task
    monkeypatch.setattr(tools, '_start_task', start_paused)

    task_id = start()
    task = tools._rom_tool_tasks[task_id]
    assert parked.wait(5), 'the worker never reached the pause wait'
    held_progress = task.get('progress', 0)
    assert task['status'] == 'paused'
    assert post(f'/api/rom-tools/task/{task_id}/resume', {}).status_code == 200
    assert _wait(lambda: task.get('end_time') is not None or task['status'] in ('completed', 'failed'))
    return task, held_progress


def test_chd_convert_holds_while_paused_and_resumes(rom_client, monkeypatch):  # noqa: F811
    import routes.tools as tools
    post, roms = rom_client
    monkeypatch.setattr(tools.shutil, 'which', lambda _p: '/usr/bin/chdman')
    (roms / 'a.cue').write_bytes(b'x')
    (roms / 'a.bin').write_bytes(b'x')
    monkeypatch.setattr(tools.subprocess, 'run',
                        lambda cmd, **_k: type('R', (), {'returncode': 1, 'stderr': '', 'stdout': ''})())
    task, held = _hold_and_release(
        monkeypatch, tools, post,
        lambda: post('/api/rom-tools/chd-converter/convert',
                     {'files': [str(roms / 'a.cue')]}).get_json()['task_id'])
    assert held == 0, 'a paused conversion went on to its file'
    assert task['progress'] == 1


def test_chd_verify_holds_while_paused_and_resumes(rom_client, monkeypatch):  # noqa: F811
    import routes.tools as tools
    post, roms = rom_client
    monkeypatch.setattr(tools.shutil, 'which', lambda _p: '/usr/bin/chdman')
    (roms / 'a.chd').write_bytes(b'x')
    monkeypatch.setattr(tools.subprocess, 'run',
                        lambda cmd, **_k: type('R', (), {'returncode': 0, 'stderr': '', 'stdout': ''})())
    task, held = _hold_and_release(
        monkeypatch, tools, post,
        lambda: post('/api/rom-tools/chd-verify/verify',
                     {'files': [str(roms / 'a.chd')]}).get_json()['task_id'])
    assert held == 0
    assert task['progress'] == 1


def test_duplicate_scan_holds_while_paused_and_resumes(rom_client, monkeypatch):  # noqa: F811
    import routes.tools as tools
    post, roms = rom_client
    for name in ('Game (USA).sfc', 'Game (Europe).sfc'):
        (roms / name).write_bytes(b'same')
    task, held = _hold_and_release(
        monkeypatch, tools, post,
        lambda: post('/api/rom-tools/duplicate-finder/scan',
                     {'path': str(roms), 'method': 'hash'}).get_json()['task_id'])
    assert held == 0
    assert task['status'] == 'completed'
    assert task['results']['files_scanned'] == 2


def test_screenshot_dedup_holds_while_paused_and_resumes(rom_client, monkeypatch):  # noqa: F811
    import routes.tools as tools
    post, _roms = rom_client
    monkeypatch.setattr(tools, 'query', lambda *_a, **_k: [
        {'id': 1, 'title': 'A', 'screenshots': '', 'system_name': 'X'}])
    task, held = _hold_and_release(
        monkeypatch, tools, post,
        lambda: post('/api/rom-tools/screenshot-dedup/scan',
                     {'method': 'hash'}).get_json()['task_id'])
    assert held == 0
    assert task['status'] == 'completed'
    assert task['progress'] == 1


@pytest.mark.parametrize('page', ['chd_converter', 'chd_verify', 'duplicate_finder',
                                  'screenshot_dedup'])
def test_task_pages_carry_the_button_and_wire_it(page):
    src = read_source(f'templates/{page}.html')
    assert 'id="pauseBtn" data-on-click="toggleTaskPause"' in src
    assert "PauseButton.init({ button: 'pauseBtn'" in src
    # Enabled while a job runs (start and restore), put back when it ends.
    assert src.count("getElementById('pauseBtn')") >= 2, page
    reset = src[src.index('function resetUI'):]
    assert "PauseButton.set(false)" in reset


def test_shared_toggle_and_poll_sync_live_in_rom_tools_js():
    js = read_source('static/js/rom-tools.js')
    assert 'async function toggleTaskPause()' in js
    assert 'window.toggleTaskPause = toggleTaskPause' in js
    # A restored paused task shows Resume: the poll sets the button from the server.
    assert 'PauseButton.set(this.isPaused)' in js


def test_multi_disc_organize_all_waits_between_games_while_paused():
    src = read_source('templates/multi_disc_organizer.html')
    assert 'id="pauseBtn" data-on-click="toggleOrganizePause"' in src
    loop = src[src.index('for (const game of [...multiDiscGames])'):]
    assert 'while (organizePaused)' in loop.split('try {')[0]


@pytest.mark.skipif(shutil.which('node') is None, reason='node not available')
def test_a_status_poll_sent_before_a_pause_click_does_not_undo_it():
    """A poll already in flight when Pause is clicked answers 'running'; that
    old answer must not flip the button back to Pause."""
    script = r"""
const vm = require('vm'); const fs = require('fs');
let release;
const ctx = {console, Promise, setInterval: () => 1, clearInterval() {}, t: s => s,
  document: {getElementById() { return null; }}, showNotification() {},
  API: {get: () => new Promise(res => { release = () => res({status: 'running', logs: []}); }),
        post: async () => ({})}};
ctx.window = ctx; ctx.addEventListener = () => {}; vm.createContext(ctx);
vm.runInContext(fs.readFileSync('static/js/rom-tools.js', 'utf8'), ctx);
const poller = ctx.window.TaskPoller;
(async () => {
  poller.taskId = 'x'; poller.logs = []; poller.isPaused = false;
  const inFlight = poller.poll();
  await poller.togglePause();
  release();
  await inFlight;
  console.log(JSON.stringify(poller.isPaused));
})();
"""
    res = subprocess.run([shutil.which('node'), '-e', script], cwd=REPO_ROOT,
                         capture_output=True, text=True, timeout=60)
    assert res.returncode == 0, res.stderr[-1500:]
    assert json.loads(res.stdout.strip().splitlines()[-1]) is True


def test_multi_disc_organize_all_turns_scan_and_row_buttons_off_while_it_runs():
    src = read_source('templates/multi_disc_organizer.html')
    assert 'id="scanBtn"' in src
    run = src[src.index('async function organizeAllMultiDisc'):]
    assert run.index('setOrganizeBusy(true)') < run.index('for (const game of [...multiDiscGames])')
    assert run.index('setOrganizeBusy(false)') > run.index('PauseButton.set(false)')
