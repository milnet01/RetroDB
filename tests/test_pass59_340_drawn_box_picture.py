"""PASS-59-340: a game no source has a 3D box picture for gets one drawn from its box."""
import os

import numpy as np
import pytest
from PIL import Image

import config
from services.box3d import build, cut3d, picture
from services.box3d.cases import CASE_TYPES
from services.database import execute, query
from tests.test_box_auto import _picture, images, make_game  # noqa: F401
from tests.test_pass59_205_esde_merge import (  # noqa: F401
    FATAL_RUN, _file, _scrape, later_source, library)

MINE = '1_retrodb3d_abcdef12.webp'


def _stored(gid):
    return query("SELECT boxart_3d FROM games WHERE id = ?", (gid,), one=True)['boxart_3d']


def _drawings(images):  # noqa: F811
    folder = images / 'boxart_3d'
    return sorted(os.listdir(folder)) if folder.exists() else []


def test_the_drawing_reads_back_as_the_box_it_was_drawn_from(tmp_path):
    """cut3d is measured on ScreenScraper's pictures: it must find the same
    fold, front and spine in ours."""
    case = CASE_TYPES['PS2 DVD Case']
    front = Image.fromarray(np.random.default_rng(1).integers(
        0, 255, (12, 8, 3), dtype=np.uint8)).resize((710, 1000), Image.Resampling.BICUBIC)
    drawn = picture.draw(front, Image.new('RGB', (74, 1000), (200, 20, 20)),
                         case.width, case.height, case.depth)
    path = tmp_path / 'drawn.webp'
    drawn.save(path)
    assert drawn.height == 1080 and drawn.getpixel((0, 0))[3] == 0
    cut_front, cut_spine = cut3d.cut_faces(str(path), case, 1000)
    assert cut3d.same_art(cut_front, front) > 0.9
    red, green, _blue = np.asarray(cut_spine).reshape(-1, 3).mean(axis=0)
    assert red > 150 and green < 60


def test_a_built_box_gives_a_picture_with_its_small_copies(make_game, images):  # noqa: F811
    gid = make_game()
    build.build_for_game(gid)
    name = _stored(gid)
    assert build.is_own_picture(name)
    stem = name[:-len('.webp')]
    assert _drawings(images) == [f'{stem}-md.webp', f'{stem}-sm.webp', name]
    before = os.stat(images / 'boxart_3d' / name).st_mtime_ns
    assert build.build_for_game(gid) == 'unchanged'  # its own drawing is not an input
    assert os.stat(images / 'boxart_3d' / name).st_mtime_ns == before


def test_a_changed_box_is_drawn_again_and_the_old_picture_goes(make_game, images):  # noqa: F811
    gid = make_game()
    build.build_for_game(gid)
    first = _stored(gid)
    cover = _picture(images / 'boxart' / f'{gid}_new.webp', 1350, 1900, (200, 30, 30))
    execute("UPDATE games SET boxart = ? WHERE id = ?", (cover, gid))
    assert build.build_for_game(gid) == 'built'
    assert _stored(gid) != first and first not in _drawings(images)


def test_a_real_picture_is_never_replaced(make_game, images):  # noqa: F811
    gid = make_game()
    real = _picture(images / 'boxart_3d' / f'{gid}_ss_boxart3d.webp', 550, 1080)
    execute("UPDATE games SET boxart_3d = ? WHERE id = ?", (real, gid))
    build.build_for_game(gid)
    assert _stored(gid) == real and _drawings(images) == [real]


@pytest.mark.parametrize('force', [False, True])
def test_a_scrape_replaces_the_drawing_when_a_source_has_a_real_one(
        library, later_source, monkeypatch, force):  # noqa: F811
    monkeypatch.setattr(config, 'IMAGE_PATH', library.images)
    monkeypatch.setattr(build, 'build_for_game', lambda _gid: 'unchanged')
    library.gamelist(FATAL_RUN)
    _file(library.image('boxart_3d', MINE))
    library.add_game(boxart_3d=MINE)
    _scrape('esde', './Fatal Run (USA).zip', force=force)
    assert library.row()['boxart_3d'] == MINE  # nothing found: the drawing stays
    _file(os.path.join(library.esde, 'downloaded_media', 'atari2600', '3dboxes',
                       'Fatal Run (USA).png'))
    _scrape('esde', './Fatal Run (USA).zip', force=force)
    assert library.row()['boxart_3d'] != MINE
    assert not os.path.exists(library.image('boxart_3d', MINE))
