"""PASS-59-845 batch G8: AI answers, play times and two small file readers."""
import json
import os

import pytest
import requests

from scraper import playtime_sources, scrape_ai, scrape_igdb, service_limits
from services import ai_fill
from services import hltb_service as hs
from tests.test_pass59_209_hltb import _game, db  # noqa: F401 - fixture
from tests.test_pass59_786_playtime_sources import _igdb, _igdb_hit, _rawg, _rawg_hit


def test_gemini_text_parts_are_one_string(monkeypatch):
    reply = {'candidates': [{'content': {'parts': [{'text': '{"genre": "Act'},
                                                   {'text': 'ion"}'}]}}]}
    monkeypatch.setattr(scrape_ai, '_post_to_ai', lambda *a, **k: object())
    monkeypatch.setattr(scrape_ai, '_reply_data', lambda *a: reply)
    assert json.loads(scrape_ai.call_gemini('p', 'k', 'm')) == {'genre': 'Action'}


def test_nested_object_of_a_cut_reply_is_not_the_answer(monkeypatch):
    cut = '{"genre": "Action", "release_dates": {"JP": "1990-03-01"}, "descr'
    replies = iter([cut, '{"units_sold": 2000000, "all_platforms_units": null}'])
    monkeypatch.setattr(scrape_ai, 'get_active_provider',
                        lambda: {'provider': 'openai', 'api_key': 'k', 'model': 'm'})
    monkeypatch.setattr(scrape_ai, 'provider_call',
                        lambda cfg: (lambda *a, **k: next(replies), {}))
    result = scrape_ai.get_game_details(None, 'Tetris', 'Game Boy',
                                        only_fields=['genre', 'units_sold'])
    assert isinstance(result, scrape_ai.PartialValues)
    assert result['units_sold'] == '2000000'


def test_ai_regional_dates_are_cut_like_any_source():
    stored = scrape_ai._validate_field('release_dates',
                                       {'JP': '1987-01-01', 'US': '1970-01-01'})
    assert json.loads(stored) == {'JP': '1987'}


@pytest.mark.parametrize('value', [float('nan'), float('inf')])
def test_a_non_finite_sales_figure_is_no_figure(value):
    assert scrape_ai.parse_units_sold(value) is None


def test_exact_title_without_a_time_does_not_borrow_another_games(monkeypatch):
    _igdb(monkeypatch, found=[_igdb_hit('Tetris', 1), _igdb_hit('Tetris DS', 2)],
          times=[{'game_id': 2, 'normally': 36000}])
    _rawg(monkeypatch, [_rawg_hit('Tetris', 0, 3), _rawg_hit('Tetris DS', 9, 4)])
    assert playtime_sources.lookup_playtime('Tetris', 'snes') is None


def test_unreadable_twitch_reply_is_a_failure_not_missing_credentials(monkeypatch):
    def auth():
        raise requests.exceptions.JSONDecodeError('Expecting value', '<html>', 0)
    monkeypatch.setattr(scrape_igdb, 'igdb_auth', auth)
    calls = _rawg(monkeypatch, [_rawg_hit()])
    with pytest.raises(playtime_sources.HLTBUnavailable):
        playtime_sources.lookup_playtime('Super Metroid', 'snes', raise_unavailable=True)
    assert calls == []


def test_a_score_filled_meanwhile_takes_its_ai_count_with_it():
    sets = {'critic_score': 80, 'critic_score_count': 12}
    filled = ['critic_score', 'critic_score_count']
    ai_fill._drop_changed_meanwhile(sets, filled, {}, {}, {'critic_score': 90})
    assert sets == {} and filled == []


@pytest.mark.parametrize('raw', ['{"manual": "cut', '{"a": 1}'])
def test_unreadable_history_is_kept_beside_the_new_entry(raw):
    history = json.loads(ai_fill._history_json({'scrape_history': raw}, ['genre'], {}, {}))
    assert history[0]['unreadable_history'] == raw


def test_a_hand_typed_platform_list_is_left_as_typed():
    sets = {}
    ai_fill._apply_fixups(sets, [], {'other_platforms': 'SNES, NES, SNES'}, {}, {}, [],
                          {'other_platforms'}, '')
    assert 'other_platforms' not in sets


def test_typed_search_text_is_looked_up_as_typed(db, monkeypatch):  # noqa: F811
    seen = {}

    def lookup(title, folder, **kwargs):
        seen.update(kwargs, title=title)
        return None
    monkeypatch.setattr(playtime_sources, 'lookup_playtime', lookup)
    game_id = _game(db, 'Stored Name')
    db.execute('UPDATE games SET igdb_id = 7 WHERE id = ?', (game_id,))
    db.commit()
    with pytest.raises(hs.NoHLTBMatch):
        hs.lookup_service.lookup(game_id, search_title='Other Name')
    assert (seen['title'], seen['igdb_id'], seen['alternate_titles']) == ('Other Name', None, None)


def test_a_saved_lookup_drops_the_queued_row(db, monkeypatch):  # noqa: F811
    game_id = _game(db, 'Contra')
    db.execute("INSERT INTO hltb_pending_matches (game_id, match_name, playtime, reason) "
               "VALUES (?, 'x', '1 hrs', 'stored_title')", (game_id,))
    db.commit()
    monkeypatch.setattr(playtime_sources, 'lookup_playtime', lambda *a, **k: {
        'source': 'rawg', 'game_id': 1, 'match_name': 'Contra', 'match_confidence': 100,
        'average': 3.0, 'main_story': None, 'main_plus_sides': None, 'completionist': None})
    hs.lookup_service.lookup(game_id)
    assert db.execute('SELECT COUNT(*) FROM hltb_pending_matches').fetchone()[0] == 0


def test_saving_to_a_missing_game_is_refused(db):  # noqa: F811
    with pytest.raises(hs.GameNotFound):
        hs.lookup_service.save_result(999999, {'playtime': '2 hrs'})


def test_approving_a_new_match_does_not_keep_the_old_report_count(db):  # noqa: F811
    game_id = _game(db, 'Contra')
    db.execute("UPDATE games SET playtime_source = 'igdb', playtime_reports = 40, "
               "playtime_source_id = 9 WHERE id = ?", (game_id,))
    db.execute("INSERT INTO hltb_pending_matches (game_id, match_name, playtime, reason, "
               "source, hltb_id) VALUES (?, 'Contra', '3 hrs', 'low_confidence', 'rawg', 5)",
               (game_id,))
    db.commit()
    pending = db.execute('SELECT id FROM hltb_pending_matches').fetchone()[0]
    hs.pending_queue.approve(pending)
    row = db.execute('SELECT playtime_reports FROM games WHERE id = ?', (game_id,)).fetchone()
    assert row[0] is None


def test_a_stopped_retroachievements_is_not_called(monkeypatch):
    from scraper import retroachievements
    calls = []
    monkeypatch.setattr(retroachievements, 'http_get', lambda *a, **k: calls.append(1))
    service_limits.stop(service_limits.RETROACHIEVEMENTS, 60, service_limits.UNAVAILABLE)
    assert retroachievements.get_user_game_progress_custom(1, 'u', 'k') is None
    assert calls == []


@pytest.mark.skipif(os.name == 'nt', reason='symlinks need a right on Windows')
def test_a_dangling_bios_link_is_skipped(tmp_path):
    from services import player_bios
    (tmp_path / 'bios.bin').symlink_to(tmp_path / 'gone')
    assert player_bios.find(player_bios.index(tmp_path), 'bios.bin') is None
