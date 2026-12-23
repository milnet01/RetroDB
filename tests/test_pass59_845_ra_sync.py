"""PASS-59-845: the bulk RA sync writes only a whole reply, under the link it asked about.

No network call is made: RA replies are built by hand.
"""
from types import SimpleNamespace

from tests.test_pass59_trophy_dataloss import ra_db  # noqa: F401 — fixture
from tests.test_pass59_118_trophies import own_ra_account  # noqa: F401 — fixture
from tests.test_pass59_batch30_ra_ai import _progress, _run_ra_sync


def _earned_five_of_ten(conn, game_id):
    conn.execute("UPDATE game_achievement_progress SET earned_achievements = 5, "
                 "total_achievements = 10 WHERE game_id = ? AND user_id = 1", (game_id,))
    conn.commit()


def _reply(body):
    return SimpleNamespace(status_code=200, json=lambda: body)


def test_a_reply_with_a_count_but_no_progress_keeps_stored_progress(
        own_ra_account, monkeypatch):  # noqa: F811
    conn, sys_id, ids = own_ra_account
    _earned_five_of_ten(conn, ids['ra'])
    job = _run_ra_sync(monkeypatch, sys_id, lambda self, url, params=None, **k:
                       _reply({'NumAchievements': 10}))
    assert _progress(conn, ids['ra']) == (5, 10)
    assert (job.success_count, job.failed_count) == (0, 2)


def test_a_link_cleared_mid_run_is_not_written_back(own_ra_account, monkeypatch):  # noqa: F811
    conn, sys_id, ids = own_ra_account

    def get(self, url, params=None, **k):
        # Clear RA Data, while the sync is waiting for RA.
        conn.execute("UPDATE games SET ra_game_id = NULL, ra_achievement_count = 0 "
                     "WHERE system_id = ?", (sys_id,))
        conn.execute("DELETE FROM game_achievement_progress WHERE game_id = ?", (ids['ra'],))
        conn.commit()
        return _reply({'NumAchievements': 10, 'NumAwardedToUser': 3, 'Achievements': {}})

    job = _run_ra_sync(monkeypatch, sys_id, get)
    assert conn.execute("SELECT ra_achievement_count FROM games WHERE id = ?",
                        (ids['ra'],)).fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM game_achievement_progress WHERE game_id = ?",
                        (ids['ra'],)).fetchone()[0] == 0
    assert job.success_count == 0
