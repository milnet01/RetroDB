"""PASS-59-845 batch G3: job and sync fixes from the December review."""
import json
import threading

import pytest


@pytest.fixture
def db():
    import app  # noqa: F401 — builds the throwaway schema
    from services.jobs.base import _get_conn
    conn = _get_conn()
    conn.execute("DELETE FROM job_queue")
    conn.commit()
    yield conn
    conn.execute("DELETE FROM job_queue")
    conn.commit()
    conn.close()


@pytest.fixture
def drops(monkeypatch):
    """Which listing caches were dropped."""
    from services import analytics, game_query
    seen = []
    monkeypatch.setattr(game_query, 'invalidate_filter_cache', lambda: seen.append('filter'))
    monkeypatch.setattr(analytics, 'invalidate_analytics_cache', lambda: seen.append('analytics'))
    return seen


def test_bulk_play_time_run_drops_the_listing_caches(monkeypatch, drops):
    from services.jobs import hltb_bulk
    monkeypatch.setattr(hltb_bulk, 'run_game_list_job', lambda *a, **k: None)
    hltb_bulk.HLTBBulkLookupJob()._worker()
    assert sorted(drops) == ['analytics', 'filter']


@pytest.mark.parametrize('fails', [False, True])
def test_mame_naming_drops_both_caches_however_it_ends(monkeypatch, drops, fails):
    from services.jobs import mame_names

    def rows(_conn):
        if fails:
            raise RuntimeError('GET /x?apikey=aaaaaaaaaaaa refused')
        return []

    monkeypatch.setattr(mame_names.mame_names, 'arcade_rows', rows)
    monkeypatch.setattr(mame_names, 'persist_job_start', lambda *a: None)
    monkeypatch.setattr(mame_names, 'persist_job_complete', lambda *a, **k: None)
    job = mame_names.MameNamesJob()
    job._worker([], None)
    assert sorted(drops) == ['analytics', 'filter']
    if fails:
        assert 'aaaaaaaaaaaa' not in job.get_status()['error']


def test_a_failed_game_list_job_reports_a_redacted_error():
    from services.jobs.base import run_game_list_job

    def prepare():
        raise RuntimeError('GET /x?apikey=aaaaaaaaaaaa refused')

    job = type('J', (), {})()
    job._lock = threading.Lock()
    run_game_list_job(job, 'x', 'X', prepare, dict, str, __import__('logging').getLogger('x'))
    assert 'aaaaaaaaaaaa' not in job.error_message


def test_the_outcome_list_is_cleared_outside_the_job_lock(monkeypatch, db):
    from services.jobs import bulk_scrape
    job = bulk_scrape.BulkScrapeJob()
    held = []
    monkeypatch.setattr(bulk_scrape, 'clear_outcomes', lambda: held.append(job._lock.locked()))
    monkeypatch.setattr(bulk_scrape, 'acquire_job_singleton_lock', lambda _n: 7)
    monkeypatch.setattr(job, '_new_worker', lambda: threading.Thread(target=lambda: None))
    assert job.start([1], None)['success']
    assert held == [False]


def test_one_corrupt_job_row_does_not_hide_the_others(db):
    from services.jobs.base import get_recoverable_jobs
    for params, when in (('{broken', '2026-01-01'), (json.dumps({'a': 1}), '2026-01-02')):
        db.execute("INSERT INTO job_queue (job_type, status, params, created_at, updated_at) "
                   "VALUES ('ra_sync', 'interrupted', ?, ?, ?)", (params, when, when))
    db.commit()
    assert [j['params'] for j in get_recoverable_jobs()] == [{'a': 1}]


def test_a_resumed_scrape_saves_its_restored_progress_at_once(monkeypatch, db):
    from services.jobs import bulk_scrape
    saved = []
    monkeypatch.setattr(bulk_scrape, 'persist_job_progress',
                        lambda _id, progress, conn=None: saved.append(progress['current']))
    job = bulk_scrape.BulkScrapeJob()
    job.game_ids = [None, None, None]
    job.current_index = 3
    job.success_count = 3
    job._run_scrape()
    assert saved[:1] == [3]


def test_the_lock_attribute_is_clear_before_the_lock_is_free(monkeypatch):
    from services.jobs import base
    job = type('J', (), {'_singleton_fd': 7})()
    seen = []
    monkeypatch.setattr(base, 'release_job_singleton_lock',
                        lambda _fd: seen.append(job._singleton_fd))
    base.release_singleton_fd(job)
    assert seen == [None]


