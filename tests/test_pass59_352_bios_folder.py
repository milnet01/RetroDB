"""PASS-59-352: the built-in RetroArch finds BIOS files in the BIOS folder.

With a BIOS folder set in Settings > Paths, each launch gives the player a
system folder of its own: links to the user's RetroArch system folder, plus
each file the core's .info names, found by name anywhere in the BIOS folder.
Nothing is written into either of the user's folders.
"""
import os

import pytest

from services import player_bios


def _files(root, *paths, size=4):
    for rel in paths:
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'x' * size)


def _snapshot(root):
    return sorted((str(p.relative_to(root)), p.is_symlink()) for p in root.rglob('*'))


@pytest.fixture
def folders(tmp_path):
    bios, user, own = tmp_path / 'bios', tmp_path / 'user_system', tmp_path / 'profile' / 'system'
    _files(bios, 'Sony - PlayStation/scph5501.bin', 'Sega - Dreamcast/dc/dc_boot.bin',
           'PSX/scph5501.bin', 'pack.zip')
    _files(user, 'existing.bin', 'dc/dc_nvmem.bin', 'PPSSPP/font.pgf')
    return bios, user, own


def test_a_file_is_found_by_name_anywhere(folders):
    bios, _user, _own = folders
    found = player_bios.index(bios)
    assert player_bios.find(found, 'scph5501.bin').name == 'scph5501.bin'   # two copies, same size
    assert player_bios.find(found, 'dc/dc_boot.bin') == bios / 'Sega - Dreamcast/dc/dc_boot.bin'
    assert player_bios.find(found, 'SCPH5501.BIN') is not None              # any case
    assert player_bios.find(found, 'scph5501.zip') is None                  # never looked inside
    assert player_bios.find(found, 'same_cdi/bios/pack.zip') == bios / 'pack.zip'   # a zip the core names
    assert player_bios.find(found, 'nothere.bin') is None


def test_two_different_files_with_one_name_are_not_guessed(folders):
    bios, _user, _own = folders
    _files(bios, 'A/bios.rom', size=4)
    _files(bios, 'B/bios.rom', size=8)
    found = player_bios.index(bios)
    assert player_bios.find(found, 'bios.rom') is None
    assert player_bios.find(found, 'B/bios.rom') == bios / 'B/bios.rom'     # its folder decides


def test_the_players_folder_sees_both_and_the_users_folders_are_untouched(folders):
    bios, user, own = folders
    before = (_snapshot(bios), _snapshot(user))
    result = player_bios.prepare(own, str(user), ['scph5501.bin', 'dc/dc_boot.bin', 'gone.bin'], bios)
    assert result == str(own)
    assert (own / 'existing.bin').resolve() == user / 'existing.bin'
    assert (own / 'PPSSPP/font.pgf').is_file()
    assert (own / 'scph5501.bin').is_file()
    # dc/ is the user's folder: it became ours, holding a link to its file and the BIOS file.
    assert not (own / 'dc').is_symlink()
    assert (own / 'dc/dc_nvmem.bin').resolve() == user / 'dc/dc_nvmem.bin'
    assert (own / 'dc/dc_boot.bin').resolve() == bios / 'Sega - Dreamcast/dc/dc_boot.bin'
    assert not (own / 'gone.bin').exists()
    assert (_snapshot(bios), _snapshot(user)) == before


def test_a_second_launch_keeps_what_a_core_wrote_and_drops_dead_links(folders):
    bios, user, own = folders
    player_bios.prepare(own, str(user), ['scph5501.bin'], bios)
    (own / 'core_wrote.cfg').write_text('kept')
    (user / 'existing.bin').unlink()
    player_bios.prepare(own, str(user), ['scph5501.bin'], bios)
    assert (own / 'core_wrote.cfg').read_text() == 'kept'
    assert not os.path.lexists(own / 'existing.bin')


def test_a_file_is_copied_where_links_fail(folders, monkeypatch):
    bios, user, own = folders

    def no_links(*_a, **_k):
        raise OSError('links not allowed')
    monkeypatch.setattr(player_bios.os, 'symlink', no_links)
    player_bios.prepare(own, str(user), ['scph5501.bin'], bios)
    assert (own / 'scph5501.bin').is_file() and not (own / 'scph5501.bin').is_symlink()


