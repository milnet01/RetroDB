"""PASS-59-397: 3D boxes keep your case choice, update with region and
survive bad box files (A15#2, #8, #10, #11, #13)."""
import io
import json

import numpy as np
import pytest
from PIL import Image

from services import box_faces
from services.box3d import build, cut3d
from services.database import execute
from tests.test_box_auto import _box_3d, _art, _built_case, _record, images, make_game  # noqa: F401


def _psx_with_pal_back(make_game):
    # A square jewel front, and a back scan the shape of a PAL card.
    return make_game(folder='psx', region='USA', front=(1200, 1180), back=(1580, 1180))


def test_a_pal_shaped_back_moves_an_unpicked_case_to_pal(make_game):
    gid = _psx_with_pal_back(make_game)
    assert build.build_for_game(gid) == 'built'
    assert _built_case(gid) == 'PS1 Jewel Case (PAL)'


def test_a_hand_picked_jewel_case_is_kept_whatever_the_back_scan(make_game):
    gid = _psx_with_pal_back(make_game)
    execute("UPDATE games SET box_case = 'PS1 Jewel Case (NTSC-U)' WHERE id = ?", (gid,))
    assert build.build_for_game(gid) == 'built'
    assert _built_case(gid) == 'PS1 Jewel Case (NTSC-U)'


def test_a_new_region_updates_a_gamecube_box(make_game):
    gid = make_game(folder='gc', region='USA')
    assert build.build_for_game(gid) == 'built'
    assert build.build_for_game(gid) == 'unchanged'
    execute("UPDATE games SET region = 'Europe' WHERE id = ?", (gid,))
    assert build.build_for_game(gid) == 'built'
    assert _record(gid)['region'] == 'PAL'


def test_a_box_recorded_without_a_region_is_not_rebuilt(make_game):
    gid = make_game(folder='gc', region='USA')
    assert build.build_for_game(gid) == 'built'
    record = _record(gid)
    del record['region']
    execute("UPDATE games SET box_faces = ? WHERE id = ?", (json.dumps(record), gid))
    assert build.build_for_game(gid) == 'unchanged'


def test_a_full_wrap_is_always_split(tmp_path, monkeypatch):
    path = tmp_path / 'wrap.webp'
    Image.new('RGB', (900, 600), (10, 20, 30)).save(path, 'WEBP')
    seen = {}

    class Stop(Exception):
        pass

    def fake(*_a, **kw):
        seen.update(kw)
        raise Stop
    monkeypatch.setattr('services.box3d.faces.build_box_model', fake)
    found = {face: None for face in ('front', 'back', 'spine', 'edge', 'top', 'bottom', 'box3d')}
    found['full'] = str(path)
    with pytest.raises(Stop):
        build._faces(build.case_for_game('saturn', 'PAL'), {'title': 'T', 'disc_serial': ''},
                     found, 'Saturn')
    assert seen['full_cover'] is True


def test_a_large_3d_picture_is_cut_at_a_bounded_size(tmp_path, monkeypatch):
    path = tmp_path / 'box.png'
    _box_3d(path, _art(1))
    with Image.open(path) as im:
        im.resize((im.width * 4, im.height * 4), Image.Resampling.NEAREST).save(path, 'PNG')
    rows = []
    real = np.asarray

    def spy(a, *args, **kw):
        out = real(a, *args, **kw)
        rows.append(out.shape[0] if out.ndim else 0)
        return out
    monkeypatch.setattr(cut3d.np, 'asarray', spy)
    cut = cut3d.cut_faces(str(path), build.case_for_game('saturn', 'PAL'), 200)
    monkeypatch.undo()
    assert cut is not None and cut[0].height <= 200
    assert max(rows) < 3 * 200      # not the picture's 2,480 rows


def test_a_deeply_nested_box_file_is_refused_cleanly():
    raw = (b'[' * 30000) + (b']' * 30000)
    with pytest.raises(box_faces.BoxImportError):
        box_faces._parse_box_file(raw)


def test_a_huge_number_in_the_shape_drops_the_shape():
    case = {'width_mm': 135, 'height_mm': 190, 'depth_mm': 14}
    shape = {key: 1 for key in box_faces.SHAPE_REQUIRED}
    shape[next(iter(box_faces.SHAPE_REQUIRED))] = 10 ** 400
    assert box_faces._shape({'shape': shape}, case) is None


def test_a_face_that_cannot_be_encoded_is_refused_cleanly(monkeypatch):
    buf = io.BytesIO()
    Image.new('RGB', (40, 60), (1, 2, 3)).save(buf, 'PNG')

    def broken(_im):
        raise OSError('encoder error -2')
    monkeypatch.setattr(box_faces, 'to_webp', broken)
    with pytest.raises(box_faces.BoxImportError):
        box_faces._encode_faces({'front': buf.getvalue()}, {'edge': '#000000'})
