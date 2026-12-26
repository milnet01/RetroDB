"""Batch 30 (PASS-59-389, PASS-59-390): trophy and achievement syncs.

A04#3 / PF05#3  the Steam schema is fetched before the game's first write.
PF05#5          a single PSN game sync downloads trophy icons a few at a time.
PF05#9          the full PSN sync links titles through an index built once.
A04#13          a cancel or shutdown during the PSN title fetch is not a failure.
PF05#8          the bulk refresh skips the group-name call for a game without DLC.
PF05#14         a game missing from the PSN title list costs no rate-limit wait.
"""
import threading
import time
from types import SimpleNamespace

import pytest

from scraper import scrape_steam
from services.jobs import platform_sync
from tests.test_pass59_218_steam_import import sync  # noqa: F401 — fixture
from tests.test_pass59_371_hltb_psn import _Client, _bulk_refresh, _trophy
from tests.test_pass59_psn_counts import NPWR, _title
from tests.test_pass59_psn_counts import db as psn_db  # noqa: F401 — fixture


# --- Steam: no network while the write lock is held ---------------------------

def test_steam_schema_is_fetched_before_the_games_first_write(sync, monkeypatch):  # noqa: F811
    with sync.conn() as c:
        c.executescript("""
            CREATE TABLE game_achievement_progress (game_id INTEGER, user_id INTEGER,
                earned_achievements INTEGER, total_achievements INTEGER,
                completion_percentage REAL, last_synced TEXT, steam_app_id TEXT,
                source TEXT, UNIQUE (game_id, user_id));
            CREATE TABLE steam_achievements (game_id INTEGER, user_id INTEGER,
                apiname TEXT, name TEXT, description TEXT, icon_url TEXT DEFAULT '',
                icon_locked_url TEXT, achieved INTEGER, unlock_time INTEGER,
                hidden INTEGER DEFAULT 0, lang TEXT DEFAULT '',
                UNIQUE (game_id, apiname, user_id));
        """)
    conns = []
    opener = platform_sync._get_conn

    def _conn():
        conns.append(opener())
        return conns[-1]
    in_transaction = []

    def schema(*_a, **_k):
        in_transaction.append(conns[-1].in_transaction)  # the sync's write connection
        return [{'name': 'A', 'displayName': 'First', 'icon': 'i.png', 'icongray': 'g.png'}]
    monkeypatch.setattr(platform_sync, '_get_conn', _conn)
    monkeypatch.setattr(scrape_steam, 'get_owned_games', lambda *a: [])
    monkeypatch.setattr(scrape_steam, 'get_player_achievements', lambda *a, **k: {
        'earned': 1, 'total': 1, 'achievements': [{'apiname': 'A', 'achieved': 1}]})
    monkeypatch.setattr(scrape_steam, 'get_achievement_schema', schema)
    job = sync.run()
    assert job.success_count == 2
    assert in_transaction == [False, False]
    with sync.conn() as c:
        assert c.execute("SELECT COUNT(*) FROM steam_achievements WHERE name = 'First'").fetchone()[0] == 2
        assert c.execute("SELECT COUNT(*) FROM game_achievement_progress").fetchone()[0] == 2


# --- PSN single-game sync: icons downloaded a few at a time -------------------

def test_single_psn_sync_downloads_trophy_icons_in_parallel(psn_db, monkeypatch, admin_test_client):  # noqa: F811
    import routes.trophies as trophies
    title = _title()
    title.title_platform = frozenset({'PS4'})
    trophy_list = [SimpleNamespace(trophy_id=n, trophy_group_id='default', trophy_name=f'T{n}',
                                   trophy_detail='', trophy_icon_url=f'https://x.test/{n}.png')
                   for n in range(8)]
    me = SimpleNamespace(trophy_titles=lambda: [title], trophies=lambda **_k: trophy_list,
                         trophy_groups_summary=lambda *a, **k: SimpleNamespace())
    monkeypatch.setattr(trophies, 'get_psn_client', lambda: (SimpleNamespace(me=lambda: me), None))
    lock = threading.Lock()
    state = {'now': 0, 'most': 0}
    fetched = []

    def download(npwr_id, url, trophy_id=None):
        with lock:
            state['now'] += 1
            state['most'] = max(state['most'], state['now'])
        time.sleep(0.05)
        with lock:
            state['now'] -= 1
            fetched.append(trophy_id)
        return 'x.png'
    monkeypatch.setattr('services.psn_titles.download_psn_trophy_image', download)
    client, csrf = admin_test_client()
    resp = client.post(f'/api/psn/sync/{NPWR}', headers={'X-CSRF-Token': csrf})
    assert resp.status_code == 200
    assert sorted(fetched) == list(range(8))
    assert state['most'] > 1
    stored = psn_db.execute("SELECT COUNT(*) FROM psn_trophies t JOIN psn_games p "
                            "ON p.id = t.psn_game_id WHERE p.npwr_id = ?", (NPWR,)).fetchone()[0]
    assert stored == 8
    psn_db.execute("DELETE FROM psn_trophies WHERE psn_game_id = "
                   "(SELECT id FROM psn_games WHERE npwr_id = ?)", (NPWR,))
    psn_db.commit()