def test_without_a_bios_folder_launches_use_the_users_system_folder(monkeypatch, tmp_path):
    from services import player
    monkeypatch.setattr(player, '_user_system_dir', lambda: str(tmp_path / 'user'))
    monkeypatch.setattr(player_bios, 'bios_folder', lambda: None)
    assert player._system_dir(str(tmp_path / 'core.so')) == str(tmp_path / 'user')
    assert player.system_dir_in_use() == str(tmp_path / 'user')


def test_with_a_bios_folder_launches_use_the_players_own(monkeypatch, tmp_path, folders):
    from services import player
    bios, user, _own = folders
    (tmp_path / 'core.info').write_text('firmware_count = "1"\nfirmware0_path = "scph5501.bin"\n'
                                        'firmware0_opt = "false"\n')
    monkeypatch.setattr(player, '_user_system_dir', lambda: str(user))
    monkeypatch.setattr(player, 'profile_dir', lambda: tmp_path / 'profile')
    monkeypatch.setattr(player_bios, 'bios_folder', lambda: bios)
    used = player._system_dir(str(tmp_path / 'core.so'))
    assert used == str(tmp_path / 'profile' / 'system') == player.system_dir_in_use()
    assert (tmp_path / 'profile' / 'system' / 'scph5501.bin').is_file()


def test_the_players_bios_check_counts_the_bios_folder(monkeypatch, folders):
    from services import emulator_adapters
    bios, _user, _own = folders
    monkeypatch.setattr(player_bios, 'bios_folder', lambda: bios)
    status = {'state': 'missing', 'missing': ['scph5501.bin', 'gone.bin'],
              'checked': ['scph5501.bin', 'gone.bin']}
    assert emulator_adapters._with_bios_folder(status)['missing'] == ['gone.bin']
    monkeypatch.setattr(player_bios, 'bios_folder', lambda: None)
    assert emulator_adapters._with_bios_folder(status) == status


def test_firmware_lists_optional_files_only_when_asked():
    info = {'firmware_count': '2', 'firmware0_path': 'a.bin', 'firmware0_opt': 'false',
            'firmware1_path': 'b.bin', 'firmware1_opt': 'true'}
    assert player_bios.firmware(info) == ['a.bin', 'b.bin']
    assert player_bios.firmware(info, optional=False) == ['a.bin']


def _fake_info_zip(path):
    import zipfile
    with zipfile.ZipFile(path, 'w') as zf:
        zf.writestr('flycast_libretro.info', 'firmware_count = "0"\n')
        zf.writestr('../evil.info', 'x')               # only the file name is kept
        zf.writestr('readme.txt', 'not kept')


def test_core_information_is_downloaded_once_and_only_info_files_kept(monkeypatch, tmp_path):
    from services import player, player_cores
    monkeypatch.setattr(player, 'profile_dir', lambda: tmp_path / 'profile')
    calls = []

    def fake_download(url, part, get=None):
        calls.append(url)
        _fake_info_zip(part)
    monkeypatch.setattr(player_cores, '_download', fake_download)
    assert player_cores.fetch_info() and player_cores.fetch_info()
    assert calls == [player_cores.INFO_URL]
    folder = player_cores.info_dir()
    assert sorted(p.name for p in folder.iterdir()) == ['evil.info', 'flycast_libretro.info']
    core = tmp_path / 'profile' / 'cores' / 'flycast_libretro.so'
    assert player_cores.info_file(core) == folder / 'flycast_libretro.info'
    core.with_suffix('.info').write_text('beside')              # beside the core wins
    assert player_cores.info_file(core) == core.with_suffix('.info')


def test_a_failed_download_is_reported_not_raised(monkeypatch, tmp_path):
    from services import player, player_cores
    monkeypatch.setattr(player, 'profile_dir', lambda: tmp_path / 'profile')

    def refuse(url, part, get=None):
        raise player_cores.CoreInstallError('HTTP 503')
    monkeypatch.setattr(player_cores, '_download', refuse)
    assert player_cores.fetch_info() is False
    assert not list(player_cores.info_dir().glob('*'))
