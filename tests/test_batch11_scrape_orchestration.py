"""Batch 11, scrape orchestration (PASS-59-378, 408, 410): what a scrape
asks of each source, and what it does when the sources fail. No test here
reaches a real service."""
import json
import logging
import sqlite3
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import pytest

from scraper import hybrid_scraper, scrape_ai, scrape_igdb, scrape_rawg, service_limits
from scraper import scraper_manager as sm
from services.jobs import bulk_scrape as bulk_scrape_mod
from services.jobs.bulk_scrape import BulkScrapeJob
from tests.test_pass59_204_file_region import library  # noqa: F401
from tests.test_scraper_parallel import stub_sources  # noqa: F401


# --- A08#5: every regional ScreenScraper name is scored ----------------------

def test_a_fallback_match_scores_every_regional_name():
    raw = {'id': 1, 'noms': [{'region': 'us', 'text': 'Mega Man'},
                             {'region': 'jp', 'text': 'Rockman'}]}
    assert hybrid_scraper._pick_best_fallback([raw], 'Rockman') is raw


# --- A08#3: a scrape no source answered does not mark the game scraped ------

def _scraped(path, game_id):
    conn = sqlite3.connect(path)
    found = conn.execute("SELECT scraped FROM games WHERE id = ?", (game_id,)).fetchone()[0]
    conn.close()
    return found


@pytest.mark.parametrize('answered', [False, True])
def test_a_scrape_no_source_answered_is_not_marked_scraped(library, monkeypatch, answered):
    import config
    add, _region = library
    add(1, 'Pitfall (USA).zip')

    def fallbacks(metadata, result, *args, **kwargs):
        if answered:
            metadata['publisher'] = 'Activision'
            result['sources_used'].append('IGDB')
    monkeypatch.setattr(hybrid_scraper, '_run_fallbacks', fallbacks)
    monkeypatch.setattr(hybrid_scraper, 'load_scraper_settings', lambda: {}, raising=False)

    result = hybrid_scraper.apply_hybrid_metadata(1, 'none', None, 'atari2600')

    assert bool(_scraped(config.DB_PATH, 1)) is answered
    assert result.get('no_source', False) is not answered


# --- A08#9: a failed save logs its traceback ---------------------------------

def test_a_failed_apply_logs_its_traceback(monkeypatch, caplog):
    conn = MagicMock()
    conn.cursor.return_value.execute.side_effect = RuntimeError('disk on fire')
    monkeypatch.setattr(hybrid_scraper, 'get_scraper_conn', lambda: conn)
    with caplog.at_level(logging.ERROR, logger='scraper.hybrid_scraper'):
        result = hybrid_scraper.apply_hybrid_metadata(1, 'none', None, 'atari2600')
    assert result['success'] is False
    failed = [r for r in caplog.records if 'Error applying hybrid metadata' in r.getMessage()]
    assert failed and failed[0].exc_info is not None


# --- PF02#6: the gap-fill does not repeat a search that found nothing --------

def _lookup(**searched_empty):
    return {'title': 'Sonic the Hedgehog', 'secondary_sources': [],
            'user_ticked': False, 'searched_empty': searched_empty}


def test_the_fallback_skips_a_search_that_already_found_nothing():
    asked = []
    found = hybrid_scraper._fallback_id(
        'igdb', 'IGDB', _lookup(igdb='Sonic The Hedgehog'), lambda: asked.append(1) or [])
    assert found is None and asked == []


@pytest.mark.parametrize('searched_empty', [{}, {'igdb': 'Sonic 2'}, {'rawg': 'Sonic the Hedgehog'}])
def test_the_fallback_searches_when_it_would_not_repeat_itself(searched_empty):
    asked = []
    hybrid_scraper._fallback_id('igdb', 'IGDB', _lookup(**searched_empty),
                                lambda: asked.append(1) or [])
    assert asked == [1]


def test_apply_takes_the_notes_apart_from_the_results(library, monkeypatch):
    add, _region = library
    add(1, 'Sonic (USA).zip')
    seen = {}

    def fallbacks(metadata, result, sources_data, game, db_game_id, primary_source,
                  system_folder, secondary_sources, *args, searched_empty=None, **kwargs):
        seen['secondary'] = secondary_sources
        seen['empty'] = searched_empty
    monkeypatch.setattr(hybrid_scraper, '_run_fallbacks', fallbacks)
    monkeypatch.setattr(hybrid_scraper, 'load_scraper_settings', lambda: {}, raising=False)
    hybrid_scraper.apply_hybrid_metadata(1, 'none', None, 'atari2600', secondary_sources=[
        {'source': 'tgdb', 'id': '5', 'name': 'Sonic'},
        {'source': 'rawg', 'id': None, 'searched_empty': 'Sonic'}])
    assert seen['secondary'] == [{'source': 'tgdb', 'id': '5', 'name': 'Sonic'}]
    assert seen['empty'] == {'rawg': 'Sonic'}


