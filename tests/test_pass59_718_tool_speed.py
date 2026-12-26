"""PASS-59-718 part 2: the library tools skip work that cannot change their answer."""
import re

import pytest

import settings_manager
from scraper.title_normalizer import without_accents
from services import game_cleanup, game_utils


def _rows(monkeypatch, rows):
    """Feed rows to the previews; returns the histories they had to read."""
    read = []
    monkeypatch.setattr(game_cleanup, 'query', lambda _sql: rows)
    real = game_cleanup._filled_by
    monkeypatch.setattr(game_cleanup, '_filled_by',
                        lambda history, field: read.append(history) or real(history, field))
    return read


def test_a_date_no_source_could_change_needs_no_history(monkeypatch):
    igdb = '[{"fields_filled": ["release_date (IGDB)"]}]'
    esde = '[{"fields_filled": ["release_date (ES-DE)"]}]'
    read = _rows(monkeypatch, [
        {'id': 1, 'release_date': '1994-07-16', 'scrape_history': igdb},
        {'id': 2, 'release_date': '1994-12-31', 'scrape_history': igdb},
        {'id': 3, 'release_date': '1994-07-01', 'scrape_history': esde},
        {'id': 4, 'release_date': '1994-07-01', 'scrape_history': igdb},
        {'id': 5, 'release_date': '1994-01-01', 'scrape_history': None},
        {'id': 6, 'release_date': '1970-01-01', 'scrape_history': None}])
    assert game_cleanup._release_date_changes() == [
        (2, '1994-12-31', '1994'), (3, '1994-07-01', '1994-07'), (6, '1970-01-01', None)]
    assert len(read) == 5


def test_only_a_history_naming_rawg_is_read_for_players(monkeypatch):
    row = dict.fromkeys(game_cleanup._LABEL_COLUMNS)
    rawg = '[{"fields_filled": ["players (RAWG)"]}]'
    igdb = '[{"fields_filled": ["players (IGDB)"]}]'
    read = _rows(monkeypatch, [{**row, 'id': n, 'players': 1, 'scrape_history': h}
                               for n, h in ((1, rawg), (2, igdb), (3, None))])
    assert [game_id for game_id, *_ in game_cleanup._label_changes()] == [1]
    assert read == [rawg]


def test_one_setting_is_read_without_copying_them_all(monkeypatch):
    monkeypatch.setattr(settings_manager, 'load_settings', None)
    regions = settings_manager.get_setting('region_options')
    regions.append('Nowhere')
    assert 'Nowhere' not in settings_manager.get_setting('region_options')
    missing = object()
    assert settings_manager.get_setting('no such setting', missing) is missing


@pytest.mark.parametrize('title', [
    'Game (Bonus)', 'Bonus Disc', 'The Making of Myst', 'Halo - Extras', 'Bonus Stage', 'The Art of War', 'Zelda'])
def test_the_joined_bonus_pattern_agrees_with_each_one(title):
    assert game_utils.is_bonus_disc_title(title) == any(
        re.search(p, title.lower()) for p in game_utils.BONUS_DISC_PATTERNS)


@pytest.mark.parametrize('title,plain', [
    ('Ghost of Yōtei', 'Ghost of Yotei'), ('ガンダム', 'ガンダム'), ('Tetris™', 'Tetris'), ('Plain', 'Plain'), (None, '')])
def test_accents_still_go(title, plain):
    assert without_accents(title) == plain
