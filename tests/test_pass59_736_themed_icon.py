"""PASS-59-736: game-list.js keeps no icon map of its own."""
from tests._util import read_source


def test_game_list_uses_the_shared_icons():
    source = read_source('static/js/game-list.js')
    assert "typeof getThemedIcon" not in source
    assert "getThemedIcon('starting')" in source
