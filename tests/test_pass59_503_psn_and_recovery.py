"""PASS-59-503 (part a): the PSN image downloads, the startup recovery of
interrupted jobs, job progress saving and the full PSN sync each run for real.

Only the network edge (requests.get, DNS, the PSN client, the icon download
of the sync) is faked; the throwaway database is the one the other tests use.
"""
import json
import os
import sqlite3
from types import SimpleNamespace

import pytest


# ---------------------------------------------------------------- PSN images

class _Resp:
    status_code = 200

    def __init__(self, chunks, then_raise=None):
        self._chunks = chunks
        self._then_raise = then_raise
        self.headers = {}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def iter_content(self, chunk_size=8192):
        yield from self._chunks
        if self._then_raise:
            raise self._then_raise


@pytest.fixture
def net(tmp_path, monkeypatch):
    import config
    import requests
    import services.ssrf as ssrf
    monkeypatch.setattr(config, 'IMAGE_PATH', str(tmp_path / 'images'))
    state = SimpleNamespace(resp=_Resp([b'x' * 10]), root=tmp_path / 'images')
    monkeypatch.setattr(requests, 'get', lambda url, **kw: state.resp)
    monkeypatch.setattr(ssrf.socket, 'getaddrinfo', lambda host, *a, **k: [
        (2, 1, 6, '', ('93.184.216.34', 0))])
    monkeypatch.setattr(requests, 'head',
                        lambda *a, **k: SimpleNamespace(status_code=200, headers={}))
    return state


def _cut_off():
    return _Resp([b'partial'], then_raise=ConnectionError('connection dropped'))


def test_a_cut_off_trophy_image_leaves_no_file_and_is_fetched_again(net):
    from services.jobs.base import _download_psn_trophy_image
    net.resp = _cut_off()
    assert _download_psn_trophy_image('NPWR503_00', 'https://cdn.example/a.png', 7) is None
    assert not list(net.root.rglob('TROP007.PNG'))
    assert not list(net.root.rglob('*.part'))
    # The next sync gets a whole file, because no half file blocked it.
    net.resp = _Resp([b'whole-image'])
    assert _download_psn_trophy_image('NPWR503_00', 'https://cdn.example/a.png', 7) == 'TROP007.PNG'
    assert (net.root / 'trophies' / 'NPWR503_00' / 'TROP007.PNG').read_bytes() == b'whole-image'


def test_an_image_already_on_disk_is_not_downloaded_again(net):
    from services.jobs.base import _download_psn_trophy_image
    assert _download_psn_trophy_image('NPWR503_00', 'https://cdn.example/a.png') == 'ICON0.PNG'
    net.resp = _Resp([b'DIFFERENT'])
    assert _download_psn_trophy_image('NPWR503_00', 'https://cdn.example/a.png') == 'ICON0.PNG'
    assert (net.root / 'trophies' / 'NPWR503_00' / 'ICON0.PNG').read_bytes() == b'x' * 10


def test_a_cut_off_avatar_keeps_the_old_picture(net):
    from services.jobs.base import _download_psn_avatar
    url = _download_psn_avatar('Bob', 'https://cdn.example/me.png')
    assert url.startswith('/static/images/avatars/psn_bob.png?t=')
    avatar = net.root / 'avatars' / 'psn_bob.png'
    assert avatar.read_bytes() == b'x' * 10
    net.resp = _cut_off()
    assert _download_psn_avatar('Bob', 'https://cdn.example/me.png') is None
    assert avatar.read_bytes() == b'x' * 10
    assert not list(net.root.rglob('*.part'))


def test_an_avatar_that_sony_refuses_is_none(net):
    from services.jobs.base import _download_psn_avatar
    net.resp = _Resp([b'x'])
    net.resp.status_code = 403
    assert _download_psn_avatar('Bob', 'https://cdn.example/me.png') is None
    assert not list(net.root.rglob('psn_bob*'))


# ------------------------------------------------- job recovery and progress

@pytest.fixture
def jobs_db():
    import app  # noqa: F401 — builds the throwaway schema
    c = sqlite3.connect(os.environ['RETRODB_DB_PATH'])
    c.row_factory = sqlite3.Row
    # Rows other tests left behind; put them back as they were afterwards.
    before = [tuple(r) for r in c.execute(
        "SELECT id, status FROM job_queue WHERE status IN ('running','queued','resuming')")]
    made = []
    yield c, made
    if made:
        c.execute(f"DELETE FROM job_queue WHERE id IN ({','.join('?' * len(made))})", made)
    for job_id, status in before:
        c.execute("UPDATE job_queue SET status = ? WHERE id = ?", (status, job_id))
    c.commit()
    c.close()


def _add_job(c, made, status, progress=None):
    cur = c.execute(
        "INSERT INTO job_queue (job_type, status, progress, created_at, updated_at) "
        "VALUES ('psn_refresh', ?, ?, 't', 't')", (status, progress))
    c.commit()
    made.append(cur.lastrowid)
    return cur.lastrowid


