"""PASS-59-786 lane A: play times come from IGDB, then RAWG, or are typed in.

INV-1 2 3 5 7 8 9 10 of docs/specs/PASS-59-786-play-time-sources.md (lane A);
INV-4 and the screen half of INV-6 (lane B) are at the end of this file.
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
                        lambda: (_ for _ in ()).throw(scrape_igdb.IGDBNotConfigured('no credentials')))
    monkeypatch.setattr(scrape_rawg, '_get_api_key', lambda: '')
    with pytest.raises(playtime_sources.HLTBUnavailable):
        playtime_sources.lookup_playtime('X', 'snes', igdb_id=5, raise_unavailable=True)


def test_missing_igdb_credentials_go_on_to_rawg(monkeypatch):
    from scraper import playtime_sources
    monkeypatch.setattr(scrape_igdb, 'igdb_auth',
                        lambda: (_ for _ in ()).throw(scrape_igdb.IGDBNotConfigured('no credentials')))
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


# --- Lane B: the pages and the edit windows (INV-4, INV-6) --------------------

def _read(rel):
    from pathlib import Path
    return (Path(__file__).resolve().parent.parent / rel).read_text(encoding='utf-8')


RAWG_LINE = 'Average play time from RAWG'
# The line as a page draws it; the JS strings list on every page also holds the words.
RAWG_LINK = '<div class="play-time-source"><a href="https://rawg.io/"'


@pytest.fixture
def page_game(admin_test_client):
    """A game in the app's own throwaway database, and a signed-in client."""
    import os
    import app  # noqa: F401 - builds the throwaway schema
    conn = sqlite3.connect(os.environ['RETRODB_DB_PATH'])
    conn.execute("INSERT INTO systems (name, folder) VALUES ('Sinclair ZX Spectrum', 'b786_zx')")
    sid = conn.execute("SELECT id FROM systems WHERE folder = 'b786_zx'").fetchone()[0]
    gid = conn.execute(
        "INSERT INTO games (system_id, title, rom_path) VALUES (?, 'OutRun', '/roms/b786.z80')",
        (sid,)).lastrowid
    conn.commit()
    client, csrf = admin_test_client()

    def set_time(text, source, reports=None):
        conn.execute("UPDATE games SET playtime_estimate = ?, playtime_source = ?, "
                     "playtime_reports = ?, hltb_match_reviewed = 0 WHERE id = ?",
                     (text, source, reports, gid))
        conn.commit()

    def row():
        return dict(conn.execute("SELECT * FROM games WHERE id = ?", (gid,)).fetchone())

    conn.row_factory = sqlite3.Row
    yield client, csrf, gid, set_time, row
    conn.execute("DELETE FROM games WHERE system_id = ?", (sid,))
    conn.execute("DELETE FROM systems WHERE id = ?", (sid,))
    conn.commit()
    conn.close()


def test_rawg_credit_on_every_page(page_game):
    client, _, gid, set_time, _row = page_game

    # The game page: a RAWG time carries RAWG's credit, an IGDB one does not.
    set_time('Average: 25 hrs', 'rawg')
    html = client.get(f'/game/{gid}').get_data(as_text=True)
    assert RAWG_LINK in html and 'Average' in html
    set_time('Main: 3.5 hrs | Main+Extras: 10 hrs | 100%: 12.2 hrs', 'igdb', 8)
    html = client.get(f'/game/{gid}').get_data(as_text=True)
    assert RAWG_LINK not in html
    assert 'Times from IGDB (8 reports)' in html

    # The achievement pages' play-time box.
    import app as app_module
    env = app_module.app.jinja_env
    source = ('{% from "_macros/game_page.html" import hltb_panel with context %}'
              "{{ hltb_panel('ach', game) }}")
    for stored, source_name, reports, expect_rawg in (
            ('Average: 25 hrs', 'rawg', None, True),
            ('Main: 3.5 hrs', 'igdb', 8, False)):
        game = {'title': 'OutRun', 'playtime_estimate': stored, 'playtime_source': source_name,
                'playtime_reports': reports, 'hltb_match_name': None}
        with app_module.app.test_request_context('/'):
            panel = env.from_string(source).render(game=game, has_permission=lambda _p: True)
        assert (RAWG_LINE in panel) is expect_rawg
        if expect_rawg:
            assert 'href="https://rawg.io/"' in panel and 'rel="noopener noreferrer"' in panel

    # The pages whose time is built in the browser or by their own markup draw
    # the line from the same two pieces.
    for rel in ('templates/game_detail.html', 'templates/psn_trophy_detail.html',
                'templates/local_trophy_detail.html'):
        text = _read(rel)
        assert 'play_time_source(' in text or 'playTimeSourceHtml(' in text, rel
    assert 'playTimeSourceHtml(' in _read('templates/local_trophy_detail.html')
    assert 'playTimeSourceHtml(' in _read('static/js/game-modals.js')
    assert 'playTimeSourceText(' in _read('templates/hltb_review.html')
    assert 'https://rawg.io/' in _read('static/js/utils.js')
    assert "'source': game.get('playtime_source')" in _read('routes/trophies.py')


