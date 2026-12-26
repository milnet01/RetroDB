"""PASS-59-845 batch G6: refused edits, stale saves, hand credits and lists."""
import sqlite3

import pytest

import config
import routes.games
import routes.games_search
from services import field_sources, game_query
from tests.test_pass59_257_credits import page_game  # noqa: F401  (a fixture)


def _post(page_game, url, **kwargs):  # noqa: F811
    client, csrf, _gid, _conn = page_game
    return client.post(url, headers={'X-CSRF-Token': csrf}, **kwargs)


def _set(conn, gid, **columns):
    conn.execute(f"UPDATE games SET {', '.join(f'{c} = ?' for c in columns)} WHERE id = ?",
                 (*columns.values(), gid))
    conn.commit()


def _get(conn, gid, column):
    return conn.execute(f"SELECT {column} FROM games WHERE id = ?", (gid,)).fetchone()[0]


# --- routes ------------------------------------------------------------------

def test_a_refused_page_action_answers_403(page_game, monkeypatch):  # noqa: F811
    _client, csrf, gid, _conn = page_game
    monkeypatch.setattr(routes.games, 'has_permission', lambda name: False)
    reply = _post(page_game, f'/game/{gid}', data={'action': 'reset', 'csrf_token': csrf})
    assert reply.status_code == 403


def test_a_field_the_window_did_not_change_keeps_what_is_stored_now(page_game):  # noqa: F811
    _client, _csrf, gid, conn = page_game
    _set(conn, gid, publisher='Filled meanwhile', title='Renamed meanwhile')
    reply = _post(page_game, f'/api/game/{gid}/edit', json={
        'publisher': '', 'title': 'Zelda', 'title_locked': False, 'developer': 'Nintendo',
        'loaded': {'publisher': '', 'title': 'Zelda', 'title_locked': False, 'developer': ''}})
    assert reply.status_code == 200, reply.get_json()
    assert _get(conn, gid, 'publisher') == 'Filled meanwhile'
    assert _get(conn, gid, 'title') == 'Renamed meanwhile'
    assert not _get(conn, gid, 'title_locked')
    assert _get(conn, gid, 'developer') == 'Nintendo'
    credits = field_sources.credits(_get(conn, gid, 'scrape_history'))
    assert 'publisher' not in credits and 'developer' in credits


def test_a_cleared_rating_that_is_converted_back_is_not_credited(page_game):  # noqa: F811
    _client, _csrf, gid, conn = page_game
    _set(conn, gid, esrb_rating='E', pegi_rating='PEGI 18')
    _post(page_game, f'/api/game/{gid}/edit', json={'esrb_rating': 'E', 'pegi_rating': ''})
    assert _get(conn, gid, 'pegi_rating')
    assert 'pegi_rating' not in field_sources.credits(_get(conn, gid, 'scrape_history'))


def test_bulk_append_adds_and_credits_only_what_is_missing(page_game):  # noqa: F811
    _client, _csrf, gid, conn = page_game
    _set(conn, gid, genre='Action, RPG', publisher='Capcom')
    reply = _post(page_game, '/api/games/bulk-edit', json={
        'game_ids': [gid], 'fields': {'genre': 'Action', 'publisher': 'Capcom, Konami'},
        'field_modes': {'genre': 'append', 'publisher': 'append'}})
    assert reply.status_code == 200, reply.get_json()
    assert _get(conn, gid, 'publisher') == 'Capcom, Konami'
    credits = field_sources.credits(_get(conn, gid, 'scrape_history'))
    assert 'publisher' in credits and 'genre' not in credits


def test_two_trophy_sets_on_one_game_are_not_added_together(page_game):  # noqa: F811
    client, _csrf, gid, conn = page_game
    uid = conn.execute("SELECT id FROM users ORDER BY id LIMIT 1").fetchone()[0]
    for npwr, earned, progress in (('N1', 1, 10), ('N2', 3, 75)):
        sid = conn.execute(
            "INSERT INTO psn_games (user_id, npwr_id, title, linked_game_id, earned_bronze, "
            "progress) VALUES (?, ?, 'Zelda', ?, ?, ?)",
            (uid, npwr, gid, earned, progress)).lastrowid
        for n in range(4):
            conn.execute("INSERT INTO psn_trophies (user_id, psn_game_id, trophy_id) "
                         "VALUES (?, ?, ?)", (uid, sid, n))
    conn.commit()
    cursor = conn.execute(game_query.CARD_SELECT_SQL + " WHERE g.id = ?", (uid, uid, uid, gid))
    card = dict(zip([d[0] for d in cursor.description], cursor.fetchone()))
    assert (card['psn_earned'], card['psn_total'], card['psn_progress']) == (3, 4, 75)
    game = client.get(f'/api/game/{gid}/detail').get_json()['game']
    assert (game['psn_earned'], game['psn_total']) == (3, 4)


@pytest.mark.parametrize('route', ['completion', 'track-view'])
def test_tracking_an_unknown_game_is_404(page_game, route):  # noqa: F811
    reply = _post(page_game, f'/api/game/999999/{route}', json={'status': 'played'})
    assert reply.status_code == 404


def test_an_unreadable_completion_body_is_400(page_game):  # noqa: F811
    _client, _csrf, gid, _conn = page_game
    reply = _post(page_game, f'/api/game/{gid}/completion', data='{',
                  content_type='application/json')
    assert reply.status_code == 400


@pytest.mark.parametrize('url', ['/api/game/{}/edit', '/api/games/bulk-edit',
                                 '/api/hltb/search', '/api/hltb-save/{}'])
def test_a_list_body_is_not_a_server_error(page_game, url):  # noqa: F811
    _client, _csrf, gid, _conn = page_game
    assert _post(page_game, url.format(gid), json=[1]).status_code < 500


def test_a_bad_confidence_threshold_is_422(page_game):  # noqa: F811
    reply = _post(page_game, '/api/hltb/bulk/start', json={'confidence_threshold': 'high'})
    assert reply.status_code == 422


def test_a_modes_value_that_is_not_a_bucket_matches_whole(page_game):  # noqa: F811
    client, _csrf, gid, conn = page_game
    _set(conn, gid, modes='Multiplayer', players=2)
    reply = client.get('/api/filter-games?type=modes&value=Online Multiplayer').get_json()
    assert reply['games'] == []


def test_a_cut_filter_list_says_so(page_game, monkeypatch):  # noqa: F811
    client, _csrf, gid, conn = page_game
    conn.execute("INSERT INTO games (system_id, title, rom_path, genre) "
                 "SELECT system_id, 'Zelda II', 'z2.zip', 'Quest' FROM games WHERE id = ?", (gid,))
    _set(conn, gid, genre='Quest')
    monkeypatch.setattr(config, 'MAX_LIST_ROWS', 1, raising=False)
    reply = client.get('/api/filter-games?type=genre&value=Quest').get_json()
    assert reply['truncated'] is True and reply['total'] == 2 and len(reply['games']) == 1


def test_a_failed_similar_games_query_is_an_error(page_game, monkeypatch):  # noqa: F811
    client, _csrf, gid, conn = page_game
    _set(conn, gid, genre='Quest')

    def _boom(*_args, **_kwargs):
        raise sqlite3.OperationalError('boom')
    monkeypatch.setattr(routes.games_search, 'listed_sql', _boom)
    assert client.get(f'/api/games/{gid}/similar').status_code == 500