def test_single_psn_sync_stops_reading_the_title_list_at_its_game(psn_db, monkeypatch, admin_test_client):  # noqa: F811
    """PASS-59-254: Sony's list comes a page at a time; the pages after the
    game are not asked for."""
    title = _title()
    title.title_platform = frozenset({'PS4'})
    read_on = []

    def pages():
        yield SimpleNamespace(np_communication_id='NPWR00001_00')
        yield title
        read_on.append(True)
        yield SimpleNamespace(np_communication_id='NPWR00002_00')
    me = SimpleNamespace(trophy_titles=pages, trophies=lambda **_k: [],
                         trophy_groups_summary=lambda *a, **k: SimpleNamespace())
    monkeypatch.setattr('routes.trophies.get_psn_client',
                        lambda: (SimpleNamespace(me=lambda: me), None))
    monkeypatch.setattr('services.psn_titles.download_psn_trophy_image', lambda *a, **k: None)
    client, csrf = admin_test_client()
    resp = client.post(f'/api/psn/sync/{NPWR}', headers={'X-CSRF-Token': csrf})
    assert resp.status_code == 200
    assert read_on == []


# --- PSN full sync: link lookups built once -----------------------------------

class _CountedTitle(str):
    compares = 0

    def __eq__(self, other):
        _CountedTitle.compares += 1
        return str.__eq__(self, other)

    __hash__ = str.__hash__


def test_psn_link_lookup_does_not_walk_every_game(monkeypatch):
    import routes.trophies as trophies
    clean = trophies._clean_title_for_matching
    rows = [(n, 'ps4', f'Other Game {n}') for n in range(200)] + [(999, 'ps4', 'Wanted Game')]
    monkeypatch.setattr(trophies, '_clean_title_for_matching', lambda t: _CountedTitle(clean(t)))
    index = trophies._psn_link_candidates(rows)
    monkeypatch.setattr(trophies, '_clean_title_for_matching', clean)
    _CountedTitle.compares = 0
    assert trophies._psn_link_for('Wanted Game', 'ps4', index) == 999
    assert _CountedTitle.compares <= 2


def test_psn_link_keeps_its_matching_order():
    from routes.trophies import _psn_link_candidates, _psn_link_for
    index = _psn_link_candidates([(1, 'ps3', 'Shared Game'), (2, 'ps4', 'Shared Game'),
                                  (3, 'ps3', 'Uncharted 2: Among Thieves')])
    assert _psn_link_for('Shared Game', 'ps4', index) == 2
    assert _psn_link_for('Shared Game', 'psvita', index) == 1
    assert _psn_link_for('Uncharted 2', 'ps3', index) == 3
    assert _psn_link_for('Nothing Here', 'ps3', index) is None


# --- PSN bulk refresh ----------------------------------------------------------

@pytest.fixture
def refresh(monkeypatch):
    """Runs PSNRefreshJob._run_refresh against a fake PSN client."""
    from services.jobs import base, psn_refresh
    done, waits = [], []
    monkeypatch.setattr(psn_refresh, 'persist_job_start', lambda *a: 'pid')
    monkeypatch.setattr(psn_refresh, 'persist_job_progress', lambda *a: None)
    monkeypatch.setattr(psn_refresh, 'persist_job_complete',
                        lambda _pid, status='completed', error=None: done.append((status, error)))
    monkeypatch.setattr(psn_refresh, 'release_singleton_fd', lambda *a: None)
    stop = threading.Event()
    monkeypatch.setattr(base, 'shutdown_requested', stop)
    monkeypatch.setattr(psn_refresh, 'shutdown_requested',
                        SimpleNamespace(is_set=stop.is_set, wait=lambda s: waits.append(s) or False))

    def run(titles, npwr_ids=(NPWR,)):
        job = psn_refresh.PSNRefreshJob()
        job._user_id = 1
        job.npwr_ids = list(npwr_ids)
        job.running = True
        client = SimpleNamespace(trophy_titles=lambda: titles(job))
        monkeypatch.setattr('services.psn_client.create_psn_client',
                            lambda *a, **k: (SimpleNamespace(me=lambda: client), None))
        job._run_refresh()
        return job
    return SimpleNamespace(run=run, done=done, waits=waits, stop=stop)


def test_cancel_during_the_title_fetch_is_not_a_failure(refresh):
    def titles(job):
        job.cancelled = True
        yield SimpleNamespace(np_communication_id=NPWR)
    job = refresh.run(titles)
    assert refresh.done == [('cancelled', None)]
    assert not job.error_message


def test_shutdown_during_the_title_fetch_stays_resumable(refresh):
    def titles(_job):
        refresh.stop.set()
        return iter(())
    job = refresh.run(titles)
    assert refresh.done == [('interrupted', None)]
    assert not job.error_message


def test_a_game_missing_from_the_title_list_costs_no_wait(refresh, psn_db):  # noqa: F811
    job = refresh.run(lambda _job: iter([SimpleNamespace(np_communication_id='NPWR99999_00')]))
    assert job.skipped_count == 1
    assert refresh.waits == []
    assert refresh.done == [('completed', None)]


class _CountingClient(_Client):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.group_calls = 0

    def trophy_groups_summary(self, *a, **k):
        self.group_calls += 1
        return super().trophy_groups_summary(*a, **k)


def test_bulk_refresh_skips_the_group_call_without_dlc(psn_db):  # noqa: F811
    client = _CountingClient([_trophy(1, 'default'), _trophy(2, None)], {'default': 'Sony Name'})
    names = _bulk_refresh(psn_db, client)
    assert client.group_calls == 0
    assert set(names.values()) == {'Base Game'}


def test_bulk_refresh_still_names_dlc_groups(psn_db):  # noqa: F811
    client = _CountingClient([_trophy(1, 'default'), _trophy(2, '001')], {'001': 'The Expansion'})
    names = _bulk_refresh(psn_db, client)
    assert client.group_calls == 1
    assert names == {'default': 'Base Game', '001': 'The Expansion'}
