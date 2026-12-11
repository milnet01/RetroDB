# PASS-59-463: Clean Missing ROMs must not delete games on an unplugged drive.
import contextlib
import os

import services.game_cleanup as gc


class _FakeConn:
    def __init__(self):
        self.deleted = []

    def execute(self, sql, params=()):
        if sql.startswith('DELETE FROM games'):
            self.deleted.extend(params)
        return self

    def fetchall(self):
        return []      # the removed rows' media (PASS-59-548): none here


def _run(monkeypatch, rows):
    conn = _FakeConn()
    monkeypatch.setattr(gc, 'query', lambda *a, **k: rows)

    @contextlib.contextmanager
    def ctx():
        yield conn
    monkeypatch.setattr(gc, 'get_db_with_context', ctx)
    count, _ = gc.clean_missing_roms()
    return count, conn.deleted


def test_rom_directly_in_empty_mount_folder_is_kept(tmp_path, monkeypatch):
    mount = tmp_path / 'usb_drive'
    mount.mkdir()  # drive unplugged: the empty mount folder remains
    rows = [{'id': 1, 'title': 'A', 'rom_path': str(mount / 'a.nes')}]
    count, deleted = _run(monkeypatch, rows)
    assert count == 0 and deleted == []


def test_rom_in_missing_folder_is_kept(tmp_path, monkeypatch):
    rows = [{'id': 1, 'title': 'A', 'rom_path': str(tmp_path / 'gone' / 'a.nes')}]
    count, deleted = _run(monkeypatch, rows)
    assert count == 0 and deleted == []


def test_genuinely_removed_rom_is_still_deleted(tmp_path, monkeypatch):
    folder = tmp_path / 'nes'
    folder.mkdir()
    (folder / 'other.nes').write_bytes(b'x')
    rows = [{'id': 1, 'title': 'A', 'rom_path': str(folder / 'a.nes')},
            {'id': 2, 'title': 'B', 'rom_path': str(folder / 'other.nes')}]
    count, deleted = _run(monkeypatch, rows)
    assert count == 1 and deleted == [1]
