"""PASS-59-845, review batch G5: half-done changes and overwrites."""
import io
import os
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

import config
from services.database_init import ensure_user_tables, init_database


@pytest.fixture
def db(tmp_path, monkeypatch):
    path = str(tmp_path / 'roms.db')
    monkeypatch.setattr(config, 'DB_PATH', path)
    ensure_user_tables()
    init_database()

    def run(sql, *args):
        c = sqlite3.connect(path)
        rows = c.execute(sql, args).fetchall()
        c.commit()
        c.close()
        return rows

    run("INSERT OR REPLACE INTO systems (id, name, folder) VALUES (1, 'PlayStation', 'psx')")
    monkeypatch.setattr(config, 'IMAGE_PATH', str(tmp_path / 'images'))

    def add(game_id, **columns):
        columns = {'id': game_id, 'system_id': 1, 'title': f'Game {game_id}',
                   'rom_path': f'/roms/psx/{game_id}.chd', **columns}
        run(f"INSERT INTO games ({', '.join(columns)}) "
            f"VALUES ({', '.join('?' * len(columns))})", *columns.values())

    def fail_on(what, table):
        run(f"CREATE TRIGGER boom BEFORE {what} ON {table} "
            "BEGIN SELECT RAISE(ABORT, 'boom'); END")

    return SimpleNamespace(run=run, add=add, fail_on=fail_on, path=path)


def _post(client, csrf, url, **kwargs):
    return client.post(url, headers={'X-CSRF-Token': csrf}, **kwargs)


# --- changes a second writer or a failure must not undo -----------------------

def test_dedup_delete_keeps_a_screenshot_added_meanwhile(
        db, admin_test_client, monkeypatch):
    import routes.tools as tools
    client, csrf = admin_test_client()
    shots = Path(config.IMAGE_PATH) / 'screenshots'
    shots.mkdir(parents=True)
    for name in ('a.webp', 'b.webp'):
        (shots / name).write_bytes(b'x')
    db.add(1, screenshots='a.webp, b.webp')

    def add_meanwhile(*_a):
        db.run("UPDATE games SET screenshots = 'a.webp, b.webp, c.webp' WHERE id = 1")
        return False
    monkeypatch.setattr(tools, 'screenshot_used_elsewhere', add_meanwhile)
    monkeypatch.setitem(tools._rom_tool_tasks, 't', {
        'task_type': 'screenshot_dedup', 'results': {'groups': [{
            'game_id': 1,
            'duplicate_sets': [{'files': [{'filename': 'a.webp'}, {'filename': 'b.webp'}]}]}]}})

    resp = _post(client, csrf, '/api/rom-tools/screenshot-dedup/delete', json={
        'task_id': 't', 'deletions': [{'game_id': 1, 'filename': 'b.webp'}]})

    assert resp.status_code == 200, resp.get_json()
    assert db.run("SELECT screenshots FROM games")[0][0] == 'a.webp, c.webp'


def test_play_does_not_overwrite_a_status_set_by_hand_meanwhile(db, monkeypatch):
    from services import game_status
    db.add(1)
    game_status.set_by_hand(1, [1], 'completed')
    monkeypatch.setattr(game_status, 'query', lambda *a, **kw: None)

    for save_changed in (True, False):
        game_status.record_session(1, 1, None, 0, 3600, save_changed, False)

    assert db.run("SELECT status, set_by, ask_pending FROM user_game_status") == [
        ('completed', 'hand', 0)]


def test_disc_ids_are_not_stored_on_a_path_that_changed(db, monkeypatch):
    from services import standalone_settings
    db.add(1, rom_path=__file__)

    def read(_path, _folder):
        db.run("UPDATE games SET rom_path = '/other.chd' WHERE id = 1")
        return 'SLUS-1', None
    monkeypatch.setattr(standalone_settings, 'read_disc_ids', read)

    standalone_settings.disc_ids({'id': 1, 'rom_path': __file__, 'system_folder': 'psx'})

    assert db.run("SELECT disc_serial FROM games") == [(None,)]


def test_approve_all_skips_a_row_dropped_meanwhile(db, monkeypatch):
    from services import hltb_service
    for game_id in (1, 2):
        db.add(game_id)
        db.run("INSERT INTO hltb_pending_matches (game_id, reason) VALUES (?, 'x')", game_id)
    applied = []
    cls = next(v for v in vars(hltb_service).values()
               if isinstance(v, type) and hasattr(v, 'approve_all'))

    def apply(_self, row):
        applied.append(row['game_id'])
        db.run("DELETE FROM hltb_pending_matches WHERE game_id != ?", row['game_id'])
    monkeypatch.setattr(cls, '_apply', apply)

    assert cls().approve_all('all') == 1
    assert len(applied) == 1


