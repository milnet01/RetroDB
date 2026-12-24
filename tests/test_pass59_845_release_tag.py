"""PASS-59-845 (medium finding): release-standalone.sh refuses a tag on GitHub that is
not the commit checked out. Runs the script's own tag section against a scratch
repository; no release script, push or network is involved."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / 'release-standalone.sh'
ENV = {**os.environ, 'GIT_CONFIG_GLOBAL': os.devnull,
       'GIT_CONFIG_SYSTEM': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1'}

pytestmark = pytest.mark.skipif(
    shutil.which('git') is None or shutil.which('bash') is None,
    reason='git or bash not available')


def _tag_section():
    src = SCRIPT.read_text(encoding='utf-8')
    return src[src.index('# ── Tag ('):src.index('# ── Dispatch')]


def _git(cwd, *args):
    return subprocess.run(['git', '-C', str(cwd), *args], capture_output=True,
                          text=True, check=True, env=ENV).stdout


@pytest.fixture
def repo(tmp_path):
    remote, work = tmp_path / 'remote.git', tmp_path / 'work'
    _git(tmp_path, 'init', '-q', '--bare', str(remote))
    _git(tmp_path, 'init', '-q', str(work))
    _git(work, 'config', 'user.email', 'test@example.invalid')
    _git(work, 'config', 'user.name', 'Test')
    _git(work, 'remote', 'add', 'origin', str(remote))
    (work / 'a').write_text('1')
    _git(work, 'add', 'a')
    _git(work, 'commit', '-qm', 'first')
    return work


def _run(repo, tag):
    script = ('set -euo pipefail\n'
              'say() { printf \'%s\\n\' "$*"; }\n'
              'die() { printf \'%s\\n\' "$*" >&2; exit 1; }\n'
              'gh() { :; }\nsleep() { :; }\n'
              f'REMOTE=origin\nWORKFLOW=release.yml\nTAG={tag}\n' + _tag_section())
    return subprocess.run(['bash', '-c', script], cwd=repo, capture_output=True,
                          text=True, env=ENV)


@pytest.mark.parametrize('annotated', [['-a', '-m', 'x'], []])
def test_a_remote_tag_at_an_older_commit_stops_the_release(repo, annotated):
    _git(repo, 'tag', *annotated, 'v1.0.0')
    _git(repo, 'push', '-q', 'origin', 'v1.0.0')
    (repo / 'a').write_text('2')
    _git(repo, 'commit', '-qam', 'second')

    stale = _run(repo, 'v1.0.0')
    assert stale.returncode != 0, stale.stdout
    assert 'not HEAD' in stale.stderr


@pytest.mark.parametrize('annotated', [['-a', '-m', 'x'], []])
def test_a_remote_tag_at_head_is_reused(repo, annotated):
    _git(repo, 'tag', *annotated, 'v1.0.0')
    _git(repo, 'push', '-q', 'origin', 'v1.0.0')

    current = _run(repo, 'v1.0.0')
    assert current.returncode == 0, current.stderr
    assert 'reusing it' in current.stdout
