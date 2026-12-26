# =============================================================================
# RETRODB - Game Query Helpers
# =============================================================================
# Shared helpers for building game-list queries: SQL LIKE escaping, filter
# option aggregation with in-memory caching, and the master WHERE/JOIN builder.
# Extracted from routes/games.py so the query logic can be reused and tested
# independently from the HTTP layer.
# =============================================================================

import logging
import threading
import time
from typing import Any, Protocol

from services.database import query
from services.game_status import STATUS_COLUMN, STATUS_JOIN
from services.game_utils import IMPORT_SOURCES, RATING_SYSTEM_KEYS, RATING_SYSTEMS, strip_trademarks
from services.mame_names import BIOS
from services.normalization import split_names

logger = logging.getLogger(__name__)

# Comma-separated text fields the Library filters on, one whole value at a
# time (whole_value_sql). Each takes several values (PASS-53-11): a game
# matches if it has any of them, and the not_ form hides a game that has
# any of them.
MULTI_FILTER_FIELDS = ('genre', 'franchise', 'developer', 'publisher',
                       'modes', 'perspective', 'dimension', 'arcade_category')


class SupportsGet(Protocol):
    """A game read by `.get`: a row from query(), or the game page's object."""

    def get(self, key: str, /) -> Any: ...


def load_game(game_id: int) -> dict[str, Any] | None:
    """The game row with its system's name and folder, or None.

    The one "game plus its system" read for a single game: AI fill, the game
    detail, the launcher and the standalone-settings page all use it.
    """
    return query("""
        SELECT g.*, s.name AS system_name, s.folder AS system_folder
        FROM games g
        JOIN systems s ON g.system_id = s.id
        WHERE g.id = ?
    """, (game_id,), one=True)


def systems_with_games() -> list[dict[str, Any]]:
    """The systems that hold at least one game, by name, for the tools pages'
    system pickers."""
    return query("""
        SELECT s.id, s.name FROM systems s
        WHERE EXISTS (SELECT 1 FROM games g WHERE g.system_id = s.id)
        ORDER BY s.name COLLATE NOCASE
    """)


def escape_like(value: str) -> str:
    """Escape special SQL LIKE characters so %, _, \\ are matched literally."""
    return value.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')


def whole_value_sql(column: str, negate: bool = False) -> str:
    """SQL testing whether a comma-separated column holds one whole value.

    Bind whole_value_param(value) to its `?`. A plain substring match let
    "Action" match "Action-Adventure", so a filter found more games than
    the filter window counted (PASS-59-160). The window splits on commas
    and trims, so this does the same: "A, B" and "A,B" both hold "B".
    A NULL column matches neither form; callers that want NULL kept by a
    negated test say so themselves.
    """
    padded = f"(',' || REPLACE(REPLACE(TRIM({column}), ', ', ','), ' ,', ',') || ',')"
    return f"{padded} {'NOT LIKE' if negate else 'LIKE'} ? ESCAPE '\\'"


def whole_value_param(value: str) -> str:
    """The bind value for whole_value_sql: one value, matched whole.

    A value holding a comma itself ("Acme, Inc.") is tidied the same way
    as the column, so it matches as one run of parts (PASS-53-11).
    """
    tidy = ','.join(part.strip() for part in value.split(','))
    return f"%,{escape_like(tidy)},%"


def _rating_columns(value: str) -> tuple[list[str], str]:
    """(columns, rating) for a rating filter value. "board:rating" keeps to
    that board; a bare rating, from an old link or saved filter, matches every
    board."""
    board, sep, rating = value.partition(':')
    if sep and board in RATING_SYSTEMS:
        return [RATING_SYSTEMS[board]['db_column']], rating
    return [RATING_SYSTEMS[k]['db_column'] for k in RATING_SYSTEM_KEYS], value


def _as_list(value: str | list[str] | tuple[str, ...] | None) -> list[str]:
    """A filter value as a list: None/'' → [], 'x' → ['x'], a list as-is."""
    if not value:
        return []
    return [v for v in value if v] if isinstance(value, (list, tuple)) else [value]


