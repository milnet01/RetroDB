"""PASS-59-840 — a playlist that names a track is never broken."""
import pytest

from tests.test_pass59_237_disc_files import _cue, dup_scan  # noqa: F401
from tests.test_pass59_rom_tools import rom_client  # noqa: F401
from tests._versions_util import vdb  # noqa: F401


def _delete(post, task_id, path):
    resp = post('/api/rom-tools/duplicate-finder/delete',
                {'task_id': task_id, 'files': [str(path)]})
    return resp.get_json()['results']


def _put(path, data=b'same'):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path

from scraper import rom_tools


def test_chd_delete_repoints_playlist_lines_naming_tracks(tmp_path):
    cue = _cue(tmp_path / 'Disc 1.cue', 'Disc 1.bin', 'Disc 1 (Track 2).bin')
    m3u = tmp_path / 'Game.m3u'
    m3u.write_bytes(b'Disc 1.cue\r\nDisc 1.bin\r\nDisc 1 (Track 2).bin\r\nDisc 2.chd\r\n')
    (tmp_path / 'Disc 1.chd').write_bytes(b'chd')
    rom_tools._delete_converted_source(cue, tmp_path / 'Disc 1.chd')
    assert m3u.read_bytes() == b'Disc 1.chd\r\nDisc 2.chd\r\n'


def test_duplicate_delete_keeps_a_disc_whose_track_a_playlist_names(dup_scan):
    post, roms, run = dup_scan
    for folder in ('a', 'b'):
        (roms / folder).mkdir()
        _cue(roms / folder / 'Game.cue', 'Game.bin')
    (roms / 'a' / 'Game.m3u').write_text('Game.bin\n')
    task_id, groups = run('hash')
    assert len(groups) == 1
    results = _delete(post, task_id, roms / 'a' / 'Game.cue')
    assert results['deleted'] == 0, results
    assert (roms / 'a' / 'Game.bin').exists()