def test_the_search_names_each_source_that_found_nothing(stub_sources, monkeypatch):
    monkeypatch.setattr(sm, 'search_igdb', lambda *a, **k: [])

    def down(*a, **k):
        raise ConnectionError('TGDB is down')
    monkeypatch.setattr(sm, 'search_tgdb', down)
    empty = []
    sm.ScraperManager().search_games('Zelda', system_name='SNES', system_folder='snes',
                                     searched_empty=empty)
    # A source that failed is not "nothing there".
    assert empty == ['igdb']


# --- PF02#5: MobyGames only when the others found no good match -------------

@pytest.fixture
def moby(stub_sources, monkeypatch):
    asked = []
    monkeypatch.setattr(sm, 'get_api_key', lambda *a, **k: 'key')
    monkeypatch.setattr(sm, '_mobygames_breaker', lambda fn: fn)
    monkeypatch.setattr(sm, 'calculate_mobygames_score', lambda *a, **k: 50)
    monkeypatch.setattr(sm, 'search_mobygames',
                        lambda *a, **k: asked.append(1) or [{'source': 'mobygames', 'score': 50}])
    return asked


@pytest.mark.parametrize('when, asked', [(None, [1]), (lambda found: True, [1]),
                                         (lambda found: False, [])])
def test_mobygames_is_asked_only_when_wanted(moby, when, asked):
    results = sm.ScraperManager().search_games('Zelda', system_name='SNES',
                                               system_folder='snes', mobygames_when=when)
    assert moby == asked
    assert ('mobygames' in [r['source'] for r in results]) is bool(asked)


def test_mobygames_judges_the_other_sources_results(moby):
    seen = []
    sm.ScraperManager().search_games('Zelda', system_name='SNES', system_folder='snes',
                                     mobygames_when=lambda found: seen.extend(found) or False)
    assert sorted(r['source'] for r in seen) == sorted(
        ['esde', 'thegamesdb', 'igdb', 'rawg', 'screenscraper'])


# --- PF02#3: a search can be limited to some sources ------------------------

def test_a_search_asks_only_the_sources_named(stub_sources):
    results = sm.ScraperManager().search_games('Zelda', system_name='SNES', system_folder='snes',
                                               sources=('igdb', 'screenscraper'))
    assert [r['source'] for r in results] == ['igdb', 'screenscraper']


def test_the_alt_titles_backfill_asks_only_igdb_and_screenscraper(tmp_path):
    from services.jobs import alt_titles_backfill as backfill, base
    path = tmp_path / 'roms.db'
    conn = sqlite3.connect(path)
    conn.executescript("""
        CREATE TABLE systems (id INTEGER PRIMARY KEY, name TEXT, folder TEXT);
        CREATE TABLE games (id INTEGER PRIMARY KEY, title TEXT, system_id INTEGER,
                            rom_path TEXT, scraped INTEGER, alternate_titles TEXT,
                            igdb_id TEXT, screenscraper_id TEXT);
        INSERT INTO systems VALUES (1, 'SNES', 'snes');
        INSERT INTO games VALUES (1, 'Zelda', 1, '/roms/snes/Zelda.sfc', 1, NULL, NULL, NULL);
    """)
    conn.commit()
    conn.close()
    calls = []

    def connect():
        c = sqlite3.connect(path)
        c.row_factory = sqlite3.Row
        return c
    job = backfill.AltTitlesBackfillJob()
    with patch.object(backfill, '_get_conn', side_effect=connect), \
         patch.object(base, '_get_conn', side_effect=connect), \
         patch.object(base, 'persist_job_start', return_value=None), \
         patch.object(base, 'persist_job_progress', return_value=None), \
         patch.object(base, 'persist_job_complete', return_value=None), \
         patch.object(base, 'release_singleton_fd'), \
         patch('scraper.scraper_manager.scraper_manager.search_games',
               side_effect=lambda *a, **k: calls.append(k) or []):
        job._worker(True)
    assert calls and calls[0].get('sources') == ('igdb', 'screenscraper')


# --- A09a#2: a source that is down raises, so its breaker can open ----------

def test_igdb_search_raises_when_igdb_is_down(monkeypatch):
    monkeypatch.setattr(scrape_igdb, 'igdb_auth', lambda: 'token')
    monkeypatch.setattr(scrape_igdb, 'get_platform_id', lambda name: 19)

    def down(*a, **k):
        raise ConnectionError('IGDB API request failed after retries')
    monkeypatch.setattr(scrape_igdb, 'igdb_request', down)
    with pytest.raises(ConnectionError):
        scrape_igdb.search_games('Zelda', 'SNES')


