"""PASS-59-835: a .venv whose creation failed part way (Debian without
python3-venv leaves one with no pip) must not block the next install."""
import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import installer_core

ROOT = Path(__file__).resolve().parent.parent
posix = pytest.mark.skipif(os.name == 'nt', reason='shell scripts stand in for Python')


def _fake_venv(base, answers):
    """A .venv whose python succeeds only for arguments holding one of
    `answers`, and announces the app when it is the one to start it."""
    python = Path(installer_core.venv_python(str(base)))
    python.parent.mkdir(parents=True)
    cases = ''.join(f'    *"{a}"*) exit 0 ;;\n' for a in answers)
    python.write_text('#!/bin/sh\ncase "$*" in\n' + cases +
                      '    server_port.py) echo 5000 ;;\n'
                      '    app.py) echo STARTED-BY-VENV ;;\n'
                      '    *) exit 1 ;;\nesac\n')
    python.chmod(0o755)
    return python


@posix
def test_a_venv_without_pip_is_not_chosen(tmp_path, monkeypatch):
    _fake_venv(tmp_path, [])
    monkeypatch.setattr(installer_core, 'externally_managed', lambda: False)
    assert installer_core.choose_python(str(tmp_path)) == (sys.executable, 'system', '')


@posix
def test_a_venv_without_pip_is_made_again(tmp_path, monkeypatch):
    python = _fake_venv(tmp_path, [])
    monkeypatch.setattr(installer_core, 'externally_managed', lambda: True)
    real_run, made = subprocess.run, []

    def run(cmd, **kwargs):
        if cmd[1:3] == ['-m', 'venv']:
            made.append(cmd[3])
            return subprocess.CompletedProcess(cmd, 0, '', '')
        return real_run(cmd, **kwargs)
    monkeypatch.setattr(installer_core.subprocess, 'run', run)
    assert installer_core.choose_python(str(tmp_path)) == (str(python), 'venv-created', '')
    assert made == [str(tmp_path / '.venv')]


@posix
def test_a_working_venv_is_kept(tmp_path):
    python = _fake_venv(tmp_path, ['-m pip --version'])
    assert installer_core.choose_python(str(tmp_path)) == (str(python), 'venv', '')


@pytest.mark.parametrize('already_there', [False, True])
def test_a_failed_creation_removes_only_what_it_made(tmp_path, monkeypatch, already_there):
    folder = tmp_path / '.venv'
    if already_there:
        folder.mkdir()
        (folder / 'mine.txt').write_text('x')

    def fails_at_pip(cmd, **kwargs):
        (folder / 'bin').mkdir(parents=True)
        return subprocess.CompletedProcess(cmd, 1, '', 'ensurepip is not available')
    monkeypatch.setattr(installer_core, 'externally_managed', lambda: True)
    monkeypatch.setattr(installer_core.subprocess, 'run', fails_at_pip)
    assert installer_core.choose_python(str(tmp_path)) == (
        None, 'failed', 'ensurepip is not available')
    assert folder.exists() is already_there


@posix
@pytest.mark.parametrize('name', ['start.sh', 'start.command'])
@pytest.mark.parametrize('answers,starter', [
    ([], 'STARTED-BY-SYSTEM'),
    (['-m pip --version', 'import flask'], 'STARTED-BY-VENV'),
    (['import flask'], 'STARTED-BY-VENV'),       # made without pip, but it runs RetroDB
])
def test_the_launchers_skip_a_half_made_venv(tmp_path, name, answers, starter):
    app, stubs = tmp_path / 'app', tmp_path / 'bin'
    app.mkdir()
    stubs.mkdir()
    shutil.copy(ROOT / name, app)
    _fake_venv(app, answers)
    system = stubs / 'python3'
    system.write_text('#!/bin/sh\ncase "$1" in\n'
                      '    server_port.py) echo 5000 ;;\n'
                      '    app.py) echo STARTED-BY-SYSTEM ;;\nesac\n')
    system.chmod(0o755)
    result = subprocess.run(
        ['bash', str(app / name)], capture_output=True, text=True, timeout=60,
        env={'PATH': f'{stubs}{os.pathsep}/usr/bin{os.pathsep}/bin', 'HOME': str(tmp_path)})
    assert starter in result.stdout, result.stdout + result.stderr


def test_start_bat_checks_the_venv_before_using_it():
    text = (ROOT / 'start.bat').read_text()
    venv = r'.venv\Scripts\python.exe'
    picks = [ln.strip() for ln in text.splitlines() if f'set PYTHON={venv}' in ln]
    # Once at the start and once after the installer. No subroutine: cmd can
    # miss a label in a file with Unix line ends, which this one has.
    assert picks == [f'("{venv}" -c "import flask" || "{venv}" -m pip --version)'
                     f' >nul 2>&1 && set PYTHON={venv}'] * 2


@posix
@pytest.mark.parametrize('answers,chosen', [([], False), (['import flask'], True)])
def test_the_desktop_launcher_skips_it_too(tmp_path, monkeypatch, answers, chosen):
    spec = importlib.util.spec_from_file_location(
        'retrodb_launcher_835', ROOT / 'scripts' / 'retrodb_launcher.py')
    launcher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(launcher)
    monkeypatch.setattr(launcher, 'ROOT', tmp_path)
    python = _fake_venv(tmp_path, answers)
    assert launcher._python() == (str(python) if chosen else sys.executable)
