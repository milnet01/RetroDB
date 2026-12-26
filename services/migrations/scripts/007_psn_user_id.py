# =============================================================================
# Migration 007 — user_id on psn_games / psn_trophies (Pass 31.1)
# =============================================================================
# Pre-Pass-31, `psn_games` was keyed on `npwr_id UNIQUE`. Two PSN-connected
# RetroDB users shared a single row per game — whichever synced last
# overwrote the other's earned-trophy counts (`ON CONFLICT(npwr_id) DO
# UPDATE SET earned_platinum = excluded.earned_platinum, …`). Every route
# that reads the table ignored ownership and returned everyone's library to
# every caller. OWASP A01.
#
# This migration:
#   (a) ensures both tables exist at all (see PSN schema history note below),
#   (b) adds `user_id INTEGER NOT NULL` + `UNIQUE(npwr_id, user_id)` on
#       psn_games (previously UNIQUE on npwr_id),
#   (c) adds `user_id INTEGER NOT NULL` on psn_trophies plus a derived
#       UNIQUE(psn_game_id, trophy_id) index,
#   (d) backfills legacy rows to the first admin user — matching the single-
#       tenant pre-Pass-27 assumption that "the admin owns everything."
#
# Why a full table rebuild: SQLite can't DROP an inline column-level UNIQUE
# constraint, only recreate the table around it. Steps follow the canonical
# 12-step procedure from https://sqlite.org/lang_altertable.html#otheralter.
# The connection factory turns FOREIGN KEYS ON (Pass 35.3), so the rebuild
# defers enforcement to COMMIT (`defer_foreign_keys`, below) and then checks
# the rebuilt tables for violations.
#
# PSN schema history: `psn_games` / `psn_trophies` / `psn_sync_status` were
# created by an ad-hoc migration in `services.psn_sync` that pre-dates the
# versioned migration runner (Pass 20.1). That module was removed; fresh
# installs have never had those tables. This migration adopts responsibility
# for creating them on a fresh install AND for rebuilding them with user_id
# on a legacy install — so PSN sync works end-to-end regardless of whether
# the installer came through the pre- or post-Pass-31 path.
# =============================================================================

import logging

from services.migrations._helpers import (
    _admin_user_id,
    _columns_ddl,
    _has_column,
    _table_exists,
)

logger = logging.getLogger(__name__)


_PSN_GAMES_COLUMNS = [
    ('id', 'INTEGER PRIMARY KEY AUTOINCREMENT'),
    ('npwr_id', 'TEXT NOT NULL'),
    ('user_id', 'INTEGER NOT NULL'),
    ('title', 'TEXT'),
    ('platform', 'TEXT'),
    ('icon_url', 'TEXT'),
    ('defined_bronze', 'INTEGER DEFAULT 0'),
    ('defined_silver', 'INTEGER DEFAULT 0'),
    ('defined_gold', 'INTEGER DEFAULT 0'),
    ('defined_platinum', 'INTEGER DEFAULT 0'),
    ('earned_bronze', 'INTEGER DEFAULT 0'),
    ('earned_silver', 'INTEGER DEFAULT 0'),
    ('earned_gold', 'INTEGER DEFAULT 0'),
    ('earned_platinum', 'INTEGER DEFAULT 0'),
    ('progress', 'INTEGER DEFAULT 0'),
    ('last_updated', 'TEXT'),
    ('created_at', 'TEXT DEFAULT CURRENT_TIMESTAMP'),
    ('linked_game_id', 'INTEGER REFERENCES games(id)'),
    ('total_platinum', 'INTEGER DEFAULT 0'),
    ('total_gold', 'INTEGER DEFAULT 0'),
    ('total_silver', 'INTEGER DEFAULT 0'),
    ('total_bronze', 'INTEGER DEFAULT 0'),
    ('total_trophies', 'INTEGER DEFAULT 0'),
    ('earned_trophies', 'INTEGER DEFAULT 0'),
    ('first_trophy_earned', 'TEXT'),
    ('last_trophy_earned', 'TEXT'),
    ('hltb_id', 'INTEGER'),
    ('hltb_title', 'TEXT'),
    ('hltb_main', 'TEXT'),
    ('hltb_extra', 'TEXT'),
    ('hltb_complete', 'TEXT'),
    ('trophies_synced', 'INTEGER DEFAULT 0'),
]

