"""AI fill reads in steps, and each guard covers every fix-up (PASS-59-596).

Pins: the one game-plus-system read, the chosen-fields guard reaching a late
fix-up, one filter-cache drop per write, and every AI-fillable column being
either tracked as "missing" in the history or named as left out.
"""
import re
import sqlite3
from pathlib import Path

import pytest

import config
from services import ai_fill, migrations

ROOT = Path(__file__).resolve().parent.parent
JOIN = re.compile(r'SELECT g\.\*,\s*s\.(?:name AS system_name,\s*s\.folder AS system_folder'
                  r'|folder AS system_folder,\s*s\.name AS system_name)')


@pytest.fixture
def library(tmp_path, monkeypatch):
    path = str(tmp_path / 'roms.db')
    conn = sqlite3.connect(path)
    migrations.apply_pending(conn)
    conn.execute("INSERT INTO systems (id, name, folder) VALUES (1, 'Atari 2600', 'atari2600')")
    conn.execute("INSERT INTO games (id, system_id, title, rom_path) "
                 "VALUES (1, 1, 'Fatal Run', '/roms/atari2600/Fatal Run.zip')")
    conn.commit()
    conn.close()
    monkeypatch.setattr(config, 'DB_PATH', path)
    monkeypatch.setattr('scraper.base_scraper.DB_PATH', path)
    monkeypatch.setattr('scraper.hybrid_scraper.get_system_default_controller_name',
                        lambda system_id: None)

    def column(name):
        c = sqlite3.connect(path)
        found = c.execute(f"SELECT {name} FROM games WHERE id = 1").fetchone()[0]
        c.close()
        return found
    return column


def _answer(monkeypatch, reply):
    monkeypatch.setattr('scraper.scrape_ai.get_game_details', lambda *a, **k: dict(reply))


def test_the_game_plus_system_read_is_written_once():
    from services import game_query
    assert ai_fill.load_game is game_query.load_game
    for rel in ('services/ai_fill.py', 'routes/games.py', 'services/launch_resolver.py',
                'services/standalone_settings.py'):
        assert not JOIN.search((ROOT / rel).read_text(encoding='utf-8')), rel


def test_a_fixup_added_late_is_still_cut_to_the_chosen_fields(library, monkeypatch):
    def stray(sets, filled_fields, *args, **kwargs):
        sets['franchise'] = 'Stray'
        filled_fields.append('franchise')
    monkeypatch.setattr(ai_fill, '_apply_fixups', stray)
    _answer(monkeypatch, {'genre': 'Racing'})

    filled = ai_fill.fill_game(ai_fill.load_game(1), fields=ai_fill.columns_for(['genre']))

    assert filled == ['genre']
    assert library('genre') == 'Racing'
    assert library('franchise') in (None, '')


def test_a_title_change_drops_the_filter_cache_once(library, monkeypatch):
    drops = []
    monkeypatch.setattr(ai_fill, 'invalidate_filter_cache', lambda: drops.append(1))
    _answer(monkeypatch, {'official_title': 'Fatal Run Deluxe', 'genre': 'Racing'})

    ai_fill.fill_game(ai_fill.load_game(1))

    assert library('title') == 'Fatal Run Deluxe'
    assert drops == [1]


def test_every_ai_fillable_column_is_tracked_or_named_as_left_out():
    from scraper.scrape_ai import AI_FILLABLE_FIELDS
    tracked = set(ai_fill._TRACKED_AS_MISSING)
    left_out = set(ai_fill._NOT_TRACKED_AS_MISSING)
    assert not tracked & left_out
    assert set(AI_FILLABLE_FIELDS) <= tracked | left_out
    assert tracked | left_out <= set(AI_FILLABLE_FIELDS)


def test_the_history_lists_what_is_still_missing(library, monkeypatch):
    import json
    _answer(monkeypatch, {'genre': 'Racing'})
    ai_fill.fill_game(ai_fill.load_game(1))
    entry = json.loads(library('scrape_history'))[-1]
    assert 'genre' not in entry['fields_missing']
    assert 'developer' in entry['fields_missing']
    assert 'genre (AI)' in entry['fields_filled']
