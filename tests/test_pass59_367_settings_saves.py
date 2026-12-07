"""PASS-59-367: saving settings never wipes other saved settings.

Findings from the 2026-12-07 review: A14#2 (with L09-C05), A14#3, A04#4, A10#17.
"""
import json
import os

import pytest

import config
from routes import scraper as scraper_routes
from routes.scraper import invalidate_scraper_settings_cache


@pytest.fixture
def stored_keys():
    """The suite's own scraper settings file, put back afterwards."""
    path = scraper_routes.SCRAPER_SETTINGS_FILE
    before = open(path).read() if os.path.exists(path) else None
    with open(path, 'w') as f:
        json.dump({'priority': ['esde'], 'enabled': {'esde': True},
                   'api_keys': {'rawg': 'REAL-RAWG-KEY', 'removebg_api_key': 'RB-SECRET-9876'}}, f)
    invalidate_scraper_settings_cache()
    yield path
    if before is None:
        os.remove(path)
    else:
        with open(path, 'w') as f:
            f.write(before)
    invalidate_scraper_settings_cache()


def _keys(path):
    return json.load(open(path))['api_keys']


def test_saving_api_keys_keeps_a_key_the_form_does_not_post(stored_keys, admin_test_client):
    client, csrf = admin_test_client()
    reply = client.post('/api/scraper-api-keys', json={'rawg': 'NEW-RAWG-KEY'},
                        headers={'X-CSRF-Token': csrf}).get_json()
    assert reply['success'], reply
    keys = _keys(stored_keys)
    assert keys['rawg'] == 'NEW-RAWG-KEY'
    assert keys['removebg_api_key'] == 'RB-SECRET-9876'


def test_removebg_key_is_masked_when_read_back():
    masked = scraper_routes.mask_api_keys_for_response({'removebg_api_key': 'RB-SECRET-9876'})
    assert masked['removebg_api_key'] == '***9876'


def test_scraper_settings_save_never_writes_posted_keys(stored_keys, admin_test_client):
    client, csrf = admin_test_client()
    body = {'priority': ['esde'], 'enabled': {'esde': True},
            'api_keys': {'rawg': '***-KEY', 'removebg_api_key': ''}}
    reply = client.post('/api/scraper-settings', json=body,
                        headers={'X-CSRF-Token': csrf}).get_json()
    assert reply['success'], reply
    keys = _keys(stored_keys)
    assert keys['rawg'] == 'REAL-RAWG-KEY'
    assert keys['removebg_api_key'] == 'RB-SECRET-9876'


def test_shared_steam_credentials_read_the_configured_file(tmp_path, monkeypatch):
    from services.jobs import platform_sync
    path = tmp_path / 'scraper.json'
    path.write_text(json.dumps({'api_keys': {'steam_api_key': 'K', 'steam_id': '7'}}))
    monkeypatch.setattr(config, 'SCRAPER_SETTINGS_FILE', str(path))
    assert platform_sync._shared_steam_credentials() == ('K', '7')


def test_a_corrupt_rom_tools_file_is_not_saved_over(tmp_path, monkeypatch, admin_test_client):
    from routes import tools
    path = tmp_path / 'rom_tools_config.json'
    path.write_text('{"chd_delete_originals": tru')     # cut off mid-write
    monkeypatch.setattr(tools, '_rom_tools_config_path', lambda: str(path))
    client, csrf = admin_test_client()
    reply = client.post('/api/rom-tools/settings', json={'recursive_scan': False},
                        headers={'X-CSRF-Token': csrf})
    assert reply.status_code == 409
    assert path.read_text() == '{"chd_delete_originals": tru'