def test_the_howlongtobeat_link_shows_only_for_a_howlongtobeat_time(page_game):
    client, _, gid, set_time, row = page_game
    set_time('Main: 9 hrs', 'igdb', 8)
    import os
    conn = sqlite3.connect(os.environ['RETRODB_DB_PATH'])
    conn.execute("UPDATE games SET hltb_id = 77, hltb_match_name = 'OutRun' WHERE id = ?", (gid,))
    conn.commit()
    assert 'howlongtobeat.com/game/77' not in client.get(f'/game/{gid}').get_data(as_text=True)
    set_time('Main: 9 hrs', 'hltb')
    assert 'howlongtobeat.com/game/77' in client.get(f'/game/{gid}').get_data(as_text=True)
    conn.close()


def test_hand_entry_save_from_the_edit_window_api(page_game):
    client, csrf, gid, set_time, row = page_game
    headers = {'X-CSRF-Token': csrf}
    stored = 'Main: 9 hrs | Main+Extras: 12 hrs'
    set_time(stored, 'igdb', 8)

    # The window shows the stored time in its boxes (the detail API feeds it).
    detail = client.get(f'/api/game/{gid}/detail').get_json()['game']
    assert detail['playtime_boxes'] == {'main': 9.0, 'extra': 12.0, 'complete': None}
    assert detail['playtime_source'] == 'igdb' and detail['playtime_reports'] == 8

    # An unchanged save writes nothing about play time.
    same = {'title': 'OutRun', 'playtime_main': '9', 'playtime_extra': '12',
            'playtime_complete': '', 'playtime_loaded': stored}
    assert client.post(f'/api/game/{gid}/edit', json=same, headers=headers).status_code == 200
    assert (row()['playtime_estimate'], row()['playtime_source']) == (stored, 'igdb')

    # A changed box is stored by hand and noted as a hand edit.
    typed = dict(same, playtime_main='3.5', playtime_complete='12.2')
    assert client.post(f'/api/game/{gid}/edit', json=typed, headers=headers).status_code == 200
    now = row()
    assert now['playtime_estimate'] == 'Main: 3.5 hrs | Main+Extras: 12 hrs | 100%: 12.2 hrs'
    assert (now['playtime_source'], now['playtime_source_id'], now['playtime_reports']) == \
        ('manual', None, None)
    assert 'playtime_estimate (manual)' in now['scrape_history']

    # Emptying all three boxes clears the time.
    loaded = now['playtime_estimate']
    empty = {'title': 'OutRun', 'playtime_main': '', 'playtime_extra': '',
             'playtime_complete': '', 'playtime_loaded': loaded}
    assert client.post(f'/api/game/{gid}/edit', json=empty, headers=headers).status_code == 200
    assert (row()['playtime_estimate'], row()['playtime_source']) == (None, None)

    # A bad box is refused and writes nothing.
    set_time(stored, 'igdb', 8)
    bad = dict(same, playtime_main='20000')
    reply = client.post(f'/api/game/{gid}/edit', json=bad, headers=headers)
    assert reply.status_code == 400
    assert (row()['playtime_estimate'], row()['playtime_source']) == (stored, 'igdb')

    # A RAWG average has no box: saving with the boxes empty keeps it.
    set_time('Average: 25 hrs', 'rawg')
    keep = {'title': 'OutRun', 'playtime_main': '', 'playtime_extra': '',
            'playtime_complete': '', 'playtime_loaded': 'Average: 25 hrs'}
    assert client.post(f'/api/game/{gid}/edit', json=keep, headers=headers).status_code == 200
    assert (row()['playtime_estimate'], row()['playtime_source']) == ('Average: 25 hrs', 'rawg')


