"""PASS-59-503 (b): the real workers run, with only the network and the clock faked.

Museum generation, the alt-titles backfill, the wishlist scrape, the Steam
achievement upsert and the RetroAchievements unlock check, each driven through
the real function on the throwaway database conftest points at.
"""
import json
import os
import sqlite3
import time
from types import SimpleNamespace

import pytest

PREFIX = 'p503b'


@pytest.fixture
def db():
    import app  # noqa: F401 - builds the throwaway schema
    conn = sqlite3.connect(os.environ['RETRODB_DB_PATH'])
    conn.row_factory = sqlite3.Row
    conn.execute("INSERT OR IGNORE INTO users (id, username, password_hash, role) "
                 "VALUES (1, 'admin-stub', 'x', 'admin')")
    conn.execute("INSERT INTO systems (name, folder) VALUES (?, ?)",
                 (f'{PREFIX} System', f'{PREFIX}sys'))
    sid = conn.execute("SELECT id FROM systems WHERE folder = ?", (f'{PREFIX}sys',)).fetchone()[0]
    conn.commit()
    yield SimpleNamespace(conn=conn, sid=sid)
    conn.execute("DELETE FROM steam_achievements WHERE game_id IN "
                 "(SELECT id FROM games WHERE system_id = ?)", (sid,))
    conn.execute("DELETE FROM games WHERE system_id = ?", (sid,))
    conn.execute("DELETE FROM system_museum WHERE system_id = ?", (sid,))
    conn.execute("DELETE FROM systems WHERE id = ?", (sid,))
    conn.execute("DELETE FROM wishlist WHERE title LIKE ?", (f'{PREFIX}%',))
    conn.execute("DELETE FROM user_settings WHERE user_id = 98503")
    conn.execute("DELETE FROM users WHERE id IN (98503, 98504)")
    conn.commit()
    conn.close()


def _game(d, title, **cols):
    cols = {'rom_path': f'/roms/{PREFIX}/{title}.zip', **cols}
    names = ''.join(f', {c}' for c in cols)
    cur = d.conn.execute(
        f"INSERT INTO games (system_id, title{names}) VALUES (?, ?{', ?' * len(cols)})",
        (d.sid, title, *cols.values()))
    d.conn.commit()
    return cur.lastrowid


# --- M1#13: the museum worker ---------------------------------------------------

class _NoWait:
    """Stands in for shutdown_requested so the 1.5 s pause between systems is skipped."""

    def wait(self, timeout=None):
        return False

    def is_set(self):
        return False


def _run_museum(monkeypatch, d, overwrite, answers):
    from services.jobs import museum
    from scraper import scrape_ai
    prompts = []

    def fake_call(prompt, api_key, model, **kw):
        prompts.append(prompt)
        return answers

    monkeypatch.setattr(museum, 'shutdown_requested', _NoWait())
    monkeypatch.setattr(scrape_ai, 'get_active_provider',
                        lambda: {'provider': 'openai', 'api_key': 'k', 'model': 'm'})
    monkeypatch.setattr(scrape_ai, 'call_openai', fake_call)
    job = museum.MuseumGenerateJob()
    job.running = True
    job.overwrite = overwrite
    job._worker([d.sid])
    return job, prompts


def _museum_row(d):
    return d.conn.execute("SELECT * FROM system_museum WHERE system_id = ?",
                          (d.sid,)).fetchone()


def test_museum_worker_keeps_an_existing_history_and_asks_nothing(db, monkeypatch):
    db.conn.execute("INSERT INTO system_museum (system_id, history, summary, discontinued) "
                    "VALUES (?, 'Old hand-checked history', 'Old summary', 1995)", (db.sid,))
    db.conn.commit()
    new = json.dumps({'history': 'AI history', 'summary': 'AI summary'})
    job, prompts = _run_museum(monkeypatch, db, False, new)
    row = _museum_row(db)
    assert (row['history'], row['summary']) == ('Old hand-checked history', 'Old summary')
    assert prompts == []
    assert (job.skipped_count, job.success_count, job.failed_count) == (1, 0, 0)
    assert job.completed and not job.running


