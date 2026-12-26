"""PASS-59-371 (part 1): HLTB and PSN syncs never overwrite what a person set.

A16#1  a stale HLTB queue row no longer clears or replaces a later hand pick.
A03#6  a full HLTB re-run keeps a stored time and a match a person approved.
A12#6  the bulk PSN refresh keeps renamed DLC groups, as the single sync does.
A13#2  importing a PSN game linked by hand makes no duplicate game.
A12#2  a network blip keeps a valid cached PSN session.
A12#13 a rescan drops the trophy cache entry without check-then-delete.
A03#1  an empty trophy icon left on disk is fetched again.
M1#3   a PSN avatar download that breaks off keeps the old avatar whole.

No network call is made: replies are built by hand.
"""
import json
import os
import sqlite3
import time
from types import SimpleNamespace

import pytest
import requests

import config
from tests._util import read_source, slice_function
from tests.test_pass59_209_hltb import _game, db  # noqa: F401 — fixture
from tests.test_pass59_psn_counts import NPWR, _title
from tests.test_pass59_psn_counts import db as psn_db  # noqa: F401 — fixture


# --- HLTB -------------------------------------------------------------------

HAND = {'playtime': 'Main: 5 hrs', 'match_name': 'Picked By Hand', 'match_platform': 'PC'}


def _queue(db, game_id, reason, match_name='Old Guess'):  # noqa: F811
    db.execute("""INSERT INTO hltb_pending_matches (game_id, match_name, playtime, reason)
                  VALUES (?, ?, 'Main: 1 hrs', ?)""", (game_id, match_name, reason))
    db.commit()
    return db.execute("SELECT id FROM hltb_pending_matches WHERE game_id = ?",
                      (game_id,)).fetchone()['id']


def _hltb(db, game_id):  # noqa: F811
    return db.execute("SELECT playtime_estimate, hltb_match_name, hltb_match_reviewed "
                      "FROM games WHERE id = ?", (game_id,)).fetchone()


def test_rejecting_a_stale_stored_row_keeps_a_later_hand_pick(db):  # noqa: F811
    from services.hltb_service import lookup_service, pending_queue
    game_id = _game(db, 'Spider-Man 2', platform='PC')
    pending_id = _queue(db, game_id, 'stored_title')
    lookup_service.save_result(game_id, HAND)
    pending_queue.reject(pending_id)
    row = _hltb(db, game_id)
    assert (row['playtime_estimate'], row['hltb_match_name']) == ('Main: 5 hrs', 'Picked By Hand')


def test_approve_all_does_not_replace_a_later_hand_pick(db):  # noqa: F811
    from services.hltb_service import lookup_service, pending_queue
    game_id = _game(db, 'Tetris')
    _queue(db, game_id, 'wrong_platform')
    lookup_service.save_result(game_id, HAND)
    pending_queue.approve_all('all')
    assert _hltb(db, game_id)['hltb_match_name'] == 'Picked By Hand'


def test_clearing_a_match_drops_its_queued_row(db):  # noqa: F811
    from services.hltb_service import lookup_service
    game_id = _game(db, 'Tetris')
    _queue(db, game_id, 'wrong_platform')
    lookup_service.clear(game_id)
    assert db.execute("SELECT COUNT(*) FROM hltb_pending_matches").fetchone()[0] == 0


def _run_bulk(monkeypatch, result):
    from scraper import playtime_sources
    from services.jobs import hltb_bulk
    monkeypatch.setattr(playtime_sources, 'lookup_playtime', lambda *a, **k: dict(result))
    monkeypatch.setattr(hltb_bulk, 'classify_match', lambda *a, **k: 'auto_apply')
    job = hltb_bulk.HLTBBulkLookupJob()
    job.running = True
    job.only_missing = False
    job._worker()
    assert job.error_message is None


def test_full_hltb_rerun_keeps_an_approved_match(db, monkeypatch):  # noqa: F811
    game_id = _game(db, 'Spider-Man 2', platform='PC', reviewed=1)
    _run_bulk(monkeypatch, {'match_name': 'Spider-Man 3', 'main_story': 20,
                            'match_confidence': 100})
    row = _hltb(db, game_id)
    assert (row['playtime_estimate'], row['hltb_match_name'], row['hltb_match_reviewed']) == \
        ('Main: 9 hrs', 'Spider-Man 2', 1)