def test_a_resumed_run_reads_more_ids_than_one_statement_holds():
    import sqlite3
    from services.jobs.checkpoint import resume_rows
    conn = sqlite3.connect(':memory:')
    conn.row_factory = sqlite3.Row
    conn.execute("CREATE TABLE g (id INTEGER PRIMARY KEY)")
    conn.executemany("INSERT INTO g VALUES (?)", [(i,) for i in range(1, 1201)])
    conn.setlimit(sqlite3.SQLITE_LIMIT_VARIABLE_NUMBER, 999)
    rows = resume_rows(conn, "SELECT id FROM g WHERE id IN ({ids})",
                       [None] + list(range(1, 1201)))
    assert rows[0] is None
    assert [r['id'] for r in rows[1:]] == list(range(1, 1201))


def test_no_queued_ra_job_starts_while_the_app_is_closing(monkeypatch):
    from services.jobs.ra_queue import RAQueue
    from services.jobs.base import shutdown_requested
    queue = RAQueue.__new__(RAQueue)
    queue._lock = threading.Lock()
    queue._items = [{'id': 1}]
    queue.busy = lambda: False
    queue._start_job = lambda *a, **k: pytest.fail('started during shutdown')
    shutdown_requested.set()
    try:
        assert queue.start_next() is None
    finally:
        shutdown_requested.clear()


def test_xbox_resume_without_a_key_keeps_the_saved_progress(monkeypatch):
    from services.jobs import platform_sync
    from scraper import scrape_xbox
    monkeypatch.setattr(scrape_xbox, 'load_tokens', lambda _u: None)
    job = platform_sync.XboxSyncJob()
    assert job.resume_from_params({'user_id': 1, 'game_ids': [1, 2]}, {'current': 1}) is False
    assert not job.running


@pytest.mark.parametrize('module, cls, params', [
    ('ra_sync', 'RASyncJob', {'system_id': 1, 'user_id': 1, 'game_ids': [1, 2]}),
    ('ra_refresh', 'RARefreshJob', {'game_ids': [1, 2]}),
])
def test_ra_resume_without_a_key_keeps_the_saved_progress(monkeypatch, module, cls, params):
    import importlib
    mod = importlib.import_module(f'services.jobs.{module}')
    monkeypatch.setattr(mod, '_get_ra_credentials', lambda *a: ('', ''))
    job = getattr(mod, cls)()
    assert job.resume_from_params(params, {'current': 1}) is False
    assert not job.running


def test_an_xbox_achievement_with_null_fields_is_stored_or_skipped():
    import sqlite3
    from services.jobs.platform_sync import _upsert_xbox_achievements
    written = []
    cursor = type('C', (), {'execute': lambda self, sql, args: written.append(args)})()
    count = _upsert_xbox_achievements(
        cursor, 1, [{'id': None}, {'id': 2, 'rewards': None, 'mediaAssets': None}], 1)
    assert count == 1 and written[0][2] == '2'


def test_cancel_ends_the_wait_for_a_hung_psn_title_list():
    from services.jobs import psn_refresh
    release = threading.Event()

    class Hung:
        def trophy_titles(self):
            release.wait(30)
            return iter(())

    job = psn_refresh.PSNRefreshJob()
    threading.Timer(0.3, setattr, (job, 'cancelled', True)).start()
    result = []
    waiter = threading.Thread(target=lambda: result.append(job._fetch_trophy_titles(Hung(), 300)),
                              daemon=True)
    waiter.start()
    waiter.join(10)
    try:
        assert result == [{}]
    finally:
        release.set()


def test_emulator_sign_out_survives_a_database_error(monkeypatch):
    import sqlite3
    from services import ra_standalone

    def broken(*_a):
        raise sqlite3.OperationalError('database is locked')

    monkeypatch.setattr(ra_standalone, 'query', broken)
    ra_standalone.sign_out('someone')


def test_two_evictions_of_one_ra_index_do_not_fail(monkeypatch):
    from services import achievement_linking as al

    class Raced(dict):
        def pop(self, key, *default):
            super().pop(key, None)          # another thread got there first
            return super().pop(key, *default)

    monkeypatch.setattr(al, '_RA_INDEXES', Raced({n: None for n in range(al._RA_INDEXES_MAX)}))
    assert al._ra_index([]) is not None


