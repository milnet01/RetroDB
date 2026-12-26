"""PASS-59-845 batch G4: review findings on game media, ROM tools, renames and
merging."""
import io
import json
import lzma
import os
import sqlite3
import subprocess
import zipfile

import pytest
from PIL import Image
from werkzeug.datastructures import FileStorage

import config
from scraper import rom_tools
from scraper.filename_regions import extract_region_from_filename
from scraper.rom_tools import ArchiveScanner, ROMToolsConfig
from services import (disc_serial, duplicate_entries, game_media_service, rom_identity, rom_rename,
                      version_groups)
from services.database_init import ensure_user_tables, init_database


@pytest.fixture
def db(tmp_path, monkeypatch):
    path = str(tmp_path / 'roms.db')
    monkeypatch.setattr(config, 'DB_PATH', path)
    ensure_user_tables()
    init_database()
    conn = sqlite3.connect(path)
    conn.execute("INSERT OR REPLACE INTO systems (id, name, folder) VALUES (1, 'PlayStation', 'psx')")
    conn.commit()
    conn.close()
    monkeypatch.setattr(config, 'IMAGE_PATH', str(tmp_path / 'images'))
    monkeypatch.setattr(config, 'VIDEO_PATH', str(tmp_path / 'videos'), raising=False)

    class Db:
        def run(self, sql, *args):
            c = sqlite3.connect(path)
            rows = c.execute(sql, args).fetchall()
            c.commit()
            c.close()
            return rows

        def add(self, game_id, rom=None, **columns):
            columns = {'id': game_id, 'system_id': 1, 'title': f'Game {game_id}',
                       'rom_path': rom or f'/roms/psx/{game_id}.chd', **columns}
            self.run(f"INSERT INTO games ({', '.join(columns)}) "
                     f"VALUES ({', '.join('?' * len(columns))})", *columns.values())

    return Db()


def _post(client, csrf, url, **kwargs):
    return client.post(url, headers={'X-CSRF-Token': csrf}, **kwargs)


# --- game media ---------------------------------------------------------------

def test_a_screenshot_upload_never_writes_over_a_file_on_disk(tmp_path, monkeypatch):
    monkeypatch.setattr(config, 'IMAGE_PATH', str(tmp_path))
    monkeypatch.setattr(config, 'IMAGE_FORMAT', 'webp')
    monkeypatch.setattr('services.image_utils._get_upscaler', lambda: None)
    folder = game_media_service.image_dir('screenshots')
    os.makedirs(folder)
    kept = os.path.join(folder, '5_ss1.webp')
    with open(kept, 'wb') as f:
        f.write(b'another row uses this')
    buf = io.BytesIO()
    Image.new('RGB', (640, 480), (1, 2, 3)).save(buf, 'PNG')
    buf.seek(0)

    csv, _dupes = game_media_service.save_screenshots([FileStorage(buf, 'a.png')], 5, '')

    assert csv == '5_ss2.webp'
    with open(kept, 'rb') as f:
        assert f.read() == b'another row uses this'


def test_a_replaced_video_is_removed(db, admin_test_client):
    from services.media_cleanup import _media_layout
    videos = next(root for field, root, _p, _l in _media_layout() if field == 'video')
    os.makedirs(videos, exist_ok=True)
    old = os.path.join(videos, '990501_custom.mp4')
    with open(old, 'wb') as f:
        f.write(b'old')
    db.add(990501, video='990501_custom.mp4')
    client, csrf = admin_test_client()

    client.post('/game/990501', headers={'X-CSRF-Token': csrf}, data={
        'action': 'edit_metadata', 'edit_title': 'Game 990501',
        'custom_video': (io.BytesIO(b'new'), 'clip.webm')})

    assert db.run("SELECT video FROM games")[0][0] == '990501_custom.webm'
    new = os.path.join(videos, '990501_custom.webm')
    assert os.path.exists(new)
    os.remove(new)
    assert not os.path.exists(old)


