"""PASS-59-381: trophy and achievement syncs report what really happened,
and a full PSN sync does not hold the database write lock while it downloads
icons."""
import os
import sqlite3
from types import SimpleNamespace

import pytest

NPWR = 'NPWR59381_00'


@pytest.fixture
def conn():
    import app  # noqa: F401 — builds the throwaway schema
    c = sqlite3.connect(os.environ['RETRODB_DB_PATH'])
    c.row_factory = sqlite3.Row
    c.execute("INSERT OR IGNORE INTO users (id, username, password_hash, role) "
              "VALUES (1, 'admin-stub', 'x', 'admin')")
    c.execute("DELETE FROM psn_games WHERE npwr_id = ?", (NPWR,))
    c.execute("INSERT INTO psn_games (npwr_id, user_id, title, platform, trophies_synced) "
              "VALUES (?, 1, 'Test Game', 'PS4', 0)", (NPWR,))
    sid = c.execute("SELECT id FROM systems LIMIT 1").fetchone()
    if sid is None:
        c.execute("INSERT INTO systems (name, folder) VALUES ('Xbox One', 'xboxone')")
        sid = c.execute("SELECT id FROM systems LIMIT 1").fetchone()
    c.execute("DELETE FROM games WHERE id = 938100")
    c.execute("INSERT INTO games (id, title, rom_path, system_id, xbox_title_id, "
              "steam_app_id, ra_game_id) VALUES (938100, 'Sync Game', "
              "'/nowhere/sync.rom', ?, '12345', '67890', '555')",
              (sid[0],))
    c.execute("DELETE FROM game_achievement_progress WHERE game_id = 938100")
    c.commit()
    yield c
    c.execute("DELETE FROM psn_games WHERE npwr_id = ?", (NPWR,))
    c.execute("DELETE FROM game_achievement_progress WHERE game_id = 938100")
    c.execute("DELETE FROM games WHERE id = 938100")
    c.commit()
    c.close()


def _psn_title():
    return SimpleNamespace(np_communication_id=NPWR, title_name='Test Game',
                           earned_trophies=None, defined_trophies=None,
                           title_icon_url=None, title_platform=frozenset({'PS4'}))


def _psn_sync(monkeypatch, admin_test_client, trophies):
    import routes.trophies as trophies_mod
    me = SimpleNamespace(trophy_titles=lambda: [_psn_title()], trophies=trophies,
                         trophy_groups_summary=lambda *a, **k: SimpleNamespace())
    monkeypatch.setattr(trophies_mod, 'get_psn_client',
                        lambda: (SimpleNamespace(me=lambda: me), None))
    client, csrf = admin_test_client()
    return client.post(f'/api/psn/sync/{NPWR}', headers={'X-CSRF-Token': csrf})


def _synced(conn):
    return conn.execute("SELECT trophies_synced FROM psn_games WHERE npwr_id = ?",
                        (NPWR,)).fetchone()[0]


def test_a_failed_trophy_fetch_is_an_error_and_leaves_the_game_unsynced(
        conn, monkeypatch, admin_test_client):
    def broken(**_k):
        raise RuntimeError('PSN down')
    resp = _psn_sync(monkeypatch, admin_test_client, broken)
    assert resp.status_code == 502
    assert _synced(conn) == 0


def test_a_fetched_trophy_list_marks_the_game_synced(conn, monkeypatch, admin_test_client):
    resp = _psn_sync(monkeypatch, admin_test_client, lambda **_k: [])
    assert resp.status_code == 200
    assert _synced(conn) == 1


def test_full_sync_icon_download_runs_with_no_write_lock_held(conn, monkeypatch):
    """Another writer must get in while an icon downloads."""
    import routes.trophies as trophies_mod
    title = SimpleNamespace(np_communication_id=NPWR, title_name='Test Game',
                            earned_trophies=None, defined_trophies=None,
                            title_icon_url='https://example.invalid/i.png',
                            title_platform=frozenset({'PS4'}))
    me = SimpleNamespace(trophy_titles=lambda: [title], online_id='tester',
                         trophy_summary=lambda: SimpleNamespace(trophy_level=1),
                         get_profile_legacy=lambda: {})
    other_writer = []

    def download(_npwr, _url, **_k):
        probe = sqlite3.connect(os.environ['RETRODB_DB_PATH'], timeout=0)
        try:
            probe.execute("UPDATE games SET title = title WHERE id = 938100")
            probe.commit()
            other_writer.append('wrote')
        except sqlite3.OperationalError as e:
            other_writer.append(str(e))
        finally:
            probe.close()
        return None

    monkeypatch.setattr(trophies_mod, 'download_psn_trophy_image', download)
    trophies_mod._run_psn_full_sync(SimpleNamespace(me=lambda: me), 1)
    assert other_writer == ['wrote']