_PSN_TROPHIES_COLUMNS = [
    ('id', 'INTEGER PRIMARY KEY AUTOINCREMENT'),
    ('psn_game_id', 'INTEGER NOT NULL'),
    ('user_id', 'INTEGER NOT NULL'),
    ('trophy_id', 'INTEGER'),
    ('name', 'TEXT'),
    ('detail', 'TEXT'),
    ('trophy_type', 'TEXT'),
    ('icon_url', 'TEXT'),
    ('earned', 'INTEGER DEFAULT 0'),
    ('earned_date', 'TEXT'),
    ('group_id', "TEXT DEFAULT 'default'"),
    ('group_name', "TEXT DEFAULT 'Base Game'"),
    ('rarity', 'REAL'),
    ('rarity_label', 'TEXT'),
    ('description', 'TEXT'),
]


def _has_rows(cursor, table):
    return cursor.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone() is not None


def _create_psn_games_fresh(cursor):
    ddl = f"""
        CREATE TABLE psn_games (
            {_columns_ddl(_PSN_GAMES_COLUMNS)}
        )
    """
    cursor.execute(ddl)
    cursor.execute(
        "CREATE UNIQUE INDEX idx_psn_games_npwr_user ON psn_games(npwr_id, user_id)"
    )
    cursor.execute("CREATE INDEX idx_psn_games_user ON psn_games(user_id)")
    cursor.execute("CREATE INDEX idx_psn_games_linked ON psn_games(linked_game_id)")


def _create_psn_trophies_fresh(cursor):
    ddl = f"""
        CREATE TABLE psn_trophies (
            {_columns_ddl(_PSN_TROPHIES_COLUMNS)},
            FOREIGN KEY (psn_game_id) REFERENCES psn_games(id)
        )
    """
    cursor.execute(ddl)
    cursor.execute(
        "CREATE UNIQUE INDEX idx_psn_trophies_unique "
        "ON psn_trophies(psn_game_id, trophy_id)"
    )
    cursor.execute(
        "CREATE INDEX idx_psn_trophies_game ON psn_trophies(psn_game_id)"
    )
    cursor.execute(
        "CREATE INDEX idx_psn_trophies_user ON psn_trophies(user_id)"
    )


def _rebuild_psn_games(cursor, admin_id):
    """Drop UNIQUE(npwr_id), add user_id, land UNIQUE(npwr_id, user_id)."""
    # Snapshot column set so we only copy what both shapes share.
    existing = [row[1] for row in cursor.execute("PRAGMA table_info(psn_games)")]
    target = [c for c, _ in _PSN_GAMES_COLUMNS]
    shared = [c for c in target if c in existing and c != 'user_id']
    select_cols = ', '.join(shared)
    insert_cols = ', '.join(shared + ['user_id'])

    cursor.execute(f"""
        CREATE TABLE psn_games_new (
            {_columns_ddl(_PSN_GAMES_COLUMNS)}
        )
    """)
    # admin_id is the fallback owner for every pre-migration row; multi-user
    # installs can later re-assign ownership by re-syncing each connected
    # account.
    # A link to a deleted game would fail the FK check below on every
    # start-up: the PSN row is kept and the link cleared (PASS-59-386).
    select_cols = ', '.join(
        'CASE WHEN linked_game_id IN (SELECT id FROM games) '
        'THEN linked_game_id END' if c == 'linked_game_id' else c
        for c in shared)
    cursor.execute(
        f"INSERT INTO psn_games_new ({insert_cols}) "
        f"SELECT {select_cols}, ? FROM psn_games",
        (admin_id,),
    )
    cursor.execute("DROP TABLE psn_games")
    cursor.execute("ALTER TABLE psn_games_new RENAME TO psn_games")
    cursor.execute(
        "CREATE UNIQUE INDEX idx_psn_games_npwr_user ON psn_games(npwr_id, user_id)"
    )
    cursor.execute("CREATE INDEX idx_psn_games_user ON psn_games(user_id)")
    cursor.execute("CREATE INDEX idx_psn_games_linked ON psn_games(linked_game_id)")


def _set_trophies_aside(cursor):
    """Move psn_trophies into a plain copy with no foreign key. Dropping
    psn_games while trophies point at it would fail the commit, or delete
    them where the key cascades (PASS-59-845)."""
    cursor.execute("CREATE TABLE psn_trophies_keep AS SELECT * FROM psn_trophies")
    cursor.execute("DROP TABLE psn_trophies")