def test_a_delete_that_cannot_remove_a_file_still_succeeds(db, admin_test_client, monkeypatch):
    def refuse(*_args, **_kwargs):
        raise OSError('read-only disk')
    monkeypatch.setattr('services.media_cleanup.delete_unshared_media', refuse)
    monkeypatch.setattr('routes.games_media.delete_unshared_media', refuse)
    db.add(1)
    client, csrf = admin_test_client()

    reply = _post(client, csrf, '/api/delete-game/1')

    assert reply.status_code == 200 and reply.get_json()['success']


# --- ROM tools ----------------------------------------------------------------

def _zip(path, names):
    with zipfile.ZipFile(path, 'w') as zf:
        for name in names:
            zf.writestr(name, name * 50)


def test_a_disc_missing_after_unpacking_fails_the_playlist(tmp_path, monkeypatch):
    archive = tmp_path / 'Game.zip'
    _zip(archive, ['Game (Disc 1).iso', 'Game (Disc 2).iso'])
    real = rom_tools._run_extract

    def lose_one(cmd, folder, **kwargs):
        result = real(cmd, folder, **kwargs)
        os.remove(folder / 'Game (Disc 2).iso')
        return result
    monkeypatch.setattr(rom_tools, '_run_extract', lose_one)

    result = ArchiveScanner(ROMToolsConfig()).create_m3u_playlist(
        str(archive), staging_folder=str(tmp_path / 'staging'))

    assert not result['success']
    assert archive.exists() and not (tmp_path / 'Game.m3u').exists()


def test_a_failed_staging_move_is_reported_and_leaves_nothing(tmp_path, monkeypatch):
    archive = tmp_path / 'Game.zip'
    _zip(archive, ['Game.iso'])
    staging = tmp_path / 'staging'

    def fail(_src, dest):
        assert os.path.exists(dest), 'the name is claimed before the move'
        raise OSError('disk full')
    monkeypatch.setattr(rom_tools.shutil, 'move', fail)

    result = ArchiveScanner(ROMToolsConfig()).create_m3u_playlist(
        str(archive), staging_folder=str(staging))

    assert result['success'] and not result['archive_moved']
    assert result['move_error'] == 'disk full'
    assert list(staging.iterdir()) == []


@pytest.mark.parametrize('ext', ['.zip', '.7z'])
def test_a_removal_stopped_at_the_time_limit_leaves_no_temp_file(tmp_path, monkeypatch, ext):
    archive = tmp_path / f'Game{ext}'
    archive.write_bytes(b'x')
    scanner = ArchiveScanner(ROMToolsConfig())
    monkeypatch.setattr(scanner, '_list_archive_contents', lambda _p: ['a.iso', 'a.nfo'])

    def killed(cmd, **_kwargs):
        # Where each tool builds the new archive: its own -b / -w folder, else
        # beside the archive.
        if '-b' in cmd:
            work = cmd[cmd.index('-b') + 1]
        else:
            work = next((a[2:] for a in cmd if a.startswith('-w')), str(tmp_path))
        with open(os.path.join(work, 'zi000001'), 'wb') as f:
            f.write(b'half written')
        raise subprocess.TimeoutExpired(cmd, 120)
    monkeypatch.setattr(rom_tools.subprocess, 'run', killed)

    assert not scanner.remove_files_from_archive(str(archive), ['a.nfo'])['success']
    assert os.listdir(tmp_path) == [f'Game{ext}']


def test_archive_tests_never_wait_for_a_password(tmp_path, monkeypatch):
    seen = []

    def run(cmd, **kwargs):
        seen.append((cmd, kwargs.get('stdin')))
        return subprocess.CompletedProcess(cmd, 0)
    monkeypatch.setattr(rom_tools.subprocess, 'run', run)
    scanner = ArchiveScanner(ROMToolsConfig())

    for name in ('a.zip', 'a.7z', 'a.rar'):
        scanner._verify_archive(tmp_path / name)

    assert [stdin for _cmd, stdin in seen] == [subprocess.DEVNULL] * 3
    assert seen[0][0][2:4] == ['-P', ''] and '-p' in seen[1][0] and '-p-' in seen[2][0]


