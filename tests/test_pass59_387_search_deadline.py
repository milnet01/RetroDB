"""PASS-59-387: the editor's online search answers after its time limit and
names the sources that had not answered (user, 2026-12-08). Without a limit
the search still waits for every source, as the scrape jobs need."""
import time

from scraper import scraper_manager as sm
from tests.test_scraper_parallel import CANONICAL_SOURCES, stub_sources  # noqa: F401


def test_a_slow_source_is_named_not_waited_for(stub_sources):
    stub_sources['delays']['igdb'] = 2.0
    late = []
    started = time.monotonic()
    results = sm.ScraperManager().search_games(
        'Zelda', system_name='SNES', system_folder='snes', deadline=0.5, late=late)
    elapsed = time.monotonic() - started

    assert elapsed < 1.5
    assert late == ['igdb']
    assert [r['source'] for r in results] == [s for s in CANONICAL_SOURCES if s != 'igdb']


def test_without_a_limit_every_source_is_waited_for(stub_sources):
    stub_sources['delays']['igdb'] = 0.6
    late = []
    results = sm.ScraperManager().search_games(
        'Zelda', system_name='SNES', system_folder='snes', late=late)

    assert late == []
    assert [r['source'] for r in results] == CANONICAL_SOURCES


def test_the_route_reports_late_sources(admin_test_client, monkeypatch):
    import routes.games_search as gs
    seen = {}

    def fake_search(title, system, system_folder=None, limit=10, deadline=None, late=None, **kw):
        seen['deadline'] = deadline
        late.append('mobygames')
        return []
    monkeypatch.setattr(gs, 'search_games', fake_search)
    client, _csrf = admin_test_client()
    body = client.get('/api/games/search?title=Zelda&system=SNES&folder=snes').get_json()

    assert body['late'] == ['mobygames']
    assert seen['deadline'] == gs.SEARCH_DEADLINE_S
