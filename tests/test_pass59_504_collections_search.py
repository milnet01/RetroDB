"""PASS-59-504: adding a tag to a game, a game to a list, and the manual-search reply."""
import pytest

from tests._versions_util import vdb  # noqa: F401  (a fixture)

OTHER = {'id': 6, 'username': 'editor-two', 'role': 'editor'}


def _post(client, csrf, url, body):
    return client.post(url, json=body, headers={'X-CSRF-Token': csrf})


@pytest.fixture
def cleanup(vdb):  # noqa: F811
    yield
    vdb.conn.execute("DELETE FROM game_tags WHERE game_id IN (SELECT id FROM games WHERE system_id = ?)", (vdb.sid,))
    vdb.conn.execute("DELETE FROM list_games WHERE game_id IN (SELECT id FROM games WHERE system_id = ?)", (vdb.sid,))
    vdb.conn.execute("DELETE FROM tags WHERE name LIKE 'P504 %'")
    vdb.conn.execute("DELETE FROM lists WHERE name LIKE 'P504 %'")
    vdb.conn.commit()


def _tags_of(vdb, game_id):  # noqa: F811
    return [r[0] for r in vdb.conn.execute(
        "SELECT t.name FROM game_tags gt JOIN tags t ON t.id = gt.tag_id WHERE gt.game_id = ?", (game_id,))]


def test_a_new_tag_name_is_created_and_attached(vdb, admin_test_client, cleanup):  # noqa: F811
    game = vdb.game('P504 Tagged')
    client, csrf = admin_test_client()
    reply = _post(client, csrf, f'/api/games/{game}/tags', {'tag_name': 'P504 fav'})
    assert reply.status_code == 201
    assert _tags_of(vdb, game) == ['P504 fav']
    assert client.get(f'/api/games/{game}/tags').get_json()['tags'][0]['name'] == 'P504 fav'


def test_an_existing_tag_is_attached_once(vdb, admin_test_client, cleanup):  # noqa: F811
    game = vdb.game('P504 Twice')
    client, csrf = admin_test_client()
    tag = _post(client, csrf, '/api/tags', {'name': 'P504 once', 'color': '#112233'}).get_json()['tag']
    assert _post(client, csrf, f'/api/games/{game}/tags', {'tag_id': tag['id']}).status_code == 201
    assert _post(client, csrf, f'/api/games/{game}/tags', {'tag_id': tag['id']}).status_code == 200
    assert _tags_of(vdb, game) == ['P504 once']


def test_a_tag_of_someone_else_cannot_be_attached(vdb, admin_test_client, cleanup):  # noqa: F811
    game = vdb.game('P504 Foreign')
    client, csrf = admin_test_client()
    tag = _post(client, csrf, '/api/tags', {'name': 'P504 theirs', 'color': '#112233'}).get_json()['tag']
    other, other_csrf = admin_test_client(user=OTHER)
    assert _post(other, other_csrf, f'/api/games/{game}/tags', {'tag_id': tag['id']}).status_code == 404
    assert _tags_of(vdb, game) == []


def test_a_tag_on_a_missing_game_or_without_a_name_is_refused(vdb, admin_test_client, cleanup):  # noqa: F811
    game = vdb.game('P504 Refuse')
    client, csrf = admin_test_client()
    assert _post(client, csrf, '/api/games/99999999/tags', {'tag_name': 'P504 x'}).status_code == 404
    assert _post(client, csrf, f'/api/games/{game}/tags', {'tag_name': ''}).status_code == 400


def _list_games(vdb, list_id):  # noqa: F811
    return [r[0] for r in vdb.conn.execute(
        "SELECT game_id FROM list_games WHERE list_id = ? ORDER BY position", (list_id,))]


def test_games_are_added_to_a_list_in_order_and_only_once(vdb, admin_test_client, cleanup):  # noqa: F811
    first, second = vdb.game('P504 One'), vdb.game('P504 Two')
    client, csrf = admin_test_client()
    lst = _post(client, csrf, '/api/lists', {'name': 'P504 list'}).get_json()['list']
    url = f"/api/lists/{lst['id']}/games"
    assert _post(client, csrf, url, {'game_id': first}).status_code == 201
    assert _post(client, csrf, url, {'game_id': second}).status_code == 201
    assert _post(client, csrf, url, {'game_id': first}).status_code == 200
    assert _list_games(vdb, lst['id']) == [first, second]
    positions = [r[0] for r in vdb.conn.execute(
        "SELECT position FROM list_games WHERE list_id = ? ORDER BY game_id", (lst['id'],))]
    assert positions == [1, 2]


def test_a_list_of_someone_else_takes_no_game(vdb, admin_test_client, cleanup):  # noqa: F811
    game = vdb.game('P504 Locked')
    client, csrf = admin_test_client()
    lst = _post(client, csrf, '/api/lists', {'name': 'P504 private'}).get_json()['list']
    other, other_csrf = admin_test_client(user=OTHER)
    assert _post(other, other_csrf, f"/api/lists/{lst['id']}/games", {'game_id': game}).status_code == 404
    assert _list_games(vdb, lst['id']) == []


def test_a_missing_game_or_game_id_is_refused_by_the_list(vdb, admin_test_client, cleanup):  # noqa: F811
    client, csrf = admin_test_client()
    lst = _post(client, csrf, '/api/lists', {'name': 'P504 empty'}).get_json()['list']
    url = f"/api/lists/{lst['id']}/games"
    assert _post(client, csrf, url, {'game_id': 99999999}).status_code == 404
    assert _post(client, csrf, url, {}).status_code == 400


# --- manual scraper search: the reply shape ---------------------------------------

def test_the_manual_search_replies_with_results_and_late_sources(admin_test_client, monkeypatch):
    import routes.games_search as gs
    seen = {}

    def fake(title, system, **kw):
        seen.update(title=title, system=system, **kw)
        kw['late'].append('MobyGames')
        return [{'title': 'Zelda', 'score': 90}]

    monkeypatch.setattr(gs, 'search_games', fake)
    client, _csrf = admin_test_client()
    body = client.get('/api/games/search?title=Zelda%20(USA)%20[!]&system=SNES&folder=snes').get_json()
    assert body['success'] is True
    assert body['results'] == [{'title': 'Zelda', 'score': 90}]
    assert body['late'] == ['MobyGames']
    assert seen['title'] == 'Zelda'
    assert seen['system'] == 'SNES'
    assert seen['system_folder'] == 'snes'


def test_the_manual_search_without_a_title_is_refused(admin_test_client):
    client, _csrf = admin_test_client()
    assert client.get('/api/games/search?system=SNES').status_code == 400
