"""PASS-59-374: the test process never reaches the user's real emulator files,
logs, cheat store or player profile.

conftest pins HOME and the logs folder to throwaway dirs before anything is
imported, as it does the database, media and settings (see
test_media_path_isolation.py), and refuses a cheat-store or player-profile
path outside the temp root. These tests fail loudly if that ever regresses.
"""
import json
import os
import tempfile
from pathlib import Path

import pytest

import config

_ROOT = os.path.realpath(tempfile.gettempdir())


def _inside_temp(path):
    real = os.path.realpath(path)
    return os.path.commonpath([_ROOT, real]) == _ROOT


def test_home_is_a_throwaway_folder():
    # RetroArch's retroarch.cfg and core-options files sit under ~ (the
    # launch resolver merges pad defaults into them).
    assert _inside_temp(Path.home()), Path.home()
    assert _inside_temp(os.path.expanduser('~/.config/retroarch'))


def test_logs_folder_is_a_throwaway_folder():
    import log_manager
    assert _inside_temp(config.LOGS_DIR), config.LOGS_DIR
    assert _inside_temp(log_manager.LOGS_DIR), log_manager.LOGS_DIR


def test_a_category_log_opens_in_the_throwaway_folder():
    import log_manager
    handler = log_manager.CategoryFileHandler('scraping')
    try:
        assert _inside_temp(handler.file_handler.baseFilename)
    finally:
        handler.file_handler.close()


@pytest.mark.parametrize('module,func', [
    ('services.cheats', 'store_dir'),
    ('services.player', 'profile_dir'),
])
def test_the_real_data_folder_is_refused(module, func):
    """A test that forgets to move BASE_DIR fails instead of writing the
    user's real cheat packs or player profile."""
    import importlib
    mod = importlib.import_module(module)
    with pytest.raises(AssertionError, match='outside the temp root'):
        getattr(mod, func)()


@pytest.mark.parametrize('module,func', [
    ('services.cheats', 'store_dir'),
    ('services.player', 'profile_dir'),
])
def test_a_moved_base_dir_is_still_allowed(module, func, monkeypatch, tmp_path):
    import importlib
    mod = importlib.import_module(module)
    monkeypatch.setattr(config, 'BASE_DIR', str(tmp_path / 'base'))
    assert str(getattr(mod, func)()).startswith(str(tmp_path))


def test_api_status_reads_the_configured_scraper_settings(monkeypatch, tmp_path):
    """The dashboard's key check read <BASE_DIR>/data/scraper_settings.json
    directly, so tests read the user's real keys."""
    import app as app_module
    path = tmp_path / 'scraper_settings.json'
    path.write_text(json.dumps({'api_keys': {'rawg': 'k'}}), encoding='utf-8')
    monkeypatch.setattr(config, 'SCRAPER_SETTINGS_FILE', str(path))
    monkeypatch.setattr(config, 'BASE_DIR', str(tmp_path / 'elsewhere'))
    monkeypatch.setattr(config, 'RAWG_API_KEY', '', raising=False)
    assert app_module.get_api_status()['rawg'] is True
