# PASS-59-833: removing an entry that is a link keeps its target.

import os

import config


def test_removing_a_linked_picture_keeps_its_target(tmp_path, monkeypatch):
    monkeypatch.setattr(config, 'IMAGE_PATH', str(tmp_path / 'images'))
    boxart = tmp_path / 'images' / 'boxart'
    boxart.mkdir(parents=True)
    target = boxart / 'original.png'
    target.write_bytes(b'x')
    (boxart / 'linked.png').symlink_to(target)
    from services.game_media_service import remove_media_file
    remove_media_file('linked.png', 'boxart')
    assert target.exists()
    assert os.path.islink(boxart / 'linked.png')