def test_full_hltb_rerun_with_no_times_keeps_the_stored_time(db, monkeypatch):  # noqa: F811
    game_id = _game(db, 'Tetris')
    _run_bulk(monkeypatch, {'match_name': 'Tetris', 'match_confidence': 100})
    assert _hltb(db, game_id)['playtime_estimate'] == 'Main: 9 hrs'


# --- PSN trophy group names ---------------------------------------------------

def _trophy(trophy_id, group_id):
    return SimpleNamespace(trophy_id=trophy_id, trophy_group_id=group_id,
                           trophy_name=f'T{trophy_id}', trophy_detail='')


class _Client:
    def __init__(self, trophies, groups=None):
        self._trophies = trophies
        self._groups = groups

    def trophies(self, **_kwargs):
        return list(self._trophies)

    def trophy_groups_summary(self, *_a, **_k):
        if self._groups is None:
            raise requests.ConnectionError('summary failed')
        return SimpleNamespace(trophy_groups=[
            SimpleNamespace(trophy_group_id=gid, trophy_group_name=name)
            for gid, name in self._groups.items()])


def _stored_groups(conn, names, by_hand=()):
    """Store one trophy per group; groups named in `by_hand` carry a typed name."""
    psn_game_id = conn.execute("SELECT id FROM psn_games WHERE npwr_id = ?", (NPWR,)).fetchone()['id']
    conn.execute("DELETE FROM psn_trophies WHERE psn_game_id = ?", (psn_game_id,))
    for trophy_id, (gid, name) in enumerate(names.items(), start=1):
        conn.execute("""INSERT INTO psn_trophies (psn_game_id, user_id, trophy_id, group_id,
                                                  group_name, name, trophy_type)
                        VALUES (?, 1, ?, ?, ?, 'old', 'B')""", (psn_game_id, trophy_id, gid, name))
        if gid in by_hand:
            conn.execute("UPDATE psn_trophies SET group_name_set_by_hand = 1 "
                         "WHERE psn_game_id = ? AND group_id = ?", (psn_game_id, gid))
    conn.commit()
    return psn_game_id


def _bulk_refresh(conn, client):
    from services.jobs.psn_refresh import PSNRefreshJob
    job = PSNRefreshJob()
    job._user_id = 1
    psn_game = conn.execute("SELECT * FROM psn_games WHERE npwr_id = ?", (NPWR,)).fetchone()
    title = _title()
    title.title_platform = frozenset({'PS4'})
    try:
        job._sync_game_trophies(client, NPWR, psn_game, title, conn)
        return {r['group_id']: r['group_name'] for r in conn.execute(
            "SELECT group_id, group_name FROM psn_trophies WHERE psn_game_id = ?",
            (psn_game['id'],))}
    finally:
        conn.execute("DELETE FROM psn_trophies WHERE psn_game_id = ?", (psn_game['id'],))
        conn.commit()


def test_bulk_refresh_keeps_a_renamed_dlc_group(psn_db):  # noqa: F811
    _stored_groups(psn_db, {'001': 'My Expansion'}, by_hand={'001'})
    names = _bulk_refresh(psn_db, _Client([_trophy(1, '001')], {'001': 'Official Name'}))
    assert names['001'] == 'My Expansion'


def test_bulk_refresh_takes_a_name_sony_changed(psn_db):  # noqa: F811
    # PASS-59-678: a stored name nobody typed is Sony's old one.
    _stored_groups(psn_db, {'001': 'Old Sony Name'})
    names = _bulk_refresh(psn_db, _Client([_trophy(1, '001')], {'001': 'New Sony Name'}))
    assert names['001'] == 'New Sony Name'