def test_museum_worker_overwrite_replaces_history_and_saves_facts(db, monkeypatch):
    db.conn.execute("INSERT INTO system_museum (system_id, history, summary) "
                    "VALUES (?, 'Old history', 'Old summary')", (db.sid,))
    db.conn.commit()
    new = json.dumps({'history': 'AI history', 'summary': 'AI summary',
                      'discontinued': 1998, 'rival': 'Rival Co'})
    job, prompts = _run_museum(monkeypatch, db, True, new)
    row = _museum_row(db)
    assert (row['history'], row['summary']) == ('AI history', 'AI summary')
    assert (row['discontinued'], row['rival'], row['generated_by']) == (1998, 'Rival Co', 'openai')
    assert prompts
    assert (job.success_count, job.failed_count, job.skipped_count) == (1, 0, 0)


def test_museum_worker_counts_an_empty_answer_as_failed_and_writes_nothing(db, monkeypatch):
    job, _ = _run_museum(monkeypatch, db, False, json.dumps({'history': '', 'summary': ''}))
    assert _museum_row(db) is None
    assert (job.failed_count, job.success_count) == (1, 0)


# --- M1#14: the alternate-titles backfill ----------------------------------------

def _run_backfill(monkeypatch, answers):
    from scraper.scraper_manager import scraper_manager
    from services.jobs.alt_titles_backfill import AltTitlesBackfillJob
    asked = []

    def search(title, **kw):
        asked.append((title, kw.get('sources')))
        return answers.get(title, [])

    monkeypatch.setattr(scraper_manager, 'search_games', search)
    job = AltTitlesBackfillJob()
    job.running = True
    job._worker(False)
    return job, asked


def _fields(d, game_id):
    return d.conn.execute("SELECT alternate_titles, igdb_id, screenscraper_id FROM games "
                          "WHERE id = ?", (game_id,)).fetchone()


def test_backfill_writes_alts_and_ids_from_good_matches_only(db, monkeypatch):
    gid = _game(db, f'{PREFIX} Sonic', scraped=1)
    answers = {f'{PREFIX} Sonic': [
        {'source': 'igdb', 'id': 55, 'score': 120,
         'alternate_titles': [{'title': f'{PREFIX} Sonic JP', 'region': 'JP'}]},
        {'source': 'screenscraper', 'id': '77:5', 'score': 100,
         'alternate_titles': [{'title': f'{PREFIX} Sonic EU', 'region': 'EU'}]},
        {'source': 'thegamesdb', 'id': 9, 'score': 40,
         'alternate_titles': [{'title': f'{PREFIX} Wrong Game'}]},
    ]}
    job, asked = _run_backfill(monkeypatch, answers)
    row = _fields(db, gid)
    stored = {a['title']: a for a in json.loads(row['alternate_titles'])}
    assert set(stored) == {f'{PREFIX} Sonic JP', f'{PREFIX} Sonic EU'}
    assert stored[f'{PREFIX} Sonic JP']['region'] == 'JP'
    assert stored[f'{PREFIX} Sonic EU']['source'] == 'screenscraper'
    assert (row['igdb_id'], row['screenscraper_id']) == (55, 77)
    assert (f'{PREFIX} Sonic', ('igdb', 'screenscraper')) in asked
    assert (job.updated_count, job.alts_added, job.failed_count) == (1, 2, 0)


def test_backfill_keeps_stored_ids_and_counts_no_match(db, monkeypatch):
    kept = _game(db, f'{PREFIX} Kept', scraped=1, igdb_id=9, screenscraper_id=8)
    nothing = _game(db, f'{PREFIX} Nothing', scraped=1)
    answers = {f'{PREFIX} Kept': [
        {'source': 'igdb', 'id': 55, 'score': 150, 'alternate_titles': []},
        {'source': 'screenscraper', 'id': 66, 'score': 150, 'alternate_titles': []},
    ]}
    job, _ = _run_backfill(monkeypatch, answers)
    row = _fields(db, kept)
    assert (row['igdb_id'], row['screenscraper_id']) == (9, 8)
    assert not row['alternate_titles']
    assert not _fields(db, nothing)['alternate_titles']
    assert job.no_match_count >= 1 and job.updated_count == 0


