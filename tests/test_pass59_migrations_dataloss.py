"""PASS-59-60 — three landed migrations discarded rows on a state their
siblings raise on.

  (a) 008 dropped a populated `collector_trophies` when no admin existed:
      the row count was never taken, so the copy was skipped and the table
      dropped. Sibling 009 raises on the same state.
  (b) 009's steam / xbox rebuilds copied the old table's whole column list,
      so a legacy table carrying an extra column failed the INSERT with
      "no such column" and Flask could never boot. The game_achievement_progress
      rebuild already intersected with the new shape.
  (c) 011 skipped its copy when a parent table was missing but still ran
      DROP TABLE, discarding every row.

Each test hand-builds the pre-migration state and drives the single migration
through the runner's own transaction shape (BEGIN IMMEDIATE / apply / COMMIT,
ROLLBACK on error), so a raise must leave the rows where they were.
"""

import importlib

import pytest

from tests._util import open_db_positional as _open


def _load(name):
    return importlib.import_module(f'services.migrations.scripts.{name}')


def _run(conn, name):
    """Drive one migration through the real `services.migrations.apply_pending`
    (its own BEGIN IMMEDIATE / COMMIT / ROLLBACK), not a copy of it."""
    from unittest import mock
    from services import migrations
    conn.execute("PRAGMA user_version = 0")
    with mock.patch.object(migrations, 'MIGRATIONS', [name]):
        migrations.apply_pending(conn)


def _seed_admin(conn):
    conn.execute(
        "CREATE TABLE users (id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "username TEXT, role TEXT NOT NULL DEFAULT 'viewer')"
    )
    conn.execute("INSERT INTO users (username, role) VALUES ('admin', 'admin')")
    conn.commit()
    return conn.execute("SELECT id FROM users WHERE role = 'admin'").fetchone()[0]


# ---------------------------------------------------------------------------
# (a) 008 — populated collector_trophies, no admin to backfill to
# ---------------------------------------------------------------------------

def test_008_populated_table_without_admin_raises_and_keeps_rows(tmp_path):
    conn = _open(str(tmp_path / 'm008.db'))
    try:
        conn.execute("""
            CREATE TABLE collector_trophies (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT,
                icon TEXT NOT NULL,
                tier TEXT NOT NULL DEFAULT 'bronze',
                category TEXT NOT NULL DEFAULT 'general',
                threshold INTEGER DEFAULT 0,
                earned_at TEXT,
                progress INTEGER DEFAULT 0
            )
        """)
        conn.execute(
            "INSERT INTO collector_trophies (id, name, icon, earned_at) "
            "VALUES ('first_game', 'First Game', 'x.svg', '2025-01-01')"
        )
        conn.commit()

        with pytest.raises(RuntimeError, match='collector_trophies has rows'):
            _run(conn, '008_collector_trophies_user_id')

        rows = conn.execute(
            "SELECT id, earned_at FROM collector_trophies"
        ).fetchall()
        assert rows == [('first_game', '2025-01-01')]
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# (b) 009 — legacy steam / xbox tables carrying a column the new DDL lacks
# ---------------------------------------------------------------------------

def test_009_legacy_extra_column_rebuilds_and_keeps_rows(tmp_path):
    conn = _open(str(tmp_path / 'm009.db'))
    try:
        admin_id = _seed_admin(conn)
        conn.execute("CREATE TABLE games (id INTEGER PRIMARY KEY, title TEXT)")
        conn.execute("INSERT INTO games (id, title) VALUES (100, 'G')")
        conn.execute("""
            CREATE TABLE steam_achievements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                game_id INTEGER NOT NULL,
                apiname TEXT NOT NULL,
                name TEXT NOT NULL,
                description TEXT DEFAULT '',
                icon_url TEXT,
                icon_locked_url TEXT,
                achieved INTEGER DEFAULT 0,
                unlock_time INTEGER DEFAULT 0,
                legacy_rarity REAL
            )
        """)
        conn.execute("""
            CREATE TABLE xbox_achievements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                game_id INTEGER NOT NULL,
                achievement_id TEXT NOT NULL,
                name TEXT NOT NULL,
                description TEXT DEFAULT '',
                icon_url TEXT,
                icon_locked_url TEXT,
                gamerscore INTEGER DEFAULT 0,
                achieved INTEGER DEFAULT 0,
                unlock_time TEXT,
                legacy_rarity REAL
            )
        """)
        conn.execute(
            "INSERT INTO steam_achievements (game_id, apiname, name, achieved, "
            "legacy_rarity) VALUES (100, 'ACH_1', 'One', 1, 0.5)"
        )
        conn.execute(
            "INSERT INTO xbox_achievements (game_id, achievement_id, name, "
            "gamerscore, legacy_rarity) VALUES (100, '7', 'Seven', 50, 0.5)"
        )
        conn.commit()

        _run(conn, '009_achievement_tables_user_id')

        assert conn.execute(
            "SELECT apiname, achieved, user_id FROM steam_achievements"
        ).fetchall() == [('ACH_1', 1, admin_id)]
        assert conn.execute(
            "SELECT achievement_id, gamerscore, user_id FROM xbox_achievements"
        ).fetchall() == [('7', 50, admin_id)]
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# (c) 011 — populated user_game_views, parent-table guard false
# ---------------------------------------------------------------------------

