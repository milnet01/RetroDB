"""PASS-59-786 lane A: play times come from IGDB, then RAWG, or are typed in.

INV-1 2 3 5 7 8 9 10 of docs/specs/PASS-59-786-play-time-sources.md; the page
half (INV-4, the screen half of INV-6) is lane B's.
"""
import sqlite3

import pytest

import config
from scraper import hltb_lookup, scrape_igdb, scrape_rawg
from tests.test_pass59_209_hltb import _game, db  # noqa: F401 - fixture

SUPER_METROID_TIMES = [{'game_id': 1103, 'hastily': 12600, 'normally': 36075,
                        'completely': 43800, 'count': 8}]


def _igdb(monkeypatch, *, times=(), found=(), calls=None, fail=None):
    """Stub IGDB: its token, its title search and its game_time_to_beats."""
    calls = calls if calls is not None else []
    monkeypatch.setattr(scrape_igdb, 'igdb_auth', lambda: 'token')

    def request(endpoint, body, token):
        calls.append((endpoint, body))
        if fail:
            raise fail
        return list(times)

    def search(title, system_name=None, limit=10):
        calls.append(('search', title))
        if fail:
            raise fail
        return list(found)

    monkeypatch.setattr(scrape_igdb, 'igdb_request', request)
    monkeypatch.setattr(scrape_igdb, 'search_games', search)
    return calls


def _rawg(monkeypatch, results=(), calls=None, fail=None):
    calls = calls if calls is not None else []
    monkeypatch.setattr(scrape_rawg, '_get_api_key', lambda: 'key')

    def search(title, system_folder=None, limit=10):
        calls.append(title)
        if fail:
            raise fail
        return list(results)

    monkeypatch.setattr(scrape_rawg, 'search_games', search)
    return calls


def _rawg_hit(name='Super Metroid', playtime=25, game_id=5):
    return {'id': game_id, 'name': name, 'playtime': playtime, 'platform_match': True,
            'matched_platform': 'SNES', 'release_date': '1994-03-19', 'source': 'rawg'}


def _igdb_hit(name='Super Metroid', game_id=1103):
    return {'id': str(game_id), 'name': name, 'platform_match': True,
            'matched_platform': 'Super Nintendo Entertainment System',
            'first_release_date': 765158400, 'source': 'igdb'}


def _game_row(db, game_id):
    return dict(db.execute('SELECT * FROM games WHERE id = ?', (game_id,)).fetchone())


def _with_igdb_id(db, title='Super Metroid', igdb_id=1103, **kw):
    game_id = _game(db, title, folder='snes', estimate=None, **kw)
    db.execute('UPDATE games SET igdb_id = ? WHERE id = ?', (igdb_id, game_id))
    db.commit()
    return game_id


def test_igdb_id_skips_title_search(monkeypatch):
    from scraper import playtime_sources
    calls = _igdb(monkeypatch, times=SUPER_METROID_TIMES)
    rawg_calls = _rawg(monkeypatch)
    found = playtime_sources.lookup_playtime('Super Metroid', 'snes', igdb_id=1103,
                                             raise_unavailable=True)
    assert calls == [('game_time_to_beats',
                      'fields game_id,hastily,normally,completely,count; where game_id = 1103;')]
    assert rawg_calls == []
    assert found['source'] == 'igdb'
    assert found['match_confidence'] == 100
    assert found['match_name'] == 'Super Metroid'


def test_igdb_title_search_runs_without_an_id(monkeypatch):
    from scraper import playtime_sources
    calls = _igdb(monkeypatch, times=SUPER_METROID_TIMES, found=[_igdb_hit()])
    found = playtime_sources.lookup_playtime('Super Metroid', 'snes', raise_unavailable=True)
    assert calls[0] == ('search', 'Super Metroid')
    assert calls[1] == ('game_time_to_beats',
                        'fields game_id,hastily,normally,completely,count; where game_id = (1103);')
    assert (found['source'], found['game_id'], found['players']) == ('igdb', 1103, 8)
    assert found['match_confidence'] == 100


