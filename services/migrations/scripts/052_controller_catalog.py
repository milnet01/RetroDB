# =============================================================================
# Migration 052 — shipped controllers and peripherals (PASS-59-350)
# =============================================================================
# Additive. Each controller or peripheral that ships in data/museum_seed.json
# carries a stable catalog_key, so a later release can correct it; edited = 1
# marks one an editor changed, which a release then leaves alone. kind sorts
# the museum's Controllers, Light guns and Peripherals apart; photo_credit is
# the free photo's author, licence and page (JSON). A shipped item an editor
# deletes is remembered in controllers_removed, so the startup fill does not
# bring it back.
# =============================================================================

from services.migrations._helpers import _add_column_if_missing


def apply(conn):
    c = conn.cursor()
    for column, ddl in (
        ('catalog_key', 'TEXT'),
        ('kind', "TEXT NOT NULL DEFAULT 'controller'"),
        ('edited', 'INTEGER NOT NULL DEFAULT 0'),
        ('photo_credit', 'TEXT'),
    ):
        _add_column_if_missing(c, 'controllers', column, ddl)
    c.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_controllers_catalog_key "
              "ON controllers(catalog_key) WHERE catalog_key IS NOT NULL")
    c.execute("""CREATE TABLE IF NOT EXISTS controllers_removed (
                     catalog_key TEXT PRIMARY KEY,
                     removed_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
