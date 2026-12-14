"""Contracts for the cached `scraper_settings.json` reader (Pass 57.5).

Pass 57.5 routed the request-path readers of `scraper_settings.json` through
`scraper_manager.load_scraper_settings()` instead of a fresh `open()` per
request. The 30-second TTL cache those readers now sit behind brings two
hazards that did not exist while every reader re-parsed the file, and both are
silent — nothing fails loudly, the wrong value simply gets used:

  * **Cache aliasing.** The GET handler mutates what it is handed: it masks
    `api_keys` down to `***<last4>` before returning them. Handing out the
    cached dict itself would replace every real key with its display mask for
    the rest of the TTL — the scrapers would then authenticate with `***`.
  * **Post-save staleness.** A save writes the file but the cache would keep
    answering from the pre-save snapshot for up to 30 s, so the Scraper Config
    page could report the value the user just overwrote.

The third test pins the file path itself: the writers anchor to
`config.BASE_DIR` and the loader used to derive its own repo-root path, which
agree from a source checkout and diverge inside a PyInstaller bundle.
"""
import json

import pytest

import config
import scraper.scraper_manager as sm


@pytest.fixture
def settings_file(tmp_path, monkeypatch):
    """Point the loader at a throwaway settings file with a clean cache.

    `SCRAPER_SETTINGS_FILE` is a module constant with no env override, so it is
    monkeypatched directly (the pattern tests/test_settings_bind_config.py uses
    for the sibling store). The cache is cleared on both sides of the test so
    neither a previously-cached real settings file leaks in nor this file's
    contents leak out.
    """
    path = tmp_path / 'scraper_settings.json'
    path.write_text(json.dumps({
        'priority': ['igdb', 'tgdb', 'mobygames'],
        'enabled': {'igdb': True, 'tgdb': False},
        'api_keys': {'tgdb': 'REAL-KEY-1234'},
    }))
    monkeypatch.setattr(sm, 'SCRAPER_SETTINGS_FILE', str(path))
    sm.invalidate_scraper_settings_cache()
    yield path
    sm.invalidate_scraper_settings_cache()


class TestReturnsACopy:
    """A caller mutating the result must not reach the shared cache."""

    def test_mutating_the_result_does_not_affect_the_next_read(self, settings_file):
        first = sm.load_scraper_settings()
        assert first['api_keys']['tgdb'] == 'REAL-KEY-1234'

        # Exactly what routes/scraper.py::api_get_scraper_settings does.
        first['api_keys']['tgdb'] = '***1234'
        first['priority'].append('screenscraper')
        first['enabled']['igdb'] = False

        second = sm.load_scraper_settings()
        assert second['api_keys']['tgdb'] == 'REAL-KEY-1234'
        assert second['priority'] == ['igdb', 'tgdb', 'mobygames']
        assert second['enabled']['igdb'] is True

    def test_nested_containers_are_copied_not_shared(self, settings_file):
        """A shallow copy would pass the test above for `priority` reassignment
        but still share the nested `api_keys` dict — assert identity directly so
        a regression to `dict(...)` is caught rather than passing by luck."""
        first = sm.load_scraper_settings()
        second = sm.load_scraper_settings()
        assert first is not second
        assert first['api_keys'] is not second['api_keys']
        assert first['enabled'] is not second['enabled']
        assert first['priority'] is not second['priority']


class TestInvalidation:
    """A write must be visible to the next read, not 30 seconds later."""

    def test_cached_read_does_not_see_a_file_change(self, settings_file):
        """The TTL is real — this is the behaviour invalidation exists to fix,
        asserted so the next test is not vacuously true."""
        assert sm.load_scraper_settings()['priority'] == ['igdb', 'tgdb', 'mobygames']
        settings_file.write_text(json.dumps({'priority': ['rawg', 'mobygames']}))
        assert sm.load_scraper_settings()['priority'] == ['igdb', 'tgdb', 'mobygames']

    def test_invalidate_forces_a_reread(self, settings_file):
        assert sm.load_scraper_settings()['priority'] == ['igdb', 'tgdb', 'mobygames']
        settings_file.write_text(json.dumps({'priority': ['rawg', 'mobygames']}))
        sm.invalidate_scraper_settings_cache()
        assert sm.load_scraper_settings()['priority'] == ['rawg', 'mobygames']

    def test_saving_settings_shows_the_new_order_at_once(
            self, settings_file, admin_test_client, monkeypatch):
        """The settings route writes the file and the very next read sees it,
        not the snapshot cached before the save."""
        import routes.scraper as routes_scraper
        monkeypatch.setattr(routes_scraper, 'SCRAPER_SETTINGS_FILE', str(settings_file))
        client, csrf = admin_test_client()
        assert sm.load_scraper_settings()['priority'] == ['igdb', 'tgdb', 'mobygames']
        reply = client.post('/api/scraper-settings', headers={'X-CSRF-Token': csrf},
                            json={'priority': ['rawg', 'igdb', 'mobygames']})
        assert reply.status_code == 200, reply.get_json()
        assert sm.load_scraper_settings()['priority'] == ['rawg', 'igdb', 'mobygames']

    def test_saving_api_keys_shows_the_new_key_at_once(
            self, settings_file, admin_test_client, monkeypatch):
        """The API-keys route does the same: no stale key for the cache's TTL."""
        import routes.scraper as routes_scraper
        monkeypatch.setattr(routes_scraper, 'SCRAPER_SETTINGS_FILE', str(settings_file))
        client, csrf = admin_test_client()
        assert sm.load_scraper_settings()['api_keys']['tgdb'] == 'REAL-KEY-1234'
        reply = client.post('/api/scraper-api-keys', headers={'X-CSRF-Token': csrf},
                            json={'tgdb': 'NEW-KEY-5678'})
        assert reply.status_code == 200, reply.get_json()
        assert sm.load_scraper_settings()['api_keys']['tgdb'] == 'NEW-KEY-5678'


class TestOlderSavedOrder:
    def test_a_list_saved_before_mobygames_asks_it_last(self, settings_file):
        """PASS-59-183 §14: a saved order without MobyGames gets it at the end."""
        settings_file.write_text(json.dumps({'priority': ['igdb', 'tgdb']}))
        sm.invalidate_scraper_settings_cache()
        assert sm.load_scraper_settings()['priority'] == ['igdb', 'tgdb', 'mobygames']


class TestPathAgreement:
    """Loader and writers must resolve to the same file in every build shape."""

    def test_loader_and_route_agree_on_the_settings_path(self):
        import routes.scraper as routes_scraper

        assert sm.SCRAPER_SETTINGS_FILE == routes_scraper.SCRAPER_SETTINGS_FILE

    def test_path_follows_config(self):
        """Every reader takes config's path — anchored to BASE_DIR, which in a
        frozen bundle sits next to the launcher rather than under _internal/
        where this module's __file__ is. config's default is pinned in
        test_pass46_frozen_paths; under pytest it is a temp file (PASS-59-239)."""
        from scraper import scrape_ai

        assert sm.SCRAPER_SETTINGS_FILE == config.SCRAPER_SETTINGS_FILE
        assert scrape_ai.SCRAPER_SETTINGS_FILE == config.SCRAPER_SETTINGS_FILE
