"""PASS-59-845 (medium finding): the job that signs releases installs only hash-checked
packages."""

from tests.test_pass59_365_hashed_build import _runs, _workflow


def test_the_signing_build_job_installs_only_from_hashed_locks():
    run = _runs(_workflow('release.yml')['jobs']['build-and-release'])
    installs = [ln.strip() for ln in run.splitlines()
                if 'pip install' in ln and not ln.strip().startswith('#')]
    assert installs
    for line in installs:
        assert '--require-hashes' in line, line