def _xbox(monkeypatch, result, minutes=0):
    import scraper.scrape_xbox as sx
    monkeypatch.setattr(sx, 'load_tokens', lambda _uid: {'api_key': 'K', 'xuid': '9'})
    monkeypatch.setattr(sx, 'get_achievements', lambda *a, **k: result)
    monkeypatch.setattr(sx, 'minutes_until_allowed', lambda _k: minutes)


def test_a_failed_xbox_fetch_is_an_error_not_no_achievements(conn, monkeypatch,
                                                             admin_test_client):
    _xbox(monkeypatch, None)
    client, csrf = admin_test_client()
    resp = client.post('/api/xbox-achievements/sync/938100', headers={'X-CSRF-Token': csrf})
    assert resp.status_code == 502


def test_an_xbox_game_with_no_achievements_still_succeeds(conn, monkeypatch,
                                                          admin_test_client):
    _xbox(monkeypatch, {'achievements': [], 'earned': 0, 'total': 0})
    client, csrf = admin_test_client()
    resp = client.post('/api/xbox-achievements/sync/938100', headers={'X-CSRF-Token': csrf})
    assert resp.status_code == 200


def _steam_reply(status, body):
    return SimpleNamespace(status_code=status, json=lambda: body,
                           raise_for_status=lambda: None)


def test_steam_tells_no_stats_from_a_refused_request(monkeypatch):
    import scraper.scrape_steam as ss
    no_stats = {'playerstats': {'error': 'Requested app has no stats', 'success': False}}
    monkeypatch.setattr(ss, 'http_get', lambda *a, **k: _steam_reply(400, no_stats))
    assert ss.get_player_achievements('K', '1', 2)['no_stats'] is True
    monkeypatch.setattr(ss, 'http_get', lambda *a, **k: _steam_reply(400, {}))
    assert ss.get_player_achievements('K', '1', 2) is None


@pytest.mark.parametrize('result,status', [
    (None, 502),
    ({'achievements': [], 'total': 0, 'earned': 0, 'game_name': '', 'no_stats': True}, 200),
])
def test_steam_single_sync_reports_failure_as_failure(conn, monkeypatch, admin_test_client,
                                                      result, status):
    import scraper.scrape_steam as ss
    import services.jobs.platform_sync as ps
    monkeypatch.setattr(ps, '_get_steam_credentials', lambda user_id=None: ('K', '1'))
    monkeypatch.setattr(ss, 'get_player_achievements', lambda *a, **k: result)
    client, csrf = admin_test_client()
    resp = client.post('/api/steam-achievements/sync/938100', headers={'X-CSRF-Token': csrf})
    assert resp.status_code == status


def test_an_ra_reply_without_achievements_is_no_answer(monkeypatch):
    import scraper.retroachievements as ra
    reply = SimpleNamespace(status_code=200, json=lambda: {'ID': 555, 'Title': 'X'})
    monkeypatch.setattr(ra, 'http_get', lambda *a, **k: reply)
    assert ra.get_user_game_progress_custom(555, 'u', 'k') is None


def test_an_ra_sync_with_an_odd_reply_keeps_stored_progress(conn, monkeypatch,
                                                            admin_test_client):
    import routes.achievements as ach
    import scraper.retroachievements as ra
    conn.execute("INSERT INTO game_achievement_progress (game_id, user_id, ra_game_id, "
                 "earned_achievements, total_achievements, source) "
                 "VALUES (938100, 1, '555', 7, 20, 'ra')")
    conn.commit()
    reply = SimpleNamespace(status_code=200, json=lambda: {'ID': 555, 'Title': 'X'})
    monkeypatch.setattr(ra, 'http_get', lambda *a, **k: reply)
    monkeypatch.setattr(ach, 'get_user_ra_credentials', lambda: ('u', 'k'))
    client, csrf = admin_test_client()
    resp = client.post('/api/achievements/sync/938100', headers={'X-CSRF-Token': csrf})
    assert resp.status_code == 502
    row = conn.execute("SELECT earned_achievements, total_achievements FROM "
                       "game_achievement_progress WHERE game_id = 938100").fetchone()
    assert tuple(row) == (7, 20)
