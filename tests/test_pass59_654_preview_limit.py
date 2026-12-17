"""PASS-59-654: the clean-up preview cap is one constant and the page reads it
from the list the server sends."""
import os
import sqlite3
from pathlib import Path

import pytest

from services import game_cleanup

MAIN_JS = Path(__file__).resolve().parent.parent / 'static' / 'js' / 'main.js'


@pytest.fixture
def add(admin_test_client):
    import app  # noqa: F401 - builds the throwaway schema
    conn = sqlite3.connect(os.environ['RETRODB_DB_PATH'])
    conn.execute("INSERT INTO systems (name, folder, system_type) VALUES ('Test 654', 'p654_sys', 'computer')")
    sid = conn.execute("SELECT id FROM systems WHERE folder = 'p654_sys'").fetchone()[0]

    def _add(rom_path):
        conn.execute("INSERT INTO games (system_id, title, rom_path) VALUES (?, 'G654', ?)", (sid, rom_path))
        conn.commit()
    yield _add
    conn.execute("DELETE FROM games WHERE system_id = ?", (sid,))
    conn.execute("DELETE FROM systems WHERE id = ?", (sid,))
    conn.commit()
    conn.close()


def test_both_cleanups_list_at_most_the_one_limit(add, monkeypatch, tmp_path):
    monkeypatch.setattr(game_cleanup, 'REMOVED_PREVIEW_LIMIT', 2)
    for n in range(3):
        add(f'clz_import/654_{n}')
    removed, preview = game_cleanup.clear_clz_imports()
    assert removed >= 3
    assert len(preview) == 2
    (tmp_path / 'still_here.bin').write_bytes(b'x')  # a live folder, so its gaps are real
    for n in range(3):
        add(str(tmp_path / f'gone_{n}.bin'))
    removed, preview = game_cleanup.clean_missing_roms()
    assert removed >= 3
    assert len(preview) == 2


def test_the_page_counts_the_rest_from_the_list_it_receives():
    src = MAIN_JS.read_text(encoding='utf-8')
    assert 'data.removed > 50' not in src
    assert 'data.removed - 50' not in src
    assert src.count('data.removed - data.removed_games.length') == 2