def test_backfill_one_failing_game_does_not_stop_the_next(db, monkeypatch):
    bad = _game(db, f'{PREFIX} Bad', scraped=1)
    good = _game(db, f'{PREFIX} Good', scraped=1)
    from scraper.scraper_manager import scraper_manager
    from services.jobs.alt_titles_backfill import AltTitlesBackfillJob

    def search(title, **kw):
        if title == f'{PREFIX} Bad':
            raise RuntimeError('source fell over')
        if title == f'{PREFIX} Good':
            return [{'source': 'igdb', 'id': 3, 'score': 100,
                     'alternate_titles': [{'title': f'{PREFIX} Fine'}]}]
        return []

    monkeypatch.setattr(scraper_manager, 'search_games', search)
    job = AltTitlesBackfillJob()
    job.running = True
    job._worker(False)
    assert not _fields(db, bad)['alternate_titles']
    assert json.loads(_fields(db, good)['alternate_titles'])[0]['title'] == f'{PREFIX} Fine'
    assert job.failed_count == 1 and job.error_message is None


# --- M1#18: the wishlist scrape ---------------------------------------------------

def _wish(d, title, **cols):
    names = ''.join(f', {c}' for c in cols)
    cur = d.conn.execute(
        f"INSERT INTO wishlist (title{names}) VALUES (?{', ?' * len(cols)})",
        (title, *cols.values()))
    d.conn.commit()
    return cur.lastrowid


def _wish_row(d, wid):
    return d.conn.execute("SELECT * FROM wishlist WHERE id = ?", (wid,)).fetchone()


def _fake_sources(monkeypatch, results, tgdb_data):
    from scraper import hybrid_scraper
    from scraper.scraper_manager import scraper_manager

    def search(title, system_name=None, system_folder=None, limit=10, sources=None, **kw):
        # A gap-fill asks one source; the first search names them all (PASS-59-700).
        return results if len(sources or ()) != 1 else []

    monkeypatch.setattr(scraper_manager, 'search_games', search)
    monkeypatch.setattr(hybrid_scraper, 'fetch_tgdb_extended', lambda source_id: tgdb_data)


def test_wishlist_scrape_writes_the_source_data_to_the_row(db, monkeypatch):
    from services.wishlist_scraper import scrape_wishlist_item
    wid = _wish(db, f'{PREFIX} Zelda')
    _fake_sources(monkeypatch,
                  [{'source': 'thegamesdb', 'id': 5, 'name': f'{PREFIX} Zelda', 'score': 90}],
                  {'name': 'Zelda', 'publisher': 'Nintendo', 'developer': 'Nintendo EAD',
                   'summary': 'A hero.'})
    out = scrape_wishlist_item(wid)
    row = _wish_row(db, wid)
    assert out['success'] and out['status'] == 'scraped' and out['sources_used'] == ['tgdb']
    assert (row['publisher'], row['developer'], row['description']) == (
        'Nintendo', 'Nintendo EAD', 'A hero.')
    assert (row['source'], row['source_id'], row['scrape_status']) == ('tgdb', '5', 'scraped')
    assert row['scraped_at']


def test_wishlist_scrape_no_source_data_is_failed_and_keeps_old_source(db, monkeypatch):
    from services.wishlist_scraper import scrape_wishlist_item
    wid = _wish(db, f'{PREFIX} Mario', source='tgdb', source_id='1', publisher='Kept Pub')
    _fake_sources(monkeypatch,
                  [{'source': 'thegamesdb', 'id': 5, 'name': f'{PREFIX} Mario', 'score': 90}], None)
    out = scrape_wishlist_item(wid)
    row = _wish_row(db, wid)
    assert not out['success'] and out['status'] == 'failed'
    assert (row['scrape_status'], row['source'], row['source_id']) == ('failed', 'tgdb', '1')
    assert row['publisher'] == 'Kept Pub'


def test_wishlist_scrape_ignores_sources_that_need_a_rom(db, monkeypatch):
    from services.wishlist_scraper import scrape_wishlist_item
    wid = _wish(db, f'{PREFIX} Metroid')
    _fake_sources(monkeypatch,
                  [{'source': 'screenscraper', 'id': 5, 'name': 'Metroid', 'score': 99}],
                  {'name': 'Metroid', 'publisher': 'Wrong'})
    out = scrape_wishlist_item(wid)
    row = _wish_row(db, wid)
    assert out['status'] == 'no_match'
    assert (row['scrape_status'], row['publisher']) == ('no_match', None)