def test_hand_entry_save_through_the_game_page_form(page_game):
    client, csrf, gid, set_time, row = page_game
    stored = 'Main: 9 hrs'
    set_time(stored, 'igdb', 8)
    page = client.get(f'/game/{gid}').get_data(as_text=True)
    assert 'name="edit_playtime_main"' in page and 'value="9"' in page

    def submit(**boxes):
        form = {'action': 'edit_metadata', 'edit_title': 'OutRun', 'csrf_token': csrf,
                'edit_playtime_loaded': stored, **{f'edit_playtime_{k}': v for k, v in boxes.items()}}
        return client.post(f'/game/{gid}', data=form, headers={'X-CSRF-Token': csrf})

    submit(main='9', extra='', complete='')
    assert (row()['playtime_estimate'], row()['playtime_source']) == (stored, 'igdb')
    submit(main='9', extra='2.5', complete='')
    assert row()['playtime_estimate'] == 'Main: 9 hrs | Main+Extras: 2.5 hrs'
    assert row()['playtime_source'] == 'manual'
    assert 'playtime_estimate (manual)' in row()['scrape_history']


# --- cold-review fixes (Batch 63, lane D) -----------------------------------


def _unavailable_stub(igdb_failed):
    from scraper import playtime_sources
    asked = []

    def lookup(title, **kw):
        asked.append(title)
        raise playtime_sources.HLTBUnavailable('down', igdb_failed=igdb_failed)

    return asked, lookup


def _run_bulk(db, monkeypatch, titles, lookup):
    from scraper import playtime_sources
    from services.jobs import hltb_bulk
    for title in titles:
        _game(db, title, folder='snes', estimate=None, reviewed=0)
    monkeypatch.setattr(playtime_sources, 'lookup_playtime', lookup)
    job = hltb_bulk.HLTBBulkLookupJob()
    job.only_missing = True
    job._worker()
    return job


def test_bulk_a_rawg_only_failure_does_not_end_the_run(db, monkeypatch):
    asked, lookup = _unavailable_stub(igdb_failed=False)
    job = _run_bulk(db, monkeypatch, ['A', 'B', 'C', 'D', 'E'], lookup)
    assert asked == ['A', 'B', 'C', 'D', 'E']
    assert job.error_message is None and job.failed_count == 5


def test_bulk_igdb_failures_in_a_row_end_the_run(db, monkeypatch):
    asked, lookup = _unavailable_stub(igdb_failed=True)
    job = _run_bulk(db, monkeypatch, ['A', 'B', 'C', 'D', 'E'], lookup)
    assert asked == ['A', 'B', 'C']
    assert job.error_message is not None


def test_an_igdb_failure_does_not_go_on_to_rawg(db, monkeypatch):
    from scraper import playtime_sources
    _igdb(monkeypatch, fail=ConnectionError('down'))
    rawg_calls = _rawg(monkeypatch, [_rawg_hit()])
    assert playtime_sources.lookup_playtime('Super Metroid', 'snes', igdb_id=1103) is None
    with pytest.raises(playtime_sources.HLTBUnavailable) as caught:
        playtime_sources.lookup_playtime('Super Metroid', 'snes', igdb_id=1103,
                                         raise_unavailable=True)
    assert caught.value.igdb_failed is True
    assert rawg_calls == []