def test_igdb_search_without_credentials_finds_nothing(monkeypatch):
    def no_keys():
        raise ValueError('IGDB credentials not configured.')
    monkeypatch.setattr(scrape_igdb, 'igdb_auth', no_keys)
    assert scrape_igdb.search_games('Zelda', 'SNES') == []


@pytest.mark.parametrize('key, stopped, raises', [
    ('key', False, True),     # no reply: RAWG is down
    ('key', True, False),     # the month's allowance is spent: service_limits
    ('', False, False),       # no key: nothing to ask
])
def test_rawg_search_raises_only_when_rawg_is_down(monkeypatch, key, stopped, raises):
    monkeypatch.setattr(scrape_rawg, '_make_request', lambda *a, **k: None)
    monkeypatch.setattr(scrape_rawg, '_get_api_key', lambda: key)
    monkeypatch.setattr(service_limits, 'stopped', lambda source: {'reason': 'x'} if stopped else None)
    if raises:
        with pytest.raises(ConnectionError):
            scrape_rawg.search_games('Zelda', 'snes')
    else:
        assert scrape_rawg.search_games('Zelda', 'snes') == []


def test_rawg_search_that_finds_nothing_does_not_raise(monkeypatch):
    monkeypatch.setattr(scrape_rawg, '_make_request', lambda *a, **k: {'results': []})
    assert scrape_rawg.search_games('Zelda', 'snes') == []


@pytest.fixture
def silent_ai(monkeypatch):
    monkeypatch.setattr(scrape_ai, 'get_active_provider',
                        lambda: {'provider': 'gemini', 'api_key': 'k', 'model': 'm'})
    # Down: no reply at all, as _post_to_ai records it.
    monkeypatch.setattr(scrape_ai, 'call_gemini', lambda *a, **k: scrape_ai._note_outage(None))
    monkeypatch.setattr(scrape_ai, 'official_title_context', lambda game_id: None)
    monkeypatch.setattr(service_limits, 'stopped', lambda source: None)


def test_an_ai_that_does_not_answer_raises_for_the_breaker(silent_ai):
    with pytest.raises(ConnectionError):
        scrape_ai.get_game_details(1, 'Zelda', 'SNES', existing_metadata={},
                                   only_fields=['genre'], raise_on_failure=True)
    # AI Fill still gets its None.
    assert scrape_ai.get_game_details(1, 'Zelda', 'SNES', existing_metadata={},
                                      only_fields=['genre']) is None


def test_the_ai_gap_fill_survives_a_provider_that_is_down(monkeypatch):
    def down(*a, **k):
        raise ConnectionError('AI provider gemini did not answer')
    monkeypatch.setattr(hybrid_scraper, 'AI_AVAILABLE', True)
    monkeypatch.setattr(hybrid_scraper, 'fetch_ai_metadata', down, raising=False)
    monkeypatch.setattr(sm, '_ai_breaker', lambda fn: fn)
    result = {'sources_used': [], 'filled_fields': []}
    hybrid_scraper._run_ai_fallback(
        {'title': None}, result, {}, 1,
        {'title': 'Zelda', 'system_name': 'SNES', 'system_folder': 'snes'}, {'ai': True})
    assert result['sources_used'] == []


# --- PF02#7: Fill Missing waits 30 days after a scrape that found nothing new

def _entry(days_ago, filled=(), sources=('IGDB',)):
    when = (datetime.now() - timedelta(days=days_ago)).isoformat()
    return json.dumps([{'timestamp': when, 'fields_filled': list(filled),
                        'sources_used': list(sources)}])


@pytest.mark.parametrize('history, expected', [
    (None, None),
    ('not json', None),
    (_entry(5, filled=['genre']), None),     # it found something
    (_entry(5, sources=()), None),           # nothing answered: no verdict
], ids=['none', 'not-json', 'found-something', 'nothing-answered'])  # fixed ids: the entries hold the time, and xdist workers must agree
def test_nothing_new_days_needs_a_scrape_that_found_nothing(history, expected):
    assert bulk_scrape_mod.nothing_new_days({'scrape_history': history}) == expected


def test_nothing_new_days_reads_utc_and_local_times():
    utc = json.dumps([{'timestamp': (datetime.now(timezone.utc) - timedelta(days=3)).isoformat(),
                       'fields_filled': [], 'sources_used': ['IGDB']}])
    assert round(bulk_scrape_mod.nothing_new_days({'scrape_history': utc})) == 3
    assert round(bulk_scrape_mod.nothing_new_days({'scrape_history': _entry(10)})) == 10


