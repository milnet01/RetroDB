"""PASS-59-528: what the launchers and the two installers share lives in one
place."""
import os
import shutil
import subprocess
import sys
from pathlib import Path
from unittest import mock

import pytest

import installer_core

ROOT = Path(__file__).resolve().parent.parent


def test_create_directories_makes_every_one(tmp_path):
    assert installer_core.create_directories(str(tmp_path)) == len(installer_core.DIRECTORIES)
    assert all((tmp_path / d).is_dir() for d in installer_core.DIRECTORIES)
    assert installer_core.create_directories(str(tmp_path)) == 0


def test_a_folder_that_cannot_be_made_is_reported_and_the_rest_are_made(tmp_path):
    (tmp_path / 'logs').write_text('a file where a folder belongs')
    with pytest.raises(OSError, match='logs'):
        installer_core.create_directories(str(tmp_path))
    assert (tmp_path / installer_core.DIRECTORIES[-1]).is_dir()


@pytest.mark.skipif(sys.platform == 'win32', reason='runs the shell launchers')
@pytest.mark.parametrize('name', ['start.sh', 'start.command'])
@pytest.mark.parametrize('blocked', [False, True])
def test_launcher_makes_the_folders_and_goes_on_past_a_failure(tmp_path, name, blocked):
    app = tmp_path / 'app'
    stubs = tmp_path / 'bin'
    app.mkdir()
    stubs.mkdir()
    shutil.copy(ROOT / name, app)
    shutil.copy(ROOT / 'installer_core.py', app)
    # Stands in for every Python step but the folder one.
    fake = stubs / 'python3'
    fake.write_text(
        '#!/bin/sh\n'
        'case "$1" in\n'
        f'    installer_core.py) exec "{sys.executable}" "$@" ;;\n'
        '    server_port.py) echo 5000 ;;\n'
        '    app.py) echo APP-STARTED ;;\n'
        'esac\n')
    fake.chmod(0o755)
    if blocked:
        (app / 'logs').write_text('a file where a folder belongs')

    result = subprocess.run(
        ['bash', str(app / name)], capture_output=True, text=True, timeout=60,
        env={'PATH': f'{stubs}{os.pathsep}/usr/bin{os.pathsep}/bin',
             'HOME': str(tmp_path), 'PYTHONDONTWRITEBYTECODE': '1'})

    assert 'APP-STARTED' in result.stdout
    assert (app / 'static' / 'images' / 'hardware').is_dir()
    assert ('Could not create folders' in result.stderr) is blocked


def test_start_bat_takes_its_folders_from_installer_core():
    text = (ROOT / 'start.bat').read_text()
    assert '%PYTHON% installer_core.py' in text
    assert 'mkdir' not in text


@pytest.mark.parametrize('present,expected', [
    (('core.bundle.js', 'games.bundle.js'), True),
    (('core.bundle.js',), False),
])
def test_js_bundles_exist_wants_every_bundle(tmp_path, present, expected):
    js = tmp_path / 'static' / 'js'
    js.mkdir(parents=True)
    for name in present:
        (js / name).write_text('')
    assert installer_core.js_bundles_exist(str(tmp_path)) is expected


def test_the_wizard_names_this_systems_pip_command(tmp_path, monkeypatch):
    install_gui = pytest.importorskip('install_gui')
    app = install_gui.InstallerApp.__new__(install_gui.InstallerApp)
    lines = []
    app.base_dir = str(tmp_path)
    app._log = lambda text, tag=None: lines.append(text)
    app._set_step = app._set_progress = app._finish = mock.Mock()
    monkeypatch.setattr(install_gui.installer_core, 'choose_python',
                        lambda base_dir: ('py', 'system', ''))
    monkeypatch.setattr(install_gui.installer_core, 'detect_distro', lambda: 'win32')
    monkeypatch.setattr(install_gui.subprocess, 'run',
                        mock.Mock(side_effect=FileNotFoundError))

    app._install_worker()

    assert any(installer_core.pip_install_hint('win32') in line for line in lines)
    assert not any('setup.sh' in line for line in lines)
