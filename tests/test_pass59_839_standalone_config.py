"""PASS-59-839 — a locally built standalone bundles config.example.py."""
import os
import sys

import pytest

from tests._util import REPO_ROOT as _REPO_ROOT

sys.path.insert(0, _REPO_ROOT)

import build_dist  # noqa: E402

MINE = 'API_KEY = "mine"\n'
EXAMPLE = 'API_KEY = ""\n'


class _Result:
    returncode = 1


def _project(tmp_path):
    base = tmp_path / 'project'
    base.mkdir()
    for name, text in (('retrodb.spec', ''), ('app.py', 'import config\n'),
                       ('config.py', MINE), ('config.example.py', EXAMPLE)):
        (base / name).write_text(text)
    return base


def _what_pyinstaller_sees(base, env):
    """config.py as PyInstaller resolves it: the entry script's folder comes
    first on its search path, ahead of the spec's pathex."""
    entry = (env or os.environ).get('RETRODB_BUILD_ENTRY_DIR', str(base))
    with open(os.path.join(entry, 'config.py')) as fh:
        config = fh.read()
    with open(os.path.join(entry, 'app.py')) as fh:
        assert fh.read() == 'import config\n'
    return entry, config


@pytest.mark.parametrize('killed', [False, True], ids=['fails', 'killed'])
def test_build_uses_the_example_config_and_leaves_the_users(tmp_path, monkeypatch, killed):
    base = _project(tmp_path)
    monkeypatch.setattr(build_dist, 'STAGING_DIR', str(tmp_path))
    seen = []

    def run(cmd, **kwargs):
        seen.append(_what_pyinstaller_sees(base, kwargs.get('env')))
        assert (base / 'config.py').read_text() == MINE
        if killed:
            raise KeyboardInterrupt
        return _Result()
    monkeypatch.setattr(build_dist, '_report_tasks', lambda tasks: None)
    monkeypatch.setattr(build_dist.subprocess, 'run', run)

    with pytest.raises(KeyboardInterrupt if killed else SystemExit):
        build_dist.build_standalone(str(base), '1.0.0', 'Linux')

    [(entry, config)] = seen
    assert config == EXAMPLE
    assert (base / 'config.py').read_text() == MINE
    assert not os.path.exists(entry), 'the temporary tree is left behind'


def test_spec_takes_its_entry_script_from_that_folder():
    with open(os.path.join(_REPO_ROOT, 'retrodb.spec'), encoding='utf-8') as fh:
        spec = fh.read()
    assert "os.environ.get('RETRODB_BUILD_ENTRY_DIR', PROJECT_ROOT)" in spec
    assert "[str(ENTRY_DIR / 'app.py')]" in spec
    assert 'pathex=[str(ENTRY_DIR), str(PROJECT_ROOT)]' in spec
