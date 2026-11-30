# =============================================================================
# Migration 051 — the museum's console facts (PASS-59-181)
# =============================================================================
# Additive. The year a console stopped being made, its units sold, launch price
# and main rival, for the museum's three views. The AI history writer fills
# them; facts_manual = 1 marks an editor's correction, which it never replaces.
# =============================================================================

from services.migrations._helpers import _add_column_if_missing


def apply(conn):
    c = conn.cursor()
    for column, ddl in (
        ('discontinued', 'INTEGER'),
        ('units_sold', 'INTEGER'),
        ('launch_price', 'TEXT'),
        ('rival', 'TEXT'),
        ('facts_manual', 'INTEGER NOT NULL DEFAULT 0'),
    ):
        _add_column_if_missing(c, 'system_museum', column, ddl)