@pytest.mark.parametrize('name,code,output', [
    ('a.zip', 82, b''),
    ('a.7z', 2, b'ERROR: Data Error in encrypted file. Wrong password? : a.bin'),
    ('a.rar', 11, b''),
])
def test_a_locked_archive_is_not_called_damaged(tmp_path, monkeypatch, name, code, output):
    monkeypatch.setattr(rom_tools.subprocess, 'run',
                        lambda cmd, **kwargs: subprocess.CompletedProcess(cmd, code, b'', output))
    scanner = ArchiveScanner(ROMToolsConfig())

    assert scanner._verify_archive(tmp_path / name) is None
    assert scanner._unchecked == [f'{name}: password-protected']


def test_a_converted_game_takes_the_new_file_size(db, tmp_path):
    from routes.tools import _game_follows
    old, new = tmp_path / 'a.cue', tmp_path / 'a.chd'
    new.write_bytes(b'x' * 321)
    db.add(1, str(old), file_size=5)

    _game_follows(str(old), str(new))

    assert db.run("SELECT rom_path, file_size FROM games") == [(str(new), 321)]


def test_clean_is_refused_while_the_saved_settings_cannot_be_read(
        tmp_path, monkeypatch, admin_test_client):
    from routes import tools
    saved = tmp_path / 'rom_tools_config.json'
    saved.write_text('{broken')
    monkeypatch.setattr(tools, '_rom_tools_config_path', lambda: str(saved))
    monkeypatch.setattr(tools, '_get_rom_path', lambda: str(tmp_path))
    archive = tmp_path / 'Game.zip'
    _zip(archive, ['Game.iso', 'readme.nfo'])
    client, csrf = admin_test_client()

    reply = _post(client, csrf, '/api/rom-tools/archive-scanner/clean', json={'path': str(archive)})

    assert reply.status_code == 409
    with zipfile.ZipFile(archive) as zf:
        assert len(zf.namelist()) == 2


# --- renames ------------------------------------------------------------------

def test_a_rename_never_overwrites_a_file_that_appeared_since_the_check(db, tmp_path):
    old, taken = tmp_path / 'a.chd', tmp_path / 'b.chd'
    old.write_bytes(b'a')
    taken.write_bytes(b'b')
    db.add(1, str(old))

    with pytest.raises(rom_rename.RenameRefused):
        rom_rename.rename_game_file(1, str(old), str(taken))

    assert taken.read_bytes() == b'b' and old.read_bytes() == b'a'


def _m3u_game(db, tmp_path):
    (tmp_path / 'Old').mkdir()
    (tmp_path / 'Old' / 'd1.chd').write_bytes(b'1')
    (tmp_path / 'Old.m3u').write_text('Old/d1.chd\n')
    (tmp_path / 'Other.m3u').write_text('Old/d1.chd\n')
    db.add(1, str(tmp_path / 'Old.m3u'))


def test_a_folder_rename_repoints_every_playlist_naming_it(db, tmp_path):
    _m3u_game(db, tmp_path)

    rom_rename.rename_game_file(1, str(tmp_path / 'Old.m3u'), str(tmp_path / 'New.m3u'))

    assert (tmp_path / 'New.m3u').read_text() == 'New/d1.chd\n'
    assert (tmp_path / 'Other.m3u').read_text() == 'New/d1.chd\n'


def test_a_refused_rename_puts_every_playlist_back_by_replacing_it(db, tmp_path, monkeypatch):
    _m3u_game(db, tmp_path)
    monkeypatch.setattr(rom_rename, '_record', lambda *_a: False)
    written_in_place = []
    real_open = open

    def watch(path, mode='r', *args, **kwargs):
        if 'w' in mode and str(path).endswith('.m3u'):
            written_in_place.append(path)
        return real_open(path, mode, *args, **kwargs)
    monkeypatch.setattr('builtins.open', watch)

    with pytest.raises(rom_rename.RenameRefused):
        rom_rename.rename_game_file(1, str(tmp_path / 'Old.m3u'), str(tmp_path / 'New.m3u'))

    assert written_in_place == []
    assert (tmp_path / 'Old.m3u').read_text() == 'Old/d1.chd\n'
    assert (tmp_path / 'Other.m3u').read_text() == 'Old/d1.chd\n'


