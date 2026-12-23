# PASS-59-620: one list of media folders, one path rule for stored pictures,
# and box scans written through atomic_io.
import os

import numpy as np
import pytest
from PIL import Image

import config
from services import box_faces, box_scans, media_cleanup
from services.box3d import build

_FOLDERS = {'boxart': 'boxart', 'boxart_3d': 'boxart_3d', 'screenshots': 'screenshots',
            'fanart': 'fanart', 'game_logo': 'game_logos', 'boxart_back': 'boxart_back',
            'manual': 'manuals'}


@pytest.fixture
def media(tmp_path, monkeypatch):
    monkeypatch.setattr(config, 'IMAGE_PATH', str(tmp_path / 'images'))
    monkeypatch.setattr(config, 'STATIC_PATH', str(tmp_path))
    monkeypatch.setattr(config, 'VIDEO_PATH', str(tmp_path / 'videos'), raising=False)
    return tmp_path


def test_the_sweep_scans_exactly_these_folders(media):
    wanted = {f'images/{folder}': kind for kind, folder in _FOLDERS.items()}
    wanted.update({'videos': 'video', 'images/box_faces': 'box_faces',
                   'images/box_scans': 'box_scans', 'images/box_scans/thumbs': 'box_scans'})
    others = ('images/controllers', 'images/hardware', 'images/videos', 'manuals')
    for folder in (*wanted, *others):
        (media / folder).mkdir(parents=True, exist_ok=True)
        (media / folder / '999_x.png').write_bytes(b'x')
    orphans, _size = media_cleanup.find_orphaned_media([])
    found = {os.path.relpath(os.path.dirname(o['path']), media): o['type'] for o in orphans}
    assert found == wanted


def test_the_column_lists_follow_the_layout():
    fields = tuple(row[0] for row in media_cleanup._media_layout())
    assert media_cleanup._GAMES_MEDIA_COLUMNS == fields
    assert media_cleanup._WISHLIST_MEDIA_COLUMNS == tuple(
        f for f in fields if f not in media_cleanup._NOT_ON_WISHLIST)
    games = 'boxart, boxart_3d, screenshots, fanart, game_logo, boxart_back, video, manual'
    assert media_cleanup.GAMES_MEDIA_SQL == games
    assert media_cleanup.WISHLIST_MEDIA_SQL == 'boxart, boxart_3d, screenshots, fanart, video, manual'


def test_a_new_media_type_reaches_the_sweep_and_the_used_names(media, monkeypatch):
    real = media_cleanup._media_layout
    monkeypatch.setattr(media_cleanup, '_media_layout', lambda: real() + (
        ('spinart', str(media / 'images' / 'spinart'), 'images/', False),))
    (media / 'images' / 'spinart').mkdir(parents=True)
    (media / 'images' / 'spinart' / '999_x.png').write_bytes(b'x')
    orphans, _size = media_cleanup.find_orphaned_media([])
    assert [o['type'] for o in orphans] == ['spinart']
    assert media_cleanup._collect_referenced_files([{'spinart': 'a.png'}]) == {'a.png'}


_RESOLVERS = [
    ('box_scans', box_scans._scan_path),
    ('box_faces', box_faces._face_path),
    ('boxart', lambda name: build._file('boxart', name)),
]


@pytest.mark.parametrize('folder, resolve', _RESOLVERS, ids=[f for f, _ in _RESOLVERS])
def test_a_stored_name_cannot_leave_its_folder(media, folder, resolve):
    base = media / 'images' / folder
    base.mkdir(parents=True)
    (base / 'ok.webp').write_bytes(b'x')
    outside = media / 'images' / 'secret.webp'
    outside.write_bytes(b'x')
    os.symlink(outside, base / 'out.webp')
    os.symlink(base / 'ok.webp', base / 'in.webp')
    assert resolve('ok.webp') == os.path.realpath(base / 'ok.webp')
    for name in ('../secret.webp', str(outside), 'out.webp', 'in.webp', '', None):
        assert resolve(name) is None, name


def _scan(path):
    rgb = np.full((200, 200, 3), 255, dtype=np.uint8)
    y, x = np.ogrid[:200, :200]
    rgb[(y - 100) ** 2 + (x - 100) ** 2 <= 60 ** 2] = (20, 40, 160)
    Image.fromarray(rgb, 'RGB').save(path, 'WEBP', lossless=True)


def test_a_cut_out_scan_is_readable_and_leaves_no_temp_file(tmp_path):
    path = str(tmp_path / '1_media_1_a.webp')
    _scan(path)
    assert box_scans.cut_out(path) is True
    assert os.stat(path).st_mode & 0o777 == 0o644
    assert os.listdir(tmp_path) == ['1_media_1_a.webp']


def test_a_failed_cut_out_write_keeps_the_scan(tmp_path, monkeypatch):
    path = str(tmp_path / '1_media_1_a.webp')
    _scan(path)
    before = open(path, 'rb').read()

    def _fail(*_a, **_k):
        raise OSError('disk full')
    monkeypatch.setattr(box_scans, 'atomic_write_bytes', _fail)
    assert box_scans.cut_out(path) is False
    assert open(path, 'rb').read() == before
    assert os.listdir(tmp_path) == ['1_media_1_a.webp']
