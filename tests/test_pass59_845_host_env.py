"""PASS-59-845: the frozen Linux build's LD_LIBRARY_PATH stays out of the
computer's own programs (emulators, flatpak, 7-Zip, chdman)."""
import sys
import time

import pytest

from services.launcher.base import LaunchContext
from services.launcher.local import LocalLauncher


def _seen_by_a_child(env=None):
    launcher = LocalLauncher()
    handle = launcher.launch(LaunchContext(
        binary=sys.executable,
        argv=[sys.executable, '-c',
              "import os, sys; sys.stderr.write(os.environ.get('LD_LIBRARY_PATH', 'unset'))"],
        cwd=None, env=env, token=f't{time.monotonic_ns()}', game_id=1, emulator_id=1,
        on_exit=None))
    launcher.wait(handle.token, timeout_s=30)
    return launcher.status(handle.token).stderr_tail


@pytest.mark.skipif(not sys.platform.startswith('linux'), reason='Linux loader variable')
@pytest.mark.parametrize('original,seen', [('/host/lib', '/host/lib'), (None, 'unset')])
def test_an_emulator_does_not_get_the_bundles_libraries(monkeypatch, original, seen):
    monkeypatch.setattr(sys, 'frozen', True, raising=False)
    monkeypatch.setenv('LD_LIBRARY_PATH', '/tmp/bundle')
    if original:
        monkeypatch.setenv('LD_LIBRARY_PATH_ORIG', original)
    else:
        monkeypatch.delenv('LD_LIBRARY_PATH_ORIG', raising=False)
    assert _seen_by_a_child() == seen


def test_a_source_install_passes_its_environment_on(monkeypatch):
    monkeypatch.delattr(sys, 'frozen', raising=False)
    monkeypatch.setenv('LD_LIBRARY_PATH', '/mine')
    assert _seen_by_a_child() == '/mine'
