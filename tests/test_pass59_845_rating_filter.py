"""PASS-59-845: the Library's rating filter matches the board that was picked.

ESRB "M" is Mature; ACB "M" is the teen tier. A value with no board (an old
link or saved filter) still matches every board.
"""
import pathlib

import pytest

from tests._versions_util import vdb  # noqa: F401 — fixture


@pytest.fixture
def games(vdb):
    d = vdb
    d.game('Adult', esrb_rating='M')
    d.game('Teen', acb_rating='M', esrb_rating='T')
    d.game('Plain')
    return d


def _titles(admin_test_client, sid, query):
    client, _ = admin_test_client(settings={'setup_completed': True})
    resp = client.get(f'/api/games?system={sid}&{query}')
    assert resp.status_code == 200, resp.get_data(as_text=True)[:300]
    return [g['title'] for g in resp.get_json()['games']]


@pytest.mark.parametrize('query,titles', [
    ('rating=esrb%3AM', ['Adult']),
    ('rating=acb%3AM', ['Teen']),
    ('not_rating=esrb%3AM', ['Plain', 'Teen']),
    ('rating=M', ['Adult', 'Teen']),
    ('not_rating=M', ['Plain']),
])
def test_rating_filter_keeps_to_its_board(games, admin_test_client, query, titles):
    assert _titles(admin_test_client, games.sid, query) == titles


def test_the_filter_window_sends_the_board_with_the_value():
    js = (pathlib.Path(__file__).parents[1] / 'static/js/all-games-controller.js').read_text()
    assert "actionArgs('rating', `${sysKey}:${val}`)" in js
