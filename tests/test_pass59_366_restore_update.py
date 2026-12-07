"""PASS-59-366: restore and update never damage the library or settings.

Findings from the 2026-12-07 review (close-findings-security-dataloss.json):
A14#1, A06#1, A06#2, A06#7, A06#8, A02#12.
"""
import json
import os
import sqlite3
import stat

import config
import updater_apply
from tests.test_updater import fake_install  # noqa: F401  (a fixture)


# --- A14#1: a '#' or '?' in the backup's path ---------------------------------

def _live_and_backup(folder):
    folder.mkdir(parents=True)
    live = folder / 'roms.db'
    src = sqlite3.connect(os.environ['RETRODB_DB_PATH'])
    dst = sqlite3.connect(live)
    src.backup(dst)
    src.close()
    dst.execute("CREATE TABLE probe (x TEXT)")
    dst.execute("INSERT INTO probe VALUES ('backup')")
    dst.commit()
    (folder / 'backups').mkdir()
    saved = sqlite3.connect(folder / 'backups' / 'probe.db')
    dst.backup(saved)
    saved.close()
    dst.execute("UPDATE probe SET x = 'live'")
    dst.commit()
    dst.close()
    return live


def test_restore_from_a_folder_with_a_hash_restores_the_backup(tmp_path, monkeypatch,
                                                                admin_test_client):
    live = _live_and_backup(tmp_path / 'My#Games?')
    monkeypatch.setattr(config, 'DB_PATH', str(live))
    client, csrf = admin_test_client()
    reply = client.post('/api/restore/probe.db', headers={'X-CSRF-Token': csrf}).get_json()
    assert reply['success'], reply
    conn = sqlite3.connect(live)
    assert conn.execute("SELECT x FROM probe").fetchone()[0] == 'backup'
    conn.close()


def test_a_backup_with_no_games_table_is_refused(tmp_path, monkeypatch, admin_test_client):
    live = _live_and_backup(tmp_path / 'lib')
    empty = sqlite3.connect(tmp_path / 'lib' / 'backups' / 'empty.db')
    empty.execute("CREATE TABLE other (x)")
    empty.commit()
    empty.close()
    monkeypatch.setattr(config, 'DB_PATH', str(live))
    client, csrf = admin_test_client()
    reply = client.post('/api/restore/empty.db', headers={'X-CSRF-Token': csrf})
    assert reply.status_code == 400
    conn = sqlite3.connect(live)
    assert conn.execute("SELECT x FROM probe").fetchone()[0] == 'live'
    conn.close()


# --- A06#1: an update keeps the keys a user set in config.py ------------------

def test_update_keeps_user_keys_and_mode_in_config_py(tmp_path):
    install = tmp_path / 'install'
    install.mkdir()
    old = install / 'config.py'
    old.write_text('RAWG_API_KEY = "my-key"\nSCRAPER_IGDB_ENABLED = False\n'
                   'APP_VERSION = "1.0.0"\n')
    os.chmod(old, 0o600)
    staging_root = tmp_path / 'staging'
    tree = staging_root / 'tree'
    tree.mkdir(parents=True)
    (tree / 'config.example.py').write_text(
        'RAWG_API_KEY = ""  # keep this comment\nSCRAPER_IGDB_ENABLED = True\n'
        'APP_VERSION = "2.0.0"\nNEW_CONSTANT = 7\n')
    swap = updater_apply.Swap(str(install), str(tmp_path / 'rollback'), lambda m: None)
    plan = {'staging_dir': str(tree), 'staging_root': str(staging_root),
            'install_dir': str(install)}
    updater_apply.swap_source(plan, swap)
    ns = {}
    exec(old.read_text(), ns)
    assert ns['RAWG_API_KEY'] == 'my-key'
    assert ns['SCRAPER_IGDB_ENABLED'] is False
    assert ns['APP_VERSION'] == '2.0.0'
    assert ns['NEW_CONSTANT'] == 7
    assert '# keep this comment' in old.read_text()
    assert stat.S_IMODE(os.stat(old).st_mode) == 0o600


# --- A06#7 / A06#8 / A02#12: files written whole ------------------------------

def _spy_replace(monkeypatch):
    calls = []
    real = os.replace

    def spy(a, b):
        calls.append((str(a), str(b)))
        return real(a, b)

    monkeypatch.setattr(updater_apply.os, 'replace', spy)
    return calls


def test_manifest_is_renamed_into_place(tmp_path, monkeypatch):
    calls = _spy_replace(monkeypatch)
    updater_apply.write_manifest(str(tmp_path), ['a.py'], '2.0.0')
    path = str(tmp_path / '.update' / 'manifest.json')
    assert any(dst == path for _, dst in calls)
    assert json.loads(open(path).read())['files'] == ['a.py']


def test_rollback_restore_renames_the_database_into_place(tmp_path, monkeypatch):
    db, backup = tmp_path / 'roms.db', tmp_path / 'backup.db'
    db.write_bytes(b'new')
    backup.write_bytes(b'old')
    calls = _spy_replace(monkeypatch)
    updater_apply.restore_database({'db_path': str(db), 'db_backup': str(backup)},
                                   lambda m: None)
    assert db.read_bytes() == b'old'
    assert any(dst == str(db) for _, dst in calls)


def test_database_backup_syncs_its_folder(tmp_path, monkeypatch):
    db = tmp_path / 'roms.db'
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE t (x)")
    conn.commit()
    conn.close()
    synced = []
    monkeypatch.setattr(updater_apply, '_fsync_dir', lambda d: synced.append(d))
    updater_apply.backup_database({'db_path': str(db),
                                   'db_backup': str(tmp_path / 'b' / 'pre.db')},
                                  lambda m: None)
    assert synced == [str(tmp_path / 'b')]


def test_a_failed_manifest_write_still_counts_as_updated(fake_install, monkeypatch):  # noqa: F811
    install, tree, plan, db = fake_install

    def boom(*a, **kw):
        raise OSError('disk full')

    monkeypatch.setattr(updater_apply, 'write_manifest', boom)
    assert updater_apply.apply(plan) == 0
    assert json.loads(open(plan['status_path']).read())['result'] == 'updated'


# --- A06#2: old rollback folders are pruned ------------------------------------

def test_success_keeps_only_this_updates_rollback_folder(tmp_path):
    root = tmp_path / 'update'
    for name in ('rollback-1.0.0', 'rollback-2.0.0', 'staging'):
        (root / name).mkdir(parents=True)
    plan = {'download_dir': str(tmp_path / 'dl'), 'staging_root': str(tmp_path / 'st'),
            'rollback_dir': str(root / 'rollback-2.0.0')}
    updater_apply.cleanup_after_success(plan)
    assert sorted(os.listdir(root)) == ['rollback-2.0.0', 'staging']
