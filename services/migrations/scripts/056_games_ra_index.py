# =============================================================================
# Migration 056 — an index of the RetroAchievements-linked games (PASS-59-392)
# =============================================================================
# The achievements pages total every linked game's counts per console. Without
# this they read each whole game row from disk, which took seconds on a first
# visit to a big library. The index holds only the linked rows and the columns
# those totals read.
# =============================================================================


def apply(conn):
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_games_ra_linked
        ON games(system_id, ra_game_id, ra_achievement_count, ra_points)
        WHERE ra_game_id IS NOT NULL AND ra_game_id != ''
    """)
