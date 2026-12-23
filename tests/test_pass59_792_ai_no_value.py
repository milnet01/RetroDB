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
