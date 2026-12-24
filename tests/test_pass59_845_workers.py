"""PASS-59-845 (medium finding): an update stops the upscale and background-removal
helpers, which run from the folder the standalone swap moves."""

import subprocess
import sys
import weakref

import pytest

from services import updater, upscale_worker


def test_stop_all_ends_a_helper_and_starts_no_other(monkeypatch):
    # A fresh set, so the server's own helpers are not stopped for later tests.
    monkeypatch.setattr(upscale_worker, '_remotes', weakref.WeakSet(), raising=False)
    remote = upscale_worker._Remote()
    remote._proc = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])
    try:
        upscale_worker.stop_all()
        assert remote._proc.poll() is not None
        with pytest.raises(RuntimeError):
            remote._start()
    finally:
        remote._proc.kill()


def test_the_update_shutdown_stops_the_helpers(monkeypatch):
    calls = []
    monkeypatch.setattr(updater.time, 'sleep', lambda s: None)
    monkeypatch.setattr('services.jobs.base.request_shutdown',
                        lambda **kw: calls.append('drain'))
    monkeypatch.setattr(upscale_worker, 'stop_all', lambda: calls.append('stop'),
                        raising=False)
    monkeypatch.setattr(updater.os, 'kill', lambda *a: calls.append('kill'))

    class Now:
        def __init__(self, target, daemon=None):
            self.start = target
    monkeypatch.setattr(updater.threading, 'Thread', Now)
    updater._shutdown_soon()
    assert calls == ['drain', 'stop', 'kill']
