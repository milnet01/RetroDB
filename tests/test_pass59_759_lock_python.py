"""PASS-59-759: every documented lock rebuild names its Python.

Without it uv resolves for whichever interpreter it finds, and a newer one
drops packages that older ones need."""
from pathlib import Path

import pytest

from installer_core import MIN_PYTHON

ROOT = Path(__file__).resolve().parent.parent
FLAG = '--python-version %d.%d' % MIN_PYTHON


@pytest.mark.parametrize('name', ['CLAUDE.md', 'docs/DEPENDENCY_POLICY.md',
                                  'scripts/ci_local.sh', 'requirements-build.in',
                                  '.github/workflows/dependabot-lockfile.yml'])
def test_every_lock_compile_command_names_the_python(name):
    text = (ROOT / name).read_text(encoding='utf-8').replace('\\\n', ' ')
    commands = [ln for ln in text.splitlines() if 'uv pip compile requirements' in ln]
    assert commands, name
    for line in commands:
        for command in line.split('uv pip compile requirements')[1:]:
            assert FLAG in command.split('`')[0], line.strip()