@pytest.mark.parametrize('result', [
    {'name': 'Completely Different Racer', 'score': 250},
    {'name': f'{PREFIX} Kirby', 'score': 250, 'platform_match': False},
])
def test_wishlist_scrape_refuses_a_wrong_game(db, monkeypatch, result):
    from services.wishlist_scraper import scrape_wishlist_item
    wid = _wish(db, f'{PREFIX} Kirby', system_id=db.sid)
    _fake_sources(monkeypatch, [{'source': 'thegamesdb', 'id': 5, **result}],
                  {'name': 'x', 'publisher': 'Wrong'})
    out = scrape_wishlist_item(wid)
    row = _wish_row(db, wid)
    assert out['status'] == 'no_match'
    assert (row['scrape_status'], row['publisher']) == ('no_match', None)


def test_wishlist_gap_fill_refuses_a_wrong_game(db, monkeypatch):
    from scraper import hybrid_scraper
    from scraper.scraper_manager import scraper_manager
    from services.wishlist_scraper import scrape_wishlist_item
    wid = _wish(db, f'{PREFIX} Pikmin')
    asked = []

    def search(title, system_name=None, system_folder=None, limit=10, sources=None, **kw):
        if sources == ['igdb']:
            return [{'source': 'igdb', 'id': 9, 'name': 'Completely Different Racer',
                     'score': 250}]
        if len(sources or ()) == 1:
            return []
        # No console on the item, so no source can confirm one.
        return [{'source': 'thegamesdb', 'id': 5, 'name': f'{PREFIX} Pikmin', 'score': 90,
                 'platform_match': False}]

    monkeypatch.setattr(scraper_manager, 'search_games', search)
    monkeypatch.setattr(hybrid_scraper, 'fetch_tgdb_extended',
                        lambda source_id: {'name': f'{PREFIX} Pikmin', 'publisher': 'Right'})
    monkeypatch.setattr(hybrid_scraper, 'fetch_igdb_extended', asked.append)
    out = scrape_wishlist_item(wid)
    assert out['sources_used'] == ['tgdb']
    assert asked == []


# --- M1#19: Steam achievements ----------------------------------------------------

def _steam(d, gid, uid, achievements):
    from services.jobs.platform_sync import _upsert_steam_achievements
    cur = d.conn.cursor()
    n = _upsert_steam_achievements(cur, gid, 123, 'key', {'achievements': achievements}, uid)
    d.conn.commit()
    return n


def _steam_rows(d, gid, uid):
    return {r['apiname']: r for r in d.conn.execute(
        "SELECT * FROM steam_achievements WHERE game_id = ? AND user_id = ?", (gid, uid))}


def test_steam_achievements_are_per_user_and_keep_unachieved(db, monkeypatch):
    from scraper import scrape_steam
    monkeypatch.setattr(scrape_steam, 'get_achievement_schema', lambda key, app, **_k: [
        {'name': 'A1', 'displayName': 'First', 'description': 'd1', 'icon': 'i1', 'icongray': 'g1'},
        {'name': 'A2', 'displayName': 'Second', 'description': 'd2', 'icon': 'i2', 'icongray': 'g2'}])
    db.conn.execute("INSERT INTO users (id, username, password_hash, role) "
                    "VALUES (98503, 'p503b-u1', 'x', 'viewer'), (98504, 'p503b-u2', 'x', 'viewer')")
    gid = _game(db, f'{PREFIX} Steam Game')
    first = [{'apiname': 'A1', 'achieved': 1, 'unlocktime': 50},
             {'apiname': 'A2', 'achieved': 0, 'unlocktime': 0}]
    assert _steam(db, gid, 98503, first) == 2
    assert _steam(db, gid, 98504, [{'apiname': 'A1', 'achieved': 0, 'unlocktime': 0}]) == 1
    one, two = _steam_rows(db, gid, 98503), _steam_rows(db, gid, 98504)
    assert set(one) == {'A1', 'A2'} and set(two) == {'A1'}
    assert (one['A1']['achieved'], one['A1']['unlock_time'], one['A1']['name'],
            one['A1']['icon_url']) == (1, 50, 'First', 'i1')
    assert one['A2']['achieved'] == 0
    assert two['A1']['achieved'] == 0
    # A second sync updates the same rows rather than adding more.
    assert _steam(db, gid, 98503, [{'apiname': 'A2', 'achieved': 1, 'unlocktime': 70}]) == 1
    again = _steam_rows(db, gid, 98503)
    assert len(again) == 2 and again['A2']['achieved'] == 1 and again['A2']['unlock_time'] == 70


