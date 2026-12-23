"""PASS-59-845: the alternate-titles backfill keeps names added during the run."""
import json
from types import SimpleNamespace

from tests.test_pass59_209_hltb import _game, db  # noqa: F401 — fixture


def test_a_name_added_during_the_search_is_kept(db):  # noqa: F811
    from scraper.metadata_normalizer import merge_alt_titles
    from services.jobs.alt_titles_backfill import AltTitlesBackfillJob
    game_id = _game(db, 'Tetris', estimate=None)
    game = {'id': game_id, 'title': 'Tetris', 'alternate_titles': None}

    def search_games(*_a, **_k):
        # A scrape adds a name while the backfill waits for its answer.
        db.execute("UPDATE games SET alternate_titles = ? WHERE id = ?",
                   (json.dumps([{'title': 'Added Meanwhile'}]), game_id))
        db.commit()
        return [{'source': 'igdb', 'score': 200,
                 'alternate_titles': [{'title': 'From Search'}]}]

    AltTitlesBackfillJob()._backfill_game(
        db, game, SimpleNamespace(search_games=search_games), merge_alt_titles,
        lambda _r: None)
    db.commit()
    stored = db.execute("SELECT alternate_titles FROM games WHERE id = ?",
                        (game_id,)).fetchone()[0]
    assert {a['title'] for a in json.loads(stored)} == {'Added Meanwhile', 'From Search'}
