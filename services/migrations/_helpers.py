# =============================================================================
# Migration helpers — Pass 42.2
# =============================================================================
# Functions previously copy-pasted across migrations 005/006/007/008/009.
# Consolidated here so a fix or hardening lands in one place.
#
# Scope: `services/database_init.py` and the migrations that need one of these
# import them. A few keep their own check: 001 has its own
# `_add_column_if_missing` (it tries the ALTER and hides only the
# duplicate-column error; it is frozen, so a change below does not reach it),
# and 004 and 014 look at `PRAGMA table_info` inline.
#
# Underscore-prefixed names match the original local helpers so call sites
# in each migration keep reading as `_table_exists(...)` after the import
# swap.
# =============================================================================


def _table_exists(cursor, name):
    return cursor.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (name,),
    ).fetchone() is not None


def _has_column(cursor, table, column):
    # SQLite column names are case-insensitive, so compare lowercased.
    cols = {row[1].lower() for row in cursor.execute(f"PRAGMA table_info({table})")}
    return column.lower() in cols


def _admin_user_id(cursor):
    """First admin user's id, or None if no users table / no admin row.

    Used by post-baseline backfill migrations to assign legacy single-tenant
    rows to the install's primary admin.
    """
    if not _table_exists(cursor, 'users'):
        return None
    row = cursor.execute(
        "SELECT id FROM users WHERE role = 'admin' ORDER BY id LIMIT 1"
    ).fetchone()
    return row[0] if row else None


def _columns_ddl(cols):
    return ',\n    '.join(f"{name} {defn}" for name, defn in cols)


def _add_column_if_missing(cursor, table, column, definition):
    """Strict variant: pre-checks `PRAGMA table_info` rather than swallowing
    `sqlite3.OperationalError`. Catches duplicate-column safely without
    masking unrelated errors (NOT NULL violations, syntax errors, etc.).
    """
    if not _has_column(cursor, table, column):
        cursor.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
