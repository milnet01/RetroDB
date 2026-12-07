"""PASS-59-365 — release builds install only pinned, hash-checked packages.

The signed Standalone bundle was built from `pip install -r requirements.txt
pyinstaller` (ranges, no hashes, PyInstaller unpinned), in a CI job that also
held the release's write and signing permissions. The Dependabot lockfile job
ran `uv pip compile` (which may build a bumped package's sdist) with a write
token persisted in .git/config.
"""
import os
import re
import sys

import pytest

from tests._util import REPO_ROOT as _REPO_ROOT

sys.path.insert(0, _REPO_ROOT)

yaml = pytest.importorskip('yaml')


def _workflow(name):
    with open(os.path.join(_REPO_ROOT, '.github', 'workflows', name), encoding='utf-8') as f:
        return yaml.safe_load(f)


def _runs(job):
    return '\n'.join(step.get('run', '') for step in job.get('steps', []))


class TestCpuBuildVenvInstallsFromHashedLocks:
    def _pip_commands(self, monkeypatch, tmp_path):
        import build_dist
        calls = []
        monkeypatch.setattr(build_dist, 'STAGING_DIR', str(tmp_path))
        monkeypatch.setattr(build_dist.os.path, 'exists', lambda p: True)
        monkeypatch.setattr(build_dist.subprocess, 'run',
                            lambda cmd, **kw: calls.append(list(cmd)))
        build_dist._cpu_build_python(_REPO_ROOT)
        return [c for c in calls if 'pip' in c and 'install' in c]

    def test_every_pip_install_requires_hashes_from_lockfiles(self, monkeypatch, tmp_path):
        cmds = self._pip_commands(monkeypatch, tmp_path)
        assert cmds, 'the CPU build venv installs nothing'
        for cmd in cmds:
            assert '--require-hashes' in cmd, cmd
            files = [cmd[i + 1] for i, a in enumerate(cmd) if a == '-r']
            assert files and all(f.endswith('.lock') for f in files), cmd
            # Everything installed comes from a -r lockfile: no bare package
            # name (pyinstaller, pip) slips in unpinned.
            named = [a for i, a in enumerate(cmd[cmd.index('install') + 1:])
                     if not a.startswith('-') and a not in files]
            assert not named, f'unpinned packages: {named}'

    def test_both_locks_installed(self, monkeypatch, tmp_path):
        files = {os.path.basename(c[i + 1]) for c in self._pip_commands(monkeypatch, tmp_path)
                 for i, a in enumerate(c) if a == '-r'}
        assert files == {'requirements.lock', 'requirements-build.lock'}


class TestBuildLock:
    LOCK = os.path.join(_REPO_ROOT, 'requirements-build.lock')

    def test_build_lock_pins_pyinstaller_with_hashes(self):
        with open(self.LOCK, encoding='utf-8') as f:
            src = f.read()
        assert re.search(r'^pyinstaller==\S+ \\$', src, re.M)
        # Every pin line continues into --hash lines.
        for block in re.split(r'\n(?=[a-z])', src.split('\n', 2)[2]):
            assert '--hash=sha256:' in block, block.splitlines()[0]

    def test_build_lock_is_compiled_universal_against_the_app_lock(self):
        with open(self.LOCK, encoding='utf-8') as f:
            header = f.read(400)
        assert '-c requirements.lock' in header and '--universal' in header \
            and '--generate-hashes' in header


class TestReleaseStandaloneJobs:
    def test_build_job_holds_no_write_or_signing_permission(self):
        job = _workflow('release.yml')['jobs']['build-standalone']
        perms = job.get('permissions', {})
        assert perms.get('contents') in (None, 'read'), perms
        assert 'id-token' not in perms, perms

    def test_a_separate_job_signs_and_uploads(self):
        jobs = _workflow('release.yml')['jobs']
        signer = [n for n, j in jobs.items()
                  if 'build-standalone' in (j.get('needs') or [])
                  and 'cosign sign-blob' in _runs(j)]
        assert signer, 'no job signs the standalone zips after build-standalone'
        job = jobs[signer[0]]
        assert 'pip ' not in _runs(job) and 'build_dist' not in _runs(job)


class TestDependabotLockfileJobs:
    def test_compile_job_is_read_only_without_persisted_credential(self):
        wf = _workflow('dependabot-lockfile.yml')
        assert wf.get('permissions', {}).get('contents') == 'read'
        for name, job in wf['jobs'].items():
            if 'pip compile' not in _runs(job):
                continue
            assert job.get('permissions', {}).get('contents', 'read') == 'read', name
            for step in job['steps']:
                if 'actions/checkout' in step.get('uses', ''):
                    assert step.get('with', {}).get('persist-credentials') is False, name

    def test_job_that_pushes_runs_no_package_code(self):
        wf = _workflow('dependabot-lockfile.yml')
        pushers = [j for j in wf['jobs'].values() if 'git push' in _runs(j)]
        assert pushers, 'no job pushes the regenerated lock'
        for job in pushers:
            assert job.get('permissions', {}).get('contents') == 'write'
            runs = _runs(job)
            for tool in ('uv ', 'pip ', 'python'):
                assert tool not in runs, tool
            assert not any('setup-python' in s.get('uses', '') for s in job['steps'])