# --- merging, versions, imports -----------------------------------------------

def test_merging_into_a_bonus_disc_gives_its_parent_the_other_discs(db):
    db.add(1, 'clz_import/psx/a')
    db.add(2, parent_game_id=1, is_bonus_disc=1)
    db.add(3, 'clz_import/psx/b')
    db.add(4, parent_game_id=3, is_bonus_disc=1)

    duplicate_entries.merge(2, [3])

    assert db.run("SELECT parent_game_id FROM games WHERE id = 4") == [(1,)]


def test_linking_checks_the_games_inside_the_write(db, monkeypatch):
    db.add(1)
    db.add(2)
    real = version_groups.get_db_with_context

    def delete_first():
        db.run("DELETE FROM games WHERE id = 2")
        return real()
    monkeypatch.setattr(version_groups, 'get_db_with_context', delete_first)

    with pytest.raises(version_groups.VersionLinkError):
        version_groups.link([1, 2])

    assert db.run("SELECT version_group_id FROM games") == [(None,)]


def test_rejecting_a_missing_game_writes_nothing(db):
    db.add(1)
    db.add(2)

    with pytest.raises(duplicate_entries.MergeError):
        duplicate_entries.reject([1, 2, 99])

    assert db.run("SELECT COUNT(*) FROM duplicate_rejections") == [(0,)]


@pytest.mark.parametrize('url', ['/api/versions/link', '/api/duplicate-entries/merge',
                                 '/api/duplicate-entries/reject', '/api/mame-names/start'])
def test_a_list_as_the_body_is_not_a_server_error(db, admin_test_client, url):
    client, csrf = admin_test_client()

    assert _post(client, csrf, url, json=[1]).status_code < 500


def test_a_clz_row_with_no_title_is_skipped(db, admin_test_client):
    client, csrf = admin_test_client()

    reply = _post(client, csrf, '/api/clz-import/import',
                  json={'games': [{'title': '', 'system_id': 1, 'system_folder': 'psx'}]})

    assert reply.get_json()['skipped'] == 1
    assert db.run("SELECT COUNT(*) FROM games") == [(0,)]


def test_a_damaged_lzma_zip_has_no_md5(tmp_path, monkeypatch):
    rom = tmp_path / 'a.sfc'
    rom.write_bytes(b'x')

    def damaged(*_args):
        raise lzma.LZMAError('Corrupt input data')
    monkeypatch.setattr(rom_identity, '_read_into', damaged)

    assert rom_identity.file_md5(str(rom)) is None


def test_chd_serials_use_the_saved_chdman(tmp_path, monkeypatch):
    from routes import tools
    chdman = '/opt/local/bin/chdman'  # an allowed folder that is rarely on PATH
    monkeypatch.setattr(disc_serial.shutil, 'which', lambda name: name)
    saved = tmp_path / 'rom_tools_config.json'
    saved.write_text(json.dumps({'chdman_path': chdman}))
    monkeypatch.setattr(tools, '_rom_tools_config_path', lambda: str(saved))

    assert disc_serial._chdman() == chdman


@pytest.mark.parametrize('name, region', [
    ('Game (Australia).zip', 'Australia'), ('Game (UK).zip', 'UK'),
    ('Game (Netherlands).zip', 'Netherlands'), ('Game (Sweden).zip', 'Sweden'),
    ('Game (Canada).zip', 'Canada'), ('Game (Taiwan).zip', 'Taiwan'),
    ('Game (Japan, Europe).zip', 'Japan/Europe'), ('Game (USA, Europe).zip', 'USA/Europe'),
])
def test_every_country_name_is_read_from_a_file_name(name, region):
    assert extract_region_from_filename(name) == region
