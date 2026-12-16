"""PASS-59-541: the game page code keeps one list of editable fields, one card
query and one tag colour, and handles non-text input the same way throughout
(L05-F05..F22, L14-F05)."""
import inspect

import pytest

from tests._versions_util import vdb  # noqa: F401  (a fixture)


@pytest.fixture
def cleanup(vdb):  # noqa: F811
    yield
    vdb.conn.execute("DELETE FROM game_tags WHERE game_id IN (SELECT id FROM games WHERE system_id = ?)", (vdb.sid,))
    vdb.conn.execute("DELETE FROM tags WHERE name LIKE 'P541 %'")
    vdb.conn.execute("DELETE FROM wishlist WHERE title LIKE 'P541 %'")
    vdb.conn.commit()


def _post(client, csrf, url, body):
    return client.post(url, json=body, headers={'X-CSRF-Token': csrf})


def test_the_form_and_json_edits_share_one_field_list():
    import routes.games as games
    assert 'EDITABLE_FIELDS' in inspect.getsource(games.api_game_edit)
    assert 'EDITABLE_FIELDS' in inspect.getsource(games.game_detail)
    assert len(set(games.EDITABLE_FIELDS)) == len(games.EDITABLE_FIELDS)


def test_the_library_and_card_data_share_one_card_select():
    import routes.games as games
    from services import game_query
    assert games.CARD_SELECT_SQL is game_query.CARD_SELECT_SQL
    sql, _values = game_query._build_games_query({}, user_id=1)
    assert game_query.CARD_SELECT_SQL in sql
    assert 'LEFT JOIN psn_games' not in inspect.getsource(games.api_games_card_data)


def test_card_data_answers_for_a_game(vdb, admin_test_client, cleanup):  # noqa: F811
    game = vdb.game('P541 Card')
    client, _csrf = admin_test_client()
    body = client.get(f'/api/games/card-data?ids={game}').get_json()
    assert [c['id'] for c in body['games']] == [game]
    assert 'is_clz_import' not in body['games'][0]


def test_the_card_builder_has_no_unused_source_flag():
    from services.game_metadata_service import build_game_card
    assert list(inspect.signature(build_game_card).parameters) == ['row', 'rpcs3_info']


def test_the_tools_pages_share_one_systems_with_games_list(vdb):  # noqa: F811
    import routes.ai_fill_bulk, routes.duplicate_entries, routes.versions
    from services import game_query
    for module in (routes.ai_fill_bulk, routes.duplicate_entries, routes.versions):
        assert module.systems_with_games is game_query.systems_with_games
    vdb.game('P541 Listed')
    assert vdb.sid in [s['id'] for s in game_query.systems_with_games()]


def test_an_auto_created_tag_has_the_default_colour(vdb, admin_test_client, cleanup):  # noqa: F811
    import routes.collections as collections
    game = vdb.game('P541 Tagged')
    client, csrf = admin_test_client()
    reply = _post(client, csrf, f'/api/games/{game}/tags', {'tag_name': 'P541 new'})
    assert reply.status_code == 201
    stored = vdb.conn.execute("SELECT color FROM tags WHERE name = 'P541 new'").fetchone()[0]
    assert stored == collections.DEFAULT_TAG_COLOUR


def test_a_tag_name_that_is_not_text_is_refused_not_a_crash(vdb, admin_test_client, cleanup):  # noqa: F811
    game = vdb.game('P541 Odd')
    client, csrf = admin_test_client()
    assert _post(client, csrf, f'/api/games/{game}/tags', {'tag_name': 5}).status_code == 400


def test_a_wishlist_note_that_is_not_text_is_kept_empty_not_a_crash(vdb, admin_test_client, cleanup):  # noqa: F811
    client, csrf = admin_test_client()
    reply = _post(client, csrf, '/api/wishlist', {'title': 'P541 Wish', 'notes': 5})
    assert reply.status_code in (200, 201), reply.get_data(as_text=True)
