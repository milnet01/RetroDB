"""PASS-59-810: app.py and the installers share one list of folders, and a file
sitting where a folder belongs does not stop start-up."""
import logging

import config
import installer_core


def test_image_folders_go_under_the_configured_image_path(tmp_path):
    base, images = tmp_path / 'base', tmp_path / 'pictures'
    installer_core.create_directories(str(base), str(images))
    assert (images / 'controllers').is_dir()
    assert (images / 'boxart').is_dir()
    assert not (base / 'static' / 'images').exists()
    assert (base / 'static' / 'videos').is_dir()
    assert (base / 'logs').is_dir()


def test_start_up_warns_and_goes_on_past_a_file_in_a_folders_place(
        tmp_path, monkeypatch, caplog):
    import app
    import log_manager
    (tmp_path / 'logs').write_text('a file where a folder belongs')
    monkeypatch.setattr(config, 'BASE_DIR', str(tmp_path))
    monkeypatch.setattr(config, 'IMAGE_PATH', str(tmp_path / 'pictures'))
    monkeypatch.setattr(log_manager, 'LOGS_DIR', str(tmp_path / 'logs'))
    with caplog.at_level(logging.WARNING):
        app._prepare_folders(log_to_files=True)
    assert 'Could not create folders' in caplog.text
    assert 'File logging is off' in caplog.text
    assert (tmp_path / 'pictures' / 'controllers').is_dir()
