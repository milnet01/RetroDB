"""PASS-59-766: a CHD turns back into its disc files, and nothing is lost."""
import os
import shutil
import subprocess
import time
from types import SimpleNamespace

import pytest

from scraper import chd_extract
from tests.test_pass59_119_rom_tools import _inline_threads, rom_client  # noqa: F401

CD, GD, DVD = 'CHT2', 'CHGD', 'DVD '


@pytest.fixture
def chdman(monkeypatch):
    """A stand-in chdman: `label` is what info prints, `fail` its error."""
    state = SimpleNamespace(label=CD, fail='', size='4,896,000', calls=[])

    def run(cmd, **_kwargs):
        state.calls.append(cmd)
        if cmd[1] == 'info':
            return SimpleNamespace(returncode=0, stderr='', stdout=(
                f"Logical size: {state.size} bytes\nMetadata:     Tag='{state.label}'  Index=0\n"))
        out = cmd[cmd.index('-o') + 1]
        with open(out, 'w') as f:
            f.write('sheet')
        if '-ob' in cmd:
            with open(cmd[cmd.index('-ob') + 1], 'w') as f:
                f.write('track')
        elif out.endswith('.gdi'):
            with open(out[:-4] + '01.bin', 'w') as f:
                f.write('track')
        return SimpleNamespace(returncode=1 if state.fail else 0, stdout='', stderr=state.fail)
    monkeypatch.setattr(chd_extract.subprocess, 'run', run)
    return state


def _chd(folder, name='Game v1.0 (USA).chd'):
    path = folder / name
    path.write_text('chd')
    return path


@pytest.mark.parametrize('label, command, files', [
    (CD, 'extractcd', ['Game v1.0 (USA).bin', 'Game v1.0 (USA).cue']),
    (GD, 'extractcd', ['Game v1.0 (USA).gdi', 'Game v1.0 (USA)01.bin']),
    (DVD, 'extractdvd', ['Game v1.0 (USA).iso']),
])
def test_each_kind_of_disc_uses_its_own_command(tmp_path, chdman, label, command, files):
    chdman.label = label
    result = chd_extract.extract_one_chd(str(_chd(tmp_path)), 'chdman')
    assert result['status'] == 'success', result['error']
    assert chdman.calls[1][1] == command
    assert sorted(os.listdir(tmp_path)) == sorted(files + ['Game v1.0 (USA).chd'])


def test_a_chd_that_is_not_a_disc_is_never_given_to_an_extract_command(tmp_path, chdman):
    chdman.label = 'GDDD'
    result = chd_extract.extract_one_chd(str(_chd(tmp_path)), 'chdman')
    assert (result['status'], result['error']) == ('failed', 'This CHD does not hold a CD or DVD')
    assert [c[1] for c in chdman.calls] == ['info']


@pytest.mark.parametrize('there', ['.cue', '.bin', '.iso', '.gdi'])
def test_a_disc_file_already_there_is_left_alone(tmp_path, chdman, there):
    chd = _chd(tmp_path)
    old = chd.with_name(chd.stem + there)
    old.write_text('mine')
    assert chd_extract.extract_one_chd(str(chd), 'chdman')['status'] == 'skipped'
    assert old.read_text() == 'mine' and not chdman.calls


def test_a_track_name_in_use_stops_every_file(tmp_path, chdman):
    chdman.label = GD
    chd = _chd(tmp_path)
    old = tmp_path / 'Game v1.0 (USA)01.bin'
    old.write_text('mine')
    result = chd_extract.extract_one_chd(str(chd), 'chdman')
    assert (result['status'], result['error']) == ('failed', f'{old.name} already exists')
    assert old.read_text() == 'mine' and sorted(os.listdir(tmp_path)) == sorted([chd.name, old.name])


