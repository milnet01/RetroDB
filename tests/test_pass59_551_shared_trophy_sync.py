"""PASS-59-551 (L06-F01): the bulk PSN refresh and the single-game sync save a
game's trophies with one function, so they follow one set of rules.

No network call is made: replies are built by hand.
"""
import pytest
from types import SimpleNamespace

from tests.test_pass59_371_hltb_psn import _Client, _trophy
from tests.test_pass59_psn_counts import NPWR, _title
from tests.test_pass59_psn_counts import db as psn_db  # noqa: F401 — fixture


class _Exploding(_Client):
    """A group-summary call that fails in a way nobody planned for."""

    def trophy_groups_summary(self, *_a, **_k):
        raise RuntimeError('unexpected reply shape')


def _game_row(conn):
    return conn.execute("SELECT * FROM psn_games WHERE npwr_id = ?", (NPWR,)).fetchone()


def _bulk(conn, client, title):
    from services.jobs.psn_refresh import PSNRefreshJob
    job = PSNRefreshJob()
    job._user_id = 1
    return job._sync_game_trophies(client, NPWR, _game_row(conn), title, conn)


def _quiet_icons(monkeypatch):
    import services.jobs.psn_refresh as job_mod
    import services.psn_titles as titles_mod
    for mod, name in ((titles_mod, 'download_psn_trophy_image'),
                      (job_mod, '_download_psn_trophy_image')):
        monkeypatch.setattr(mod, name, lambda *a, **k: None, raising=False)


def test_bulk_refresh_updates_title_platform_and_icon(psn_db, monkeypatch):  # noqa: F811
    _quiet_icons(monkeypatch)
    title = _title()
    title.title_name = 'Renamed Game'
    title.title_icon_url = 'https://example.invalid/new.png'
    title.title_platform = frozenset({'PS5'})
    _bulk(psn_db, _Client([]), title)
    row = _game_row(psn_db)
    assert row['title'] == 'Renamed Game'
    assert row['platform'] == 'PS5'
    assert row['icon_url'] == 'https://example.invalid/new.png'


def test_bulk_refresh_survives_an_unexpected_group_summary_failure(psn_db, monkeypatch):  # noqa: F811
    _quiet_icons(monkeypatch)
    title = _title()
    title.title_platform = frozenset({'PS4'})
    count = _bulk(psn_db, _Exploding([_trophy(1, '001')]), title)
    assert count == 1
    name = psn_db.execute("SELECT group_name FROM psn_trophies WHERE psn_game_id = ?",
                          (_game_row(psn_db)['id'],)).fetchone()['group_name']
    assert name == 'DLC Trophy Pack 1'


def test_a_title_with_no_platform_saves_counts_then_fails_unsynced(psn_db, monkeypatch):  # noqa: F811
    _quiet_icons(monkeypatch)
    from routes.trophies import save_psn_game_trophies
    title = _title()  # no platform
    title.title_name = 'Saved Before Failing'
    with pytest.raises(Exception, match='No platform'):
        save_psn_game_trophies(_Client([]), NPWR, _game_row(psn_db), title, psn_db, 1)
    row = _game_row(psn_db)
    assert row['title'] == 'Saved Before Failing'
    assert row['trophies_synced'] == 0
