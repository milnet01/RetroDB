"""PASS-59-135: a saved MobyGames id stands in for the search."""
import pytest

from scraper import hybrid_scraper, scrape_mobygames
from tests.test_pass59_205_esde_merge import library  # noqa: F401  (a fixture)

MEGA_DRIVE = scrape_mobygames.platform_id('megadrive')
SONIC = {'game_id': 5, 'title': 'Sonic the Hedgehog', 'platforms': [{'platform_id': MEGA_DRIVE}]}


@pytest.fixture
def moby(monkeypatch):
    """MobyGames with `records` by id; `asked` lists what was requested."""
    records, asked = {5: SONIC, 9: {**SONIC, 'game_id': 9}}, []
    monkeypatch.setattr(scrape_mobygames, 'fetch_game_details',
                        lambda game_id, folder=None: asked.append(game_id) or records.get(game_id))

    def search(title, folder, limit=5):
        asked.append('search')
        return [{'id': 9, 'name': title, 'platform_match': True}]
    monkeypatch.setattr(scrape_mobygames, 'search_games', search)
    return records, asked


def _fetch(**extra):
    return hybrid_scraper._fetch_mobygames({
        'api_keys': {'mobygames_apikey': 'k'}, 'title': 'Sonic the Hedgehog',
        'system_folder': 'megadrive', 'game_id': 7, 'secondary_sources': [], **extra})


def test_a_saved_id_needs_no_search(moby):
    _records, asked = moby
    assert _fetch(stored_moby_id=5)['game_id'] == 5
    assert asked == [5]


@pytest.mark.parametrize('record', [
    {**SONIC, 'title': 'Streets of Rage'},          # another game
    {**SONIC, 'platforms': [{'platform_id': -1}]},  # another console
    None,                                           # gone from MobyGames
])
def test_a_saved_id_that_is_not_this_game_is_searched_for(moby, record):
    records, asked = moby
    records[5] = record
    assert _fetch(stored_moby_id=5)['game_id'] == 9
    assert asked == [5, 'search', 9]


def test_a_result_the_user_ticked_wins_over_the_saved_id(moby):
    _records, asked = moby
    picked = [{'source': 'mobygames', 'id': 9, 'name': 'Sonic the Hedgehog'}]
    assert _fetch(stored_moby_id=5, secondary_sources=picked, user_ticked=True)['game_id'] == 9
    assert asked == [9]


@pytest.mark.parametrize('force, expected', [(False, 5), (True, None)])
def test_only_a_fill_uses_the_saved_id(monkeypatch, library, force, expected):  # noqa: F811
    seen = []
    monkeypatch.setattr(hybrid_scraper, '_run_fallbacks',
                        lambda *a, stored_moby_id=None, **k: seen.append(stored_moby_id))
    library.add_game(mobygames_id=5)
    hybrid_scraper.apply_hybrid_metadata(1, 'none', None, 'megadrive', force_overwrite=force)
    assert seen == [expected]
