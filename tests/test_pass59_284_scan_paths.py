"""PASS-59-284: emulator folders split on the OS list separator.

Split on ':', every Windows folder broke at its drive letter (C:\\Emu became
'C' and '\\Emu'). The list now splits like PATH: ';' on Windows, ':' here.
"""

from pathlib import Path

import pytest


def test_windows_folders_survive(monkeypatch):
    import routes.launch_settings as ls
    monkeypatch.setattr(ls.os, 'pathsep', ';')
    monkeypatch.setattr(ls, 'get_setting', lambda key, default=None: r'C:\Emu;D:\Games\Emulators')
    assert ls._scan_paths() == [Path(r'C:\Emu'), Path(r'D:\Games\Emulators')]


def test_linux_folders_unchanged(monkeypatch):
    import routes.launch_settings as ls
    monkeypatch.setattr(ls.os, 'pathsep', ':')
    monkeypatch.setattr(ls, 'get_setting', lambda key, default=None: '/mnt/Emulators:/opt')
    assert ls._scan_paths() == [Path('/mnt/Emulators'), Path('/opt')]


@pytest.mark.parametrize('sep, paths', [(';', r'C:\Emu;D:\Games'), (':', '/mnt/Emu:/opt')])
def test_page_gets_the_separator_and_the_paths(admin_test_client, monkeypatch, tmp_path, sep, paths):
    import routes.emulators as emulators
    monkeypatch.setattr('config.BASE_DIR', str(tmp_path / 'base'))   # no real player profile
    monkeypatch.setattr(emulators.os, 'pathsep', sep)
    monkeypatch.setattr(emulators, 'get_setting',
                        lambda key, default=None: paths if key == 'emulator_scan_paths' else default)
    client, _csrf = admin_test_client()
    resp = client.get('/settings/emulators')
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert f'data-sep="{sep}"' in html
    assert f'data-paths="{paths}"' in html


def test_the_page_script_reads_and_saves_with_that_separator():
    from tests._util import read_source
    js = read_source('static/js/emulators-settings.js')
    assert 'folderList.dataset.sep' in js
    assert "split(pathSep)" in js
    assert "emulator_scan_paths: next.join(pathSep)" in js
