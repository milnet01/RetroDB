"""PASS-59-845: an emulator that dies as it starts says so on the page.

The repo has no browser test setup, so this runs the real watcher under node.
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

JS = (Path(__file__).resolve().parent.parent / 'static/js/game-launch.js').read_text(encoding='utf-8')


def _shown(status):
    """The notifications the watcher shows for a launch that reports `status`."""
    block = re.search(r'const CRASH_WATCH_MS.*?\n    }\n(?=\n)', JS, re.S).group(0)
    script = f"""
const STATUS_POLL_MS = 1000, sleep = async () => {{}}, shown = [];
const t = (s, p) => s.replace('{{error}}', p.error);
const showNotification = (msg, type) => shown.push([msg, type]);
const fetch = async () => ({{ok: true, json: async () => ({{data: {json.dumps(status)}}})}});
{block}
watchForCrash('tok').then(() => console.log(JSON.stringify(shown)));
"""
    out = subprocess.run(['node', '-e', script], capture_output=True, text=True,
                         check=True, timeout=30).stdout
    return json.loads(out)


@pytest.mark.skipif(not shutil.which('node'), reason='node not installed')
@pytest.mark.parametrize('status,shown', [
    ({'state': 'exited', 'exit_code': 1, 'stderr_tail': 'a\nb\nc\ncore <missing>\n'},
     [['Launch failed: b\nc\ncore <missing>', 'error']]),
    ({'state': 'exited', 'exit_code': -11, 'stderr_tail': ''}, [['Launch failed: -11', 'error']]),
    ({'state': 'exited', 'exit_code': 0, 'stderr_tail': 'noise'}, []),
    ({'state': 'exited', 'exit_code': -15, 'stderr_tail': ''}, []),
    ({'state': 'running', 'exit_code': None}, []),
])
def test_a_crash_at_start_is_reported(status, shown):
    assert _shown(status) == shown


def test_every_started_launch_is_watched():
    started = JS[JS.index('function screenStarted'):JS.index('async function launchGameImpl')]
    # Before the screen check: the emulator's window may have closed it.
    assert started.index('watchForCrash(token)') < started.index('if (!screen) return')
