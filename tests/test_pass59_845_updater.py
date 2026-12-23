"""PASS-59-845: an update, or going back from one, never loses the user's data.
Spec: docs/specs/PASS-59-169-self-updater.md §5.
"""
import os

import pytest

import updater_apply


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