def _status(c, job_id):
    return c.execute("SELECT status FROM job_queue WHERE id = ?", (job_id,)).fetchone()[0]


def test_startup_recovery_marks_every_orphaned_job_interrupted(jobs_db):
    from services.jobs.base import mark_jobs_interrupted
    c, made = jobs_db
    running = _add_job(c, made, 'running')
    queued = _add_job(c, made, 'queued')
    resuming = _add_job(c, made, 'resuming')
    done = _add_job(c, made, 'completed')
    failed = _add_job(c, made, 'failed')
    affected = mark_jobs_interrupted()
    by_id = {a['id']: a for a in affected}
    assert {running: 'running', queued: 'queued', resuming: 'resuming'} == {
        i: by_id[i]['status'] for i in (running, queued, resuming)}
    assert done not in by_id and failed not in by_id
    assert [_status(c, i) for i in (running, queued, resuming)] == ['interrupted'] * 3
    assert _status(c, done) == 'completed'
    assert _status(c, failed) == 'failed'


def test_startup_recovery_returns_nothing_when_the_database_fails(monkeypatch):
    import services.jobs.base as base

    def boom():
        raise sqlite3.OperationalError('unable to open')
    monkeypatch.setattr(base, '_get_conn', boom)
    assert base.mark_jobs_interrupted() == []


def test_saved_progress_is_read_back_from_the_row(jobs_db):
    from services.jobs.base import persist_job_start, persist_job_progress
    c, made = jobs_db
    job_id = persist_job_start('psn_refresh', {'user_id': 5})
    made.append(job_id)
    other = _add_job(c, made, 'running', json.dumps({'current': 1, 'total': 9}))
    persist_job_progress(job_id, {'current': 3, 'total': 10, 'current_item': 'Game'})
    row = c.execute("SELECT progress, params, updated_at, created_at FROM job_queue "
                    "WHERE id = ?", (job_id,)).fetchone()
    assert json.loads(row['progress']) == {'current': 3, 'total': 10, 'current_item': 'Game'}
    assert json.loads(row['params']) == {'user_id': 5}
    assert row['updated_at'] != row['created_at']
    untouched = c.execute("SELECT progress FROM job_queue WHERE id = ?", (other,)).fetchone()[0]
    assert json.loads(untouched) == {'current': 1, 'total': 9}


def test_saved_progress_on_a_shared_connection_is_committed(jobs_db):
    from services.jobs.base import persist_job_start, persist_job_progress, _get_conn
    c, made = jobs_db
    job_id = persist_job_start('psn_refresh')
    made.append(job_id)
    shared = _get_conn()
    try:
        persist_job_progress(job_id, {'current': 4, 'total': 8}, conn=shared)
    finally:
        shared.close()
    got = c.execute("SELECT progress FROM job_queue WHERE id = ?", (job_id,)).fetchone()[0]
    assert json.loads(got) == {'current': 4, 'total': 8}


def test_progress_for_no_job_writes_nothing(jobs_db):
    from services.jobs.base import persist_job_progress
    c, made = jobs_db
    row = _add_job(c, made, 'running', json.dumps({'current': 2}))
    persist_job_progress(None, {'current': 99})
    assert json.loads(c.execute("SELECT progress FROM job_queue WHERE id = ?",
                                (row,)).fetchone()[0]) == {'current': 2}


# ------------------------------------------------------- the full PSN sync

OWNER, OTHER = 59503, 59504
NPWR_A, NPWR_B = 'NPWR59503_00', 'NPWR59503_01'


@pytest.fixture
def sync_db():
    import app  # noqa: F401
    import routes.trophies as trophies_mod
    c = sqlite3.connect(os.environ['RETRODB_DB_PATH'])
    c.row_factory = sqlite3.Row

    def clean():
        for uid in (OWNER, OTHER):
            c.execute("DELETE FROM psn_games WHERE user_id = ?", (uid,))
            c.execute("DELETE FROM psn_sync_status WHERE user_id = ?", (uid,))
        c.execute("DELETE FROM users WHERE id IN (?, ?)", (OWNER, OTHER))
        c.commit()
    clean()
    for uid in (OWNER, OTHER):
        c.execute("INSERT INTO users (id, username, password_hash, role) "
                  "VALUES (?, ?, 'x', 'user')", (uid, f'psn503-{uid}'))
    # The other person's sync is in flight and has a row of their own.
    c.execute("INSERT INTO psn_sync_status (user_id, username, sync_in_progress, "
              "trophy_level, avatar_url) VALUES (?, 'other-online', 1, 77, '/other.png')",
              (OTHER,))
    c.execute("INSERT INTO psn_games (npwr_id, user_id, title, platform) "
              "VALUES (?, ?, 'Other Persons Title', 'PS4')", (NPWR_A, OTHER))
    c.commit()
    with trophies_mod._psn_sync_lock:
        trophies_mod._psn_sync_states.pop(OWNER, None)
    yield c
    clean()
    with trophies_mod._psn_sync_lock:
        trophies_mod._psn_sync_states.pop(OWNER, None)
    c.close()


