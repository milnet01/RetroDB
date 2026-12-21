# =============================================================================
# Migration 058 — where a play time came from (PASS-59-786)
# =============================================================================
# HowLongToBeat answers programs with a challenge page, so play times now come
# from IGDB or RAWG, or are typed by hand. games records which, and the id and
# the number of reports the source gave. Every time stored so far came from
# HowLongToBeat and is credited to it; no time is changed and nothing is
# dropped. A queued match (hltb_pending_matches) gains the same source name.
# =============================================================================

from services.migrations._helpers import _add_column_if_missing, _table_exists


def apply(conn):
    cursor = conn.cursor()
    if _table_exists(cursor, 'games'):
        _add_column_if_missing(cursor, 'games', 'playtime_source', 'TEXT')
        _add_column_if_missing(cursor, 'games', 'playtime_source_id', 'INTEGER')
        _add_column_if_missing(cursor, 'games', 'playtime_reports', 'INTEGER')
        cursor.execute("""
            UPDATE games SET playtime_source = 'hltb',
                             playtime_source_id = hltb_id,
                             playtime_reports = hltb_players
            WHERE playtime_source IS NULL
              AND playtime_estimate IS NOT NULL AND playtime_estimate != ''
        """)
    if _table_exists(cursor, 'hltb_pending_matches'):
        _add_column_if_missing(cursor, 'hltb_pending_matches', 'source', 'TEXT')
        cursor.execute("UPDATE hltb_pending_matches SET source = 'hltb' WHERE source IS NULL")
