"""PASS-59-845: a duplicate merge keeps per-game emulator settings and set flags."""
from services import duplicate_entries as de
from tests._versions_util import vdb  # noqa: F401 — fixture


def test_merge_moves_the_removed_games_emulator_settings(vdb):  # noqa: F811
    conn = vdb.conn
    keep = vdb.game('Fuse', rom='Fuse.iso')
    gone = vdb.game('Fuse', rom_path='psn_import/ps3/NPWR1')
    emulator = conn.execute("SELECT id FROM emulators LIMIT 1").fetchone()[0]
    for setting, game, value in (('a', gone, '1'), ('b', keep, 'mine'), ('b', gone, 'theirs')):
        conn.execute("INSERT INTO emulator_setting_choices "
                     "(emulator_id, scope, scope_id, setting, value) "
                     "VALUES (?, 'game', ?, ?, ?)", (emulator, game, setting, value))
    conn.commit()
    de.merge(keep, [gone])
    rows = conn.execute("SELECT setting, value FROM emulator_setting_choices "
                        "WHERE scope = 'game' AND scope_id = ?", (keep,)).fetchall()
    assert sorted(tuple(r) for r in rows) == [('a', '1'), ('b', 'mine')]
    conn.execute("DELETE FROM emulator_setting_choices")
    conn.commit()


def test_merge_takes_each_flag_with_its_value(vdb):  # noqa: F811
    conn = vdb.conn
    keep = vdb.game('Fuse', rom='Fuse.iso')
    gone = vdb.game('Fuse', rom_path='psn_import/ps3/NPWR1')
    conn.execute("UPDATE games SET ra_game_id = 7, has_retroachievements = 1, scraped = 1, "
                 "playtime_estimate = 'Main: 2 hrs', hltb_match_reviewed = 1 WHERE id = ?",
                 (gone,))
    conn.commit()
    de.merge(keep, [gone])
    row = conn.execute("SELECT has_retroachievements, scraped, hltb_match_reviewed "
                       "FROM games WHERE id = ?", (keep,)).fetchone()
    assert tuple(row) == (1, 1, 1)