def test_auto_link_leaves_a_game_marked_not_a_bonus_disc(db, admin_test_client, monkeypatch):
    import routes.bonus_discs as bonus
    client, csrf = admin_test_client()
    db.add(1, not_bonus_disc=1)
    monkeypatch.setattr(bonus, 'auto_detect_bonus_discs', lambda _s: {
        'detected': 1, 'games': [{'id': 1, 'base_title': None, 'system_id': 1}]})

    assert _post(client, csrf, '/api/bonus-discs/auto-link').status_code == 200

    assert db.run("SELECT COALESCE(is_bonus_disc, 0) FROM games") == [(0,)]


def test_job_history_older_than_the_window_is_swept(db):
    from services.jobs.base import sweep_old_job_history
    old = datetime.now(timezone.utc) - timedelta(days=1, seconds=5)
    db.run("INSERT INTO job_queue (job_type, status, created_at, updated_at, "
           "completed_at) VALUES ('x', 'completed', ?, ?, ?)", *[old.isoformat()] * 3)

    assert sweep_old_job_history(1) == 1


def test_restore_waits_for_a_full_psn_sync(db, admin_test_client, monkeypatch, tmp_path):
    import routes.settings as settings_routes
    import routes.trophies as trophies
    client, csrf = admin_test_client()
    (tmp_path / 'roms_backup_x.db').write_bytes(b'x')
    monkeypatch.setattr(settings_routes, 'backups_dir', lambda: str(tmp_path))
    monkeypatch.setitem(trophies._psn_sync_states, 1, {'running': True})

    assert _post(client, csrf, '/api/restore/roms_backup_x.db').status_code == 409


def test_a_failed_psn_profile_call_keeps_the_stored_level(db, monkeypatch):
    import routes.trophies as trophies
    db.run("INSERT INTO psn_sync_status (user_id, username, trophy_level, avatar_url) "
           "VALUES (1, 'me', 42, '/a.png')")

    def down():
        raise RuntimeError('PSN down')
    me = SimpleNamespace(online_id='me', trophy_summary=down, get_profile_legacy=down,
                         trophy_titles=lambda: [])

    trophies._run_psn_full_sync(SimpleNamespace(me=lambda: me), 1)

    assert db.run("SELECT trophy_level, avatar_url FROM psn_sync_status "
                  "WHERE user_id = 1") == [(42, '/a.png')]


def test_a_group_name_typed_during_a_sync_is_kept(db, monkeypatch):
    from services import psn_titles
    db.run("INSERT INTO psn_games (id, npwr_id, user_id, title) VALUES (1, 'N', 1, 'T')")
    db.run("INSERT INTO psn_trophies (psn_game_id, user_id, trophy_id, group_id, group_name, "
           "name) VALUES (1, 1, 0, 'default', 'Base Game', 'a')")
    client = SimpleNamespace(trophies=lambda **kw: [SimpleNamespace(trophy_id=0)])
    title = SimpleNamespace(title_name='T', title_platform=['PS4'], title_icon_url=None)

    def rename_meanwhile(*_a):
        db.run("UPDATE psn_trophies SET group_name = 'Mine', group_name_set_by_hand = 1")
    monkeypatch.setattr(psn_titles, '_download_trophy_icons', rename_meanwhile)
    monkeypatch.setattr(psn_titles, 'extract_psn_platform', lambda _t: 'PS4')
    monkeypatch.setattr(psn_titles, 'psn_trophy_counts',
                        lambda _t: dict.fromkeys(psn_titles._PSN_COUNT_COLUMNS))
    conn = sqlite3.connect(db.path)
    conn.row_factory = sqlite3.Row
    try:
        psn_titles.save_psn_game_trophies(client, 'N', {'id': 1}, title, conn, 1)
    finally:
        conn.close()

    assert db.run("SELECT group_name FROM psn_trophies") == [('Mine',)]


@pytest.mark.parametrize('url', ['/api/clear-ra-data', '/api/clear-ra-data/1'])
def test_clearing_ra_data_is_all_or_nothing(db, admin_test_client, url):
    client, csrf = admin_test_client()
    db.add(1, ra_game_id=9)
    db.run("INSERT INTO game_achievement_progress (game_id, user_id) VALUES (1, 1)")
    db.fail_on('DELETE', 'game_achievement_progress')

    assert _post(client, csrf, url).status_code == 500

    assert db.run("SELECT ra_game_id FROM games") == [(9,)]