def test_igdb_seconds_to_stored_text(db, monkeypatch):
    from services.hltb_service import lookup_service
    game_id = _with_igdb_id(db)
    _igdb(monkeypatch, times=SUPER_METROID_TIMES)
    _rawg(monkeypatch)
    reply = lookup_service.lookup(game_id)
    row = _game_row(db, game_id)
    assert row['playtime_estimate'] == 'Main: 3.5 hrs | Main+Extras: 10 hrs | 100%: 12.2 hrs'
    assert (row['playtime_source'], row['playtime_source_id'], row['playtime_reports']) == \
        ('igdb', 1103, 8)
    assert row['hltb_id'] is None and row['hltb_players'] is None
    assert (reply['source'], reply['source_id'], reply['reports']) == ('igdb', 1103, 8)


def test_a_missing_igdb_figure_is_left_out(monkeypatch):
    from scraper import playtime_sources
    _igdb(monkeypatch, times=[{'game_id': 1, 'normally': 7200, 'count': 2}])
    found = playtime_sources.lookup_playtime('X', 'snes', igdb_id=1)
    assert (found['main_story'], found['main_plus_sides'], found['completionist']) == \
        (None, 2.0, None)


def test_rawg_only_after_igdb_empty(db, monkeypatch):
    from services.hltb_service import lookup_service
    # IGDB answers: RAWG is never asked.
    game_id = _with_igdb_id(db)
    _igdb(monkeypatch, times=SUPER_METROID_TIMES)
    rawg_calls = _rawg(monkeypatch, [_rawg_hit()])
    lookup_service.lookup(game_id)
    assert rawg_calls == []

    # IGDB has no time: RAWG's average is stored as Average, source rawg.
    other = _with_igdb_id(db, 'Metroid Fusion', igdb_id=77)
    _igdb(monkeypatch, times=[])
    rawg_calls = _rawg(monkeypatch, [_rawg_hit('Metroid Fusion', playtime=25, game_id=9)])
    reply = lookup_service.lookup(other)
    row = _game_row(db, other)
    assert rawg_calls == ['Metroid Fusion']
    assert row['playtime_estimate'] == 'Average: 25 hrs'
    assert (row['playtime_source'], row['playtime_source_id'], row['playtime_reports']) == \
        ('rawg', 9, None)
    assert reply['source'] == 'rawg'


def test_rawg_playtime_zero_is_no_answer(monkeypatch):
    from scraper import playtime_sources
    _igdb(monkeypatch, times=[])
    _rawg(monkeypatch, [_rawg_hit(playtime=0)])
    assert playtime_sources.lookup_playtime('Super Metroid', 'snes') is None


def test_rawg_search_results_carry_playtime(monkeypatch):
    monkeypatch.setattr(scrape_rawg, '_get_api_key', lambda: 'key')
    monkeypatch.setattr(scrape_rawg, '_make_request', lambda endpoint, params=None: {
        'results': [{'id': 1, 'name': 'A', 'playtime': 12}]})
    assert scrape_rawg.search_games('A')[0]['playtime'] == 12


def test_not_answering(db, monkeypatch):
    from scraper import playtime_sources
    from services.hltb_service import HLTBNotAnswering, lookup_service
    game_id = _with_igdb_id(db)
    db.execute("UPDATE games SET playtime_estimate = 'Main: 9 hrs' WHERE id = ?", (game_id,))
    db.commit()
    _igdb(monkeypatch, fail=ConnectionError('down'))
    _rawg(monkeypatch, fail=ConnectionError('down'))
    with pytest.raises(playtime_sources.HLTBUnavailable):
        playtime_sources.lookup_playtime('Super Metroid', 'snes', igdb_id=1103,
                                         raise_unavailable=True)
    assert playtime_sources.lookup_playtime('Super Metroid', 'snes', igdb_id=1103) is None
    with pytest.raises(HLTBNotAnswering):
        lookup_service.lookup(game_id)
    assert _game_row(db, game_id)['playtime_estimate'] == 'Main: 9 hrs'