def get_retroachievements_info(game: SupportsGet) -> dict[str, Any] | None:
    """The RetroAchievements set a game is linked to, for its game page.

    Read from the link the RA refresh or a scrape stored (`ra_game_id` and
    its counts), the same link the Library's RA badge shows. A fresh title
    search here missed games the refresh had matched by ROM name, so a game
    with the badge had no RA card (Metroid Prime on GameCube). RA is never
    asked here: a link with no stored count shows no card until an RA
    refresh fills the count.
    """
    ra_id = game.get('ra_game_id')
    count = game.get('ra_achievement_count') or 0
    if not ra_id or not count:
        return None
    return {
        'id': ra_id,
        'title': game.get('ra_title'),
        'achievement_count': count,
        'points': game.get('ra_points') or 0,
        'has_achievements': True,
        'url': f"https://retroachievements.org/game/{ra_id}",
    }


def get_trophy_info_for_game(
        game_title: str, system_name: str) -> tuple[str, dict[str, Any]] | tuple[None, None]:
    """Get RPCS3 trophy info for a PS3 game."""
    if 'playstation 3' not in system_name.lower() and 'ps3' not in system_name.lower():
        return None, None

    try:
        from routes.trophies import get_trophy_data
        trophy_sets, _ = get_trophy_data()
        if not trophy_sets:
            return None, None

        TROPHY_TITLE_ALIASES = {
            'Grand Theft Auto IV': 'GTA IV',
            'Grand Theft Auto V': 'GTA V',
        }

        clean_game_title = strip_trademarks(game_title).lower()

        for npwr_id, ts in trophy_sets.items():
            trophy_title = strip_trademarks(ts['title'])

            if clean_game_title == trophy_title.lower():
                return npwr_id, ts

            for alias_from, alias_to in TROPHY_TITLE_ALIASES.items():
                if clean_game_title == alias_from.lower() and alias_to.lower() in trophy_title.lower():
                    return npwr_id, ts

        return None, None
    except Exception as e:
        logger.debug(f"Trophy lookup failed: {e}")
        return None, None


def get_bonus_discs_for_game(parent_game_id: int) -> list[dict[str, Any]]:
    """Get all bonus discs linked to a parent game."""
    return query("""
        SELECT id, title, boxart, rom_path
        FROM games
        WHERE parent_game_id = ? AND is_bonus_disc = 1
        ORDER BY title
    """, (parent_game_id,))


# =============================================================================
# FILTER-OPTIONS CACHE
# =============================================================================

_filter_cache: dict[str, dict[str, list[tuple[str, int]]]] = {}
_filter_cache_time: dict[str, float] = {}
_filter_cache_lock = threading.Lock()
_FILTER_CACHE_TTL = 60
_FILTER_CACHE_MAX = 50


def invalidate_filter_cache() -> None:
    """Clear the filter options cache (call after game data changes)."""
    with _filter_cache_lock:
        _filter_cache.clear()
        _filter_cache_time.clear()