@pytest.mark.parametrize('mode', ['ai_fill', 'ai_fill_partial'])
def test_nothing_new_days_passes_over_an_ai_fill(mode):
    ai = {'timestamp': datetime.now(timezone.utc).isoformat(), 'fields_filled': [],
          'sources_used': ['AI'], 'scrape_mode': mode}
    found = json.loads(_entry(60, filled=['genre']))
    nothing = json.loads(_entry(10))

    def days(history):
        return bulk_scrape_mod.nothing_new_days({'scrape_history': json.dumps(history)})

    assert days(found + [ai]) is None
    assert days([ai]) is None
    assert round(days(nothing + [ai])) == 10


@pytest.fixture
def bulk_db(tmp_path):
    path = tmp_path / 'roms.db'
    conn = sqlite3.connect(path)
    conn.executescript("""
        CREATE TABLE systems (id INTEGER PRIMARY KEY, name TEXT, folder TEXT);
        CREATE TABLE games (id INTEGER PRIMARY KEY, title TEXT, system_id INTEGER,
                            rom_path TEXT, last_bulk_scraped TEXT, scrape_history TEXT);
        INSERT INTO systems VALUES (1, 'SNES', 'snes');
    """)
    conn.commit()
    conn.close()
    return path


def _run_bulk(path, game_ids, search, mode='fill_missing', apply=None):
    def connect():
        c = sqlite3.connect(path)
        c.row_factory = sqlite3.Row
        return c
    job = BulkScrapeJob()
    job.game_ids = game_ids
    job.scrape_mode = mode
    with patch.object(bulk_scrape_mod, '_get_conn', side_effect=connect), \
         patch.object(bulk_scrape_mod, 'persist_job_start', return_value=None), \
         patch.object(bulk_scrape_mod, 'persist_job_progress', return_value=None), \
         patch.object(bulk_scrape_mod, 'persist_job_complete', return_value=None), \
         patch.object(bulk_scrape_mod, 'record_outcome'), \
         patch.object(job, '_finish_worker'), \
         patch('scraper.scraper_manager.load_scraper_settings', return_value={}), \
         patch('scraper.scraper_manager.get_match_settings',
               return_value={'mode': 'score', 'min_score': 0}), \
         patch('scraper.scraper_manager.scraper_manager.search_games', side_effect=search), \
         patch('services.game_metadata_service.apply_hybrid_metadata_to_game',
               side_effect=apply or (lambda **k: {'success': True})):
        job._run_scrape()
    return job


def test_fill_missing_waits_30_days_after_a_scrape_that_found_nothing(bulk_db):
    conn = sqlite3.connect(bulk_db)
    conn.executemany("INSERT INTO games (id, title, system_id, scrape_history) VALUES (?, ?, 1, ?)", [
        (1, 'Nothing New', _entry(5)),
        (2, 'Long Ago', _entry(31)),
        (3, 'Found Some', _entry(5, filled=['genre'])),
    ])
    conn.commit()
    conn.close()
    searched = []
    _run_bulk(bulk_db, [1, 2, 3], lambda title, *a, **k: searched.append(title) or [])
    assert searched == ['Long Ago', 'Found Some']


def test_full_rescrape_ignores_the_30_days(bulk_db):
    conn = sqlite3.connect(bulk_db)
    conn.execute("INSERT INTO games (id, title, system_id, scrape_history) VALUES (1, 'Nothing New', 1, ?)",
                 (_entry(5),))
    conn.commit()
    conn.close()
    searched = []
    _run_bulk(bulk_db, [1], lambda title, *a, **k: searched.append(title) or [], mode='full_rescrape')
    assert searched == ['Nothing New']


# --- A08#3 / PF02#6 / PF02#5 in the bulk job ---------------------------------

def test_the_bulk_job_passes_on_what_it_searched_and_counts_no_source_as_no_update(bulk_db):
    conn = sqlite3.connect(bulk_db)
    conn.execute("INSERT INTO games (id, title, system_id) VALUES (1, 'Zelda', 1)")
    conn.commit()
    conn.close()
    seen = {}

    def search(title, system_name, system_folder, searched_empty=None, mobygames_when=None, **k):
        searched_empty.append('rawg')
        seen['moby_if_nothing'] = mobygames_when([])
        seen['moby_if_good'] = mobygames_when([{'score': 400, 'title_score': 300}])
        return [{'source': 'igdb', 'id': '7', 'name': 'Zelda', 'score': 400, 'title_score': 300}]

    def apply(**kwargs):
        seen['secondary'] = kwargs['secondary_sources']
        return {'success': True, 'no_source': True, 'sources_used': []}

    job = _run_bulk(bulk_db, [1], search, apply=apply)
    assert seen['moby_if_nothing'] is True and seen['moby_if_good'] is False
    assert {'source': 'rawg', 'id': None, 'searched_empty': 'Zelda'} in seen['secondary']
    assert (job.success_count, job.skipped_count) == (0, 1)
