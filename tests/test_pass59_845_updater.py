"""PASS-59-845: an update, or going back from one, never loses the user's data.
Spec: docs/specs/PASS-59-169-self-updater.md §5.
"""
import errno
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

import updater_apply
from services import updater
from tests.test_updater import _dead_pid, fake_install  # noqa: F401  (fixture)

ROOT = Path(updater_apply.__file__).parent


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
    # A helper an earlier test left running would be killed through the same
    # os.kill this test records.
    monkeypatch.setattr('services.upscale_worker.stop_all', lambda: None)
    monkeypatch.setattr('services.jobs.base.request_shutdown',
                        lambda timeout=None: steps.append('drain'))
    monkeypatch.setattr(updater.os, 'kill', lambda pid, sig: steps.append('kill'))
    monkeypatch.setattr(updater, 'time', SimpleNamespace(sleep=lambda s: None))
    monkeypatch.setattr(updater, 'threading', SimpleNamespace(
        Thread=lambda target, daemon: SimpleNamespace(start=target)))
    updater._shutdown_soon()
    assert steps == ['drain', 'kill']


# --- The swap, and undoing it --------------------------------------------------

class Killed(BaseException):
    """Stands for a power cut: nothing in the helper catches it."""


def _on_replace(monkeypatch, act):
    """Call act(src, dst) before each rename the helper makes."""
    real = os.replace

    def replace(src, dst):
        act(str(src), str(dst))
        return real(src, dst)
    monkeypatch.setattr(updater_apply.os, 'replace', replace)


@pytest.fixture
def update(fake_install, monkeypatch):  # noqa: F811
    """fake_install with its rollback folder where a real one is, and its
    helper's process gone."""
    install, tree, plan, db = fake_install
    plan['rollback_dir'] = str(install / '.update' / 'rollback-1.0.0')
    monkeypatch.setattr(updater_apply, 'pid_alive', lambda pid: False)
    return install, tree, plan, db


def _assert_all_old(install):
    assert (install / 'VERSION').read_text() == '1.0.0'
    assert (install / 'config.py').read_text() == 'USER_CONFIG = True'
    assert (install / 'routes' / 'old_only.py').exists()
    assert not (install / 'routes' / 'new_only.py').exists()
    assert not (install / 'config.example.py').exists()
    assert not list(install.rglob('*.update-new'))


@pytest.mark.parametrize('version', ['2.0.0', 'broken'])
def test_files_on_another_drive_are_swapped_and_put_back(update, monkeypatch, version):
    """static/images can be a link to another drive, where a rename fails."""
    install, tree, plan, _db = update
    (tree / 'VERSION').write_text(version)
    inside = plan['rollback_dir'] + os.sep

    def other_drive(src, dst):
        if src.startswith(inside) != dst.startswith(inside):
            raise OSError(errno.EXDEV, 'Invalid cross-device link')
    _on_replace(monkeypatch, other_drive)
    updater_apply.apply(plan)
    if version == 'broken':
        assert _status(plan)['result'] == 'rolled_back' and 'not_restored' not in _status(plan)
        _assert_all_old(install)
    else:
        assert _status(plan)['result'] == 'updated'
        assert (install / 'VERSION').read_text() == '2.0.0'


def test_what_could_not_be_put_back_is_reported(update, monkeypatch):
    install, tree, plan, _db = update
    (tree / 'VERSION').write_text('broken')

    def refuse(src, dst):
        if src == os.path.join(plan['rollback_dir'], 'routes', 'old_only.py'):
            raise OSError('in use')
    _on_replace(monkeypatch, refuse)

    def full(plan, log):
        raise OSError('disk full')
    monkeypatch.setattr(updater_apply, 'restore_database', full)
    assert updater_apply.apply(plan) == 1
    status = _status(plan)
    assert status['not_restored'] == ['routes/old_only.py', 'the database']
    assert 'did not start' in status['reason'] and 'routes/old_only.py' in status['reason']


def _cut_mid_swap(monkeypatch, plan):
    """Stop the helper after app.py and VERSION are swapped."""
    def cut(src, dst):
        if dst == os.path.join(plan['install_dir'], 'config.example.py'):
            raise Killed
    with monkeypatch.context() as m:
        _on_replace(m, cut)
        with pytest.raises(Killed):
            updater_apply.apply(plan)


def test_an_interrupted_swap_is_undone_at_the_next_start(update, monkeypatch):
    install, _tree, plan, _db = update
    _cut_mid_swap(monkeypatch, plan)
    assert (install / 'VERSION').read_text() == '2.0.0'
    assert updater_apply.recover_at_start(str(install)) is True
    _assert_all_old(install)
    assert _status(plan)['result'] == 'rolled_back'
    assert 'interrupted' in _status(plan)['reason']
    assert updater_apply.recover_at_start(str(install)) is False     # once only