def test_bulk_refresh_keeps_a_typed_name_for_the_main_set(psn_db):  # noqa: F811
    # PASS-59-678: the main set's typed name used to go back to Base Game.
    _stored_groups(psn_db, {'default': 'Main Campaign'}, by_hand={'default'})
    names = _bulk_refresh(psn_db, _Client([_trophy(1, 'default')], {}))
    assert names['default'] == 'Main Campaign'


def test_editing_a_group_name_marks_it_typed(psn_db, admin_test_client):  # noqa: F811
    psn_game_id = _stored_groups(psn_db, {'001': 'Old Sony Name'})
    try:
        client, csrf = admin_test_client()
        resp = client.post('/api/psn/edit-group-name', headers={'X-CSRF-Token': csrf},
                           json={'npwr_id': NPWR, 'group_id': '001', 'name': 'Mine'})
        assert resp.status_code == 200, resp.get_json()
        row = psn_db.execute("SELECT group_name, group_name_set_by_hand FROM psn_trophies "
                             "WHERE psn_game_id = ? AND group_id = '001'", (psn_game_id,)).fetchone()
        assert (row['group_name'], row['group_name_set_by_hand']) == ('Mine', 1)
    finally:
        psn_db.execute("DELETE FROM psn_trophies WHERE psn_game_id = ?", (psn_game_id,))
        psn_db.commit()


def test_bulk_refresh_with_no_summary_does_not_write_a_bare_dlc(psn_db):  # noqa: F811
    names = _bulk_refresh(psn_db, _Client([_trophy(1, '001'), _trophy(2, 'abc')]))
    assert names == {'001': 'DLC Trophy Pack 1', 'abc': 'DLC Set 1'}


def test_bulk_refresh_replaces_an_old_bare_dlc_placeholder(psn_db):  # noqa: F811
    _stored_groups(psn_db, {'001': 'DLC'})
    names = _bulk_refresh(psn_db, _Client([_trophy(1, '001')], {'001': 'Official Name'}))
    assert names['001'] == 'Official Name'


# --- PSN import of a hand-linked game ---------------------------------------

def test_psn_import_skips_a_game_linked_by_hand(psn_db, admin_test_client):  # noqa: F811
    system_id = psn_db.execute("INSERT INTO systems (name, folder) VALUES "
                               "('Hand Link Test', 'hand_link_test')").lastrowid
    game_id = psn_db.execute("INSERT INTO games (system_id, title, rom_path) "
                             "VALUES (?, 'My Own Copy', 'hand_link_test/own.iso')",
                             (system_id,)).lastrowid
    psn_db.execute("UPDATE psn_games SET linked_game_id = ?, link_set_by_hand = 1 "
                   "WHERE npwr_id = ?", (game_id, NPWR))
    psn_db.commit()
    try:
        client, csrf = admin_test_client()
        resp = client.post('/api/psn/import', headers={'X-CSRF-Token': csrf}, json={
            'games': [{'npwr_id': NPWR, 'name': 'A Different PSN Name', 'platform': 'ps4'}]})
        assert resp.status_code == 200, resp.get_data(as_text=True)
        made = psn_db.execute("SELECT id FROM games WHERE psn_npwr_id = ?", (NPWR,)).fetchall()
        linked = psn_db.execute("SELECT linked_game_id FROM psn_games WHERE npwr_id = ?",
                                (NPWR,)).fetchone()[0]
        assert made == [] and linked == game_id
    finally:
        psn_db.execute("DELETE FROM games WHERE psn_npwr_id = ? OR id = ?", (NPWR, game_id))
        psn_db.execute("DELETE FROM systems WHERE id = ?", (system_id,))
        psn_db.commit()


# --- PSN session --------------------------------------------------------------

class _Offline:
    def __init__(self, *_a, **_k):
        self.authenticator = SimpleNamespace(token_response=None)

    def me(self):
        raise requests.ConnectionError('network blip')


def _stored_tokens(uid):
    conn = sqlite3.connect(config.DB_PATH)
    try:
        row = conn.execute("SELECT tokens FROM user_platform_tokens "
                           "WHERE user_id = ? AND platform = 'psn'", (uid,)).fetchone()
    finally:
        conn.close()
    return json.loads(row[0]) if row else None