def _get_filter_options(system_id: int | None = None) -> dict[str, list[tuple[str, int]]]:
    """Get unique values for filter dropdowns (every MULTI_FILTER_FIELDS field and each rating board).

    One query per field counts each stored text; Python then splits the texts
    (necessary for comma-delimited data).
    Results are cached for 60 seconds to avoid re-computing on every page load.
    """
    cache_key = f"filter_{system_id or 'all'}"
    now = time.time()
    with _filter_cache_lock:
        if cache_key in _filter_cache and (now - _filter_cache_time.get(cache_key, 0)) < _FILTER_CACHE_TTL:
            return _filter_cache[cache_key]

    params = (system_id,) if system_id else ()

    rating_cols = {k: RATING_SYSTEMS[k]['db_column'] for k in RATING_SYSTEM_KEYS
                   if RATING_SYSTEMS[k]['db_column'].isidentifier()}
    # Counted over the rows the lists show: no bonus discs or BIOS sets.
    where = f"WHERE {listed_sql('g')}" + (" AND g.system_id = ?" if system_id else "")

    # SQL counts the rows of each stored text, so Python splits a text once,
    # not once per game. MIN(id) puts spellings that differ only by case in
    # the order the library holds them. The + keeps the grouping off that
    # column's own index, which would read every game row (PASS-59-718).
    field_counts: dict[str, dict[str, int]] = {f: {} for f in MULTI_FILTER_FIELDS}
    for field, counts in field_counts.items():
        for row in query(f"""
            SELECT g.{field} AS text, COUNT(*) AS games FROM games g
            {where} AND g.{field} IS NOT NULL AND g.{field} != ''
            GROUP BY +g.{field} ORDER BY MIN(g.id)
        """, params):
            for v in split_names(row['text']):
                counts[v] = counts.get(v, 0) + row['games']

    # Few ratings differ, so one query groups by all the boards at once.
    rating_counts: dict[str, dict[str, int]] = {k: {} for k in rating_cols}
    rating_list = ', '.join(f'g.{col}' for col in rating_cols.values())
    for row in query(f"SELECT {rating_list}, COUNT(*) AS games FROM games g "
                     f"{where} GROUP BY {rating_list}", params):
        for key, col in rating_cols.items():
            value = row[col]
            if value:
                rating_counts[key][value] = rating_counts[key].get(value, 0) + row['games']

    options = {f: sorted(counts.items(), key=lambda x: x[0].lower())
               for f, counts in field_counts.items()}
    # Ordered by value, as the GROUP BY ... ORDER BY it replaces.
    for key, counts in rating_counts.items():
        options[key] = sorted(counts.items())

    with _filter_cache_lock:
        if len(_filter_cache) >= _FILTER_CACHE_MAX:
            # mypy cannot match dict.get's overloads to a sort key.
            oldest_key = min(_filter_cache_time, key=_filter_cache_time.get)  # type: ignore[arg-type]
            _filter_cache.pop(oldest_key, None)
            _filter_cache_time.pop(oldest_key, None)

        _filter_cache[cache_key] = options
        _filter_cache_time[cache_key] = now
    return options


# PASS-59-106 — a card's group and the group's whole size (not the filtered
# size). Shared with routes/games.py::api_games_card_data.
VERSION_COLUMNS = """g.version_group_id,
                   CASE WHEN g.version_group_id IS NULL THEN 1
                        ELSE (SELECT COUNT(*) FROM games gv
                              WHERE gv.version_group_id = g.version_group_id)
                   END AS version_count"""


def _listed_rules(alias: str) -> dict[str, str]:
    """What the game lists leave out, one SQL condition each, by name."""
    return {'bonus_disc': f"COALESCE({alias}.is_bonus_disc, 0) = 0",
            'bios': f"COALESCE({alias}.arcade_category, '') != '{BIOS}'"}


def listed_sql(alias: str = 'g') -> str:
    """SQL that holds for a row the game lists show: not a bonus disc, and not
    a BIOS set (PASS-59-227). Counts, letter bars and side lists use it;
    _build_games_query applies the same rules, less any its filters lift."""
    return f"({' AND '.join(_listed_rules(alias).values())})"


def listed_letters(system_id: int | None = None) -> list[str]:
    """The first letters of the listed games' names, sorted, for the letter
    bar: the whole library, or one system. The inner DISTINCT leaves few
    letters to upper-case."""
    system = " AND g.system_id = ?" if system_id else ""
    rows = query(f"""
        SELECT DISTINCT UPPER(first) AS letter FROM (
            SELECT DISTINCT SUBSTR(COALESCE(g.sort_title, g.title), 1, 1) AS first
            FROM games g WHERE {listed_sql('g')}{system})
        ORDER BY letter
    """, (system_id,) if system_id else ())
    return [r['letter'] for r in rows if r['letter']]


# Holds for a game whose system is there; one whose system is gone is never
# listed. A join would say the same, but SQLite then picks an index that lacks
# the filter's or sort's column and reads every game row (PASS-59-718). The +
# keeps it from searching system by system.
HAS_SYSTEM_SQL = "+g.system_id IN (SELECT id FROM systems)"


