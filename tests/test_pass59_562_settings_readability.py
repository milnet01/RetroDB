"""PASS-59-562: the one backups folder and the one size formatter."""

import os

import config
from services.database import backups_dir


def test_backups_dir_sits_next_to_the_database():
    assert backups_dir() == os.path.join(os.path.dirname(config.DB_PATH), 'backups')


def test_settings_routes_use_the_shared_helpers():
    from routes import settings
    from services import formatters
    assert settings.format_size is formatters.format_size
    assert settings.backups_dir is backups_dir


def test_updater_backup_goes_in_the_backups_dir():
    from services import updater
    assert os.path.dirname(updater._backup_path('9.9.9')) == backups_dir()
