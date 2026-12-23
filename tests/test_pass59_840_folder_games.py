"""PASS-59-840 — the duplicate scan leaves folder games whole."""
import time

import pytest

import routes.tools as tools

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


@pytest.mark.parametrize('method', ['hash', 'name'])
def test_duplicate_scan_never_enters_a_ps3_folder_game(dup_scan, method):
    _post, roms, run = dup_scan
    for game in ('A.PS3', 'B.ps3'):
        _put(roms / 'ps3' / game / 'PS3_GAME' / 'USRDIR' / 'EBOOT.BIN')
    assert run(method)[1] == []


def test_duplicate_scan_started_inside_a_folder_game_finds_nothing(dup_scan):
    post, roms, _run = dup_scan
    inner = roms / 'ps3' / 'A.PS3' / 'PS3_GAME'
    for name in ('x', 'y'):
        _put(inner / name / 'data.bin')
    task_id = post('/api/rom-tools/duplicate-finder/scan',
                   {'path': str(inner), 'method': 'hash'}).get_json()['task_id']
    task = tools._rom_tool_tasks[task_id]
    for _ in range(200):
        if task['status'] != 'running':
            break
        time.sleep(0.02)
    assert task['results']['groups'] == []
