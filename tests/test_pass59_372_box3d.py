"""PASS-59-372: a 3D box build never writes over an imported box.

A15#7 an import with a lost face file is left for the user to fix.
A15#9 an import saved while the faces are drawn wins over the build.
"""
import json
import os

from services import box_faces
from services.box3d import build
from services.database import query
from tests.test_box_auto import _files, _import, _record, images, make_game  # noqa: F401


def test_a15_7_an_import_with_a_lost_face_is_not_rebuilt(make_game, images):  # noqa: F811
    gid = make_game()
    _import(gid)
    before = _record(gid)
    os.remove(images / 'box_faces' / before['faces']['spine'])
    assert build.build_for_game(gid) == 'imported'
    assert _record(gid) == before
    assert _files(images) == [before['faces']['front']]


def test_a15_9_an_import_saved_during_the_build_wins(make_game, images, monkeypatch):  # noqa: F811
    import services.atomic_io as atomic_io
    gid = make_game()
    real = atomic_io.atomic_write_bytes
    state = {'imported': None}

    def write(path, data, **kwargs):
        # The editor's import lands between the build's re-read and its write.
        if state['imported'] is None:
            state['imported'] = False
            _import(gid)
            state['imported'] = _record(gid)
        return real(path, data, **kwargs)
    monkeypatch.setattr(atomic_io, 'atomic_write_bytes', write)
    assert build.build_for_game(gid) == 'imported'
    record = _record(gid)
    assert record == state['imported'] and 'source' not in record
    assert _files(images) == sorted(f for f in record['faces'].values() if f)
    assert box_faces.faces_for(query("SELECT box_faces, rom_path FROM games WHERE id = ?",
                                     (gid,), one=True)) is not None


def test_a15_9_an_import_with_no_expected_value_still_replaces(make_game, images):  # noqa: F811
    gid = make_game()
    assert build.build_for_game(gid) == 'built'
    _import(gid)
    assert 'source' not in json.loads(query("SELECT box_faces FROM games WHERE id = ?",
                                            (gid,), one=True)['box_faces'])
