"""PASS-59-845: Reject All deletes only the queued matches it read."""
from tests.test_pass59_209_hltb import _game, db  # noqa: F401 — fixture


def _queue(db, game_id, reason):  # noqa: F811
    db.execute("INSERT INTO hltb_pending_matches (game_id, match_name, reason) "
               "VALUES (?, 'Some Match', ?)", (game_id, reason))
    db.commit()


def test_reject_all_keeps_a_match_queued_while_it_runs(db, monkeypatch):  # noqa: F811
    from services import hltb_service
    stored = _game(db, 'Spider-Man 2', platform='PC')
    later = _game(db, 'Tetris')
    _queue(db, stored, 'stored_platform')
    monkeypatch.setattr(hltb_service.lookup_service, 'clear',
                        lambda _game_id: _queue(db, later, 'low_confidence'))
    assert hltb_service.pending_queue.reject_all('all') == 1
    assert [r['game_id'] for r in db.execute(
        "SELECT game_id FROM hltb_pending_matches")] == [later]
