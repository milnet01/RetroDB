"""PASS-59-553: the trophy and achievement routes share what they had copied.

No network call is made.
"""
from types import SimpleNamespace

import pytest

from tests.test_pass59_psn_counts import NPWR
from tests.test_pass59_psn_counts import db as psn_db  # noqa: F401 — fixture


def test_the_game_list_and_select_all_use_the_same_filters(psn_db, admin_test_client):  # noqa: F811
    psn_db.execute("UPDATE psn_games SET title = 'Zelda_100%', platform = 'PS4' WHERE npwr_id = ?",
                   (NPWR,))
    psn_db.execute("INSERT INTO psn_games (npwr_id, user_id, title, platform) "
                   "VALUES ('NPWR553_00', 1, 'Zork', 'PS5')")
    psn_db.commit()
    try:
        client, _csrf = admin_test_client()
        for qs in ('search=100%25', 'search=ork', 'letter=Z', 'letter=%23', 'platform=ps5',
                   'platform=PS4&letter=Z', 'search=_'):
            listed = {g['npwr_id'] for g in client.get(f'/api/psn/games?{qs}&per_page=200')
                      .get_json()['games']}
            ids = set(client.get(f'/api/psn/games/ids?{qs}').get_json()['ids'])
            assert listed == ids, qs
        only = client.get('/api/psn/games/ids?platform=ps5').get_json()['ids']
        assert only == ['NPWR553_00']
    finally:
        psn_db.execute("DELETE FROM psn_games WHERE npwr_id = 'NPWR553_00'")
        psn_db.commit()


def test_psn_settings_read_from_a_dict_a_row_or_nothing(app_ctx=None):
    import sqlite3
    from flask import Flask, g
    from routes.trophies import _psn_setting
    app = Flask(__name__)
    row = sqlite3.connect(':memory:')
    row.row_factory = sqlite3.Row
    row = row.execute("SELECT 'tok' AS psn_npsso").fetchone()
    with app.app_context():
        assert _psn_setting('psn_npsso') == ''
        g.user_settings = None
        assert _psn_setting('psn_npsso') == ''
        g.user_settings = {'psn_npsso': 'abc', 'psn_username': None}
        assert _psn_setting('psn_npsso') == 'abc'
        assert _psn_setting('psn_username') == ''
        assert _psn_setting('missing') == ''
        g.user_settings = row
        assert _psn_setting('psn_npsso') == 'tok'
        assert _psn_setting('psn_username') == ''


def test_both_title_matchers_run_the_same_passes():
    from routes.trophies import _first_title_match
    pairs = [(0, 'Uncharted 2: Among Thieves'), (1, 'Doom Eternal')]
    assert _first_title_match('x', (None, 5), ([],)) == 5
    assert _first_title_match('x', (0, 5), ([],)) == 0          # position 0 is a hit
    assert _first_title_match('Uncharted 2', (None,), (pairs,)) == 0
    assert _first_title_match('Doom', (None,), (pairs,)) is None  # never a loose substring


def test_a_title_with_nothing_to_match_on_matches_nothing(monkeypatch):
    import routes.trophies as tr
    rows = [{'id': 1, 'title': '!!!', 'folder': 'ps3'}]
    monkeypatch.setattr(tr, 'query', lambda *a, **k: rows)
    assert tr.find_matching_game('!!!') is None
    index = tr._psn_link_candidates([(1, 'ps3', '!!!')])
    assert tr._psn_link_for('!!!', 'ps3', index) is None


def test_the_game_with_its_system_query_is_shared(admin_test_client):
    import routes.achievements as ach
    import routes.steam_achievements as steam
    import routes.xbox_achievements as xbox
    import routes.trophies as tro
    assert steam.game_with_system is xbox.game_with_system is ach.game_with_system
    assert tro.game_with_system is ach.game_with_system
    assert ach.game_with_system(-1) is None


def test_the_two_system_log_copies_are_gone():
    import routes.achievements as ach
    import routes.ra_sync as ra
    assert not hasattr(ach, 'system_log') and not hasattr(ra, 'system_log')


def test_collector_stats_need_a_user():
    from routes.collector_trophies import _gather_collection_stats
    with pytest.raises(TypeError):
        _gather_collection_stats()
