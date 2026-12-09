"""PASS-59-371 (part 2): achievement syncs and job hand-offs keep stored data.

A04#12 / A09b#4  a failed Steam schema call keeps stored icons and text.
A12#8            a single RA sync labels the row as RetroAchievements.
A04#2            resuming RA Refresh waits while an RA Sync runs.
A03#4            a shutdown does not start the next queued bulk scrape.
A03#13           MAME names commits on schedule however few rows change.

No network call is made: replies are built by hand.
"""
import sqlite3
import threading

from tests.test_pass59_209_hltb import _game, db  # noqa: F401 — fixture


def _steam_row(db):  # noqa: F811
    return db.execute("SELECT name, description, icon_url, icon_locked_url, achieved "
                      "FROM steam_achievements WHERE apiname = 'ACH_1'").fetchone()


def _upsert(db, monkeypatch, schema):  # noqa: F811
    from scraper import scrape_steam
    from services.jobs.platform_sync import _upsert_steam_achievements
    monkeypatch.setattr(scrape_steam, 'get_achievement_schema', lambda *_a: schema)
    game_id = db.execute("SELECT id FROM games").fetchone()['id']
    _upsert_steam_achievements(db.cursor(), game_id, 10, 'key',
                               {'achievements': [{'apiname': 'ACH_1', 'achieved': 1,
                                                  'unlocktime': 5}]}, 1)
    db.commit()
    return game_id


def _seed_steam(db):  # noqa: F811
    game_id = _game(db, 'Half-Life')
    db.execute("""INSERT INTO steam_achievements (game_id, user_id, apiname, name, description,
                                                  icon_url, icon_locked_url, achieved)
                  VALUES (?, 1, 'ACH_1', 'Nice Name', 'Stored text', 'https://i/on.jpg',
                          'https://i/off.jpg', 0)""", (game_id,))
    db.commit()


def test_failed_steam_schema_keeps_icons_and_text(db, monkeypatch):  # noqa: F811
    _seed_steam(db)
    _upsert(db, monkeypatch, [])
    row = _steam_row(db)
    assert tuple(row) == ('Nice Name', 'Stored text', 'https://i/on.jpg', 'https://i/off.jpg', 1)


def test_a_good_steam_schema_still_updates_icons_and_text(db, monkeypatch):  # noqa: F811
    _seed_steam(db)
    # The schema is asked only for a row with no icon (PASS-59-414 PF03b#11).
    db.execute("UPDATE steam_achievements SET icon_url = ''")
    db.commit()
    _upsert(db, monkeypatch, [{'name': 'ACH_1', 'displayName': 'New Name',
                               'description': 'New text', 'icon': 'https://i/new.jpg',
                               'icongray': 'https://i/newoff.jpg'}])
    row = _steam_row(db)
    assert tuple(row) == ('New Name', 'New text', 'https://i/new.jpg', 'https://i/newoff.jpg', 1)


def test_single_ra_sync_labels_the_row_as_ra(monkeypatch, admin_test_client):
    import os

    import routes.achievements as achievements
    from scraper import retroachievements
    client, csrf = admin_test_client()  # imports app, which builds the schema
    conn = sqlite3.connect(os.environ['RETRODB_DB_PATH'])
    conn.row_factory = sqlite3.Row
    system_id = conn.execute("INSERT INTO systems (name, folder) VALUES "
                             "('RA Label Test', 'ra_label_test')").lastrowid
    game_id = conn.execute("INSERT INTO games (system_id, title, rom_path, ra_game_id) "
                           "VALUES (?, 'Sonic', 'ra_label_test/sonic.md', 77)",
                           (system_id,)).lastrowid
    conn.execute("INSERT OR IGNORE INTO users (id, username, password_hash, role) "
                 "VALUES (1, 'admin-stub', 'x', 'admin')")
    conn.execute("""INSERT INTO game_achievement_progress (game_id, user_id, earned_achievements,
                                                          total_achievements, source)
                    VALUES (?, 1, 3, 10, 'steam')""", (game_id,))
    conn.commit()
    monkeypatch.setattr(achievements, 'get_user_ra_credentials', lambda: ('me', 'key'))
    monkeypatch.setattr(retroachievements, 'get_user_game_progress_custom',
                        lambda *_a: {'unlocked_count': 5, 'achievement_count': 20})
    try:
        resp = client.post(f'/api/achievements/sync/{game_id}', headers={'X-CSRF-Token': csrf})
        assert resp.status_code == 200, resp.get_data(as_text=True)
        row = conn.execute("SELECT source, ra_game_id, earned_achievements "
                           "FROM game_achievement_progress WHERE game_id = ?", (game_id,)).fetchone()
        assert tuple(row) == ('ra', 77, 5)
    finally:
        conn.execute("DELETE FROM game_achievement_progress WHERE game_id = ?", (game_id,))
        conn.execute("DELETE FROM games WHERE id = ?", (game_id,))
        conn.execute("DELETE FROM systems WHERE id = ?", (system_id,))
        conn.commit()
        conn.close()