def test_an_igdb_stop_does_not_go_on_to_rawg(monkeypatch):
    from scraper import playtime_sources, service_limits
    _igdb(monkeypatch, times=SUPER_METROID_TIMES)
    rawg_calls = _rawg(monkeypatch, [_rawg_hit()])
    service_limits.stop(service_limits.IGDB, 3600)
    assert playtime_sources.lookup_playtime('Super Metroid', 'snes', igdb_id=1103) is None
    assert rawg_calls == []


def test_the_search_route_uses_the_games_igdb_id_for_its_own_title(page_game, monkeypatch):
    import os
    client, csrf, gid, _set_time, _row = page_game
    conn = sqlite3.connect(os.environ['RETRODB_DB_PATH'])
    conn.execute('UPDATE games SET igdb_id = 4242 WHERE id = ?', (gid,))
    conn.commit()
    conn.close()
    calls = _igdb(monkeypatch, times=[{'game_id': 4242, 'hastily': 3600, 'count': 3}])
    _rawg(monkeypatch)
    headers = {'X-CSRF-Token': csrf}
    for query_text in ('OutRun', '  outrun '):
        calls.clear()
        reply = client.post('/api/hltb/search', headers=headers, json={
            'query': query_text, 'system_folder': 'b786_zx', 'game_id': gid})
        assert reply.status_code == 200, reply.get_json()
        assert calls == [('game_time_to_beats',
                          'fields game_id,hastily,normally,completely,count; where game_id = 4242;')]
        assert reply.get_json()['result']['match_platform'] == 'Sinclair ZX Spectrum'
    # Typed text that is not the game's title is searched as typed.
    calls.clear()
    client.post('/api/hltb/search', headers=headers, json={
        'query': 'Something else', 'system_folder': 'b786_zx', 'game_id': gid})
    assert calls[0] == ('search', 'Something else')


def test_an_igdb_id_match_carries_the_games_own_platform(monkeypatch):
    from scraper import playtime_sources
    _igdb(monkeypatch, times=SUPER_METROID_TIMES)
    found = playtime_sources.lookup_playtime('Super Metroid', 'snes', igdb_id=1103,
                                             platform_name='Super Nintendo')
    assert found['match_platform'] == 'Super Nintendo'


def test_applying_a_queued_row_keeps_the_stored_source_id_and_reports(db):
    from services.hltb_service import pending_queue
    game_id = _game(db, 'Kept', folder='snes', estimate='Main: 9 hrs', reviewed=0)
    db.execute("UPDATE games SET playtime_source = 'igdb', playtime_source_id = 1103, "
               "playtime_reports = 8 WHERE id = ?", (game_id,))
    db.execute("INSERT INTO hltb_pending_matches (game_id, match_name, confidence, playtime, "
               "reason, source) VALUES (?, 'Kept', 99, 'Main: 9 hrs', 'stored_title', 'igdb')",
               (game_id,))
    db.commit()
    pending_queue.approve(db.execute('SELECT id FROM hltb_pending_matches').fetchone()['id'])
    row = _game_row(db, game_id)
    assert (row['playtime_source'], row['playtime_source_id'], row['playtime_reports']) == \
        ('igdb', 1103, 8)


def test_a_new_source_never_shows_the_old_count(db):
    from services.hltb_service import write_match
    game_id = _game(db, 'Old', folder='snes', estimate='Main: 9 hrs', reviewed=0)
    db.execute("UPDATE games SET playtime_source = 'hltb', playtime_source_id = 5, "
               "playtime_reports = 30, hltb_id = 5, hltb_players = 30 WHERE id = ?", (game_id,))
    db.commit()
    write_match(db.execute, game_id, playtime='Main: 3 hrs', match_name='Old', match_platform=None,
                confidence=100, hltb_id=77, players=None, reviewed=False,
                keep_old=('playtime_estimate', 'hltb_id', 'hltb_players'), source='igdb')
    row = _game_row(db, game_id)
    assert (row['playtime_source'], row['playtime_source_id'], row['playtime_reports']) == \
        ('igdb', 77, None)
    assert row['hltb_id'] is None and row['hltb_players'] is None