def test_no_credentials_for_either_source_is_not_answering(monkeypatch):
    from scraper import playtime_sources
    monkeypatch.setattr(scrape_igdb, 'igdb_auth',
                        lambda: (_ for _ in ()).throw(ValueError('no credentials')))
    monkeypatch.setattr(scrape_rawg, '_get_api_key', lambda: '')
    with pytest.raises(playtime_sources.HLTBUnavailable):
        playtime_sources.lookup_playtime('X', 'snes', igdb_id=5, raise_unavailable=True)


def test_missing_igdb_credentials_go_on_to_rawg(monkeypatch):
    from scraper import playtime_sources
    monkeypatch.setattr(scrape_igdb, 'igdb_auth',
                        lambda: (_ for _ in ()).throw(ValueError('no credentials')))
    _rawg(monkeypatch, [_rawg_hit()])
    found = playtime_sources.lookup_playtime('Super Metroid', 'snes', igdb_id=5)
    assert found['source'] == 'rawg'


def test_a_rawg_stop_after_an_empty_igdb_is_not_answering(monkeypatch):
    from scraper import playtime_sources, service_limits
    _igdb(monkeypatch, times=[])
    _rawg(monkeypatch, [])
    service_limits.stop(service_limits.RAWG, 3600)
    with pytest.raises(playtime_sources.HLTBUnavailable):
        playtime_sources.lookup_playtime('X', 'snes', igdb_id=5, raise_unavailable=True)


def test_hltb_never_called(db, monkeypatch):
    from scraper import base_scraper, playtime_sources
    from services.hltb_service import HLTBError, lookup_service
    from services.jobs import hltb_bulk
    urls = []

    def fake_http(url, *a, **k):
        urls.append(url)
        return None

    for module in (base_scraper, hltb_lookup, scrape_igdb, scrape_rawg):
        for name in ('http_get', 'http_post'):
            if hasattr(module, name):
                monkeypatch.setattr(module, name, fake_http)

    def forbidden(*a, **k):
        raise AssertionError('HowLongToBeat was asked')

    monkeypatch.setattr(hltb_lookup, 'lookup_playtime', forbidden)
    monkeypatch.setattr(hltb_lookup, '_search_hltb', forbidden)
    monkeypatch.setattr(hltb_lookup, '_get_auth_token', forbidden)
    monkeypatch.setattr(scrape_igdb, 'igdb_auth', lambda: 'token')
    monkeypatch.setattr(scrape_rawg, '_get_api_key', lambda: 'key')
    game_id = _with_igdb_id(db)
    with pytest.raises(HLTBError):
        lookup_service.lookup(game_id)
    with pytest.raises(HLTBError):
        lookup_service.search('Super Metroid', 'snes')
    job = hltb_bulk.HLTBBulkLookupJob()
    job.only_missing = True
    job._worker()
    assert not [u for u in urls if 'howlongtobeat' in u]
    assert urls  # IGDB or RAWG was asked instead
    assert playtime_sources.lookup_playtime  # the module the callers use


def test_no_caller_imports_the_hltb_lookup():
    import pathlib
    import re
    root = pathlib.Path(__file__).resolve().parent.parent
    for rel in ('services', 'routes', 'scraper', 'app.py'):
        paths = [root / rel] if rel.endswith('.py') else sorted((root / rel).rglob('*.py'))
        for path in paths:
            if path.name == 'hltb_lookup.py':
                continue
            text = path.read_text(encoding='utf-8')
            assert not re.search(r'hltb_lookup import[^\n]*lookup_playtime', text), path
            assert 'hltb_lookup.lookup_playtime' not in text, path