def test_a_network_blip_keeps_the_cached_psn_session(monkeypatch):
    import app as app_module
    import services.psn_client as trophies
    from tests.test_psn_keepalive import _seed_psn
    expiry = time.time() + 5 * 86400
    _seed_psn(7371, 'npsso-blip', expiry)
    monkeypatch.setattr(trophies, 'PSNAWP_AVAILABLE', True)
    monkeypatch.setattr(trophies, 'PSNAWP', _Offline)
    with app_module.app.app_context():
        _client, err = trophies.create_psn_client('npsso-blip', user_id=7371)
    assert err
    tokens = _stored_tokens(7371)
    assert tokens and tokens['refresh_token_expires_at'] == expiry


def test_rescan_drops_the_cache_entry_in_one_step():
    body = slice_function(read_source('routes/trophies.py'), 'api_scan_trophies')
    assert 'del _trophy_cache[' not in body
    assert '_trophy_cache.pop(' in body


# --- PSN trophy icons -----------------------------------------------------------

def test_an_empty_trophy_icon_on_disk_is_fetched_again(monkeypatch):
    from services.jobs import base
    npwr = 'NPWR59371_00'
    dest = os.path.join(config.IMAGE_PATH, 'trophies', npwr, 'TROP001.PNG')
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    open(dest, 'wb').close()
    calls = []
    monkeypatch.setattr(base, '_fetch_psn_image', lambda url, path, **_k: calls.append(path) or True)
    try:
        assert base._download_psn_trophy_image(npwr, 'https://example.invalid/t.png',
                                               trophy_id=1) == 'TROP001.PNG'
        assert calls == [dest]
    finally:
        os.remove(dest)


# --- PSN avatar (M1#3) --------------------------------------------------------

class _CutShort:
    """A 200 reply whose body breaks off after one chunk."""
    status_code = 200
    headers = {}

    def __enter__(self):
        return self

    def __exit__(self, *_a):
        return False

    def iter_content(self, chunk_size=8192):
        yield b'new-partial'
        raise requests.ConnectionError('dropped')


def test_a_failed_avatar_download_keeps_the_old_avatar_whole(monkeypatch):
    import contextlib

    from services import ssrf
    from services.jobs import base
    dest = os.path.join(config.IMAGE_PATH, 'avatars', 'psn_m13user.png')
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, 'wb') as f:
        f.write(b'old-avatar-bytes')
    monkeypatch.setattr(ssrf, 'validate_outbound_url', lambda url, **_k: (True, url, ['203.0.113.9']))
    monkeypatch.setattr(ssrf, 'pin_host_ip', lambda *_a: contextlib.nullcontext())
    monkeypatch.setattr(base.requests, 'get', lambda *_a, **_k: _CutShort())
    try:
        assert base._download_psn_avatar('m13user', 'https://example.invalid/a.png') is None
        with open(dest, 'rb') as f:
            assert f.read() == b'old-avatar-bytes'
        assert not os.path.exists(dest + '.part')
    finally:
        os.remove(dest)


def test_a_match_approved_during_the_run_is_not_overwritten(db, monkeypatch):  # noqa: F811
    from scraper import playtime_sources
    from services.jobs import hltb_bulk
    game_id = _game(db, 'Spider-Man 2', platform='PC')

    def approve_then_answer(*_a, **_k):
        # The person approves the match while the job waits on HLTB.
        db.execute("UPDATE games SET hltb_match_reviewed = 1 WHERE id = ?", (game_id,))
        db.commit()
        return {'match_name': 'Spider-Man 3', 'main_story': 20, 'match_confidence': 100}

    monkeypatch.setattr(playtime_sources, 'lookup_playtime', approve_then_answer)
    monkeypatch.setattr(hltb_bulk, 'classify_match', lambda *a, **k: 'auto_apply')
    job = hltb_bulk.HLTBBulkLookupJob()
    job.running = True
    job.only_missing = False
    job._worker()
    row = _hltb(db, game_id)
    assert (row['playtime_estimate'], row['hltb_match_name'], row['hltb_match_reviewed']) == \
        ('Main: 9 hrs', 'Spider-Man 2', 1)
