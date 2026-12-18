"""PASS-59-523: the retired "system" log category is gone from the settings.

A settings.json written by an older version may still hold logging.system; it
must load, and save back without the key, without an error.
"""

import json

import pytest

import settings_manager
from services.settings_validators import validate_settings_value


@pytest.fixture
def settings_file(tmp_path, monkeypatch):
    path = tmp_path / 'settings.json'
    monkeypatch.setattr(settings_manager, 'SETTINGS_FILE', str(path))
    settings_manager._invalidate_cache()
    yield path
    settings_manager._invalidate_cache()


def test_defaults_have_no_system_category():
    assert 'system' not in settings_manager.DEFAULT_SETTINGS['logging']


def test_old_file_holding_system_loads_and_saves_without_it(settings_file):
    settings_file.write_text(json.dumps({'logging': {
        'scraping': {'info': False, 'warning': True, 'error': True},
        'system': {'info': True, 'warning': True, 'error': True}}}))
    loaded = settings_manager.load_settings()
    assert 'system' not in loaded['logging']
    assert loaded['logging']['scraping']['info'] is False  # a real choice survives
    assert settings_manager.save_settings(loaded)
    assert 'system' not in json.loads(settings_file.read_text())['logging']


def test_validator_accepts_and_drops_the_retired_category():
    ok, reason, cleaned = validate_settings_value('logging', {
        'scraping': {'info': True}, 'system': {'info': True}})
    assert ok, reason
    assert cleaned == {'scraping': {'info': True}}


def test_rawg_key_reads_either_name_current_one_first():
    from scraper.scraper_manager import rawg_key_from
    assert rawg_key_from({'rawg': 'new', 'rawg_api_key': 'old'}) == 'new'
    assert rawg_key_from({'rawg_api_key': 'old'}) == 'old'
    assert rawg_key_from({}) == ''


def test_validator_categories_follow_the_defaults():
    from services import settings_validators as sv
    assert sv._ALLOWED_LOG_CATEGORIES == set(settings_manager.DEFAULT_SETTINGS['logging'])
    ok, _, _ = validate_settings_value('logging', {'bogus': {'info': True}})
    assert not ok
