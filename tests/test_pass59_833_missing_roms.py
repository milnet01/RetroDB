# PASS-59-833: Clean Missing ROMs removes only a ROM it knows is gone.

import contextlib
import os

import pytest

import services.game_cleanup as gc


class _FakeConn:
    def __init__(self, current):
        self.deleted, self.current = [], current

    def execute(self, sql, params=()):
        if sql.startswith('DELETE FROM games'):
            self.deleted.extend(params)
        return self

    def fetchall(self):
        return self.current


def _run(monkeypatch, rom_path, current_path=None):
    """Run the clean-up over one game; `current_path` is what its row names by
    the time of the delete, when that differs."""
    conn = _FakeConn([{'id': 1, 'rom_path': current_path}] if current_path else [])
    monkeypatch.setattr(gc, 'query',
                        lambda *a, **k: [{'id': 1, 'title': 'G', 'rom_path': str(rom_path)}])
    monkeypatch.setattr(gc, 'get_db_with_context', lambda: contextlib.nullcontext(conn))
    monkeypatch.setattr(gc, '_after_removal', lambda rows: None)
    count, _ = gc.clean_missing_roms()
    return count, conn.deleted


def test_a_link_to_a_drive_that_is_away_is_kept(tmp_path, monkeypatch):
    rom = tmp_path / 'game.sfc'
    rom.symlink_to(tmp_path / 'offline_drive' / 'game.sfc')
    assert _run(monkeypatch, rom) == (0, [])


@pytest.mark.parametrize('leftover', ['.stray', 'systeminfo.txt', 'Thumbs.db'])
def test_a_folder_holding_only_leftovers_counts_as_empty(tmp_path, monkeypatch, leftover):
    (tmp_path / leftover).write_bytes(b'x')
    assert _run(monkeypatch, tmp_path / 'game.sfc') == (0, [])


def test_a_rom_the_disk_cannot_answer_for_is_kept(tmp_path, monkeypatch):
    rom = str(tmp_path / 'game.sfc')
    (tmp_path / 'other.sfc').write_bytes(b'x')
    real = os.stat

    def stat(path, *a, **k):
        if path == rom:
            raise OSError(5, 'Input/output error')
        return real(path, *a, **k)

    monkeypatch.setattr(os, 'stat', stat)
    assert _run(monkeypatch, rom) == (0, [])


def test_a_game_renamed_meanwhile_is_kept(tmp_path, monkeypatch):
    (tmp_path / 'other.sfc').write_bytes(b'x')
    answer = _run(monkeypatch, tmp_path / 'old.sfc', current_path=str(tmp_path / 'new.sfc'))
    assert answer == (0, [])
