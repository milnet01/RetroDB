"""PASS-59-363: viewers cannot use what only editors and admins should."""

import pytest

from tests.conftest import ADMIN_STUB_USER

VIEWER = dict(ADMIN_STUB_USER, role='viewer')


def test_viewer_emulator_list_hides_paths_and_arguments(admin_test_client, monkeypatch):
    """A07#12: server paths and command-line templates went to viewers."""
    import routes.emulators as emu_mod
    row = {'id': 1, 'name': 'RetroArch', 'is_player': 0,
           'binary_path_override': '/opt/secret/retroarch',
           'args_template': '-L {core} {rom}', 'extra_args': '--verbose'}
    monkeypatch.setattr(emu_mod, 'query', lambda *a, **k: [row])
    client, _csrf = admin_test_client(user=VIEWER)
    emus = client.get('/api/emulators').get_json()['emulators']
    assert emus and emus[0]['name'] == 'RetroArch'
    for key in ('binary_path_override', 'args_template', 'extra_args'):
        assert key not in emus[0]

    client, _csrf = admin_test_client()
    assert client.get('/api/emulators').get_json()['emulators'][0]['args_template']


@pytest.mark.parametrize('path, body', [
    ('/api/wishlist/1/scrape', None),
    ('/api/wishlist/scrape-all', None),
    ('/api/wishlist', {'title': 'Some Game', 'scrape': True}),
])
def test_viewer_cannot_start_wishlist_scrapes(admin_test_client, monkeypatch, path, body):
    """A13#1: wishlist scrapes spend scraper quota; viewers lack 'scrape'."""
    from services import wishlist_scraper
    started = []
    monkeypatch.setattr(wishlist_scraper, 'scrape_wishlist_item_async',
                        lambda *a, **k: started.append(a))
    client, csrf = admin_test_client(user=VIEWER)
    resp = client.post(path, json=body if body is not None else {},
                       headers={'X-CSRF-Token': csrf})
    assert resp.status_code == 403, resp.get_json()
    assert started == []


def test_viewer_cannot_fan_out_scraper_searches(admin_test_client, monkeypatch):
    """A11#8: the game page's search spends every scraper's allowance."""
    import routes.games_search as gs
    calls = []
    monkeypatch.setattr(gs, 'search_games', lambda *a, **k: calls.append(a) or [])
    client, _csrf = admin_test_client(user=VIEWER)
    assert client.get('/api/games/search?title=Zelda&system=SNES').status_code == 403
    assert calls == []


def test_hltb_search_caps_the_alternate_titles(monkeypatch):
    """A16#15: an uncapped list let one request burn the HLTB budget."""
    from scraper import playtime_sources
    from services.hltb_service import lookup_service
    seen = {}

    def fake_lookup(q, folder, year=None, alternate_titles=None, raise_unavailable=False,
                    igdb_id=None, platform_name=None):
        seen['alts'] = alternate_titles
        return None
    monkeypatch.setattr(playtime_sources, 'lookup_playtime', fake_lookup)
    try:
        lookup_service.search('Zelda', 'snes',
                              alternate_titles=[f'title {i}' * 50 for i in range(500)])
    except Exception:
        pass
    assert seen['alts'] is not None
    assert len(seen['alts']) <= 10
    assert all(len(t) <= 200 for t in seen['alts'])
