"""PASS-59-760: CHD Verify says why a file failed, and when a check timed out.

The stubbed messages are what chdman 0.289 writes; no chdman runs.
"""
import subprocess

from tests.test_pass59_119_rom_tools import _inline_threads

CORRUPT = ('Verifying, 0.0% complete... \rError reading CHD file (Game.chd): '
           'Decompression error\nFatal error occurred: 1\n')
# A wrong checksum: chdman reports it and still exits 0.
WRONG_SUM = ('Verifying, 0.0% complete... \rError: Raw SHA1 in header = 1111\n'
             '              actual SHA1 = ecfc\n')


def _verify(monkeypatch, tmp_path, admin_test_client, run):
    from routes import tools
    chd = tmp_path / 'Game.chd'
    chd.write_bytes(b'x')
    _inline_threads(monkeypatch)
    monkeypatch.setattr(tools, '_get_rom_path', lambda: str(tmp_path))
    monkeypatch.setattr(tools.shutil, 'which', lambda _p: '/usr/bin/chdman')
    monkeypatch.setattr(tools.subprocess, 'run', run)
    client, csrf = admin_test_client()
    reply = client.post('/api/rom-tools/chd-verify/verify', json={'files': [str(chd)]},
                        headers={'X-CSRF-Token': csrf})
    return tools._rom_tool_tasks[reply.get_json()['task_id']]


def _exits(code, stderr):
    return lambda cmd, **_k: subprocess.CompletedProcess(cmd, code, '', stderr)


def test_a_failed_check_shows_chdmans_reason(monkeypatch, tmp_path, admin_test_client):
    task = _verify(monkeypatch, tmp_path, admin_test_client, _exits(1, CORRUPT))
    assert task['logs'][-1].endswith(
        '✗ Invalid: Error reading CHD file (Game.chd): Decompression error')
    assert task['results']['invalid'] == 1


def test_a_wrong_checksum_is_not_valid(monkeypatch, tmp_path, admin_test_client):
    task = _verify(monkeypatch, tmp_path, admin_test_client, _exits(0, WRONG_SUM))
    assert (task['results']['valid'], task['results']['invalid']) == (0, 1)
    assert 'SHA1 in header' in task['logs'][-1]


def test_a_check_that_runs_too_long_says_so(monkeypatch, tmp_path, admin_test_client):
    def run(cmd, **kw):
        raise subprocess.TimeoutExpired(cmd, kw['timeout'])
    task = _verify(monkeypatch, tmp_path, admin_test_client, run)
    assert task['logs'][-1].endswith('✗ Timed out: chdman did not finish within 10 minutes')
    assert [f['status'] for f in task['results']['files']] == ['invalid']


def test_a_conversion_with_a_wrong_checksum_keeps_the_original(monkeypatch, tmp_path):
    from pathlib import Path

    from scraper import rom_tools
    src = tmp_path / 'Game.iso'
    src.write_bytes(b'disc')

    def run(cmd, **_k):
        if cmd[1] == 'verify':
            return subprocess.CompletedProcess(cmd, 0, '', WRONG_SUM)
        Path(cmd[cmd.index('-o') + 1]).write_bytes(b'chd')
        return subprocess.CompletedProcess(cmd, 0, '', '')
    monkeypatch.setattr(rom_tools.subprocess, 'run', run)
    result = rom_tools.convert_one_to_chd(str(src), 'chdman', delete_original=True)
    assert result['status'] == 'failed' and result['verify_failed']
    assert src.exists() and not (tmp_path / 'Game.chd').exists()