def _bring_trophies_back(cursor, admin_id):
    """Create psn_trophies in its new shape and fill it from the copy."""
    existing = [row[1] for row in cursor.execute("PRAGMA table_info(psn_trophies_keep)")]
    target = [c for c, _ in _PSN_TROPHIES_COLUMNS]
    shared = [c for c in target if c in existing and c != 'user_id']
    select_cols = ', '.join(shared)
    insert_cols = ', '.join(shared + ['user_id'])
    owner = 'COALESCE(user_id, ?)' if 'user_id' in existing else '?'

    _create_psn_trophies_fresh(cursor)
    cursor.execute(
        f"INSERT INTO psn_trophies ({insert_cols}) "
        f"SELECT {select_cols}, {owner} FROM psn_trophies_keep "
        # Trophies of a PSN game that is gone are dropped (PASS-59-386).
        f"WHERE psn_game_id IN (SELECT id FROM psn_games)",
        (admin_id,),
    )
    cursor.execute("DROP TABLE psn_trophies_keep")


def apply(conn):
    cursor = conn.cursor()

    # Defer FK enforcement until COMMIT. `PRAGMA foreign_keys = OFF` is a
    # no-op inside a transaction (SQLite docs: FK enforcement state cannot
    # change mid-txn), but `defer_foreign_keys = ON` works inside a txn and
    # is auto-reset at txn end. Lets the rebuild drop and recreate referenced
    # tables atomically without spurious immediate-FK violations.
    cursor.execute("PRAGMA defer_foreign_keys = ON")

    admin_id = _admin_user_id(cursor)
    trophies_aside = False

    # psn_games
    if not _table_exists(cursor, 'psn_games'):
        # Fresh install — table has never existed. Create with the new shape.
        _create_psn_games_fresh(cursor)
    elif _has_column(cursor, 'psn_games', 'user_id'):
        # Partial run (someone ran a patched version of this migration manually)
        # — ensure indexes exist and move on.
        cursor.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_psn_games_npwr_user "
            "ON psn_games(npwr_id, user_id)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_psn_games_user ON psn_games(user_id)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_psn_games_linked ON psn_games(linked_game_id)"
        )
    else:
        # Legacy install — rebuild to add user_id and change UNIQUE.
        if admin_id is None and _has_rows(cursor, 'psn_games'):
            # Refused rather than leaving rows with a NULL owner. An empty
            # table has nothing to own, so it is rebuilt without an admin.
            raise RuntimeError(
                "Migration 007: legacy psn_games table exists but no admin user "
                "is available to backfill ownership. Create an admin user first."
            )
        if _table_exists(cursor, 'psn_trophies'):
            _set_trophies_aside(cursor)
            trophies_aside = True
        _rebuild_psn_games(cursor, admin_id)

    # psn_trophies
    if trophies_aside:
        _bring_trophies_back(cursor, admin_id)
    elif not _table_exists(cursor, 'psn_trophies'):
        _create_psn_trophies_fresh(cursor)
    elif _has_column(cursor, 'psn_trophies', 'user_id'):
        cursor.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_psn_trophies_unique "
            "ON psn_trophies(psn_game_id, trophy_id)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_psn_trophies_user ON psn_trophies(user_id)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_psn_trophies_game ON psn_trophies(psn_game_id)"
        )
    else:
        if admin_id is None and _has_rows(cursor, 'psn_trophies'):
            raise RuntimeError(
                "Migration 007: legacy psn_trophies table exists but no admin "
                "user is available to backfill ownership."
            )
        _set_trophies_aside(cursor)
        _bring_trophies_back(cursor, admin_id)

    # defer_foreign_keys auto-resets at COMMIT — no explicit restoration needed.

    # Pass 45.10 — fail loudly if the rebuild left dangling FK references
    # IN THE TABLES THIS MIGRATION REBUILT. SQLite's plain foreign_key_check
    # walks every FK in the whole DB; we scope to psn_games + psn_trophies
    # so pre-existing data-integrity issues elsewhere (legacy installs that
    # still have orphan rows from before the FK was added in another
    # migration) don't block this one.
    for table in ('psn_games', 'psn_trophies'):
        violations = cursor.execute(
            f"PRAGMA foreign_key_check({table})"
        ).fetchall()
        if violations:
            raise RuntimeError(
                f"Migration 007 left foreign-key violations on {table}: "
                f"{violations}"
            )

    logger.info(
        "psn_games / psn_trophies now carry user_id; npwr_id uniqueness is "
        "scoped per user (admin_id=%s)",
        admin_id,
    )
