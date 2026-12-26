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