def test_bulk_skips_manual(db, monkeypatch):
    from scraper import playtime_sources
    from services.jobs import hltb_bulk
    typed = _game(db, 'Typed', folder='snes', estimate='Main: 1 hrs', reviewed=0)
    db.execute("UPDATE games SET playtime_source = 'manual' WHERE id = ?", (typed,))
    other = _game(db, 'Plain', folder='snes', estimate='Main: 2 hrs', reviewed=0)
    db.commit()
    asked = []

    def would_apply(title, **kw):
        asked.append(title)
        return {'game_id': 1, 'players': 3, 'match_name': title, 'match_platform': None,
                'match_confidence': 100, 'platform_mismatch': False, 'year_mismatch': False,
                'main_story': 9.0, 'main_plus_sides': None, 'completionist': None,
                'release_world': None, 'search_term_used': title,
                'matched_via_alternate': False, 'source': 'igdb'}

    monkeypatch.setattr(playtime_sources, 'lookup_playtime', would_apply)
    job = hltb_bulk.HLTBBulkLookupJob()
    job.only_missing = False
    job._worker()
    assert asked == ['Plain']
    assert _game_row(db, typed)['playtime_estimate'] == 'Main: 1 hrs'
    assert _game_row(db, other)['playtime_source'] == 'igdb'


def test_write_match_never_overwrites_manual_when_the_job_writes(db):
    from services.hltb_service import write_match
    typed = _game(db, 'Typed', folder='snes', estimate='Main: 1 hrs', reviewed=0)
    db.execute("UPDATE games SET playtime_source = 'manual' WHERE id = ?", (typed,))
    db.commit()
    write_match(db.execute, typed, playtime='Main: 9 hrs', match_name='T', match_platform=None,
                confidence=100, hltb_id=None, players=None, reviewed=False,
                only_unreviewed=True, source='igdb')
    assert _game_row(db, typed)['playtime_estimate'] == 'Main: 1 hrs'


def test_bulk_stores_source_and_a_queued_row_applies_it(db, monkeypatch):
    from scraper import playtime_sources
    from services.hltb_service import pending_queue
    from services.jobs import hltb_bulk
    game_id = _game(db, 'Alt', folder='snes', estimate=None, reviewed=0)

    def via_alternate(title, **kw):
        return {'game_id': 33, 'players': 4, 'match_name': title, 'match_platform': None,
                'match_confidence': 100, 'platform_mismatch': False, 'year_mismatch': False,
                'main_story': None, 'main_plus_sides': None, 'completionist': 9.0,
                'release_world': None, 'search_term_used': 'Other',
                'matched_via_alternate': True, 'source': 'rawg'}

    monkeypatch.setattr(playtime_sources, 'lookup_playtime', via_alternate)
    job = hltb_bulk.HLTBBulkLookupJob()
    job.only_missing = True
    job._worker()
    queued = db.execute('SELECT * FROM hltb_pending_matches').fetchone()
    assert queued['source'] == 'rawg'
    pending_queue.approve(queued['id'])
    row = _game_row(db, game_id)
    assert (row['playtime_source'], row['playtime_source_id'], row['playtime_reports']) == \
        ('rawg', 33, 4)
    assert row['hltb_id'] is None


def test_main_story_hours_average():
    from services.playtime import main_story_hours
    assert main_story_hours('Average: 25 hrs') == 25.0
    assert main_story_hours('Average: 36 mins') == pytest.approx(0.6)
    assert main_story_hours('Main: 5 hrs | Average: 25 hrs') == 5.0
    assert main_story_hours('Average: 25 hrs | Main: 5 hrs') == 5.0
    assert main_story_hours('Main+Extras: 10 hrs') is None


