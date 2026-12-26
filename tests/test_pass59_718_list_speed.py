"""PASS-59-718 — the list, count and total queries read indexes instead of the
wide game rows. Speed is not tested here; what is: the answers are the ones the
plain queries give, and SQLite still answers from the indexes.
"""
import random
import sqlite3

import pytest

import config
from services import analytics, game_query, playtime
from services.game_query import GAME_SORTS, MULTI_FILTER_FIELDS, _build_games_query
from services.normalization import split_names

GENRES = ['Action', 'action', 'Action, Platformer', 'Action-Adventure', 'RPG,Puzzle', '', None]
COMPANIES = ['Nintendo', 'NINTENDO', 'Acme, Inc.', 'Capcom, Sega', '', None]
TIMES = ['Main: 36 mins | 100%: 5 hrs', 'Main: 10 hrs', 'Average: 25 hrs', 'Main+Extras: 9 hrs', '', None]


@pytest.fixture
def conn(tmp_path, monkeypatch):
    """A small library with one of everything, in a copy of the migrated test
    database that every connection uses."""
    path = tmp_path / 'retrodb.db'
    src, db = sqlite3.connect(config.DB_PATH), sqlite3.connect(path)
    src.backup(db)
    src.close()
    monkeypatch.setattr(config, 'DB_PATH', str(path))
    game_query.invalidate_filter_cache()
    pick = random.Random(718).choice
    db.execute("DELETE FROM games")
    systems = [db.execute("INSERT INTO systems (name, folder, system_type) VALUES (?, ?, ?)",
                          (f'Sys {n}', f'sys718-{n}', kind)).lastrowid
               for n, kind in enumerate(('Console', 'Arcade', None))]
    groups = [db.execute("INSERT INTO version_groups (created_at) VALUES ('2026-01-01')").lastrowid
              for _ in range(12)]
    for n in range(400):
        # Members of a group share a system, as version linking makes them.
        group = pick(range(len(groups))) if n % 3 == 0 else None
        title = pick(['Zelda', 'zelda II', 'Mario', '1942', 'Éclair', 'Sonic']) + pick(['', ' 2', f' {n}'])
        row = {
            'system_id': systems[group % 3 if group is not None else n % 3],
            'title': title, 'sort_title': pick([None, title, title.upper()]),
            'rom_path': pick(['', 'steam_import/', 'clz_import/']) + f'g{n}{pick([" (USA)", " (Japan)", ""])}.rom',
            'version_group_id': groups[group] if group is not None else None,
            'is_bonus_disc': pick([0, 0, 0, None]) if group is not None else pick([0, 0, 0, 1, None]),
            'arcade_category': pick([None, None, '', 'BIOS', 'Shooter']),
            'region': pick([None, 'USA', 'Europe']),
            'scraped': pick([0, 1]), 'has_retroachievements': pick([0, 1, None]),
            'genre': pick(GENRES), 'franchise': pick(COMPANIES),
            'developer': pick(COMPANIES), 'publisher': pick(COMPANIES),
            'modes': pick(['Single', 'Single, Multi', None]), 'players': pick([None, 1, 4]),
            'perspective': pick([None, 'Side', 'side']), 'dimension': pick([None, '2D', '3D']),
            'esrb_rating': pick([None, '', 'T', 'M']), 'pegi_rating': pick([None, 'PEGI 12', 'PEGI 18']),
            'release_date': pick([None, '', '1994', '1994-05-01', '2001-01']),
            'critic_score': pick([None, 0, 70, 95.5]), 'user_score': pick([None, 60, 80]),
            'created_at': pick([None, '2026-01-01', '2026-02-02']),
            'boxart': pick([None, '', 'b.webp']), 'description': pick([None, '', 'text']),
            'playtime_estimate': pick(TIMES),
        }
        db.execute(f"INSERT INTO games ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})",
                   list(row.values()))
    # Plans depend on statistics, which other tests may have left behind.
    db.execute("ANALYZE")
    db.commit()
    db.row_factory = sqlite3.Row
    yield db
    db.close()
    game_query.invalidate_filter_cache()


