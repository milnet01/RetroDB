"""PASS-59-373: files are written whole or not at all.

Each test stages a crash in the middle of a write (the disk fills, or the
process dies before the new file is in place) and checks that the file
already there is still whole.
"""
import contextlib
import errno
import importlib.util
import json
import logging
import os
import pathlib
import sqlite3
import stat
import sys

import pytest

import config
from tests._util import REPO_ROOT


def _disk_full(*_a, **_k):
    raise OSError(errno.ENOSPC, 'No space left on device')


@contextlib.contextmanager
def _crash_mid_write(monkeypatch):
    """A plain write truncates its file and then fails; an atomic write
    fails before its rename. Whichever a writer uses, it fails part way."""
    def _truncate_then_fail(self, *_a, **_k):
        open(self, 'w').close()
        _disk_full()
    with monkeypatch.context() as m:
        m.setattr(pathlib.Path, 'write_text', _truncate_then_fail)
        m.setattr(os, 'replace', _disk_full)
        yield


def _load_script(name):
    path = pathlib.Path(REPO_ROOT) / 'scripts' / f'{name}.py'
    spec = importlib.util.spec_from_file_location(f'pass59_373_{name}', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _no_temp_files(folder):
    return [p for p in os.listdir(folder) if p.startswith('.')] == []


# ---------------------------------------------------------------------------
# A07#3: VICE pad defaults in the user's own core-options file
# ---------------------------------------------------------------------------

def test_vice_options_file_survives_a_failed_write(tmp_path, monkeypatch):
    from services import launch_resolver
    target = tmp_path / 'VICE x64.opt'
    target.write_text('vice_some_user_option = "on"\n', encoding='utf-8')
    with _crash_mid_write(monkeypatch):
        with pytest.raises(OSError):
            launch_resolver._merge_pad_defaults(target)
    assert target.read_text(encoding='utf-8') == 'vice_some_user_option = "on"\n'
    assert _no_temp_files(tmp_path)


def test_vice_options_file_keeps_its_mode_and_link(tmp_path):
    from services import launch_resolver
    real = tmp_path / 'real.opt'
    real.write_text('vice_some_user_option = "on"\n', encoding='utf-8')
    real.chmod(0o600)
    link = tmp_path / 'VICE x64.opt'
    link.symlink_to(real)
    launch_resolver._merge_pad_defaults(link)
    assert link.is_symlink()
    assert 'vice_mapper_start' in real.read_text(encoding='utf-8')
    assert 'vice_some_user_option = "on"' in real.read_text(encoding='utf-8')
    assert stat.S_IMODE(real.stat().st_mode) == 0o600


# ---------------------------------------------------------------------------
# A07#4 and L18-C05: the player's per-game record
# ---------------------------------------------------------------------------

@pytest.fixture
def player(tmp_path, monkeypatch):
    monkeypatch.setattr('config.BASE_DIR', str(tmp_path / 'base'))
    from services import player
    return player


def test_player_record_survives_a_failed_write(player, monkeypatch):
    rec = player._record(7)
    rec['user']['cfg']['video_smooth'] = 'true'
    player._save_record(7, rec)
    rec['user']['cfg']['video_smooth'] = 'false'
    with _crash_mid_write(monkeypatch):
        with pytest.raises(OSError):
            player._save_record(7, rec)
    assert player._record(7)['user']['cfg'] == {'video_smooth': 'true'}
    assert _no_temp_files(player._game_file(7, 'json').parent)


def test_player_game_cfg_survives_a_failed_write(player, monkeypatch):
    path = player._game_file(7, 'cfg')
    player._write(path, {'video_smooth': 'true'})
    with _crash_mid_write(monkeypatch):
        with pytest.raises(OSError):
            player._write(path, {'video_smooth': 'false'})
        with pytest.raises(OSError):
            player._set_keys(path, {'video_smooth': 'false'})
    assert player._read(path) == {'video_smooth': 'true'}


def test_an_unreadable_player_record_is_logged(player, caplog):
    path = player._game_file(7, 'json')
    path.parent.mkdir(parents=True)
    path.write_text('{"user": {"cfg": {"video', encoding='utf-8')
    with caplog.at_level(logging.WARNING, logger='services.player'):
        rec = player._record(7)
    assert rec['user']['cfg'] == {}
    assert any('7' in r.getMessage() for r in caplog.records
               if r.name == 'services.player' and r.levelno >= logging.WARNING)


def test_a_missing_player_record_is_not_logged(player, caplog):
    with caplog.at_level(logging.WARNING, logger='services.player'):
        player._record(8)
    assert not [r for r in caplog.records if r.name == 'services.player']


def test_reset_removes_the_fbneo_cheat_copy(player, tmp_path):
    copy = tmp_path / 'system' / 'fbneo' / 'cheats' / 'sf2.ini'
    copy.parent.mkdir(parents=True)
    copy.write_text('[Cheat]\n', encoding='utf-8')
    rec = player._record(7)
    rec['fbneo_cheats'] = str(copy)
    player._save_record(7, rec)
    player.reset(7)
    assert not copy.exists(), 'Reset left the FBNeo cheat copy behind'
    assert not player._game_file(7, 'json').exists()


# ---------------------------------------------------------------------------
# A01#12: the avatar
# ---------------------------------------------------------------------------

def test_a_failed_avatar_save_keeps_the_current_one(admin_test_client, monkeypatch):
    import io
    from PIL import Image
    client, csrf = admin_test_client(user={'id': 937301, 'username': 'av373', 'role': 'admin'})
    avatars = os.path.join(config.IMAGE_PATH, 'avatars')
    os.makedirs(avatars, exist_ok=True)
    live = os.path.join(avatars, 'user_937301_avatar.png')
    with open(live, 'wb') as f:
        f.write(b'current picture')

    def _half_written(self, fp, *_a, **_k):
        with open(fp, 'wb') as f:
            f.write(b'half')
        _disk_full()
    buf = io.BytesIO()
    Image.new('RGB', (4, 4), 'red').save(buf, 'PNG')
    buf.seek(0)
    try:
        with monkeypatch.context() as m:
            m.setattr(Image.Image, 'save', _half_written)
            r = client.post('/api/users/avatar', headers={'X-CSRF-Token': csrf},
                            data={'avatar': (buf, 'new.png')},
                            content_type='multipart/form-data')
        assert r.status_code == 422
        with open(live, 'rb') as f:
            assert f.read() == b'current picture'
        assert _no_temp_files(avatars)
    finally:
        for name in os.listdir(avatars):
            if 'user_937301_' in name:
                os.remove(os.path.join(avatars, name))


def test_a_saved_avatar_is_readable_by_everyone(admin_test_client):
    import io
    from PIL import Image
    client, csrf = admin_test_client(user={'id': 937302, 'username': 'av373b', 'role': 'admin'})
    avatars = os.path.join(config.IMAGE_PATH, 'avatars')
    os.makedirs(avatars, exist_ok=True)
    buf = io.BytesIO()
    Image.new('RGB', (4, 4), 'red').save(buf, 'PNG')
    buf.seek(0)
    path = os.path.join(avatars, 'user_937302_avatar.png')
    try:
        r = client.post('/api/users/avatar', headers={'X-CSRF-Token': csrf},
                        data={'avatar': (buf, 'new.png')}, content_type='multipart/form-data')
        assert r.status_code == 200, r.get_json()
        with Image.open(path) as img:
            assert img.format == 'PNG'
        assert stat.S_IMODE(os.stat(path).st_mode) == 0o644
    finally:
        if os.path.isfile(path):
            os.remove(path)


# ---------------------------------------------------------------------------
# B11#11: scripts/apply_po_translations.py
# ---------------------------------------------------------------------------

def test_po_catalog_survives_a_failed_write(tmp_path, monkeypatch):
    from babel.messages.catalog import Catalog
    from babel.messages.pofile import write_po
    po_dir = tmp_path / 'translations' / 'de' / 'LC_MESSAGES'
    po_dir.mkdir(parents=True)
    cat = Catalog(locale='de')
    cat.add('Done', 'Fertig')
    with open(po_dir / 'messages.po', 'wb') as f:
        write_po(f, cat)
    before = (po_dir / 'messages.po').read_bytes()
    (tmp_path / 't.json').write_text(json.dumps({'Done': 'Erledigt'}), encoding='utf-8')
    script = _load_script('apply_po_translations')
    monkeypatch.setattr(script, '_REPO_ROOT', str(tmp_path))
    monkeypatch.setattr(sys, 'argv', ['x', 'de', str(tmp_path / 't.json')])

    def _half_written(f, *_a, **_k):
        f.write(b'msgid ""\nmsgstr ""\n')
        _disk_full()
    monkeypatch.setattr(script, 'write_po', _half_written)
    with pytest.raises(OSError):
        script.main()
    assert (po_dir / 'messages.po').read_bytes() == before
    assert _no_temp_files(po_dir)


# ---------------------------------------------------------------------------
# A14#5: deleting today's log in the viewer
# ---------------------------------------------------------------------------

def test_deleting_todays_log_keeps_new_lines(admin_test_client):
    import log_manager
    client, csrf = admin_test_client()
    log_manager.ensure_logs_dir()
    path = log_manager.get_log_filename('scraping')
    handler = logging.FileHandler(path, encoding='utf-8')
    try:
        handler.stream.write('old line\n')
        handler.flush()
        r = client.delete(f'/api/logs/delete/{os.path.basename(path)}',
                          headers={'X-CSRF-Token': csrf})
        assert r.status_code == 200, r.get_json()
        assert r.get_json().get('cleared') is True
        handler.stream.write('new line\n')
        handler.flush()
        assert os.path.isfile(path), 'the log open for writing was unlinked'
        with open(path, encoding='utf-8') as f:
            assert f.read() == 'new line\n'
    finally:
        handler.close()


def test_deleting_an_older_log_removes_it(admin_test_client):
    import log_manager
    client, csrf = admin_test_client()
    log_manager.ensure_logs_dir()
    path = os.path.join(log_manager.LOGS_DIR, 'scraping_2000-01-01.log')
    with open(path, 'w', encoding='utf-8') as f:
        f.write('old\n')
    r = client.delete('/api/logs/delete/scraping_2000-01-01.log',
                      headers={'X-CSRF-Token': csrf})
    assert r.status_code == 200, r.get_json()
    assert not r.get_json().get('cleared')
    assert not os.path.exists(path)


# ---------------------------------------------------------------------------
# B11#17: scripts/export_museum_seed.py catalog ids
# ---------------------------------------------------------------------------

def test_a_generated_catalog_id_never_repeats_a_stored_one():
    script = _load_script('export_museum_seed')
    conn = sqlite3.connect(':memory:')
    conn.row_factory = sqlite3.Row
    conn.executescript("""
        CREATE TABLE systems (id INTEGER PRIMARY KEY, folder TEXT);
        CREATE TABLE system_controllers (controller_id INTEGER, system_id INTEGER,
                                         is_default INTEGER);
        CREATE TABLE controllers (id INTEGER PRIMARY KEY, name TEXT, system_id INTEGER,
            image TEXT, catalog_id TEXT, kind TEXT, photo_credit TEXT, sort_order INTEGER,
            manufacturer TEXT, release_year INTEGER, description TEXT, button_layout TEXT);
        INSERT INTO systems VALUES (1, 'nes');
        INSERT INTO controllers (id, name, system_id) VALUES (1, 'Pad', 1);
        INSERT INTO controllers (id, name, system_id, catalog_id) VALUES (2, 'Other', 1, 'nes/pad');
    """)
    controllers, _missing = script.export_controllers(conn)
    ids = [c['catalog_id'] for c in controllers]
    assert len(ids) == len(set(ids)), ids
    assert dict(zip([c['key'] for c in controllers], ids))[2] == 'nes/pad'


# ---------------------------------------------------------------------------
# A05#10: a picture a scrape saves while an upscale encodes wins
# ---------------------------------------------------------------------------

def test_a_newer_picture_saved_during_the_encode_is_kept(tmp_path, monkeypatch):
    from PIL import Image
    from services import image_utils
    path = tmp_path / 'game.png'
    Image.new('RGB', (40, 300), 'red').save(path)

    def _identity():
        st = os.stat(path)
        return (st.st_ino, st.st_size, st.st_mtime_ns)
    seen = _identity()
    real_save = Image.Image.save

    def _scrape_lands_mid_encode(self, fp, *a, **k):
        if os.path.basename(str(fp)).startswith('.save_'):
            newer = tmp_path / 'newer.png'
            real_save(Image.new('RGB', (10, 10), 'blue'), newer)
            os.replace(newer, path)
        return real_save(self, fp, *a, **k)
    monkeypatch.setattr(Image.Image, 'save', _scrape_lands_mid_encode)
    image_utils.standardize_image(str(path), 'boxart', 100,
                                  still_wanted=lambda: _identity() == seen)
    monkeypatch.undo()
    with Image.open(path) as img:
        assert img.size == (10, 10), 'the upscale replaced a newer picture'
    assert _no_temp_files(tmp_path)
