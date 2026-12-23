"""PASS-59-845: an applied play-time match leaves no older one in the review queue."""
from tests.test_pass59_209_hltb import _game, db  # noqa: F401 — fixture


def test_an_applied_match_drops_the_games_older_queued_one(db):  # noqa: F811
    from services.jobs.hltb_bulk import HLTBBulkLookupJob
    game_id = _game(db, 'Tetris', estimate=None)
    db.execute("INSERT INTO hltb_pending_matches (game_id, match_name, reason) "
               "VALUES (?, 'Old Match', 'low_confidence')", (game_id,))
    db.commit()
    HLTBBulkLookupJob()._apply_match(db, {'id': game_id},
                                     {'match_name': 'Tetris', 'match_confidence': 1.0},
                                     'Main: 2 hrs')
    db.commit()
    assert db.execute("SELECT COUNT(*) FROM hltb_pending_matches").fetchone()[0] == 0
