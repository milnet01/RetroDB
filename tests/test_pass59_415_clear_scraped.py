"""PASS-59-415: Clear Scraped Data and the per-game Reset empty the same fields.

Bulk Clear keeps what a person chose by hand (a locked title, a box case);
the per-game Reset clears those too (user, 2026-12-08).
"""
import os
import sqlite3

import pytest

# Media and box records are cleared by both paths and pinned elsewhere
# (test_pass59_destructive_ops, test_pass59_242_user_edits); filling them
# here would only exercise the file deletes.
_MEDIA = {'boxart', 'boxart_3d', 'screenshots', 'fanart', 'game_logo',
          'boxart_back', 'video', 'manual', 'box_scans'}

# The fields the 2026-12-07 review found Reset clearing and bulk Clear not.
_FOUND_MISSING = ('rating', 'campaign', 'edition', 'other_platforms',
                  'alternate_titles', 'hltb_match_name', 'hltb_match_platform',
                  'hltb_match_confidence', 'hltb_id', 'hltb_players')


def _value(sql_type):
    sql_type = (sql_type or '').upper()
    if 'INT' in sql_type:
        return 1
    if 'REAL' in sql_type or 'FLOA' in sql_type:
        return 1.5
    return 'x'


@pytest.fixture
def two_games(admin_test_client):
    import app  # noqa: F401 — builds the throwaway schema
    from services.game_cleanup import _SCRAPED_FIELDS
    conn = sqlite3.connect(os.environ['RETRODB_DB_PATH'])
    types = {r[1]: r[2] for r in conn.execute("PRAGMA table_info(games)")}
    fields = [f for f in dict.fromkeys(tuple(_SCRAPED_FIELDS) + _FOUND_MISSING)
              if f not in _MEDIA]
    conn.execute("INSERT INTO systems (name, folder) VALUES ('P415', 'p415')")
    sid = conn.execute("SELECT id FROM systems WHERE folder = 'p415'").fetchone()[0]
    ids = []
    for name in ('Bulk', 'Single'):
        cols = ', '.join(fields)
        marks = ', '.join('?' for _ in fields)
        gid = conn.execute(
            f"INSERT INTO games (system_id, title, rom_path, scraped, title_locked, "
            f"box_case, {cols}) VALUES (?, ?, ?, 1, 1, 'dvd', {marks})",
            (sid, name, f'/roms/p415/{name} (USA).nes',
             *[_value(types[f]) for f in fields])).lastrowid
        ids.append(gid)
    conn.commit()
    client, csrf = admin_test_client()
    yield client, csrf, sid, ids, fields, conn
    conn.execute("DELETE FROM games WHERE system_id = ?", (sid,))
    conn.execute("DELETE FROM systems WHERE id = ?", (sid,))
    conn.commit()
    conn.close()


def _row(conn, gid, cols):
    conn.row_factory = sqlite3.Row
    try:
        return dict(conn.execute(
            f"SELECT {', '.join(cols)} FROM games WHERE id = ?", (gid,)).fetchone())
    finally:
        conn.row_factory = None


def test_bulk_clear_and_reset_empty_the_same_fields(two_games):
    client, csrf, sid, (bulk, single), fields, conn = two_games
    from services.game_cleanup import clear_scraped_data
    clear_scraped_data(system_id=sid)
    client.post(f'/game/{single}', data={'action': 'reset', 'csrf_token': csrf},
                headers={'X-CSRF-Token': csrf})
    left_bulk = {k for k, v in _row(conn, bulk, fields).items() if v is not None}
    left_single = {k for k, v in _row(conn, single, fields).items() if v is not None}
    assert left_bulk == set(), f'bulk Clear left {sorted(left_bulk)}'
    assert left_single == set(), f'Reset left {sorted(left_single)}'


def test_bulk_clear_keeps_hand_choices_reset_does_not(two_games):
    client, csrf, sid, (bulk, single), _fields, conn = two_games
    from services.game_cleanup import clear_scraped_data
    clear_scraped_data(system_id=sid)
    client.post(f'/game/{single}', data={'action': 'reset', 'csrf_token': csrf},
                headers={'X-CSRF-Token': csrf})
    cols = ('title', 'title_locked', 'box_case', 'scraped')
    assert _row(conn, bulk, cols) == {'title': 'Bulk', 'title_locked': 1,
                                      'box_case': 'dvd', 'scraped': 0}
    assert _row(conn, single, cols) == {'title': 'Single', 'title_locked': 0,
                                        'box_case': None, 'scraped': 0}
