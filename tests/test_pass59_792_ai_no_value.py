"""PASS-59-792: "there is no such value" is an answer, not a failure."""
import pytest

from tests.test_ai_fill_bulk import _game, db  # noqa: F401 - fixture


def _fill(monkeypatch, db, reply, fields, **cols):  # noqa: F811
    from scraper import scrape_ai
    from services.ai_fill import fill_game
    from services.game_query import load_game
    monkeypatch.setattr(scrape_ai, 'get_active_provider',
                        lambda: {'provider': 'gemini', 'api_key': 'k', 'model': 'm'})
    monkeypatch.setattr(scrape_ai, 'provider_call',
                        lambda config: (lambda *a, **k: reply, {}))
    gid = _game(db, 'Quantum Break', **cols)
    return fill_game(load_game(gid), fields)


@pytest.mark.parametrize('reply, field', [
    ('{"franchise": ""}', 'franchise'),
    ('```json\n{"franchise": null}\n```', 'franchise'),
    ('{"franchise": "None"}', 'franchise'),
    ('{"units_sold": null, "all_platforms_units": null, "all_platforms": ""}', 'units_sold'),
])
def test_no_such_value_is_unchanged(db, monkeypatch, reply, field):  # noqa: F811
    assert _fill(monkeypatch, db, reply, {field}) == []


@pytest.mark.parametrize('reply, field', [
    ('I could not find it.', 'franchise'),
    ('{}', 'franchise'),
    ('{"error": "quota"}', 'franchise'),
    ('{"genre": "Not A Real Genre"}', 'genre'),
    ('no idea', 'units_sold'),
])
def test_a_malformed_answer_still_fails(db, monkeypatch, reply, field):  # noqa: F811
    assert _fill(monkeypatch, db, reply, {field}) is None


def test_nothing_left_to_ask_is_unchanged(db, monkeypatch):  # noqa: F811
    assert _fill(monkeypatch, db, 'unused', {'franchise'}, franchise='Halo') == []


def test_only_the_games_own_console_is_unchanged(db, monkeypatch):  # noqa: F811
    """PASS-59-814"""
    system = db.conn.execute("SELECT name FROM systems WHERE id = ?",
                             (db.sids[0],)).fetchone()[0]
    db.conn.execute("UPDATE systems SET name = 'PlayStation' WHERE id = ?", (db.sids[0],))
    db.conn.commit()
    try:
        assert _fill(monkeypatch, db, '{"other_platforms": "PlayStation"}',
                     {'other_platforms'}) == []
    finally:
        db.conn.execute("UPDATE systems SET name = ? WHERE id = ?", (system, db.sids[0]))
        db.conn.commit()


def test_only_a_rejected_official_title_is_unchanged(db, monkeypatch):  # noqa: F811
    """PASS-59-814"""
    from scraper import scrape_ai
    monkeypatch.setattr(scrape_ai, '_official_title_rejected',
                        lambda _gid, title: title == 'Quantum Split')
    assert _fill(monkeypatch, db, '{"official_title": "Quantum Split"}', {'title'}) == []


_NO_SALES = '{"units_sold": null, "all_platforms_units": null, "all_platforms": ""}'


@pytest.mark.parametrize('main, sales', [
    ('', _NO_SALES),
    ('{"franchise": ""}', ''),
])
def test_an_empty_reply_leaves_the_game_failed(db, monkeypatch, main, sales):  # noqa: F811
    from scraper import scrape_ai
    from services.ai_fill import fill_game
    from services.game_query import load_game
    monkeypatch.setattr(scrape_ai, 'get_active_provider',
                        lambda: {'provider': 'gemini', 'api_key': 'k', 'model': 'm'})
    monkeypatch.setattr(scrape_ai, 'provider_call', lambda config: (
        lambda prompt, *a, **k: sales if 'all_platforms_units' in prompt else main, {}))
    gid = _game(db, 'Quantum Break')
    assert fill_game(load_game(gid), {'franchise', 'units_sold'}) is None


def test_a_game_never_asked_about_gets_no_history(db, monkeypatch):  # noqa: F811
    from scraper import scrape_ai
    from services.ai_fill import fill_game
    from services.game_query import load_game
    monkeypatch.setattr(scrape_ai, 'get_active_provider',
                        lambda: {'provider': 'gemini', 'api_key': 'k', 'model': 'm'})
    gid = _game(db, 'Quantum Break', franchise='Halo')
    assert fill_game(load_game(gid), {'franchise'}) == []
    assert not load_game(gid)['scrape_history']


@pytest.mark.parametrize('reply', [
    '{"franchise": ""}',
    '{"franchise": null, "genre": "Not A Real Genre"}',
])
def test_an_answer_leaving_an_asked_key_out_still_fails(db, monkeypatch, reply):  # noqa: F811
    assert _fill(monkeypatch, db, reply, {'franchise', 'genre'}) is None


@pytest.mark.parametrize('reply, fields', [
    ('{"units_sold": null}', {'units_sold'}),
    ('{"critic_score": null}', {'critic_score', 'critic_score_count'}),
    ('{"user_score": ""}', {'user_score', 'user_score_count'}),
])
def test_an_empty_value_needs_no_companion_key(db, monkeypatch, reply, fields):  # noqa: F811
    assert _fill(monkeypatch, db, reply, fields) == []


@pytest.mark.parametrize('reply, fields', [
    ('{"all_platforms_units": null}', {'units_sold'}),
    ('{"critic_score_count": null}', {'critic_score', 'critic_score_count'}),
])
def test_a_companion_alone_is_no_answer(db, monkeypatch, reply, fields):  # noqa: F811
    assert _fill(monkeypatch, db, reply, fields) is None


@pytest.mark.parametrize('main, sales, filled', [
    ('', '{"units_sold": 5000000}', ['units_sold']),
    ('no idea', '{"units_sold": 5000000}', ['units_sold']),
    ('{"franchise": "Quantum"}', '', ['franchise']),
])
def test_half_an_answer_is_saved_and_asked_again(db, monkeypatch, main, sales, filled):  # noqa: F811
    from scraper import scrape_ai
    from services.ai_fill import fill_game
    from services.game_query import load_game
    from services.jobs.ai_fill_bulk import games_to_fill
    monkeypatch.setattr(scrape_ai, 'get_active_provider',
                        lambda: {'provider': 'gemini', 'api_key': 'k', 'model': 'm'})
    monkeypatch.setattr(scrape_ai, 'provider_call', lambda config: (
        lambda prompt, *a, **k: sales if 'all_platforms_units' in prompt else main, {}))
    gid = _game(db, 'Quantum Break')
    assert fill_game(load_game(gid), {'franchise', 'units_sold'}) == filled
    assert '(AI)' in load_game(gid)['scrape_history']
    assert gid in {g['id'] for g in games_to_fill(db.conn, db.sids[0])}


@pytest.mark.parametrize('reply, fields', [
    ('{"critic_score": "0", "critic_score_count": "0"}', {'critic_score', 'critic_score_count'}),
    ('{"units_sold": "0"}', {'units_sold'}),
    ('{"esrb_rating": "Not Rated"}', {'esrb_rating'}),
])
def test_zero_and_no_rating_are_empty_values(db, monkeypatch, reply, fields):  # noqa: F811
    assert _fill(monkeypatch, db, reply, fields) == []
