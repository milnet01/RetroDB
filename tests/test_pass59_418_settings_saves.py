"""PASS-59-418: settings saves are safe, and a restore checks the backup's version.

Findings from the 2026-12-07 review (close-findings-review-code-bugs-perf.json):
A14#4 (saves outside the write lock), A14#21 (restore with no version check).
A14#6 is in test_launch_settings_validators.py.
"""
import sqlite3
import threading

import config
import settings_manager
from services.migrations import latest_version
from tests.test_pass59_366_restore_update import _live_and_backup


# --- A14#4: two saves at once both land --------------------------------------

def test_update_settings_holds_the_write_lock(monkeypatch):
    """A second update waits for the first, so it reads the first's change
    instead of a copy missing it."""
    store = {'a': 0, 'b': 0}
    second_loaded = threading.Event()

    def load():
        if threading.current_thread().name == 'second':
            second_loaded.set()
        return dict(store)
    monkeypatch.setattr(settings_manager, 'load_settings', load)
    first_loaded = threading.Event()
    release = threading.Event()

    def save(settings):
        if not first_loaded.is_set():
            first_loaded.set()
            release.wait(5)
        store.clear()
        store.update(settings)
        return True
    monkeypatch.setattr(settings_manager, 'save_settings', save)

    t = threading.Thread(target=settings_manager.update_settings, args=({'a': 1},))
    t.start()
    first_loaded.wait(5)
    second = threading.Thread(target=settings_manager.update_settings, args=({'b': 2},),
                              name='second')
    second.start()
    # Without the lock the second load happens now, while the first save is
    # held; with it the wait times out and the second load comes after.
    second_loaded.wait(0.5)
    release.set()
    t.join(5)
    second.join(5)
    assert store == {'a': 1, 'b': 2}


def test_update_settings_reports_changed_keys_and_failure(monkeypatch):
    monkeypatch.setattr(settings_manager, 'load_settings', lambda: {'a': 1, 'b': 2})
    monkeypatch.setattr(settings_manager, 'save_settings', lambda s: True)
    assert settings_manager.update_settings({'a': 1, 'b': 3}) == ['b']
    monkeypatch.setattr(settings_manager, 'save_settings', lambda s: False)
    assert settings_manager.update_settings({'a': 5}) is None


# --- A14#21: a backup from a newer RetroDB is refused -------------------------

def _set_backup_version(folder, version):
    conn = sqlite3.connect(folder / 'backups' / 'probe.db')
    conn.execute(f'PRAGMA user_version = {int(version)}')
    conn.commit()
    conn.close()


def test_a_backup_from_a_newer_version_is_refused(tmp_path, monkeypatch, admin_test_client):
    live = _live_and_backup(tmp_path / 'lib')
    _set_backup_version(tmp_path / 'lib', latest_version() + 1)
    monkeypatch.setattr(config, 'DB_PATH', str(live))
    client, csrf = admin_test_client()
    reply = client.post('/api/restore/probe.db', headers={'X-CSRF-Token': csrf})
    assert reply.status_code == 400
    assert 'newer version' in reply.get_json()['error']
    conn = sqlite3.connect(live)
    assert conn.execute("SELECT x FROM probe").fetchone()[0] == 'live'
    conn.close()


def test_a_backup_from_an_older_version_restores(tmp_path, monkeypatch, admin_test_client):
    """An older one is upgraded by the migrations at the restart."""
    live = _live_and_backup(tmp_path / 'lib')
    _set_backup_version(tmp_path / 'lib', latest_version() - 1)
    monkeypatch.setattr(config, 'DB_PATH', str(live))
    client, csrf = admin_test_client()
    reply = client.post('/api/restore/probe.db', headers={'X-CSRF-Token': csrf}).get_json()
    assert reply['success'], reply
    conn = sqlite3.connect(live)
    assert conn.execute("SELECT x FROM probe").fetchone()[0] == 'backup'
    conn.close()