def test_011_populated_table_without_parents_raises_and_keeps_rows(tmp_path):
    conn = _open(str(tmp_path / 'm011.db'))
    try:
        # No `games` table: the copy's INNER JOIN cannot run.
        _seed_admin(conn)
        conn.execute("""
            CREATE TABLE user_game_views (
                user_id INTEGER NOT NULL,
                game_id INTEGER NOT NULL,
                last_viewed TEXT NOT NULL,
                PRIMARY KEY (user_id, game_id)
            )
        """)
        conn.execute(
            "INSERT INTO user_game_views VALUES (1, 100, '2025-01-01T00:00:00')"
        )
        conn.commit()

        with pytest.raises(RuntimeError, match='user_game_views has rows'):
            _run(conn, '011_user_game_views_cascade_fk')

        assert conn.execute(
            "SELECT user_id, game_id FROM user_game_views"
        ).fetchall() == [(1, 100)]
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# PASS-59-386 — rows of deleted games no longer stop the upgrade; re-runs of
# 020 and 027 add nothing
# ---------------------------------------------------------------------------

def test_009_drops_rows_of_deleted_games_instead_of_failing_every_boot(tmp_path):
    conn = _open(str(tmp_path / 'm009o.db'))
    try:
        admin_id = _seed_admin(conn)
        conn.execute("CREATE TABLE games (id INTEGER PRIMARY KEY, title TEXT)")
        conn.execute("INSERT INTO games (id, title) VALUES (100, 'G')")
        conn.execute("CREATE TABLE game_achievement_progress (id INTEGER PRIMARY KEY, "
                     "game_id INTEGER NOT NULL UNIQUE, earned_achievements INTEGER)")
        conn.execute("CREATE TABLE steam_achievements (id INTEGER PRIMARY KEY, "
                     "game_id INTEGER NOT NULL, apiname TEXT NOT NULL, name TEXT NOT NULL)")
        conn.execute("CREATE TABLE xbox_achievements (id INTEGER PRIMARY KEY, "
                     "game_id INTEGER NOT NULL, achievement_id TEXT NOT NULL, "
                     "name TEXT NOT NULL)")
        for game_id in (100, 999):  # 999 was deleted long ago
            conn.execute("INSERT INTO game_achievement_progress (game_id, "
                         "earned_achievements) VALUES (?, 3)", (game_id,))
            conn.execute("INSERT INTO steam_achievements (game_id, apiname, name) "
                         "VALUES (?, 'A', 'A')", (game_id,))
            conn.execute("INSERT INTO xbox_achievements (game_id, achievement_id, name) "
                         "VALUES (?, '1', 'A')", (game_id,))
        conn.commit()

        _run(conn, '009_achievement_tables_user_id')

        for table in ('game_achievement_progress', 'steam_achievements',
                      'xbox_achievements'):
            assert conn.execute(f"SELECT game_id, user_id FROM {table}").fetchall() == [
                (100, admin_id)], table
    finally:
        conn.close()


def test_007_clears_dead_links_and_drops_orphan_trophies(tmp_path):
    conn = _open(str(tmp_path / 'm007o.db'))
    try:
        admin_id = _seed_admin(conn)
        conn.execute("CREATE TABLE games (id INTEGER PRIMARY KEY, title TEXT)")
        conn.execute("INSERT INTO games (id, title) VALUES (100, 'G')")
        conn.execute("CREATE TABLE psn_games (id INTEGER PRIMARY KEY, "
                     "npwr_id TEXT NOT NULL UNIQUE, title TEXT, linked_game_id INTEGER)")
        conn.execute("CREATE TABLE psn_trophies (id INTEGER PRIMARY KEY, "
                     "psn_game_id INTEGER NOT NULL, trophy_id INTEGER, name TEXT)")
        conn.execute("INSERT INTO psn_games VALUES (1, 'NPWR1', 'Kept', 100), "
                     "(2, 'NPWR2', 'Dead link', 999)")
        conn.execute("INSERT INTO psn_trophies VALUES (1, 1, 0, 'A'), (2, 7, 0, 'Orphan')")
        conn.commit()

        _run(conn, '007_psn_user_id')

        assert conn.execute("SELECT id, linked_game_id, user_id FROM psn_games "
                            "ORDER BY id").fetchall() == [(1, 100, admin_id),
                                                          (2, None, admin_id)]
        assert conn.execute("SELECT psn_game_id FROM psn_trophies").fetchall() == [(1,)]
    finally:
        conn.close()


