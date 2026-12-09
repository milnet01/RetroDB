"""Batch 15 (trophy and achievement server fixes, 2026-12-09).

A12#7   a sign-in that raises leaves the full PSN sync free to run again.
A12#9   the library card's RPCS3 progress uses the Trophies page's matcher.
A12#12  the Achievements link only goes to a remembered system that has RA games.
A12#14  two first collector refreshes at once do not hit the primary key.
A12#15  a failed collector-rank read is logged.
L06-C04 the Japanese and North American Mega Drive / 32X folders get the RA hash check.
L06-C02 a PSN library error from the group-name fetch does not fail the game.
L20-C01 the saved error of a failed PSN refresh is redacted.
L20-C03 the museum image job reports a 1-based current item.
L31-C05 an earned DLC group with no stored name is a DLC pack, not Base Game.
VD-L1   achievements for a game with no RA link redirect to the game page.
VD-L3   a Steam sync with no account says only store details were filled.
VD-L17  linking a PSN game the caller does not own is refused.

No network call is made: replies are built by hand.
"""
import logging
import os
import sqlite3
import threading
from types import SimpleNamespace

import pytest

from tests.test_pass59_trophy_dataloss import ra_db  # noqa: F401 — fixture
from tests.test_pass59_psn_counts import NPWR
from tests.test_pass59_psn_counts import db as psn_db  # noqa: F401 — fixture
from tests.test_pass59_371_hltb_psn import _bulk_refresh, _Client, _trophy
from tests.test_pass59_museum_images_job import museum_db, no_pause, _wait_done  # noqa: F401


def _conn():
    import app  # noqa: F401 — builds the throwaway schema
    conn = sqlite3.connect(os.environ['RETRODB_DB_PATH'])
    conn.row_factory = sqlite3.Row
    return conn


# --- A12#7 ------------------------------------------------------------------

def test_a_sign_in_that_raises_does_not_leave_the_sync_running(monkeypatch, admin_test_client):
    import routes.trophies as trophies

    def locked():
        raise sqlite3.OperationalError('database is locked')

    monkeypatch.setattr(trophies, 'get_psn_client', locked)
    client, csrf = admin_test_client()
    try:
        try:
            client.post('/api/psn/sync', headers={'X-CSRF-Token': csrf})
        except sqlite3.OperationalError:
            pass  # TESTING propagates an unhandled error
        monkeypatch.setattr(trophies, 'get_psn_client', lambda: (None, 'not signed in'))
        resp = client.post('/api/psn/sync', headers={'X-CSRF-Token': csrf})
        assert resp.status_code == 400, resp.get_json()
    finally:
        trophies._psn_sync_states.pop(1, None)


# --- A12#9 ------------------------------------------------------------------

def _trophy_set(title, earned, total):
    return SimpleNamespace(title=title, base_game_trophies=[
        SimpleNamespace(unlocked=i < earned) for i in range(total)])


@pytest.fixture
def ps3_games():
    conn = _conn()
    row = conn.execute("SELECT id FROM systems WHERE folder = 'ps3'").fetchone()
    added_system = row is None
    sys_id = (conn.execute("INSERT INTO systems (name, folder) VALUES ('PS3 B15', 'ps3')").lastrowid
              if added_system else row['id'])
    ids = {}
    for key, title in (('alias', 'Metal Gear Solid 4: Guns of the Patriots'),
                       ('subtitle', 'Zzqx Saga 2: Among Thieves')):
        ids[key] = conn.execute("INSERT INTO games (system_id, title, rom_path) VALUES (?, ?, ?)",
                                (sys_id, title, f'/roms/b15-{key}.pkg')).lastrowid
    conn.commit()
    yield ids
    conn.execute(f"DELETE FROM games WHERE id IN ({','.join('?' * len(ids))})", list(ids.values()))
    if added_system:
        conn.execute("DELETE FROM systems WHERE id = ?", (sys_id,))
    conn.commit()
    conn.close()


def test_the_library_card_matches_rpcs3_trophies_as_the_trophies_page_does(ps3_games):
    import app as app_module
    from services.achievement_linking import build_rpcs3_trophy_map, lookup_rpcs3_info
    sets = {'NPWR1': _trophy_set('MGS4', 2, 5), 'NPWR2': _trophy_set('Zzqx Saga 2', 1, 3)}
    rows = [{'id': ps3_games['alias'], 'title': 'Metal Gear Solid 4: Guns of the Patriots',
             'system_folder': 'ps3'},
            {'id': ps3_games['subtitle'], 'title': 'Zzqx Saga 2: Among Thieves',
             'system_folder': 'ps3'}]
    with app_module.app.app_context():
        trophy_map = build_rpcs3_trophy_map(rows, sets)
    assert lookup_rpcs3_info(rows[0], trophy_map) == {'earned': 2, 'total': 5}
    assert lookup_rpcs3_info(rows[1], trophy_map) == {'earned': 1, 'total': 3}