def one_row_per_group(where: str, values: list[Any]) -> tuple[str, list[Any]]:
    """`where` narrowed to each version group's preferred row (PASS-59-106
    §4.3), over `games g`. Returns (where, values).
    Only grouped rows are ranked: a game in no group is its own group, and
    ranking every row cost the library list most of its time (PASS-59-376).
    The + stops SQLite answering the OR from two indexes, which would lose
    the name order a page stops early on (PASS-59-718)."""
    from services.version_groups import preferred_rank_sql
    rank_sql, rank_values = preferred_rank_sql('g')
    return f"""(({where}) AND (+g.version_group_id IS NULL OR g.id IN (
            SELECT id FROM (
                SELECT g.id, ROW_NUMBER() OVER (
                         PARTITION BY g.version_group_id
                         ORDER BY {rank_sql}, g.id) AS version_rank
                FROM games g
                WHERE g.version_group_id IS NOT NULL AND ({where})
            ) WHERE version_rank = 1)))""", [*values, *rank_values, *values]


GROUP_KEY_SQL = "COALESCE(g.version_group_id, -g.id)"


def card_count_sql(when: str = '1', alias: str = 'g') -> str:
    """SQL counting the cards of the rows where `when` holds: a version group
    is one card, a game in no group is its own. Adding the two is quicker than
    COUNT(DISTINCT) over a key that differs for almost every game."""
    group = f"{alias}.version_group_id"
    return (f"(COUNT(DISTINCT CASE WHEN {when} THEN {group} END)"
            f" + COUNT(CASE WHEN {when} AND {group} IS NULL THEN 1 END))")


# PASS-53-2 — the Library sort control's choices. A `sort` param not in this
# map falls back to 'name'. Missing dates and scores sort last; `g.id` breaks
# ties so LIMIT/OFFSET pages never repeat or skip a game.
_NAME_ORDER = "COALESCE(g.sort_title, g.title) COLLATE NOCASE"
GAME_SORTS: dict[str | None, str] = {
    'name': f"{_NAME_ORDER}, g.id",
    'release_new': f"NULLIF(g.release_date, '') IS NULL, NULLIF(g.release_date, '') DESC, {_NAME_ORDER}, g.id",
    'release_old': f"NULLIF(g.release_date, '') IS NULL, NULLIF(g.release_date, '') ASC, {_NAME_ORDER}, g.id",
    'critic_score': f"g.critic_score IS NULL, g.critic_score DESC, {_NAME_ORDER}, g.id",
    'user_score': f"g.user_score IS NULL, g.user_score DESC, {_NAME_ORDER}, g.id",
    'added': "g.created_at IS NULL, g.created_at DESC, g.id DESC",
}


