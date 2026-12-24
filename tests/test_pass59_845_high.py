"""PASS-59-845: the high findings of the December review, games and scraping."""
import sqlite3

import pytest


@pytest.mark.parametrize('rom_path,folder,title', [
    ('steam_import/windows/440', 'windows', 'Team Fortress 2'),
    ('psn_import/ps3/NPWR03772_00', 'ps3', 'Journey'),
    ('clz_import/nes/Dr. Mario', 'nes', 'Dr. Mario'),
])
def test_reset_keeps_an_imported_games_title(rom_path, folder, title):
    from services.game_utils import reset_game_title_from_filename
    conn = sqlite3.connect(':memory:')
    conn.row_factory = sqlite3.Row
    conn.executescript("""
        CREATE TABLE systems (id INTEGER PRIMARY KEY, folder TEXT);
        CREATE TABLE games (id INTEGER PRIMARY KEY, system_id INT, rom_path TEXT,
                            title TEXT, sort_title TEXT, title_locked INT);
    """)
    conn.execute("INSERT INTO systems VALUES (1, ?)", (folder,))
    conn.execute("INSERT INTO games VALUES (7, 1, ?, ?, 'stale', 0)", (rom_path, title))
    assert reset_game_title_from_filename(7, conn) == title
    row = conn.execute("SELECT title, sort_title FROM games").fetchone()
    assert row['title'] == title
    assert row['sort_title'] != 'stale'
