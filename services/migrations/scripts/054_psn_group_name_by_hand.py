# =============================================================================
# Migration 054 — remember a trophy group name typed by hand (PASS-59-678)
# =============================================================================
# A sync kept any stored group name that did not look made up, so a name Sony
# changed never landed, and a hand name for the main set ('default') went back
# to Base Game every sync. group_name_set_by_hand = 1 marks a typed name; a
# sync keeps only those and takes Sony's name for the rest.
#
# Existing rows cannot tell a typed name from Sony's. Every stored name that
# a sync would not have made up is marked, so no typed name is lost; those
# games keep today's behaviour until their group is renamed again.
# =============================================================================

from services.migrations._helpers import _has_column


def apply(conn):
    c = conn.cursor()
    if not c.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' "
                     "AND name = 'psn_trophies'").fetchone():
        return
    if _has_column(c, 'psn_trophies', 'group_name_set_by_hand'):
        return
    c.execute("ALTER TABLE psn_trophies ADD COLUMN "
              "group_name_set_by_hand INTEGER NOT NULL DEFAULT 0")
    # The names a sync makes up (routes/trophies.py trophy_group_name).
    c.execute("""
        UPDATE psn_trophies SET group_name_set_by_hand = 1
        WHERE group_name IS NOT NULL AND group_name != ''
          AND group_name NOT IN ('Base Game', 'DLC')
          AND group_name NOT GLOB 'DLC Trophy Pack [0-9]*'
          AND group_name NOT GLOB 'DLC Set [0-9]*'
          AND group_id != 'default'
    """)
    # The main set's hand name was reset at every sync, so one that is not
    # Base Game now was typed since the last sync.
    c.execute("""
        UPDATE psn_trophies SET group_name_set_by_hand = 1
        WHERE group_id = 'default' AND group_name IS NOT NULL
          AND group_name NOT IN ('', 'Base Game')
    """)