# The card query up to its WHERE: the Library lists and /api/games/card-data
# both build on it. It binds user_id three times, for the achievement join,
# the status join (PASS-59-332) and the PSN subquery, in that order, ahead of
# the WHERE's own values.
CARD_SELECT_SQL = f"""
    SELECT g.id, g.title, g.sort_title, g.system_id, g.emulator_override_id,
       g.boxart, g.boxart_3d,
       g.fanart, g.game_logo, g.genre, g.franchise, g.developer, g.publisher,
       g.release_date, g.modes, g.esrb_rating, g.pegi_rating,
       g.cero_rating, g.usk_rating, g.acb_rating, g.fpb_rating,
       g.grac_rating, g.classind_rating, g.china_rating,
       g.critic_score, g.critic_score_count, g.user_score, g.user_score_count,
       {STATUS_COLUMN}, g.scraped, g.has_retroachievements,
       g.is_bonus_disc, g.rom_path, g.disc_serial, g.ra_achievement_count,
       s.name AS system_name, s.folder AS system_folder, s.system_type,
       COALESCE(bc.bonus_count, 0) AS bonus_count,
       {VERSION_COLUMNS},
       gap.earned_achievements,
       CASE WHEN COALESCE(gap.total_achievements, 0) > 0
            THEN gap.total_achievements
            ELSE g.ra_achievement_count END AS achievement_total,
       gap.completion_percentage AS achievement_pct,
       gap.source AS achievement_source,
       psn.psn_earned, psn.psn_total, psn.psn_progress
FROM games g
JOIN systems s ON g.system_id = s.id
LEFT JOIN (
    SELECT parent_game_id, COUNT(*) AS bonus_count
    FROM games
    WHERE is_bonus_disc = 1
    GROUP BY parent_game_id
) bc ON bc.parent_game_id = g.id
LEFT JOIN game_achievement_progress gap ON gap.game_id = g.id AND gap.user_id = ?
{STATUS_JOIN}
LEFT JOIN (
    -- Two trophy sets can link to one game (merged duplicates): each is
    -- counted by itself and the most progressed one is shown.
    SELECT pg.linked_game_id,
           (pg.earned_bronze + pg.earned_silver + pg.earned_gold + pg.earned_platinum) AS psn_earned,
           COUNT(pt.id) AS psn_total,
           pg.progress AS psn_progress,
           ROW_NUMBER() OVER (PARTITION BY pg.linked_game_id
                              ORDER BY pg.progress DESC, pg.id) AS psn_pick
    FROM psn_games pg
    LEFT JOIN psn_trophies pt ON pt.psn_game_id = pg.id
    WHERE pg.linked_game_id IS NOT NULL
      AND pg.user_id = ?
    GROUP BY pg.id
) psn ON psn.linked_game_id = g.id AND psn.psn_pick = 1
"""