def _controller(db, controller_id, name='Pad', **columns):
    columns = {'id': controller_id, 'name': name, **columns}
    db.run(f"INSERT INTO controllers ({', '.join(columns)}) "
           f"VALUES ({', '.join('?' * len(columns))})", *columns.values())


def test_a_failed_default_change_keeps_the_old_default(db, admin_test_client):
    client, csrf = admin_test_client()
    _controller(db, 90001)
    _controller(db, 90002, 'Other')
    db.run("INSERT INTO system_controllers (system_id, controller_id, is_default) "
           "VALUES (1, 90001, 1)")
    db.fail_on('INSERT', 'system_controllers')

    resp = _post(client, csrf, '/api/systems/1/default-controllers',
                 json={'controller_ids': [90002]})

    assert resp.status_code == 500
    assert db.run("SELECT is_default FROM system_controllers WHERE controller_id = 90001") == [(1,)]


def test_a_failed_controller_delete_keeps_its_systems(db, admin_test_client):
    client, csrf = admin_test_client()
    _controller(db, 90001)
    db.run("INSERT INTO system_controllers (system_id, controller_id) VALUES (1, 90001)")
    db.fail_on('DELETE', 'controllers')

    assert client.delete('/api/controllers/90001',
                         headers={'X-CSRF-Token': csrf}).status_code == 500

    assert db.run("SELECT COUNT(*) FROM system_controllers WHERE controller_id = 90001") == [(1,)]


def test_a_new_photo_leaves_a_renamed_controllers_shared_file_alone(db):
    from routes import museum
    _controller(db, 90001, image='90001.webp')
    _controller(db, 90002, 'Renamed', image='90001.webp')

    assert museum.own_photo_name(90001) != '90001.webp'
    assert museum.own_photo_name(90002) == '90002.webp'


def test_a_new_account_without_a_settings_row_is_not_created(db, admin_test_client):
    client, csrf = admin_test_client()
    db.fail_on('INSERT', 'user_settings')

    resp = _post(client, csrf, '/api/users/create', json={
        'username': 'sam', 'password': 'a long enough password', 'role': 'editor'})

    assert resp.status_code == 500, resp.get_json()
    assert db.run("SELECT COUNT(*) FROM users WHERE username = 'sam'") == [(0,)]


def test_a_failed_avatar_save_keeps_the_old_picture(db, admin_test_client):
    from PIL import Image
    client, csrf = admin_test_client()
    avatars = Path(config.IMAGE_PATH) / 'avatars'
    avatars.mkdir(parents=True)
    (avatars / 'user_1_avatar.jpg').write_bytes(b'old')
    db.run("INSERT OR IGNORE INTO users (id, username, password_hash) VALUES (1, 'a', 'x')")
    db.run("INSERT OR IGNORE INTO user_settings (user_id) VALUES (1)")
    db.fail_on('UPDATE', 'user_settings')
    picture = io.BytesIO()
    Image.new('RGB', (10, 10)).save(picture, 'PNG')
    picture.seek(0)

    with pytest.raises(sqlite3.IntegrityError):
        _post(client, csrf, '/api/users/avatar', data={'avatar': (picture, 'me.png')},
              content_type='multipart/form-data')

    assert (avatars / 'user_1_avatar.jpg').exists()


def test_a_failed_edit_credits_nobody(db, admin_test_client):
    client, csrf = admin_test_client()
    db.add(1)
    db.fail_on('UPDATE OF developer', 'games')

    resp = _post(client, csrf, '/api/game/1/edit',
                 json={'developer': 'Me', 'esrb_rating': 'E'})

    assert resp.status_code == 500
    assert db.run("SELECT scrape_history FROM games") == [(None,)]


def test_a_failed_title_reset_leaves_the_games_scraped(db, monkeypatch):
    from services import game_cleanup
    db.add(1, scraped=1, developer='Someone')

    def fail(*_a):
        raise RuntimeError('boom')
    monkeypatch.setattr(game_cleanup, 'reset_game_title_from_filename', fail)

    with pytest.raises(RuntimeError):
        game_cleanup.clear_scraped_data()

    assert db.run("SELECT scraped, developer FROM games") == [(1, 'Someone')]