def test_ra_refresh_resume_waits_while_ra_sync_runs(monkeypatch):
    from services import jobs
    from services.jobs import ra_refresh
    monkeypatch.setattr(jobs.ra_sync_job, 'get_status',
                        lambda: {'running': True, 'completed': False})
    monkeypatch.setattr(ra_refresh, 'try_acquire_singleton_or_warn', lambda _name: 99)
    monkeypatch.setattr(ra_refresh, 'acquire_job_singleton_lock', lambda _name: 99)
    monkeypatch.setattr(ra_refresh, 'release_singleton_fd', lambda _job: None)
    for progress in ({'current': 1}, None):
        job = ra_refresh.RARefreshJob()
        job._run_refresh = lambda: None
        assert job.resume_from_params({'system_id': None, 'game_ids': [1, 2, 3]},
                                      progress=progress) is False
        assert job.running is False


def test_shutdown_does_not_start_the_next_queued_scrape(monkeypatch):
    from services.jobs import bulk_scrape
    stopping = threading.Event()
    stopping.set()
    removed = []
    monkeypatch.setattr(bulk_scrape, 'shutdown_requested', stopping)
    monkeypatch.setattr(bulk_scrape, 'remove_queued_job', removed.append)
    job = bulk_scrape.BulkScrapeJob()
    started = []
    job._start_worker = lambda: started.append(True)
    queued = {'job_id': 'q1', 'game_ids': [1, 2], 'system_id': 3, 'db_queue_id': 41}
    job._queue = [queued]
    assert job._start_next_queued() is False
    assert job._queue == [queued] and removed == [] and started == []


def test_ra_sync_resume_waits_while_ra_refresh_runs(monkeypatch):
    from services import jobs
    from services.jobs import ra_sync
    monkeypatch.setattr(jobs.ra_refresh_job, 'get_status',
                        lambda: {'running': True, 'completed': False})
    monkeypatch.setattr(ra_sync, 'try_acquire_singleton_or_warn', lambda _name: 99)
    monkeypatch.setattr(ra_sync, 'acquire_job_singleton_lock', lambda _name: 99)
    monkeypatch.setattr(ra_sync, 'release_singleton_fd', lambda _job: None)
    params = {'system_id': 4, 'system_name': 'SNES', 'game_ids': [1, 2, 3], 'user_id': 1}
    for progress in ({'current': 1}, None):
        job = ra_sync.RASyncJob()
        job._run_sync = lambda: None
        assert job.resume_from_params(params, progress=progress) is False
        assert job.running is False


def test_mame_names_commits_while_few_rows_change(monkeypatch):
    """A03#13: one change early must not keep the write open for the whole apply."""
    from services import mame_names
    from services.jobs import mame_names as job_module
    conn = sqlite3.connect(':memory:')
    conn.execute("CREATE TABLE t (n INTEGER)")
    commits = []
    monkeypatch.setattr(mame_names, 'set_name', lambda row: row['n'])
    monkeypatch.setattr(mame_names, 'changes_for',
                        lambda row, *_a: {'year': '1990'} if row['n'] == 0 else {})
    monkeypatch.setattr(mame_names, 'apply_changes',
                        lambda c, _gid, _ch: c.execute("INSERT INTO t VALUES (1)"))
    monkeypatch.setattr(job_module, '_commit_with_retry',
                        lambda c: commits.append(True) or c.commit())
    rows = [{'id': n, 'n': n} for n in range(job_module._COMMIT_EVERY * 2 + 5)]
    job_module.MameNamesJob()._apply(conn, rows, {}, {})
    assert commits and not conn.in_transaction