def _build_games_query(params: dict[str, Any], count_only: bool = False, ids_only: bool = False,
                       user_id: int | None = None, group_versions: bool = True,
                       page: tuple[int, int] | None = None) -> tuple[str, list[Any]]:
    """Build dynamic WHERE clause for game queries from filter params.

    Returns (sql, bind_values) tuple. The SQL is either a SELECT for data,
    a COUNT, or an ids-only query depending on flags. `page` is the card
    query's (limit, offset); None is the whole list.

    The filters read `games g` alone and name only columns that
    idx_games_list_name (migration 061) holds, so SQLite answers them from
    that index and not from the wide game rows. A filter or sort on another
    column still works, but reads every game row: add it to the index.

    PASS-59-106 §4.3 — with `group_versions` (the default) the filters run
    first, then each version group keeps one row: its preferred version
    (services.version_groups.preferred_rank_sql). Ungrouped games are their
    own group. A count gives `total`, the cards, and `total_roms`, every row;
    `group_versions=False` makes `total` count rows too.

    Pass 31.1 — `user_id` scopes the achievement and PSN progress joins to
    the caller. The card query needs it: without it those joins would take
    every user's rows and repeat a card per user (PASS-59-249). COUNT and
    ids_only variants join no progress and ignore it.
    """
    if not count_only and not ids_only and user_id is None:
        raise ValueError('the card query needs user_id')
    conditions: list[str] = []
    values: list[Any] = []
    # One multi-value list, or one rating, further down.
    wanted: list[str] | str
    unwanted: list[str] | str

    # listed_sql()'s rules, less two the filters lift: show_bonus=1 shows bonus
    # discs, and a BIOS set shows when asked for by name (PASS-59-227).
    lifted = set()
    if params.get('show_bonus', '0') == '1':
        lifted.add('bonus_disc')
    # A value may be one string or a list of them (PASS-53-11).
    if BIOS in _as_list(params.get('arcade_category')):
        lifted.add('bios')
    conditions.extend(sql for name, sql in _listed_rules('g').items()
                      if name not in lifted)

    if params.get('system'):
        conditions.append("g.system_id = ?")
        values.append(params['system'])

    if params.get('system_type'):
        conditions.append("+g.system_id IN (SELECT id FROM systems WHERE system_type = ?)")
        values.append(params['system_type'])
    else:
        conditions.append(HAS_SYSTEM_SQL)

    for field in MULTI_FILTER_FIELDS:
        wanted = _as_list(params.get(field))
        if wanted:
            conditions.append('(' + ' OR '.join(
                [whole_value_sql(f'g.{field}')] * len(wanted)) + ')')
            values.extend(whole_value_param(v) for v in wanted)
        unwanted = _as_list(params.get(f'not_{field}'))
        if unwanted:
            conditions.append(f"(g.{field} IS NULL OR (" + ' AND '.join(
                [whole_value_sql(f'g.{field}', negate=True)] * len(unwanted)) + '))')
            values.extend(whole_value_param(v) for v in unwanted)

    if params.get('rating'):
        columns, wanted = _rating_columns(params['rating'])
        conditions.append('(' + ' OR '.join(f"g.{col} = ?" for col in columns) + ')')
        values.extend([wanted] * len(columns))

    if params.get('not_rating'):
        columns, unwanted = _rating_columns(params['not_rating'])
        for col in columns:
            conditions.append(f"(g.{col} != ? OR g.{col} IS NULL)")
            values.append(unwanted)

    source = params.get('source')
    prefixes = {name: prefix for prefix, name in IMPORT_SOURCES.items()}
    if source in prefixes:
        conditions.append(f"g.rom_path LIKE '{prefixes[source]}%'")
    elif source == 'rom':
        # Explicit inner parens: the AND chain must group before the OR with
        # IS NULL, otherwise SQL precedence still works but reads ambiguously.
        not_imported = ' AND '.join(f"g.rom_path NOT LIKE '{p}%'" for p in IMPORT_SOURCES)
        conditions.append(f"(({not_imported}) OR g.rom_path IS NULL)")

    if params.get('search'):
        conditions.append("(g.title LIKE ? ESCAPE '\\' OR COALESCE(g.sort_title, '') LIKE ? ESCAPE '\\')")
        search_val = f"%{escape_like(params['search'])}%"
        values.extend([search_val] * 2)

    if params.get('letter'):
        letter = params['letter']
        if letter == '#':
            conditions.append("UPPER(SUBSTR(COALESCE(g.sort_title, g.title), 1, 1)) NOT BETWEEN 'A' AND 'Z'")
        else:
            conditions.append("UPPER(SUBSTR(COALESCE(g.sort_title, g.title), 1, 1)) = ?")
            values.append(letter.upper())

    if params.get('ra_only') == '1':
        conditions.append("g.has_retroachievements = 1")

    if params.get('_unscraped'):
        # The +: idx_games_scraped would read half the game rows of a new library.
        conditions.append("+g.scraped = 0")

    if params.get('_no_boxart'):
        conditions.append("(g.boxart IS NULL OR g.boxart = '')")

    where = " AND ".join(conditions) if conditions else "1=1"

    # Previous / Next: a game the filters no longer match (scraped from an
    # Unscraped list) keeps its place in the list.
    if params.get('_keep_id'):
        where = f"(({where}) OR g.id = ?)"
        values.append(params['_keep_id'])

    order_by = GAME_SORTS.get(params.get('sort'), GAME_SORTS['name'])

    if count_only:
        # One card per group that has a matching row: counting the groups
        # gives the same number without ranking (PASS-59-376).
        counted = card_count_sql() if group_versions else "COUNT(*)"
        sql = f"SELECT {counted} AS total, COUNT(*) AS total_roms FROM games g WHERE {where}"
        return sql, values

    if group_versions:
        where, values = one_row_per_group(where, values)

    sql = f"SELECT g.id FROM games g WHERE {where} ORDER BY {order_by}"
    if not ids_only:
        # The page's ids are picked first, so only its own cards are read.
        if page:
            sql += " LIMIT ? OFFSET ?"
            values.extend(page)
        # Pass 31.1 / 31.2 — psn and gap joins scope by user_id, so each
        # user sees only their own progress on game cards.
        sql = f"{CARD_SELECT_SQL}\n            WHERE g.id IN ({sql})\n            ORDER BY {order_by}"
        # The gap JOIN, the status JOIN (PASS-59-332) and the psn subquery
        # each consume one user_id bind, in that order, before the WHERE
        # bindings.
        values = [user_id, user_id, user_id, *values]

    return sql, values
