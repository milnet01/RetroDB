"""PASS-59-845: an update, or going back from one, never loses the user's data.
Spec: docs/specs/PASS-59-169-self-updater.md §5.
"""
import json
import os
import sqlite3
from types import SimpleNamespace

import pytest

import updater_apply
from services import updater
from tests.test_updater import fake_install  # noqa: F401  (fixture)


def _status(plan):
    with open(plan['status_path']) as f:
        return json.load(f)


def _value(db):
    conn = sqlite3.connect(db)
    try:
        return conn.execute('SELECT v FROM t').fetchone()[0]
    finally:
        conn.close()


# --- Putting the database back -----------------------------------------------

@pytest.mark.parametrize('step', ['copy', 'rename'])
def test_a_failed_restore_leaves_the_live_database_whole(tmp_path, monkeypatch, step):
    db, backup = tmp_path / 'roms.db', tmp_path / 'backup.db'
    db.write_bytes(b'live')
    (tmp_path / 'roms.db-wal').write_bytes(b'latest writes')
    backup.write_bytes(b'old')
    real = os.replace

    def full(*a, **k):
        raise OSError('disk full')

    def locked(src, dst):
        if str(dst) == str(db):
            raise OSError('in use')
        return real(src, dst)

    if step == 'copy':
        monkeypatch.setattr(updater_apply.shutil, 'copy2', full)
    else:
        monkeypatch.setattr(updater_apply.os, 'replace', locked)
    with pytest.raises(OSError):
        updater_apply.restore_database({'db_path': str(db), 'db_backup': str(backup)}, lambda m: None)
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == {
        'roms.db': b'live', 'roms.db-wal': b'latest writes', 'backup.db': b'old'}


# --- A relative RETRODB_DB_PATH ----------------------------------------------

def test_a_relative_database_path_is_backed_up_and_restored(fake_install):  # noqa: F811
    install, tree, plan, db = fake_install
    (tree / 'VERSION').write_text('broken')      # changes the database, then dies
    plan.update(db_path='database/roms.db', db_backup='database/backups/pre.db')
    assert updater_apply.apply(plan) == 1
    assert (install / 'database' / 'backups' / 'pre.db').exists()
    assert _value(db) == 'before'


def test_a_missing_database_stops_the_update_before_it_starts(fake_install, tmp_path):  # noqa: F811
    install, _tree, plan, _db = fake_install
    plan['db_path'] = str(tmp_path / 'nowhere.db')
    assert updater_apply.apply(plan) == 1
    assert _status(plan)['result'] == 'failed'
    assert (install / 'VERSION').read_text() == '1.0.0'


def test_the_plan_names_the_database_by_its_full_path(tmp_path, monkeypatch):
    monkeypatch.setattr(updater, '_base', lambda: str(tmp_path))
    monkeypatch.setattr('config.DB_PATH', 'mine/roms.db')
    monkeypatch.chdir(tmp_path)
    plan = updater.build_plan('/tree', 'source', '9.0.0', 5000, updater._backup_path('9.0.0'))
    assert plan['db_path'] == str(tmp_path / 'mine' / 'roms.db')
    assert plan['db_backup'].startswith(str(tmp_path / 'mine' / 'backups'))


# --- Running jobs save before the server stops -------------------------------

def test_an_install_drains_the_jobs_itself(monkeypatch):
    """On Windows os.kill ends the process at once, so app.py's handler, which
    drains the jobs elsewhere, never runs."""
    steps = []
    monkeypatch.setattr('services.jobs.base.request_shutdown',
                        lambda timeout=None: steps.append('drain'))
    monkeypatch.setattr(updater.os, 'kill', lambda pid, sig: steps.append('kill'))
    monkeypatch.setattr(updater, 'time', SimpleNamespace(sleep=lambda s: None))
    monkeypatch.setattr(updater, 'threading', SimpleNamespace(
        Thread=lambda target, daemon: SimpleNamespace(start=target)))
    updater._shutdown_soon()
    assert steps == ['drain', 'kill']
