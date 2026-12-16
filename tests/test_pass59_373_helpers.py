"""PASS-59-373: the upscale helper survives a Ctrl-C cleanly, and two local
gate runs at once do not delete each other's environments."""
import os
import re
import shutil
import signal
import subprocess
import sys
import textwrap
import time
from unittest.mock import MagicMock

import numpy as np
import pytest

from services import upscale_worker
from tests._util import REPO_ROOT

posix_only = pytest.mark.skipif(os.name != 'posix', reason='POSIX sessions and signals')


# ---------------------------------------------------------------------------
# A05#6: the upscale helper and Ctrl-C
# ---------------------------------------------------------------------------

@posix_only
def test_the_helper_runs_in_its_own_session(monkeypatch):
    """A Ctrl-C in the server's terminal goes to its whole process group;
    the helper must not be in it."""
    seen = {}

    def _popen(argv, **kw):
        seen.update(kw)
        return MagicMock(pid=1)
    monkeypatch.setattr(upscale_worker.subprocess, 'Popen', _popen)
    upscale_worker._Remote()._start()
    assert seen.get('start_new_session') is True


@posix_only
def test_a_ctrl_c_skips_the_helpers_exit_handlers(tmp_path):
    """ROCm's exit handlers leave a core dump, so SIGINT must end the helper
    with os._exit, as stdin closing does."""
    marker = tmp_path / 'exit-handlers-ran'
    script = textwrap.dedent(f'''
        import atexit
        from services import upscale_worker
        upscale_worker._log_to_file = lambda *_a: None
        atexit.register(lambda: open({str(marker)!r}, 'w').close())
        upscale_worker.serve(lambda arr: ('ok', arr, ''))
    ''')
    proc = subprocess.Popen([sys.executable, '-c', script], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, cwd=REPO_ROOT)
    try:
        upscale_worker._send(proc.stdin, 'work', np.zeros((1, 1, 3), dtype=np.uint8))
        assert upscale_worker._recv(proc.stdout)[0] == 'ok'   # serving now
        proc.send_signal(signal.SIGINT)
        proc.wait(timeout=10)
    finally:
        if proc.poll() is None:
            proc.kill()
    time.sleep(0.1)
    assert not marker.exists(), 'SIGINT ran the exit handlers'


# ---------------------------------------------------------------------------
# B11#19: scripts/ci_local.sh environments
# ---------------------------------------------------------------------------

def _enter_env_source():
    with open(os.path.join(REPO_ROOT, 'scripts', 'ci_local.sh'), encoding='utf-8') as f:
        text = f.read()
    return re.search(r'^enter_env\(\) \{.*?^\}', text, re.S | re.M).group(0)


@pytest.mark.skipif(not (shutil.which('bash') and shutil.which('flock')),
                    reason='needs bash and flock')
def test_a_new_environment_leaves_one_in_use(tmp_path):
    """Run B builds a new environment while run A, on an older commit, still
    uses its own: A's must stay. One unused for over a day goes."""
    stubs = tmp_path / 'bin'
    stubs.mkdir()
    uv = stubs / 'uv'
    uv.write_text('#!/bin/sh\nfor a; do last="$a"; done\nmkdir -p "$last"\n')
    uv.chmod(0o755)
    root = tmp_path / 'envs'
    in_use = root / 'lint-and-smoke-py3.13-aaaaaaaaaaaa'
    stale = root / 'lint-and-smoke-py3.13-bbbbbbbbbbbb'
    for d in (in_use, stale):
        d.mkdir(parents=True)
        (d / '.ready').touch()
    old = time.time() - 3 * 86400
    os.utime(stale, (old, old))
    script = textwrap.dedent('''
        have() { command -v "$1" >/dev/null 2>&1; }
        missing() { echo "missing $*"; }
        step() { :; }
        fail() { echo "FAIL $*"; }
        install_job() { :; }
        packages_for() { echo ruff; }
    ''') + f'BASE_PATH={str(stubs)!r}:"$PATH"\nENV_ROOT={str(root)!r}\n' \
        + _enter_env_source() + '\nenter_env lint-and-smoke 3.13 && echo "ENTERED $VIRTUAL_ENV"\n'
    # On GitHub, enter_env installs into the runner's Python and builds nothing.
    env = {k: v for k, v in os.environ.items() if k != 'GITHUB_ACTIONS'}
    out = subprocess.run(['bash', '-c', script], cwd=REPO_ROOT, capture_output=True,
                         text=True, timeout=60, env=env)
    assert 'ENTERED ' in out.stdout, out.stdout + out.stderr
    built = out.stdout.split('ENTERED ', 1)[1].strip()
    assert os.path.isfile(os.path.join(built, '.ready'))
    assert in_use.is_dir(), 'an environment another run may be using was deleted'
    assert not stale.exists(), 'an environment unused for days was kept'
