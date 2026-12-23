"""PASS-59-840 — CHD conversion never takes a file a sheet names."""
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


def test_chd_conversion_keeps_an_iso_a_cue_names(tmp_path, monkeypatch):
    def chdman(cmd, **_kw):
        open(cmd[cmd.index('-o') + 1], 'wb').write(b'chd')
        return type('P', (), {'returncode': 0, 'stderr': ''})()
    monkeypatch.setattr(rom_tools.subprocess, 'run', chdman)
    _cue(tmp_path / 'Game.cue', 'Game.iso')
    result = rom_tools.convert_one_to_chd(
        str(tmp_path / 'Game.iso'), 'chdman', do_verify=True, delete_original=True)
    assert result['status'] == 'skipped', result
    assert (tmp_path / 'Game.iso').exists()


def test_converted_source_delete_refuses_a_track(tmp_path):
    _cue(tmp_path / 'Game.cue', 'Game.iso')
    with pytest.raises(OSError):
        rom_tools._delete_converted_source(tmp_path / 'Game.iso', tmp_path / 'Game.chd')
    assert (tmp_path / 'Game.iso').exists()


def test_chd_scan_lists_a_track_as_skipped(rom_client):  # noqa: F811
    post, roms = rom_client
    _cue(roms / 'Game.cue', 'Game.iso')
    body = post('/api/rom-tools/chd-converter/scan', {'path': str(roms)}).get_json()
    assert [f['name'] for f in body['files']] == ['Game.cue'], body
    assert [f['name'] for f in body['skipped']] == ['Game.iso']
