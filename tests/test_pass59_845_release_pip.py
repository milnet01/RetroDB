"""PASS-59-845 (medium finding): the job that signs releases installs only hash-checked
packages."""

import os

from tests.test_pass59_365_hashed_build import _REPO_ROOT, _runs, _workflow


def test_the_signing_build_job_installs_only_from_hashed_locks():
    run = _runs(_workflow('release.yml')['jobs']['build-and-release'])
    installs = [ln.strip() for ln in run.splitlines()
                if 'pip install' in ln and not ln.strip().startswith('#')]
    assert installs
    for line in installs:
        assert '--require-hashes' in line, line


def test_the_sbom_tool_stays_out_of_the_standalone_build():
    """The standalone installs requirements-build.lock, and PyInstaller packs
    what the app can import from it (chardet, which requests then prefers)."""
    def lock(name):
        with open(os.path.join(_REPO_ROOT, name), encoding='utf-8') as f:
            return f.read()
    assert 'cyclonedx' not in lock('requirements-build.lock')
    assert '\ncyclonedx-bom==' in lock('requirements-sbom.lock')