FILTERS = [
    {}, {'show_bonus': '1'}, {'system': 'FIRST'}, {'system_type': 'Console'},
    *({field: 'Action'} for field in MULTI_FILTER_FIELDS),
    {'genre': ['Action', 'Puzzle']}, {'genre': 'No such'}, {'not_genre': 'Action'},
    {'publisher': 'Acme, Inc.'}, {'modes': 'Multi'}, {'arcade_category': 'BIOS'},
    {'rating': 'T'}, {'rating': 'pegi:PEGI 12'}, {'not_rating': 'T'},
    {'source': 'rom'}, {'source': 'steam'}, {'search': 'zelda'}, {'search': '1942', 'system': 'FIRST'},
    {'letter': 'Z'}, {'letter': '#'}, {'ra_only': '1'}, {'_unscraped': True}, {'_no_boxart': True},
    {'_unscraped': True, 'system': 'FIRST', 'genre': 'Action'}, {'genre': 'RPG', '_keep_id': 'FIRST'},
]


def _plain_queries(params):
    """(ids SQL, counts SQL, values) as they were before the rework: both
    tables joined, groups counted by one key, every row ranked."""
    from services.version_groups import preferred_rank_sql
    sql, values = _build_games_query(params, count_only=True, group_versions=False)
    where = sql.split(' WHERE ', 1)[1].replace('+g.', 'g.')
    joined = 'FROM games g JOIN systems s ON g.system_id = s.id'
    rank, rank_values = preferred_rank_sql('g')
    order = GAME_SORTS[params.get('sort', 'name')]
    ids = f"""SELECT id FROM (
        SELECT g.*, ROW_NUMBER() OVER (
            PARTITION BY COALESCE(g.version_group_id, -g.id) ORDER BY {rank}, g.id) AS pick
        {joined} WHERE {where}) g WHERE pick = 1 ORDER BY {order}"""
    counts = f"""SELECT COUNT(DISTINCT COALESCE(g.version_group_id, -g.id)) AS total,
                        COUNT(*) AS total_roms {joined} WHERE {where}"""
    return ids, counts, rank_values, values


@pytest.mark.parametrize('filters', FILTERS, ids=str)
def test_lists_match_the_plain_queries(conn, filters):
    first = {'system': "SELECT MIN(system_id) FROM games", '_keep_id': "SELECT MIN(id) FROM games"}
    params = {k: conn.execute(first[k]).fetchone()[0] if v == 'FIRST' else v for k, v in filters.items()}
    for sort in GAME_SORTS:
        params['sort'] = sort
        ids_sql, counts_sql, rank_values, values = _plain_queries(params)
        want = [r[0] for r in conn.execute(ids_sql, [*rank_values, *values])]
        sql, vals = _build_games_query(params, ids_only=True)
        assert [r[0] for r in conn.execute(sql, vals)] == want, sort
        sql, vals = _build_games_query(params, user_id=1, page=(7, 5))
        assert [r['id'] for r in conn.execute(sql, vals)] == want[5:12], sort
    sql, vals = _build_games_query(params, count_only=True)
    assert dict(conn.execute(sql, vals).fetchone()) == dict(conn.execute(counts_sql, values).fetchone())
    assert conn.execute(sql, vals).fetchone()['total'] == len(want)


def _listed(conn):
    return [r for r in conn.execute("SELECT * FROM games ORDER BY id")
            if not r['is_bonus_disc'] and r['arcade_category'] != 'BIOS']


def test_page_headers_match_the_rows(conn):
    from routes.games import _LIST_COUNTS_SQL
    rows = _listed(conn)
    cards = lambda rs: len({r['version_group_id'] or -r['id'] for r in rs})
    counts = conn.execute(_LIST_COUNTS_SQL).fetchone()
    assert (counts['total_games'], counts['total_roms'], counts['total_missing']) == (
        cards(rows), len(rows), cards([r for r in rows if not r['scraped']]))
    # SQLite's UPPER leaves an accented letter alone.
    letters = {(r['sort_title'] or r['title'])[0] for r in rows}
    assert game_query.listed_letters() == sorted({c.upper() if c.isascii() else c for c in letters})