def test_ra_resume_drops_a_game_unlinked_since(db, monkeypatch):
    from services.jobs import ra_sync
    db.execute("INSERT OR IGNORE INTO systems (id, name, folder) VALUES (9846, 'G3R', 'g3r')")
    db.execute("INSERT INTO games (id, system_id, title, rom_path) "
               "VALUES (9846, 9846, 'Unlinked', 'g3r/a')")
    db.commit()
    saved = []
    monkeypatch.setattr(ra_sync, '_get_ra_credentials', lambda *a: ('u', 'k'))
    monkeypatch.setattr(ra_sync, 'persist_job_start',
                        lambda _t, params: saved.append(params['game_ids']))
    job = ra_sync.RASyncJob()
    job._user_id = 1
    job._resume_game_ids = [9846]
    try:
        job._run_sync()
    finally:
        db.execute("DELETE FROM games WHERE id = 9846")
        db.execute("DELETE FROM systems WHERE id = 9846")
        db.commit()
    assert saved == [[None]]


def test_a_failed_progress_clear_leaves_the_games_linked(monkeypatch):
    import contextlib
    import inspect
    import sqlite3
    from types import SimpleNamespace

    import app
    from routes import ra_sync
    ran = []

    def execute(sql, *_a):
        if 'DELETE' in sql:
            raise sqlite3.OperationalError('database is locked')
        ran.append(sql)

    monkeypatch.setattr(ra_sync, 'query', lambda *a, **k: [{'id': 1}])
    monkeypatch.setattr(ra_sync, 'get_db_with_context',
                        lambda: contextlib.nullcontext(SimpleNamespace(execute=execute)))
    with app.app.test_request_context(), pytest.raises(sqlite3.OperationalError):
        inspect.unwrap(ra_sync.api_clear_ra_data_system)(1)
    assert ran == []


@pytest.fixture
def steam_game(db):
    db.execute("INSERT OR IGNORE INTO systems (id, name, folder) VALUES (9847, 'G3S', 'g3s')")
    db.execute("INSERT INTO games (id, system_id, title, rom_path, steam_app_id) "
               "VALUES (9847, 9847, 'Steam', 'g3s/a', '10')")
    db.commit()
    yield
    db.execute("DELETE FROM games WHERE id = 9847")
    db.execute("DELETE FROM systems WHERE id = 9847")
    db.commit()


def test_a_broken_store_page_still_syncs_achievements(steam_game, monkeypatch):
    from scraper import scrape_steam
    from services.jobs import platform_sync

    def broken(_game):
        raise ValueError('bad store reply')

    asked = []
    monkeypatch.setattr(platform_sync, '_get_steam_credentials', lambda **k: ('key', 'sid'))
    monkeypatch.setattr(platform_sync, '_fill_from_steam_store', broken)
    monkeypatch.setattr(scrape_steam, 'get_owned_games', lambda *a: [])
    monkeypatch.setattr(scrape_steam, 'get_player_achievements',
                        lambda *a, **k: asked.append(a[2]))
    monkeypatch.setattr(platform_sync.shutdown_requested, 'wait', lambda _t: False)
    platform_sync.SteamSyncJob()._run_sync()
    assert '10' in [str(a) for a in asked]


def test_the_steam_account_message_is_built_outside_the_lock(steam_game, monkeypatch):
    from services.jobs import platform_sync
    job = platform_sync.SteamSyncJob()
    held = []
    monkeypatch.setattr(platform_sync, '_get_steam_credentials', lambda **k: (None, None))
    monkeypatch.setattr(platform_sync, '_fill_from_steam_store', lambda _g: None)
    monkeypatch.setattr(platform_sync, 'steam_account_problem',
                        lambda *a, **k: held.append(job._lock.locked()))
    monkeypatch.setattr(platform_sync.shutdown_requested, 'wait', lambda _t: False)
    job._run_sync()
    assert held == [False]


def test_one_users_broken_token_does_not_skip_the_rest(monkeypatch):
    from services import database, platform_tokens, psn_client
    from services.jobs.psn_keepalive import run_psn_keepalive

    def load(uid, _platform):
        if uid == 1:
            raise OSError('unreadable')
        return {'refresh_token_expires_at': 1}

    monkeypatch.setattr(psn_client, 'PSNAWP_AVAILABLE', True)
    monkeypatch.setattr(database, 'query',
                        lambda *a, **k: [{'uid': 1, 'npsso': 'n'}, {'uid': 2, 'npsso': 'n'}])
    monkeypatch.setattr(platform_tokens, 'load_tokens', load)
    assert run_psn_keepalive(now=100)[2:] == (1, 1)