def test_a_time_that_rounds_to_zero_fills_no_box():
    from services.hltb_service import hand_typed_times
    from services.playtime import playtime_boxes
    assert playtime_boxes('Main: 2 mins') == {'main': None, 'extra': None, 'complete': None}
    assert hand_typed_times('', '', '', 'Main: 2 mins')[0] is False


def test_the_loaded_play_time_must_be_short_text(page_game):
    client, csrf, gid, set_time, row = page_game
    headers = {'X-CSRF-Token': csrf}
    set_time('Main: 9 hrs', 'igdb', 8)
    for loaded in (['Main: 9 hrs'], 5, 'x' * 2001):
        body = {'title': 'OutRun', 'playtime_main': '3', 'playtime_extra': '',
                'playtime_complete': '', 'playtime_loaded': loaded}
        assert client.post(f'/api/game/{gid}/edit', json=body, headers=headers).status_code == 400
    assert (row()['playtime_estimate'], row()['playtime_source']) == ('Main: 9 hrs', 'igdb')


def test_the_help_names_what_the_screen_shows():
    help_text = _read('templates/help.html')
    section = help_text[help_text.index('<section id="hltb"'):help_text.index('<!-- Trophies -->')]
    assert 'Look Up Play Time"' in section and 'Look Up Play Times' not in section
    assert 'Main Story</strong>, <strong>Main + Extras</strong> and <strong>Completionist' in section
    for rel in ('templates/_modals/game_edit_modal.html', 'templates/_modals/edit_modal.html'):
        for label in ("_('Main Story')", "_('Main + Extras')", "_('Completionist')"):
            assert label in _read(rel), (rel, label)
    assert "_('Look Up Play Time')" in _read('templates/_modals/game_edit_modal.html')


def test_the_igdb_report_count_has_a_singular_and_a_plural_form(page_game):
    client, _, gid, set_time, _row = page_game
    set_time('Main: 3 hrs', 'igdb', 1)
    assert 'Times from IGDB (1 report)' in client.get(f'/game/{gid}').get_data(as_text=True)
    set_time('Main: 3 hrs', 'igdb', 1500)
    assert 'Times from IGDB (1 500 reports)' in client.get(f'/game/{gid}').get_data(as_text=True)
    assert "tn('Times from IGDB ({count} report)'" in _read('static/js/utils.js')


def _psn_page(client, conn_path, gid):
    conn = sqlite3.connect(conn_path)
    conn.execute("INSERT INTO psn_games (npwr_id, user_id, title, linked_game_id) "
                 "VALUES ('NPWRB786', 1, 'OutRun', ?)", (gid,))
    conn.commit()
    conn.close()
    try:
        return client.get('/psn-trophies/NPWRB786').get_data(as_text=True)
    finally:
        conn = sqlite3.connect(conn_path)
        conn.execute("DELETE FROM psn_games WHERE npwr_id = 'NPWRB786'")
        conn.commit()
        conn.close()


def _local_page(client, monkeypatch, gid):
    from routes import trophies
    from scraper.trophy_parser import TrophySet
    game = dict(trophies.game_with_system(gid))
    monkeypatch.setattr(trophies, 'get_trophy_data', lambda path=None: (
        {'NPWRB786': TrophySet(npcomm_id='NPWRB786', title='OutRun', description='')}, {}))
    monkeypatch.setattr(trophies, 'find_matching_game', lambda *a, **k: game)
    return client.get('/trophies/NPWRB786').get_data(as_text=True)


def test_rawg_credit_on_the_trophy_pages_only_for_a_rawg_time(page_game, monkeypatch):
    import os
    client, _, gid, set_time, _row = page_game
    path = os.environ['RETRODB_DB_PATH']
    for stored, source, reports, expect_rawg in (
            ('Average: 25 hrs', 'rawg', None, True),
            ('Main: 3.5 hrs', 'igdb', 8, False)):
        set_time(stored, source, reports)
        for name, html in (('psn', _psn_page(client, path, gid)),
                           ('local', _local_page(client, monkeypatch, gid))):
            assert 'play-time-source' in html, name
            assert (RAWG_LINK in html) is expect_rawg, (name, source)
