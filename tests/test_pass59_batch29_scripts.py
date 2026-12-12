"""Batch 29 (maintainer scripts): regression pins for PASS-59-443.
Each test names the review finding it locks."""
import json
import os
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

import pytest

from tests._util import REPO_ROOT

sys.path.insert(0, os.path.join(REPO_ROOT, 'scripts'))
import audit_contrast  # noqa: E402

SCRIPTS = Path(REPO_ROOT, 'scripts')


@pytest.mark.skipif(shutil.which('jq') is None, reason='jq not available')
def test_rebuild_hint_reads_the_session_and_reaches_the_model():
    """B11#1: the second jq read empty stdin, so every session shared one
    reminder. B11#20: systemMessage is shown to the user only; the model
    reads additionalContext."""
    session = f'test-{uuid.uuid4().hex}'
    sentinel = Path(f'/tmp/retrodb-rebuild-hint-{session}-CSS')
    payload = json.dumps({'tool_input': {'file_path': '/x/static/css/a.css'},
                          'session_id': session})
    try:
        out = subprocess.run(['bash', str(SCRIPTS / 'hook-on-static-asset-edit.sh')],
                             input=payload, capture_output=True, text=True, check=True).stdout
        assert sentinel.exists()
        reply = json.loads(out)['hookSpecificOutput']
        assert reply['hookEventName'] == 'PostToolUse'
        assert 'build_css.py' in reply['additionalContext']
    finally:
        sentinel.unlink(missing_ok=True)


def test_contrast_audit_fails_on_an_unresolved_colour(tmp_path, monkeypatch, capsys):
    """B11#16: a pair whose colour did not resolve was a SKIP row, and only
    FAIL rows failed the audit."""
    pair = ('Renamed token', '--no-such-colour', '--bg-primary', 4.5, '')
    monkeypatch.setattr(audit_contrast, 'PAIRS', [*audit_contrast.PAIRS, pair])
    monkeypatch.setattr(audit_contrast, 'REPORT', tmp_path / 'report.md')
    monkeypatch.setattr(audit_contrast, 'REPO_ROOT', tmp_path)
    assert audit_contrast.main() == 1
    assert 'SKIP' in capsys.readouterr().out


@pytest.mark.skipif(shutil.which('git') is None, reason='git not available')
def test_setup_hooks_restores_the_pin_when_the_install_fails(tmp_path):
    """B11#18: set -e ended the script before core.hooksPath was put back."""
    repo, bin_dir = tmp_path / 'repo', tmp_path / 'bin'
    (repo / 'scripts').mkdir(parents=True)
    bin_dir.mkdir()
    fake = bin_dir / 'pre-commit'
    fake.write_text('#!/bin/sh\nexit 1\n')
    fake.chmod(0o755)
    shutil.copy(SCRIPTS / 'setup-hooks.sh', repo / 'scripts')
    git = ['git', '-C', str(repo)]
    subprocess.run([*git, 'init', '-q'], check=True)
    subprocess.run([*git, 'config', '--local', 'core.hooksPath', '.git/hooks'], check=True)
    env = {**os.environ, 'PATH': f'{bin_dir}{os.pathsep}{os.environ["PATH"]}'}
    run = subprocess.run(['bash', 'scripts/setup-hooks.sh'], cwd=repo, env=env,
                         capture_output=True, text=True)
    assert run.returncode != 0
    pin = subprocess.run([*git, 'config', '--local', 'core.hooksPath'],
                         capture_output=True, text=True).stdout.strip()
    assert pin == '.git/hooks'


@pytest.mark.parametrize('name', ['fix_onnxruntime_rocm_rocsolver.sh',
                                  'fix_onnxruntime_rocm_libhipblas.sh'])
def test_rocm_scripts_never_end_a_pipe_with_grep_q(name):
    """B11#6, B11#7: under pipefail, grep -q closing a pipe early can fail
    the pipe, and a failed pipe in an assignment ended the script before
    its error message."""
    text = (SCRIPTS / name).read_text()
    assert not [line for line in text.splitlines()
                if '|' in line and 'grep -q' in line and not line.lstrip().startswith('#')]
