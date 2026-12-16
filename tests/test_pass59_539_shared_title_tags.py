"""PASS-59-539: the manual-search title and the filename title share one tag list."""
import pytest

from services.game_utils import derive_title_from_filename, strip_rom_tags


@pytest.mark.parametrize('name', [
    'Game (UK)', 'Game (USA, Europe)', 'Game (Greatest Hits)', 'Game (Hack)',
    'Game (Disk 2)', 'Game [!]', 'Game (En,Fr,De)',
])
def test_search_title_strips_the_same_tags_as_the_filename_title(name):
    assert strip_rom_tags(name).strip() == 'Game'
    assert derive_title_from_filename(name + '.zip') == 'Game'


def test_search_route_uses_the_shared_helper(client_logged_in=None):
    import inspect
    from routes import games_search
    src = inspect.getsource(games_search.api_search_games)
    assert 'strip_rom_tags' in src
    assert 'patterns_to_remove' not in src


def test_a_title_with_a_dot_is_not_cut_as_an_extension():
    assert strip_rom_tags('Super Mario Bros. 3 (USA)').strip() == 'Super Mario Bros. 3'