def test_the_card_map_skips_a_page_with_no_ps3_game():
    from services.achievement_linking import build_rpcs3_trophy_map
    rows = [{'id': 1, 'title': 'MGS4', 'system_folder': 'snes'}]
    assert build_rpcs3_trophy_map(rows, {'NPWR1': _trophy_set('MGS4', 1, 1)}) == {}


# --- A12#12, VD-L1 ----------------------------------------------------------

def test_the_achievements_link_checks_the_remembered_system(ra_db, admin_test_client):  # noqa: F811
    _conn_, sys_id, _ids = ra_db
    client, _csrf = admin_test_client()
    html = client.get('/achievements').get_data(as_text=True)
    known_line = next(line for line in html.splitlines() if 'const known' in line)
    assert str(sys_id) in known_line
    assert 'known.includes(' in html and 'removeItem' in html


def test_achievements_for_an_unlinked_game_go_to_the_game_page(ra_db, admin_test_client):  # noqa: F811
    _conn_, _sys_id, ids = ra_db
    client, _csrf = admin_test_client()
    resp = client.get(f"/achievements/{ids['xbox']}")
    assert resp.status_code == 302
    assert resp.headers['Location'].endswith(f"/game/{ids['xbox']}")


# --- A12#14, A12#15 ---------------------------------------------------------

def test_two_first_collector_refreshes_do_not_collide(monkeypatch):
    import app as app_module
    import routes.collector_trophies as ct
    real_query = ct.query

    def first_time_query(sql, *a, **k):
        # The second refresh read its rows before the first one wrote.
        if sql.startswith('SELECT id, earned_at FROM collector_trophies'):
            return []
        return real_query(sql, *a, **k)

    try:
        with app_module.app.test_request_context():
            ct._refresh_trophies(user_id=1)
        monkeypatch.setattr(ct, 'query', first_time_query)
        with app_module.app.test_request_context():
            result = ct._refresh_trophies(user_id=1)
        assert result['total_trophies'] == len(ct.TROPHY_DEFINITIONS)
    finally:
        conn = _conn()
        conn.execute("DELETE FROM collector_trophies WHERE user_id = 1")
        conn.commit()
        conn.close()


def test_a_failed_rank_read_is_logged(monkeypatch, caplog):
    import app as app_module
    import routes.collector_trophies as ct
    from flask import g

    def broken(*_a, **_k):
        raise sqlite3.OperationalError('database is locked')

    monkeypatch.setattr(ct, 'query', broken)
    with app_module.app.test_request_context(), caplog.at_level(logging.WARNING):
        g.user = {'id': 1}
        rank = ct.get_current_rank()
    assert rank['points'] == 0
    assert any(r.exc_info for r in caplog.records if r.levelno >= logging.WARNING)


# --- L06-C04 ----------------------------------------------------------------

def test_regional_mega_drive_and_32x_folders_get_the_hash_check():
    from services.achievement_linking import PLAIN_MD5_FOLDERS
    assert {'megadrivejp', 'sega32xjp', 'sega32xna'} <= PLAIN_MD5_FOLDERS


# --- L06-C02, L20-C01 -------------------------------------------------------

class _LibraryErrorClient(_Client):
    def trophy_groups_summary(self, *_a, **_k):
        from psnawp_api.core.psnawp_exceptions import PSNAWPError
        raise PSNAWPError('{"error": "server_error"}')


def test_a_psn_library_error_from_the_group_names_keeps_the_game(psn_db):  # noqa: F811
    pytest.importorskip('psnawp_api')
    names = _bulk_refresh(psn_db, _LibraryErrorClient([_trophy(1, '001')]))
    assert names == {'001': 'DLC Trophy Pack 1'}


def test_a_failed_psn_refresh_saves_a_redacted_error(monkeypatch):
    import routes.trophies as trophies
    import services.jobs.psn_refresh as psn_refresh
    secret = 'eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.c2lnbmF0dXJlc2lnbmF0dXJl'  # made-up sample token  gitleaks:allow
    saved = []
    title = SimpleNamespace(np_communication_id=NPWR)
    me = SimpleNamespace(trophy_titles=lambda: [title])
    monkeypatch.setattr(trophies, 'create_psn_client',
                        lambda *a, **k: (SimpleNamespace(me=lambda: me), None))
    monkeypatch.setattr(psn_refresh, 'persist_job_start', lambda *a, **k: 'b15')
    monkeypatch.setattr(psn_refresh, 'persist_job_complete',
                        lambda _pid, **k: saved.append(k))

    def broken_conn():
        raise RuntimeError(f'refused token {secret}')

    monkeypatch.setattr(psn_refresh, '_get_conn', broken_conn)
    job = psn_refresh.PSNRefreshJob()
    job.npwr_ids, job._user_id, job.running = [NPWR], 1, True
    job._run_refresh()
    assert saved and saved[-1]['status'] == 'failed'
    assert secret not in saved[-1]['error']