def test_a_start_undoes_a_swap_once_per_launch(update, monkeypatch):
    """Where the journal cannot be deleted, app.py would restart for ever."""
    install, _tree, plan, _db = update
    _cut_mid_swap(monkeypatch, plan)
    monkeypatch.setattr(updater_apply.Swap, 'close', lambda self: None)
    assert updater_apply.recover_at_start(str(install)) is True
    monkeypatch.setenv(updater_apply.UNDONE_ENV, '1')      # as app.py restarts
    assert updater_apply.recover_at_start(str(install)) is False
    assert 'UNDONE_ENV' in (ROOT / 'app.py').read_text(encoding='utf-8')


def test_a_start_leaves_a_swap_that_is_still_running(update, monkeypatch):
    install, _tree, plan, _db = update
    _cut_mid_swap(monkeypatch, plan)
    monkeypatch.setattr(updater_apply, 'pid_alive', lambda pid: True)
    assert updater_apply.recover_at_start(str(install)) is False
    assert (install / 'VERSION').read_text() == '2.0.0'


def test_files_replaced_by_hand_since_are_left_alone(update, monkeypatch):
    install, _tree, plan, _db = update
    _cut_mid_swap(monkeypatch, plan)
    (install / 'routes' / 'old_only.py').write_text('# unpacked over it by hand, longer')
    assert updater_apply.recover_at_start(str(install)) is False
    assert (install / 'VERSION').read_text() == '2.0.0'
    assert not list(install.rglob('*.update-new'))


def test_an_interrupted_rollback_is_finished_with_its_database(update, monkeypatch):
    install, tree, plan, db = update
    (tree / 'VERSION').write_text('broken')

    def cut(plan, log):
        raise Killed
    with monkeypatch.context() as m:
        m.setattr(updater_apply, 'restore_database', cut)
        with pytest.raises(Killed):
            updater_apply.apply(plan)
    assert _value(db) == 'migrated'
    assert updater_apply.recover_at_start(str(install)) is True
    _assert_all_old(install)
    assert _value(db) == 'before'


def test_a_retry_puts_the_old_files_back_before_it_starts_over(update, monkeypatch):
    """A retry wiped the rollback folder, the only copy of the old files."""
    install, tree, plan, db = update

    def cut(root):
        raise Killed
    with monkeypatch.context() as m:
        m.setattr(updater_apply, 'purge_bytecode', cut)      # every file is swapped
        with pytest.raises(Killed):
            updater_apply.apply(dict(plan))
    conn = sqlite3.connect(db)
    conn.execute("UPDATE t SET v = 'played since'")
    conn.commit()
    conn.close()
    (tree / 'VERSION').write_text('broken')
    assert updater_apply.apply(plan) == 1
    _assert_all_old(install)
    assert _value(db) == 'played since'


def test_app_py_undoes_an_interrupted_swap_before_it_imports_anything(update, monkeypatch):
    install, tree, plan, _db = update
    _cut_mid_swap(monkeypatch, plan)
    with open(plan['rollback_dir'] + '/swap-journal.json') as f:
        journal = json.load(f)
    journal['pid'] = _dead_pid()
    with open(plan['rollback_dir'] + '/swap-journal.json', 'w') as f:
        json.dump(journal, f)
    head = Path(ROOT, 'app.py').read_text().split('from werkzeug', 1)[0]
    (install / 'app.py').write_text(head + "print('new code ran on')\n")
    # What the swap put aside is what the restart must run.
    Path(plan['rollback_dir'], 'app.py').write_text("import sys; print('old version', sys.argv[1:])")
    Path(install, 'updater_apply.py').write_text(Path(ROOT, 'updater_apply.py').read_text())
    out = subprocess.run([sys.executable, str(install / 'app.py'), 'x'], cwd=install,
                         capture_output=True, text=True, timeout=60)
    assert out.stdout.strip() == "old version ['x']", out.stderr
    _assert_all_old(install)


def test_an_update_refuses_to_wipe_old_files_it_still_cannot_put_back(update, monkeypatch):
    install, _tree, plan, _db = update
    _cut_mid_swap(monkeypatch, plan)
    kept = os.path.join(plan['rollback_dir'], 'VERSION')

    def refuse(src, dst):
        if src == kept:
            raise OSError('in use')
    with monkeypatch.context() as m:
        _on_replace(m, refuse)
        assert updater_apply.apply(dict(plan)) == 1
    assert _status(plan)['result'] == 'failed' and 'VERSION' in _status(plan)['reason']
    assert Path(kept).read_text() == '1.0.0'
    journal = updater_apply.read_journal(plan['rollback_dir'])      # it can now
    assert updater_apply.recover_swap(plan['rollback_dir'], journal, print, database=False) == []
    _assert_all_old(install)
