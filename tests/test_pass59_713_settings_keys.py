"""PASS-59-713: the Settings page shows the keys the app really uses.

It merged config.py and the saved file its own way, so a key saved empty hid a
config.py key every scrape still used."""
from flask import template_rendered

import config
import settings_manager


def test_an_empty_saved_key_shows_the_config_key(admin_test_client, monkeypatch):
    import app
    import scraper.scraper_manager as manager
    monkeypatch.setattr(config, 'RAWG_API_KEY', 'config-rawg-key-9876', raising=False)
    saved = lambda: {'api_keys': {'rawg': ''}}
    monkeypatch.setattr(manager, 'load_scraper_settings', saved)
    monkeypatch.setattr('routes.scraper.load_scraper_settings', saved)
    client, _csrf = admin_test_client(
        settings={**settings_manager.DEFAULT_SETTINGS, 'setup_completed': True})
    seen = []

    def record(_sender, template, context, **_extra):
        seen.append(context)

    with template_rendered.connected_to(record, app.app):
        assert client.get('/settings').status_code == 200
    shown = next(c['scraper_settings'] for c in seen if 'scraper_settings' in c)
    assert shown['api_keys']['rawg'].endswith('9876')