# --- L20-C03 ----------------------------------------------------------------

def test_the_museum_job_counts_items_from_one(museum_db, no_pause, monkeypatch,  # noqa: F811
                                              admin_test_client):
    _conn_, sys_id, _ids = museum_db
    monkeypatch.setattr(no_pause, '_fetch_and_process_image', lambda *a: None)
    client, csrf = admin_test_client()
    client.post(f'/api/museum/controller-images-bulk/{sys_id}', headers={'X-CSRF-Token': csrf})
    status = _wait_done()
    assert status['current'] == status['total'] == 3


# --- L31-C05 ----------------------------------------------------------------

def test_an_earned_dlc_group_with_no_name_is_a_dlc_pack(psn_db, admin_test_client):  # noqa: F811
    psn_game_id = psn_db.execute("SELECT id FROM psn_games WHERE npwr_id = ?",
                                 (NPWR,)).fetchone()['id']
    # Two groups, both earned and unnamed: the page shows group headings.
    psn_db.executemany("""INSERT INTO psn_trophies (psn_game_id, user_id, trophy_id, group_id,
                                                    group_name, name, trophy_type, earned)
                          VALUES (?, 1, ?, ?, NULL, 'b15 trophy', 'B', 1)""",
                       [(psn_game_id, 1, 'default'), (psn_game_id, 2, '001')])
    psn_db.commit()
    try:
        client, _csrf = admin_test_client()
        html = client.get(f'/psn-trophies/{NPWR}').get_data(as_text=True)
        assert 'DLC Trophy Pack 1' in html
        assert html.count('Base Game') == 1
    finally:
        psn_db.execute("DELETE FROM psn_trophies WHERE psn_game_id = ?", (psn_game_id,))
        psn_db.commit()


# --- VD-L3 ------------------------------------------------------------------

@pytest.fixture
def steam_game():
    conn = _conn()
    sys_id = conn.execute("INSERT INTO systems (name, folder) VALUES ('Steam B15', 'steamb15')"
                          ).lastrowid
    gid = conn.execute("INSERT INTO games (system_id, title, rom_path, steam_app_id) "
                       "VALUES (?, 'Steam B15', '/roms/steam-b15', '5967103')",
                       (sys_id,)).lastrowid
    conn.commit()
    yield gid
    conn.execute("DELETE FROM games WHERE id = ?", (gid,))
    conn.execute("DELETE FROM systems WHERE id = ?", (sys_id,))
    conn.commit()
    conn.close()


def test_a_steam_sync_with_no_account_says_only_store_details_were_filled(steam_game,
                                                                          monkeypatch):
    import services.jobs.platform_sync as platform_sync
    filled = []
    monkeypatch.setattr(platform_sync, '_get_steam_credentials', lambda user_id=None: (None, None))
    monkeypatch.setattr(platform_sync, '_fill_from_steam_store', lambda game: filled.append(game['id']))
    monkeypatch.setattr(platform_sync, 'shutdown_requested', SimpleNamespace(wait=lambda s: None))
    monkeypatch.setattr(platform_sync, 'persist_job_start', lambda *a, **k: None)
    monkeypatch.setattr(platform_sync, 'persist_job_progress', lambda *a, **k: None)
    monkeypatch.setattr(platform_sync, 'persist_job_complete', lambda *a, **k: None)
    job = platform_sync.SteamSyncJob()
    job._user_id, job.running = 1, True
    job._run_sync()
    status = job.get_status()
    assert steam_game in filled
    assert status['completed'] is True
    # A note, not a failure: the page shows it as a warning and reloads.
    assert 'only store details were filled' in (status['note'] or '')
    assert status['error'] is None


# --- VD-L17 -----------------------------------------------------------------

OTHER_NPWR = 'NPWR59671_17'


def test_linking_another_users_psn_game_is_refused(admin_test_client):
    conn = _conn()
    conn.execute("INSERT OR IGNORE INTO users (id, username, password_hash, role) "
                 "VALUES (2, 'other-stub', 'x', 'user')")
    conn.execute("DELETE FROM psn_games WHERE npwr_id = ?", (OTHER_NPWR,))
    conn.execute("INSERT INTO psn_games (npwr_id, user_id, title, platform) "
                 "VALUES (?, 2, 'Theirs', 'PS4')", (OTHER_NPWR,))
    conn.commit()
    try:
        client, csrf = admin_test_client()
        resp = client.post('/api/psn/link-game', headers={'X-CSRF-Token': csrf},
                           json={'npwr_id': OTHER_NPWR, 'game_id': 1})
        assert resp.status_code == 404
        row = conn.execute("SELECT linked_game_id FROM psn_games WHERE npwr_id = ?",
                           (OTHER_NPWR,)).fetchone()
        assert row['linked_game_id'] is None
    finally:
        conn.execute("DELETE FROM psn_games WHERE npwr_id = ?", (OTHER_NPWR,))
        conn.commit()
        conn.close()