def _title(npwr, name):
    return SimpleNamespace(np_communication_id=npwr, title_name=name,
                           earned_trophies=None, defined_trophies=None,
                           title_icon_url='https://cdn.example/' + npwr + '.png',
                           title_platform=frozenset({'PS4'}))


def _client(titles, **extra):
    me = SimpleNamespace(online_id='owner-online', trophy_titles=lambda: titles,
                         trophy_summary=lambda: SimpleNamespace(trophy_level=12),
                         get_profile_legacy=lambda: {}, **extra)
    return SimpleNamespace(me=lambda: me)


def _state():
    import routes.trophies as trophies_mod
    with trophies_mod._psn_sync_lock:
        return dict(trophies_mod._psn_state_for(OWNER))


def test_full_sync_stores_one_users_trophies_and_leaves_another_alone(sync_db, monkeypatch):
    import routes.trophies as trophies_mod
    monkeypatch.setattr(trophies_mod, 'download_psn_trophy_image',
                        lambda npwr, url, **k: 'ICON0.PNG')
    trophies_mod._psn_sync_states[OWNER] = trophies_mod._new_psn_sync_state()
    trophies_mod._psn_sync_states[OWNER].update(running=True)
    trophies_mod._run_psn_full_sync(
        _client([_title(NPWR_A, 'Game A'), _title(NPWR_B, 'Game B')]), OWNER)

    mine = {r['npwr_id']: r['title'] for r in sync_db.execute(
        "SELECT npwr_id, title FROM psn_games WHERE user_id = ?", (OWNER,))}
    assert mine == {NPWR_A: 'Game A', NPWR_B: 'Game B'}
    theirs = sync_db.execute("SELECT title FROM psn_games WHERE user_id = ?",
                             (OTHER,)).fetchall()
    assert [r['title'] for r in theirs] == ['Other Persons Title']

    status = sync_db.execute("SELECT * FROM psn_sync_status WHERE user_id = ?",
                             (OWNER,)).fetchone()
    assert (status['username'], status['sync_in_progress'], status['trophy_level'],
            status['total_games']) == ('owner-online', 0, 12, 2)
    other = sync_db.execute("SELECT * FROM psn_sync_status WHERE user_id = ?",
                            (OTHER,)).fetchone()
    assert (other['username'], other['sync_in_progress'], other['trophy_level']) == (
        'other-online', 1, 77)

    state = _state()
    assert (state['phase'], state['running'], state['games_synced'],
            state['images_downloaded'], state['total']) == ('complete', False, 2, 2, 2)


def test_a_failed_full_sync_is_reported_and_stops_being_in_progress(sync_db):
    import routes.trophies as trophies_mod
    sync_db.execute("INSERT INTO psn_sync_status (user_id, username, sync_in_progress) "
                    "VALUES (?, 'owner-online', 1) ON CONFLICT(user_id) "
                    "WHERE user_id IS NOT NULL DO UPDATE SET sync_in_progress = 1", (OWNER,))
    sync_db.commit()
    trophies_mod._psn_sync_states[OWNER] = trophies_mod._new_psn_sync_state()
    trophies_mod._psn_sync_states[OWNER].update(running=True)

    def broken():
        raise RuntimeError('PSN down')
    trophies_mod._run_psn_full_sync(SimpleNamespace(me=broken), OWNER)

    state = _state()
    assert state['phase'] == 'error'
    assert state['running'] is False
    assert state['error']
    flags = {r['user_id']: r['sync_in_progress'] for r in sync_db.execute(
        "SELECT user_id, sync_in_progress FROM psn_sync_status WHERE user_id IN (?, ?)",
        (OWNER, OTHER))}
    assert flags == {OWNER: 0, OTHER: 1}


def test_one_bad_title_does_not_stop_the_rest_of_the_sync(sync_db, monkeypatch):
    import routes.trophies as trophies_mod
    monkeypatch.setattr(trophies_mod, 'download_psn_trophy_image',
                        lambda npwr, url, **k: None)
    trophies_mod._psn_sync_states[OWNER] = trophies_mod._new_psn_sync_state()
    bad = SimpleNamespace(np_communication_id=NPWR_A, title_name='Bad',
                          earned_trophies=None, title_platform=frozenset({'PS4'}))
    trophies_mod._run_psn_full_sync(_client([bad, _title(NPWR_B, 'Game B')]), OWNER)
    mine = [r['npwr_id'] for r in sync_db.execute(
        "SELECT npwr_id FROM psn_games WHERE user_id = ?", (OWNER,))]
    assert mine == [NPWR_B]
    state = _state()
    assert (state['phase'], state['games_synced'], state['images_downloaded']) == (
        'complete', 1, 0)
