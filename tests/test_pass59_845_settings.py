"""PASS-59-845: settings read as defaults are never saved over the user's file."""
import json

import settings_manager


def test_another_readers_success_does_not_let_defaults_be_saved(tmp_path, monkeypatch):
    path = tmp_path / 'settings.json'
    path.write_text('{not json', encoding='utf-8')
    monkeypatch.setattr(settings_manager, 'SETTINGS_FILE', str(path))
    settings_manager._invalidate_cache()
    try:
        writers = settings_manager.load_settings()      # fails: defaults
        path.write_text(json.dumps({'server_port': 5123}), encoding='utf-8')
        settings_manager._invalidate_cache()
        settings_manager.load_settings()                # another reader succeeds
        assert settings_manager.save_settings(writers) is False
        assert json.loads(path.read_text(encoding='utf-8')) == {'server_port': 5123}
    finally:
        settings_manager._invalidate_cache()
