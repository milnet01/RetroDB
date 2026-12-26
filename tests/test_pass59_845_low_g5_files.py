"""PASS-59-845, review batch G5: files written in one step."""
import contextlib
import os
import sqlite3
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

import config
import updater_apply


def _post(client, csrf, url, **kwargs):
    return client.post(url, headers={'X-CSRF-Token': csrf}, **kwargs)


def _half_copy(_src, dest, **_kw):
    Path(dest).write_bytes(b'half')
    raise OSError('disk full')


# --- files written in one step ------------------------------------------------

def test_a_failed_bios_copy_leaves_no_truncated_file(tmp_path, monkeypatch):
    from services import player_bios
    source = tmp_path / 'bios.bin'
    source.write_bytes(b'whole bios')

    def no_links(*_a, **_kw):
        raise OSError('no links')
    monkeypatch.setattr(player_bios.os, 'symlink', no_links)
    monkeypatch.setattr('shutil.copy2', _half_copy)

    with pytest.raises(OSError):
        player_bios._place(tmp_path / 'target.bin', source)

    assert os.listdir(tmp_path) == ['bios.bin']


def test_a_failed_seed_photo_copy_leaves_nothing(tmp_path, monkeypatch):
    from services import museum_seed
    shipped = tmp_path / 'static' / 'images' / 'controllers'
    shipped.mkdir(parents=True)
    (shipped / 'pad.webp').write_bytes(b'photo')
    monkeypatch.setattr(config, 'STATIC_PATH', str(tmp_path / 'static'))
    monkeypatch.setattr(config, 'IMAGE_PATH', str(tmp_path / 'images'))
    monkeypatch.setattr('shutil.copyfile', _half_copy)
    monkeypatch.setattr('shutil.copy2', _half_copy)

    assert museum_seed._photo_for(7, {'image': 'pad.webp', 'key': 3}) is None

    assert os.listdir(tmp_path / 'images' / 'controllers') == []


def test_a_full_disk_leaves_the_cheat_list_whole(tmp_path, monkeypatch):
    from services import cheats, player
    own = tmp_path / '5.cht'
    own.write_text('cheats = 1\ncheat0_desc = "a"\ncheat0_enable = false\n')
    before = own.read_text()
    monkeypatch.setattr(cheats, 'cheats_folder', lambda _f: 'x')
    monkeypatch.setattr(cheats, 'player_candidates', lambda *a: [])
    monkeypatch.setattr(player, '_game_file', lambda *a: own)
    monkeypatch.setattr(player, '_record', lambda _g: {})

    def full(_fd):
        raise OSError(28, 'No space left on device')

    def truncating(self, *a, **kw):
        open(self, 'w').close()
        full(None)
    monkeypatch.setattr(Path, 'write_text', truncating)
    monkeypatch.setattr(os, 'fsync', full)

    with pytest.raises(OSError):
        cheats._player_save({'id': 5, 'system_folder': 'nes', 'rom_path': 'a.nes'}, ['a'], None)

    assert own.read_bytes().decode() == before


def test_a_failed_fbneo_copy_is_not_remembered_as_ours(tmp_path, monkeypatch):
    from services import cheats, player
    record = {}
    monkeypatch.setattr(cheats, '_fbneo_file', lambda _p: tmp_path / 'set.ini')
    monkeypatch.setattr(player, '_record', lambda _g: record)
    monkeypatch.setattr(player, '_save_record', lambda _g, _r: None)
    monkeypatch.setattr(player, 'profile_dir', lambda: tmp_path / 'profile')

    def fail(*_a):
        raise OSError('disk full')
    monkeypatch.setattr(cheats, '_copy', fail)

    with pytest.raises(OSError):
        cheats._place_fbneo(1, Path('game.zip'), tmp_path / 'system')

    assert 'fbneo_cheats' not in record


def test_an_interrupted_core_info_unpack_leaves_none(tmp_path, monkeypatch):
    from services import player_cores

    def download(_url, part):
        with zipfile.ZipFile(part, 'w') as zf:
            zf.writestr('a.info', 'a')
            zf.writestr('b.info', 'b')
    folder = tmp_path / 'cores' / 'info'
    monkeypatch.setattr(player_cores, 'info_dir', lambda: folder)
    monkeypatch.setattr(player_cores, '_download', download)
    real = Path.write_bytes

    def fail_second(self, data):
        if self.name == 'b.info':
            raise OSError('disk full')
        return real(self, data)
    monkeypatch.setattr(Path, 'write_bytes', fail_second)

    assert player_cores.fetch_info() is False
    assert not list(folder.glob('*.info'))
    assert os.listdir(folder.parent) in ([], ['info'])


