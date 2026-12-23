"""Batch 12 (B): fewer wasted requests to HLTB, IGDB, MobyGames, Steam and RA.

PF03b#1   HLTB asks at most three alternate titles, each read-alike one once.
PF03b#12  the stored-match check stops at the first title that fits.
PF03a#5   an IGDB result with ' or ! in its name counts as an exact title.
PF03b#10  a person's MobyGames search asks once.
PF03b#11  Steam's schema is asked only for an achievement with no stored icon.
PF03b#15  a failed RA game list pauses RA, so a bulk run asks once.

No network call is made: replies are built by hand.
"""
import pytest

from scraper import hltb_lookup, retroachievements, scrape_igdb, scrape_mobygames, service_limits
from tests.test_pass59_209_hltb import _game, db  # noqa: F401 — fixture


def _row(name, game_id=1):
    return {'game_id': game_id, 'game_name': name, 'comp_main': 36000, 'comp_plus': 39600,
            'comp_100': 43200, 'profile_platform': 'NES', 'release_world': 1991}


def test_hltb_alternates_are_read_alike_deduped_and_capped(monkeypatch):
    asked = []
    monkeypatch.setattr(hltb_lookup, '_search_hltb',
                        lambda title, platform='', year=None: asked.append(title) or [])
    hltb_lookup.lookup_playtime(
        'Zelda II', system_folder='nes',
        alternate_titles=['ZELDA ii', 'Zelda 2', 'Alpha', 'Beta', 'Gamma', 'Delta', 'Epsilon'])
    titles = list(dict.fromkeys(asked))
    # primary is asked; "ZELDA ii" and "Zelda 2" read the same as it
    assert titles == ['Zelda II', 'Alpha', 'Beta', 'Gamma']


def test_stored_match_check_stops_at_the_first_fitting_title(monkeypatch):
    from services import hltb_service
    seen = []

    def score(title, name):
        seen.append(title)
        return 1.0

    monkeypatch.setattr('scraper.playtime_sources.title_score', score)
    game = {'system_folder': '', 'hltb_match_platform': '', 'title': 'A',
            'alternate_titles': '[{"title": "B"}, {"title": "C"}]', 'hltb_match_name': 'A'}
    assert hltb_service.stored_match_problem(game) is None
    assert seen == ['A']


def test_igdb_apostrophe_title_is_an_exact_match_without_a_second_search(monkeypatch):
    calls = []

    def fake_request(endpoint, body, token):
        calls.append(body)
        return [{'id': 1, 'name': "Kirby's Dream Land"}]

    monkeypatch.setattr(scrape_igdb, 'igdb_auth', lambda: 'tok')
    monkeypatch.setattr(scrape_igdb, 'igdb_request', fake_request)
    monkeypatch.setattr(scrape_igdb, 'get_platform_id', lambda s: 33)
    scrape_igdb.search_games("Kirby's Dream Land", 'gb')
    assert len(calls) == 1


@pytest.fixture
def moby(monkeypatch):
    service_limits.clear()
    service_limits.set_pace(service_limits.MOBYGAMES, 0)
    calls = []
    monkeypatch.setattr(scrape_mobygames, '_request',
                        lambda params, **kw: calls.append(params) or {'games': []})
    monkeypatch.setattr(scrape_mobygames, 'platform_id', lambda folder: 6)
    yield calls
    service_limits.clear()


def test_a_bulk_moby_miss_keeps_three_tries(moby):
    scrape_mobygames.search_games('Final Fantasy VII', 'psx')
    assert len(moby) == 3


def test_a_manual_moby_miss_asks_once(moby):
    scrape_mobygames.search_games('Final Fantasy VII', 'psx', single_try=True)
    assert len(moby) == 1


def _steam(db, monkeypatch, icon):  # noqa: F811
    from scraper import scrape_steam
    from services.jobs.platform_sync import _upsert_steam_achievements
    asked = []
    monkeypatch.setattr(scrape_steam, 'get_achievement_schema',
                        lambda *_a, **_k: asked.append(1) or [])
    game_id = _game(db, 'Half-Life')
    db.execute("""INSERT INTO steam_achievements (game_id, user_id, apiname, name, description,
                                                  icon_url, icon_locked_url, achieved, lang)
                  VALUES (?, 1, 'ACH_1', 'N', 'D', ?, '', 0, 'english')""", (game_id, icon))
    db.commit()
    _upsert_steam_achievements(db.cursor(), game_id, 10, 'key',
                               {'achievements': [{'apiname': 'ACH_1', 'achieved': 1}]}, 1)
    return asked


def test_steam_schema_is_skipped_when_the_icon_is_stored(db, monkeypatch):  # noqa: F811
    assert _steam(db, monkeypatch, 'https://i/on.jpg') == []


def test_steam_schema_is_asked_when_no_icon_is_stored(db, monkeypatch):  # noqa: F811
    assert _steam(db, monkeypatch, '') == [1]


def test_a_failed_ra_game_list_pauses_ra(monkeypatch):
    service_limits.clear()
    calls = []
    monkeypatch.setattr(retroachievements, 'get_ra_credentials', lambda: ('me', 'key'))
    monkeypatch.setattr(retroachievements, '_ra_cache_get', lambda _c: None)
    monkeypatch.setattr(retroachievements, 'http_get',
                        lambda *a, **k: calls.append(1))  # None: RA did not answer
    try:
        assert retroachievements.fetch_ra_game_list(7) is None
        assert retroachievements.fetch_ra_game_list(3) is None
        assert len(calls) == 1
    finally:
        service_limits.clear()


def test_manager_passes_single_try_to_mobygames(monkeypatch):
    from scraper import scraper_manager as sm
    seen = []
    monkeypatch.setattr(sm, 'search_mobygames',
                        lambda *a, **k: seen.append(k.get('single_try')) or [])
    monkeypatch.setattr(sm, 'load_scraper_enabled', lambda: {'mobygames': True})
    monkeypatch.setattr(sm, 'get_api_key', lambda name: 'key')
    sm.scraper_manager.search_games('Doom', 'PC', 'pc', sources=['mobygames'],
                                    mobygames_single_try=True)
    sm.scraper_manager.search_games('Doom', 'PC', 'pc', sources=['mobygames'])
    assert seen == [True, False]


def test_manual_search_route_asks_mobygames_once():
    import inspect
    from routes import games_search
    src = inspect.getsource(games_search.api_search_games)
    assert 'mobygames_single_try=True' in src