def test_a_failed_move_takes_back_the_files_already_moved(tmp_path, chdman, monkeypatch):
    chd, real = _chd(tmp_path), os.rename

    def rename(src, dst):
        if str(dst) == str(tmp_path / f'{chd.stem}.cue'):
            raise OSError('disk error')
        real(src, dst)
    monkeypatch.setattr(chd_extract.os, 'rename', rename)
    assert chd_extract.extract_one_chd(str(chd), 'chdman')['status'] == 'failed'
    assert os.listdir(tmp_path) == [chd.name]


def test_a_failed_extraction_leaves_nothing_behind(tmp_path, chdman):
    chdman.fail = 'Error reading CHD file: hunk'
    chd = _chd(tmp_path)
    result = chd_extract.extract_one_chd(str(chd), 'chdman')
    assert result['status'] == 'failed' and 'hunk' in result['error']
    assert os.listdir(tmp_path) == [chd.name]


def test_a_full_disk_is_refused_before_anything_is_written(tmp_path, chdman):
    chdman.size = '9' * 18
    result = chd_extract.extract_one_chd(str(_chd(tmp_path)), 'chdman')
    assert result['error'] == 'Not enough free disk space'
    assert [c[1] for c in chdman.calls] == ['info']


def test_only_old_work_folders_of_the_same_chd_are_cleared(tmp_path, chdman):
    chd = _chd(tmp_path)
    old, new = (tmp_path / f'.{chd.name}.{c * 12}.part' for c in 'ab')
    other = tmp_path / f'.Other.chd.{"a" * 12}.part'
    for folder in (old, new, other):
        folder.mkdir()
    for folder in (old, other):
        os.utime(folder, (time.time() - 200_000,) * 2)
    chd_extract.extract_one_chd(str(chd), 'chdman')
    assert not old.exists() and new.exists() and other.exists()


def test_the_page_job_extracts_and_reports(rom_client, monkeypatch, chdman, tmp_path):  # noqa: F811
    import routes.tools as tools
    post, roms = rom_client
    monkeypatch.setattr(tools.shutil, 'which', lambda _p: '/usr/bin/chdman')
    _inline_threads(monkeypatch)
    chd = _chd(roms)
    _chd(roms, 'Done.chd')
    (roms / 'Done.iso').write_text('x')
    found = post('/api/rom-tools/chd-converter/scan', {'path': str(roms), 'mode': 'extract'}).get_json()
    assert [f['name'] for f in found['files']] == [chd.name]
    outside = tmp_path / 'elsewhere.chd'
    outside.write_text('chd')
    task_id = post('/api/rom-tools/chd-converter/extract',
                   {'files': [str(chd), str(outside)]}).get_json()['task_id']
    results = tools._rom_tool_tasks[task_id]['results']
    assert (results['converted'], results['failed']) == (1, 1)
    assert chd.exists() and (roms / 'Game v1.0 (USA).cue').exists()


def test_only_an_admin_may_extract():
    from tests._util import read_source
    body = read_source('routes/tools.py')
    at = body.index("'/api/rom-tools/chd-converter/extract'")
    assert body[at:].splitlines()[1] == '@admin_required'


@pytest.mark.skipif(not shutil.which('chdman'), reason='chdman not installed')
def test_the_real_chdman_gives_the_same_bytes_back(tmp_path):
    from services.disc_files import complete_tracks
    data = os.urandom(2352 * 400)
    (tmp_path / 'In A.bin').write_bytes(data)
    (tmp_path / 'In A.cue').write_text(
        'FILE "In A.bin" BINARY\n  TRACK 01 MODE1/2352\n    INDEX 01 00:00:00\n')
    chd = tmp_path / 'My Game (USA).chd'
    subprocess.run(['chdman', 'createcd', '-i', str(tmp_path / 'In A.cue'), '-o', str(chd)],
                   check=True, capture_output=True)
    result = chd_extract.extract_one_chd(str(chd), 'chdman')
    assert result['status'] == 'success', result['error']
    [track] = complete_tracks(result['destination'])
    with open(track, 'rb') as f:
        assert f.read() == data
