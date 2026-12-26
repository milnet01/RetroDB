# =============================================================================
# Migration 061 — indexes the everyday pages read instead of the games (PASS-59-718)
# =============================================================================
# A game row runs to several KB, so reading every row to list, filter or count
# games is slow in a library of 200,000. Each index here holds all the columns
# one group of queries reads, so SQLite never opens the rows themselves:
#   idx_games_list_name    the Library's lists, filters and sorts, in name order
#   idx_games_list_system  a console's plain list, and the totals per console
#   idx_games_figures      the dashboard's and analytics page's totals
# The expressions must stay word for word what the queries write, or SQLite
# does not use the index for them.
# =============================================================================

import logging

from services.migrations._helpers import _has_column

logger = logging.getLogger(__name__)

_NAME = "COALESCE(sort_title, title) COLLATE NOCASE"

# (index, expressions before the plain columns, plain columns, columns held
# only as "is it filled in", because their text can be long).
_INDEXES = (
    ('idx_games_list_name', (_NAME,),
     ('id', 'system_id', 'is_bonus_disc', 'arcade_category', 'version_group_id',
      'scraped', 'has_retroachievements', 'sort_title', 'title',
      'release_date', 'critic_score', 'user_score', 'created_at',
      'genre', 'franchise', 'developer', 'publisher', 'modes', 'players',
      'perspective', 'dimension',
      'esrb_rating', 'pegi_rating', 'cero_rating', 'usk_rating', 'acb_rating',
      'fpb_rating', 'grac_rating', 'classind_rating', 'china_rating',
      'rom_path', 'boxart'), ()),
    ('idx_games_list_system', ('system_id', _NAME),
     ('id', 'is_bonus_disc', 'arcade_category', 'version_group_id', 'scraped',
      'sort_title', 'title', 'file_size', 'has_retroachievements',
      'critic_score', 'user_score'), ()),
    ('idx_games_figures', (),
     ('playtime_estimate', 'region', 'save_type', 'edition', 'players',
      'units_sold', 'sales_all_platforms', 'has_retroachievements',
      'critic_score'),
     ('description', 'boxart', 'genre', 'developer', 'publisher',
      'release_date', 'screenshots', 'fanart', 'video', 'manual',
      'modes', 'region')),
)


def apply(conn):
    cursor = conn.cursor()
    for name, first, columns, filled in _INDEXES:
        # An index only adds speed, so a database without one of its columns
        # goes without the index instead of failing to start.
        missing = [c for c in (*columns, *filled) if not _has_column(cursor, 'games', c)]
        if missing:
            logger.warning("%s not created: games has no %s", name, ', '.join(missing))
            continue
        parts = (*first, *columns, *(f"({c} IS NOT NULL AND {c} != '')" for c in filled))
        cursor.execute(f"CREATE INDEX IF NOT EXISTS {name} ON games({', '.join(parts)})")