def test_steam_failed_schema_keeps_stored_name_and_text(db, monkeypatch):
    from scraper import scrape_steam
    db.conn.execute("INSERT INTO users (id, username, password_hash, role) "
                    "VALUES (98503, 'p503b-u1', 'x', 'viewer')")
    gid = _game(db, f'{PREFIX} Steam Schema')
    monkeypatch.setattr(scrape_steam, 'get_achievement_schema', lambda key, app, **_k: [
        {'name': 'A1', 'displayName': 'Pretty Name', 'description': 'Nice text'}])
    _steam(db, gid, 98503, [{'apiname': 'A1', 'achieved': 0}])

    def down(key, app, **_k):
        raise ConnectionError('Steam is down')
    monkeypatch.setattr(scrape_steam, 'get_achievement_schema', down)
    _steam(db, gid, 98503, [{'apiname': 'A1', 'achieved': 1, 'unlocktime': 9}])
    row = _steam_rows(db, gid, 98503)['A1']
    assert (row['name'], row['description']) == ('Pretty Name', 'Nice text')
    assert (row['achieved'], row['unlock_time']) == (1, 9)


# --- M1#20: RetroAchievements unlock check ----------------------------------------

START, END = 1_800_000_000, 1_800_003_600


def _stamp(epoch):
    return time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime(epoch))


def _ra(d, monkeypatch, progress, creds=True, ra_game=4242):
    from scraper import retroachievements
    d.conn.execute("INSERT OR IGNORE INTO users (id, username, password_hash, role) "
                   "VALUES (98503, 'p503b-u1', 'x', 'viewer')")
    gid = _game(d, f'{PREFIX} RA Game', ra_game_id=ra_game)
    if creds:
        d.conn.execute("INSERT INTO user_settings (user_id, ra_username, ra_api_key) "
                       "VALUES (98503, 'someone', 'secret')")
    d.conn.commit()

    def fake(game_id, user, key, **kw):
        if isinstance(progress, Exception):
            raise progress
        return progress

    monkeypatch.setattr(retroachievements, 'get_user_game_progress_custom', fake)
    from services.play_sessions import _achievement_earned
    return lambda: _achievement_earned(98503, gid, START, END)


@pytest.mark.parametrize('stamp,expected', [
    (START + 10, True),
    (START, True),
    (START - 1, False),
    (END + 120, True),
    (END + 121, False),
])
def test_ra_unlock_must_fall_inside_the_session_window(db, monkeypatch, stamp, expected):
    check = _ra(db, monkeypatch, {'achievements': [{'date_earned': _stamp(stamp)}]})
    assert check() is expected


def test_ra_hardcore_stamp_alone_counts(db, monkeypatch):
    check = _ra(db, monkeypatch, {'achievements': [
        {'date_earned': None, 'date_earned_hardcore': _stamp(START + 5)}]})
    assert check() is True


def test_ra_no_credentials_or_no_answer_is_false(db, monkeypatch):
    inside = {'achievements': [{'date_earned': _stamp(START + 5)}]}
    assert _ra(db, monkeypatch, inside, creds=False)() is False


def test_ra_error_from_the_service_is_false(db, monkeypatch):
    assert _ra(db, monkeypatch, ConnectionError('down'))() is False


def test_ra_game_without_link_is_false(db, monkeypatch):
    inside = {'achievements': [{'date_earned': _stamp(START + 5)}]}
    assert _ra(db, monkeypatch, inside, ra_game=None)() is False