def test_020_rerun_after_rename_adds_no_second_player(tmp_path):
    conn = _open(str(tmp_path / 'm020.db'))
    try:
        conn.execute("CREATE TABLE emulators (id INTEGER PRIMARY KEY, name TEXT UNIQUE, "
                     "binary_name TEXT, args_template TEXT NOT NULL, is_retroarch INTEGER, "
                     "description TEXT, enabled INTEGER, created_at TEXT, updated_at TEXT)")
        conn.commit()
        _run(conn, '020_player')
        conn.execute("UPDATE emulators SET name = 'Renamed' WHERE is_player = 1")
        conn.commit()
        _run(conn, '020_player')
        assert conn.execute("SELECT COUNT(*) FROM emulators WHERE is_player = 1"
                            ).fetchone()[0] == 1
    finally:
        conn.close()


def test_027_rerun_queues_no_second_ra_refresh(tmp_path):
    conn = _open(str(tmp_path / 'm027.db'))
    try:
        conn.execute("CREATE TABLE games (id INTEGER PRIMARY KEY, system_id INTEGER, "
                     "ra_game_id TEXT, title TEXT, has_retroachievements INTEGER, "
                     "ra_achievement_count INTEGER, ra_points INTEGER)")
        conn.execute("CREATE TABLE job_queue (id INTEGER PRIMARY KEY, job_type TEXT, "
                     "status TEXT, progress TEXT, created_at TEXT, updated_at TEXT)")
        conn.commit()
        for _ in range(2):
            # Two sequels sharing one link: the repair queues a refresh.
            conn.execute("INSERT INTO games (system_id, ra_game_id, title) VALUES "
                         "(1, '9', 'Game 2'), (1, '9', 'Game 3')")
            conn.commit()
            _run(conn, '027_games_ra_title')
        assert conn.execute("SELECT COUNT(*) FROM job_queue WHERE job_type = 'ra_refresh'"
                            ).fetchone()[0] == 1
    finally:
        conn.close()


@pytest.mark.parametrize('on_delete', ['', ' ON DELETE CASCADE'])
def test_007_keeps_trophies_that_point_at_their_game_with_a_foreign_key(tmp_path, on_delete):
    """PASS-59-845: dropping psn_games while psn_trophies pointed at it failed
    the commit on every start, or deleted every trophy where the key cascades."""
    conn = _open(str(tmp_path / 'm007f.db'))
    try:
        conn.execute('PRAGMA foreign_keys = ON')
        admin_id = _seed_admin(conn)
        conn.execute("CREATE TABLE games (id INTEGER PRIMARY KEY, title TEXT)")
        conn.execute("CREATE TABLE psn_games (id INTEGER PRIMARY KEY, "
                     "npwr_id TEXT NOT NULL UNIQUE, title TEXT, linked_game_id INTEGER)")
        conn.execute("CREATE TABLE psn_trophies (id INTEGER PRIMARY KEY, psn_game_id INTEGER "
                     f"NOT NULL REFERENCES psn_games(id){on_delete}, trophy_id INTEGER, name TEXT)")
        conn.execute("INSERT INTO psn_games VALUES (1, 'NPWR1', 'One', NULL), (2, 'NPWR2', 'Two', NULL)")
        conn.execute("INSERT INTO psn_trophies VALUES (5, 1, 0, 'A'), (6, 2, 0, 'B')")
        conn.commit()

        _run(conn, '007_psn_user_id')

        assert conn.execute("SELECT id, psn_game_id, name, user_id FROM psn_trophies "
                            "ORDER BY id").fetchall() == [(5, 1, 'A', admin_id), (6, 2, 'B', admin_id)]
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        names = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE name LIKE 'psn_%'")}
        assert names == {'psn_games', 'psn_trophies'}
    finally:
        conn.close()