def test_migration_058_backfill():
    import importlib
    migration = importlib.import_module('services.migrations.scripts.058_playtime_source')
    conn = sqlite3.connect(':memory:')
    conn.execute('CREATE TABLE games (id INTEGER PRIMARY KEY, playtime_estimate TEXT, '
                 'hltb_id INTEGER, hltb_players INTEGER)')
    conn.execute('CREATE TABLE hltb_pending_matches (id INTEGER PRIMARY KEY, game_id INTEGER)')
    conn.executemany('INSERT INTO games VALUES (?, ?, ?, ?)', [
        (1, 'Main: 5 hrs', 77, 12), (2, None, None, None), (3, '', 5, 1),
        (4, 'Main: 2 hrs', None, None)])
    conn.execute('INSERT INTO hltb_pending_matches VALUES (1, 1)')
    migration.apply(conn)
    migration.apply(conn)  # twice without harm
    rows = {r[0]: r[1:] for r in conn.execute(
        'SELECT id, playtime_estimate, playtime_source, playtime_source_id, playtime_reports '
        'FROM games')}
    assert rows[1] == ('Main: 5 hrs', 'hltb', 77, 12)
    assert rows[2] == (None, None, None, None)
    assert rows[3] == ('', None, None, None)
    assert rows[4] == ('Main: 2 hrs', 'hltb', None, None)
    assert conn.execute('SELECT source FROM hltb_pending_matches').fetchone() == ('hltb',)
    assert {'hltb_id', 'hltb_players'} <= {r[1] for r in conn.execute('PRAGMA table_info(games)')}


def test_migration_058_is_registered():
    from services import migrations
    assert '058_playtime_source' in migrations.MIGRATIONS


def test_hand_entry_save(db):
    from services.hltb_service import HLTBError, save_manual_times
    game_id = _with_igdb_id(db)
    db.execute("UPDATE games SET playtime_estimate = 'Main: 9 hrs', playtime_source = 'igdb', "
               "playtime_source_id = 1103, playtime_reports = 8, hltb_match_name = 'Super Metroid' "
               "WHERE id = ?", (game_id,))
    db.commit()

    # An unchanged save writes nothing.
    assert save_manual_times(game_id, 9, None, None) is False
    row = _game_row(db, game_id)
    assert (row['playtime_source'], row['playtime_source_id']) == ('igdb', 1103)

    # A changed box is stored by hand and counts as confirmed.
    assert save_manual_times(game_id, 3.5, 10, '12.2') is True
    row = _game_row(db, game_id)
    assert row['playtime_estimate'] == 'Main: 3.5 hrs | Main+Extras: 10 hrs | 100%: 12.2 hrs'
    assert (row['playtime_source'], row['playtime_source_id'], row['playtime_reports'],
            row['hltb_match_reviewed'], row['hltb_match_name']) == ('manual', None, None, 1, None)

    # Emptying every box clears the time.
    assert save_manual_times(game_id, None, '', None) is True
    row = _game_row(db, game_id)
    assert row['playtime_estimate'] is None and row['playtime_source'] is None

    for bad in (-1, 10001, 'abc', float('nan'), True):
        with pytest.raises(HLTBError):
            save_manual_times(game_id, bad, None, None)


def test_clear_empties_the_source(db):
    from services.hltb_service import lookup_service
    game_id = _with_igdb_id(db)
    db.execute("UPDATE games SET playtime_estimate = 'Main: 9 hrs', playtime_source = 'igdb', "
               "playtime_source_id = 1103, playtime_reports = 8 WHERE id = ?", (game_id,))
    db.commit()
    lookup_service.clear(game_id)
    row = _game_row(db, game_id)
    assert (row['playtime_source'], row['playtime_source_id'], row['playtime_reports']) == \
        (None, None, None)


def test_game_cleanup_clears_the_source_columns():
    from services.game_cleanup import _SCRAPED_FIELDS
    assert {'playtime_source', 'playtime_source_id', 'playtime_reports'} <= set(_SCRAPED_FIELDS)


def test_a_non_hltb_match_is_not_judged_by_hltb_platform_names(db):
    from services.hltb_service import pending_queue
    game_id = _game(db, 'Super Metroid', folder='snes', estimate='Main: 3.5 hrs',
                    platform='Super Nintendo Entertainment System')
    db.execute("UPDATE games SET playtime_source = 'igdb' WHERE id = ?", (game_id,))
    db.commit()
    assert pending_queue.count_stored_suspects() == 0
