"""PASS-59-787: a PSP .iso becomes a CHD with 2048-byte hunks, as PPSSPP's
docs give the command. PS2 keeps chdman's own hunk size. No chdman runs.
"""
import subprocess
from pathlib import Path

import pytest

from scraper import rom_tools


@pytest.mark.parametrize('system,expected', [
    ('psp', ['createdvd', '-hs', '2048']),
    ('ps2', ['createdvd']),
    ('psx', ['createcd']),
])
def test_the_chdman_command_for_each_system(monkeypatch, tmp_path, system, expected):
    src = tmp_path / 'Game.iso'
    src.write_bytes(b'disc')
    calls = []

    def run(cmd, **_k):
        calls.append(cmd)
        Path(cmd[cmd.index('-o') + 1]).write_bytes(b'chd')
        return subprocess.CompletedProcess(cmd, 0, '', '')
    monkeypatch.setattr(rom_tools.subprocess, 'run', run)
    rom_tools.convert_one_to_chd(str(src), 'chdman', system=system, do_verify=False)
    assert calls[0][1:calls[0].index('-i')] == expected