def test_an_overwriting_download_never_leaves_the_picture_missing(tmp_path, monkeypatch):
    from scraper import base_scraper
    dest = tmp_path / 'videos' / '1.mp4'
    dest.parent.mkdir()
    dest.write_bytes(b'old')

    @contextlib.contextmanager
    def reply(*_a, **_kw):
        yield SimpleNamespace(status_code=200, headers={},
                              iter_content=lambda chunk_size: [b'new'])
    monkeypatch.setattr('services.ssrf.pinned_get', reply)
    monkeypatch.setattr(base_scraper, 'downloaded_media_ok', lambda *a: True)
    real = os.replace
    present = []

    def watch(src, dst):
        if str(src).endswith('.part'):
            present.append(os.path.exists(dst))
        return real(src, dst)
    monkeypatch.setattr(os, 'replace', watch)

    assert base_scraper.download_image('https://x/1.mp4', str(dest), overwrite=True)

    assert present == [True]
    assert dest.read_bytes() == b'new'


def test_a_failed_overwrite_keeps_the_old_file_and_no_spare(tmp_path, monkeypatch):
    from scraper import base_scraper
    dest = tmp_path / '1.mp4'
    dest.write_bytes(b'old')

    @contextlib.contextmanager
    def reply(*_a, **_kw):
        yield SimpleNamespace(status_code=200, headers={},
                              iter_content=lambda chunk_size: [b'new'])
    monkeypatch.setattr('services.ssrf.pinned_get', reply)
    monkeypatch.setattr(base_scraper, 'downloaded_media_ok', lambda *a: True)
    real = os.replace

    def fail_promote(src, dst):
        if str(src).endswith('.part'):
            raise OSError('disk full')
        return real(src, dst)
    monkeypatch.setattr(os, 'replace', fail_promote)

    assert not base_scraper.download_image('https://x/1.mp4', str(dest), overwrite=True)

    assert os.listdir(tmp_path) == ['1.mp4']
    assert dest.read_bytes() == b'old'


def test_the_update_database_copy_is_flushed_before_it_is_named(tmp_path, monkeypatch):
    src = tmp_path / 'roms.db'
    sqlite3.connect(src).close()
    flushed = []
    monkeypatch.setattr(updater_apply, '_fsync_file', flushed.append)

    updater_apply.backup_database(
        {'db_path': str(src), 'db_backup': str(tmp_path / 'copy.db')}, print)

    assert [os.path.basename(p).endswith('.partial') for p in flushed] == [True]


def test_old_update_backups_are_pruned(tmp_path):
    from services import updater
    for i in range(7):
        path = tmp_path / f'pre_update_{i}.db'
        path.write_bytes(b'x')
        os.utime(path, (1000 + i, 1000 + i))
    (tmp_path / 'pre_restore_1.db').write_bytes(b'x')

    updater._prune_update_backups(str(tmp_path))

    assert sorted(os.listdir(tmp_path)) == [
        'pre_restore_1.db', 'pre_update_3.db', 'pre_update_4.db',
        'pre_update_5.db', 'pre_update_6.db']


def test_a_second_source_of_one_chd_does_not_replace_it(
        admin_test_client, monkeypatch, tmp_path):
    import time

    import routes.tools as tools
    from scraper import rom_tools
    client, csrf = admin_test_client()
    for name in ('Game.iso', 'Game.cue'):
        (tmp_path / name).write_bytes(b'x')
    monkeypatch.setattr(tools, '_get_rom_path', lambda: str(tmp_path))
    monkeypatch.setattr(tools.shutil, 'which', lambda _n: '/usr/bin/chdman')
    converted = []

    def convert(path, *_a, **_kw):
        converted.append(path)
        return {'source': path, 'destination': str(tmp_path / 'Game.chd'),
                'status': 'success', 'error': '', 'original_size': 1, 'compressed_size': 1}
    monkeypatch.setattr(rom_tools, 'convert_one_to_chd', convert)

    body = _post(client, csrf, '/api/rom-tools/chd-converter/convert', json={
        'files': [str(tmp_path / 'Game.iso'), str(tmp_path / 'Game.cue')],
        'skip_existing': False}).get_json()
    task = tools._rom_tool_tasks[body['task_id']]
    for _i in range(200):
        if task['status'] != 'running':
            break
        time.sleep(0.02)

    assert converted == [str(tmp_path / 'Game.iso')]
    assert task['results']['failed'] == 1
