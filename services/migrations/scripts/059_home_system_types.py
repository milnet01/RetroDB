# =============================================================================
# Migration 059 — the home Neo Geo and Visual Pinball are not Arcade (PASS-59-804)
# =============================================================================
# SYSTEM_TYPE_MAP gave both Arcade, and that was stored when the system was
# added. The map now gives Console and Computer; this moves existing rows. Only
# a row still holding Arcade changes.
# =============================================================================

from services.migrations._helpers import _table_exists


def apply(conn):
    cursor = conn.cursor()
    if not _table_exists(cursor, 'systems'):
        return
    for folder, system_type in (('neogeoaes', 'Console'), ('vpinball', 'Computer')):
        cursor.execute("UPDATE systems SET system_type = ? "
                       "WHERE folder = ? COLLATE NOCASE AND system_type = 'Arcade'",
                       (system_type, folder))
