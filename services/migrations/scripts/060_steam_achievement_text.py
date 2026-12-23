# =============================================================================
# Migration 060 — Steam achievement rows say their language and if hidden
# =============================================================================
# PASS-59-218. `lang` is the Steam language the stored name and text are in;
# '' is not known, so the next sync asks for them again. `hidden` = 1 is an
# achievement Steam keeps secret until it is unlocked.
# =============================================================================

from services.migrations._helpers import _add_column_if_missing, _table_exists


def apply(conn):
    cursor = conn.cursor()
    if not _table_exists(cursor, 'steam_achievements'):
        return
    _add_column_if_missing(cursor, 'steam_achievements', 'hidden', 'INTEGER NOT NULL DEFAULT 0')
    _add_column_if_missing(cursor, 'steam_achievements', 'lang', "TEXT NOT NULL DEFAULT ''")
