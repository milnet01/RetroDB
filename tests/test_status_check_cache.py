# A status check is reused for ten minutes (PASS-59-411: PF03a#1, PF03a#4), and
# RAWG's screenshots call is skipped when the merger would refuse them (PF03b#7).

import pytest

import routes.scraper as scraper_routes
from scraper import scrape_rawg


@pytest.fixture(autouse=True)
def _fresh_cache():
    scraper_routes.clear_status_cache()
    yield
    scraper_routes.clear_status_cache()


def _ai_stub(monkeypatch):
    calls = []
    import scraper.scrape_ai as scrape_ai
    monkeypatch.setattr(scrape_ai, 'check_api_status',
                        lambda: calls.append(1) or {'online': True, 'provider': 'gemini', 'model': 'm'})
    monkeypatch.setattr(scraper_routes, 'get_saved_api_keys', lambda: {'ai_provider': 'gemini'})
    return calls


def test_a_second_view_reuses_the_result(monkeypatch, admin_test_client):
    calls = _ai_stub(monkeypatch)
    client, _csrf = admin_test_client()
    assert client.get('/api/check-scraper/ai').get_json()['online'] is True
    again = client.get('/api/check-scraper/ai').get_json()
    assert again['online'] is True and again['cached'] is True
    assert len(calls) == 1


def test_force_asks_again(monkeypatch, admin_test_client):
    calls = _ai_stub(monkeypatch)
    client, _csrf = admin_test_client()
    client.get('/api/check-scraper/ai')
    assert 'cached' not in client.get('/api/check-scraper/ai?force=1').get_json()
    assert len(calls) == 2


def test_a_result_expires(monkeypatch, admin_test_client):
    calls = _ai_stub(monkeypatch)
    client, _csrf = admin_test_client()
    client.get('/api/check-scraper/ai')
    key = next(iter(scraper_routes._status_cache))
    stamp, payload = scraper_routes._status_cache[key]
    scraper_routes._status_cache[key] = (stamp - scraper_routes.STATUS_CACHE_SECONDS - 1, payload)
    client.get('/api/check-scraper/ai')
    assert len(calls) == 2


def test_changed_keys_or_a_save_clear_it(monkeypatch, admin_test_client):
    calls = _ai_stub(monkeypatch)
    client, _csrf = admin_test_client()
    client.get('/api/check-scraper/ai')
    monkeypatch.setattr(scraper_routes, 'get_saved_api_keys', lambda: {'ai_provider': 'openai'})
    client.get('/api/check-scraper/ai')
    assert len(calls) == 2
    scraper_routes.clear_status_cache()
    client.get('/api/check-scraper/ai')
    assert len(calls) == 3


def test_a_passing_network_fault_is_not_kept(monkeypatch, admin_test_client):
    import scraper.scrape_ai as scrape_ai
    calls = []
    monkeypatch.setattr(scrape_ai, 'check_api_status',
                        lambda: calls.append(1) or {'online': False, 'reason': 'Connection error'})
    monkeypatch.setattr(scraper_routes, 'get_saved_api_keys', lambda: {})
    client, _csrf = admin_test_client()
    client.get('/api/check-scraper/ai')
    client.get('/api/check-scraper/ai')
    assert len(calls) == 2


def _rawg_requests(monkeypatch, platforms):
    asked = []

    def fake_request(endpoint, params=None):
        asked.append(endpoint)
        if endpoint == 'games/7':
            return {'id': 7, 'name': 'Game', 'platforms': platforms}
        return {'results': [{'image': 'http://x/1.jpg'}]}

    monkeypatch.setattr(scrape_rawg, '_make_request', fake_request)
    return asked


MANY = [{'platform': {'id': 1}}, {'platform': {'id': 2}}]


def test_rawg_skips_screenshots_the_merger_would_refuse(monkeypatch):
    asked = _rawg_requests(monkeypatch, MANY)
    import scraper.scrape_rawg as mod
    monkeypatch.setattr(mod, 'per_game_screenshots_fit', lambda data, game_id: False)
    details = scrape_rawg.get_game_details(7, db_game_id=5)
    assert asked == ['games/7'] and details['screenshot_urls'] == []


def test_rawg_still_asks_when_the_pictures_can_be_used(monkeypatch):
    asked = _rawg_requests(monkeypatch, MANY)
    import scraper.scrape_rawg as mod
    monkeypatch.setattr(mod, 'per_game_screenshots_fit', lambda data, game_id: True)
    details = scrape_rawg.get_game_details(7, db_game_id=5)
    assert 'games/7/screenshots' in asked and details['screenshot_urls']
    asked.clear()
    assert scrape_rawg.get_game_details(7)['screenshot_urls']  # no game named: as before