def test_filter_options_match_the_rows(conn):
    options = game_query._get_filter_options()
    for field in MULTI_FILTER_FIELDS:
        counts = {}
        for row in _listed(conn):
            for value in split_names(row[field]):
                counts[value] = counts.get(value, 0) + 1
        assert options[field] == sorted(counts.items(), key=lambda x: x[0].lower()), field
    ratings = [r['esrb_rating'] for r in _listed(conn) if r['esrb_rating']]
    assert options['esrb'] == sorted((v, ratings.count(v)) for v in set(ratings))


def test_figures_match_the_rows(conn):
    rows = conn.execute("SELECT * FROM games ORDER BY id").fetchall()
    hours = [h for h in (playtime.main_story_hours(r['playtime_estimate']) for r in rows) if h is not None]
    assert sum(games for _h, games in playtime.main_story_counts()) == len(hours)
    assert sum(h * games for h, games in playtime.main_story_counts()) == pytest.approx(sum(hours))
    quality = analytics._get_metadata_quality()
    for field in ('description', 'boxart', 'genre', 'release_date'):
        assert quality[field] == round(sum(bool(r[field]) for r in rows) / len(rows) * 100, 1), field
    counts = {}
    for row in rows:
        if row['perspective']:
            counts[row['perspective']] = counts.get(row['perspective'], 0) + 1
    ranked = sorted(counts.items(), key=lambda x: x[1], reverse=True)
    assert analytics._count_listed_values('perspective') == ([v for v, _ in ranked], [n for _, n in ranked])


@pytest.mark.parametrize('params', [
    {}, {'search': 'zelda'}, {'genre': 'Action'}, {'sort': 'critic_score'}, {'sort': 'release_new'},
    {'sort': 'added'}, {'letter': 'Z'}, {'_unscraped': True}, {'_no_boxart': True},
    {'source': 'rom'}, {'rating': 'T'}, {'system_type': 'Console'}, {'system': 1},
], ids=str)
def test_lists_are_answered_from_the_indexes(conn, params):
    """The full game rows are read only for the cards on the page."""
    # SQLite 3.45 does not call an index covering when a query names a column
    # past the 63rd beside an indexed expression, though it reads no row for it.
    probe = conn.execute("EXPLAIN QUERY PLAN SELECT id FROM games WHERE +version_group_id IS NULL "
                         "ORDER BY COALESCE(sort_title, title) COLLATE NOCASE").fetchone()[3]
    wanted = ('USING COVERING ' if 'COVERING' in probe else '') + 'INDEX idx_games_list'
    for which, (sql, values) in (('count', _build_games_query(params, count_only=True)),
                                 ('ids', _build_games_query(params, ids_only=True))):
        plan = [r[3] for r in conn.execute('EXPLAIN QUERY PLAN ' + sql, values)]
        # The first step on g is the list; ranking the version groups follows.
        step = next(s for s in plan if s.split()[1] == 'g')
        assert wanted in step, plan
        if which == 'ids' and not {'sort', 'system'} & set(params):
            # Walked in name order, so a page stops early instead of sorting.
            assert 'idx_games_list_name' in step, plan


def test_dashboard_totals_are_answered_from_the_index(conn, monkeypatch):
    seen = []
    monkeypatch.setattr(analytics, 'query', lambda sql, *a, **k: seen.append(sql) or dict.fromkeys(
        ('total', *'description boxart genre developer publisher release_date screenshots fanart '
         'video manual hltb ratings modes region'.split()), 0))
    analytics._get_metadata_quality()
    plan = ' '.join(r[3] for r in conn.execute('EXPLAIN QUERY PLAN ' + seen[0]))
    assert 'idx_games_figures' in plan, plan
