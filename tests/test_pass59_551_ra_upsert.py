"""PASS-59-551 (L06-F03): the single-game RetroAchievements save and the bulk
sync write progress with one function, so both keep stored points when the
reply carries no achievement list.

No network call is made: replies are built by hand.
"""
from types import SimpleNamespace

from tests.test_pass59_381_sync_truth import conn  # noqa: F401 — fixture


def _stored(conn):  # noqa: F811
    return tuple(conn.execute(
        "SELECT earned_achievements, total_achievements, earned_points, total_points, source "
        "FROM game_achievement_progress WHERE game_id = 938100").fetchone())


def _single_sync(conn, monkeypatch, admin_test_client, body):  # noqa: F811
    import routes.achievements as ach
    import scraper.retroachievements as ra
    monkeypatch.setattr(ra, 'http_get',
                        lambda *a, **k: SimpleNamespace(status_code=200, json=lambda: body))
    monkeypatch.setattr(ach, 'get_user_ra_credentials', lambda: ('u', 'k'))
    client, csrf = admin_test_client()
    return client.post('/api/achievements/sync/938100', headers={'X-CSRF-Token': csrf})


def test_single_sync_keeps_stored_points_when_the_reply_has_no_list(
        conn, monkeypatch, admin_test_client):  # noqa: F811
    conn.execute("INSERT INTO game_achievement_progress (game_id, user_id, ra_game_id, "
                 "earned_achievements, total_achievements, earned_points, total_points, source) "
                 "VALUES (938100, 1, '555', 2, 10, 40, 200, 'ra')")
    conn.commit()
    body = {'ID': 555, 'Title': 'X', 'Achievements': {},
            'NumAchievements': 10, 'NumAwardedToUser': 4}
    resp = _single_sync(conn, monkeypatch, admin_test_client, body)
    assert resp.status_code == 200
    assert _stored(conn) == (4, 10, 40, 200, 'ra')


def test_single_sync_still_writes_points_from_a_full_list(
        conn, monkeypatch, admin_test_client):  # noqa: F811
    conn.execute("INSERT INTO game_achievement_progress (game_id, user_id, ra_game_id, "
                 "earned_points, total_points, source) VALUES (938100, 1, '555', 1, 2, 'ra')")
    conn.commit()
    body = {'ID': 555, 'Title': 'X', 'NumAchievements': 2, 'NumAwardedToUser': 1,
            'Achievements': {
                '1': {'ID': 1, 'Title': 'a', 'Points': 10, 'DateEarned': '2020-01-01'},
                '2': {'ID': 2, 'Title': 'b', 'Points': 30, 'DateEarned': None}}}
    resp = _single_sync(conn, monkeypatch, admin_test_client, body)
    assert resp.status_code == 200
    assert _stored(conn) == (1, 2, 10, 40, 'ra')
