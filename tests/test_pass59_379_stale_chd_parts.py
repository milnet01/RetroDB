"""PASS-59-379: a conversion clears the .part files a killed run of the same
disc left, once they are a day old. No chdman runs.
"""
import os
import subprocess
import time
from pathlib import Path

from scraper import rom_tools


def test_old_parts_of_this_disc_go_and_the_rest_stay(monkeypatch, tmp_path):
    folder = tmp_path / '[Redump]'
    folder.mkdir()
    src = folder / 'Game.iso'
    src.write_bytes(b'disc')
    old = folder / 'Game.chd.0123456789ab.part'
    fresh = folder / 'Game.chd.ba9876543210.part'  # another run may be writing it
    other = folder / 'Other.chd.0123456789ab.part'
    own_name = folder / 'Game.chd.notes.part'
    for f in (old, fresh, other, own_name):
        f.write_bytes(b'x')
    two_days_ago = time.time() - 2 * 86400
    for f in (old, other, own_name):
        os.utime(f, (two_days_ago, two_days_ago))

    def run(cmd, **_k):
        Path(cmd[cmd.index('-o') + 1]).write_bytes(b'chd')
        return subprocess.CompletedProcess(cmd, 0, '', '')
    monkeypatch.setattr(rom_tools.subprocess, 'run', run)
    result = rom_tools.convert_one_to_chd(str(src), 'chdman', do_verify=False)
    assert result['status'] == 'success'
    assert not old.exists()
    assert fresh.exists() and other.exists() and own_name.exists()
