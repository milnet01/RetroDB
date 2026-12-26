"""PASS-59-601: one writer, one platform text and one playtime text for HLTB.

L12-F02: every HLTB match write goes through hltb_service.write_match.
L12-F03: the platform list becomes text in one function.
L12-F04: the playtime text is built once on the server and once in the page.
L12-F16: applying a queued row keeps the stored HLTB ID and player count.
"""
import json
import re
import shutil
import sqlite3
import subprocess

import pytest

from tests._util import REPO_ROOT

NODE = shutil.which('node')


def _read(rel):
    with open(f'{REPO_ROOT}/{rel}', encoding='utf-8') as fh:
        return fh.read()


def _db(**row):
    conn = sqlite3.connect(':memory:')
    conn.row_factory = sqlite3.Row
    conn.execute("""CREATE TABLE games (id INTEGER PRIMARY KEY, playtime_estimate TEXT,
        hltb_match_name TEXT, hltb_match_platform TEXT, hltb_match_confidence REAL,
        hltb_match_reviewed INTEGER NOT NULL DEFAULT 0, hltb_id INTEGER, hltb_players INTEGER,
        playtime_source TEXT, playtime_source_id INTEGER, playtime_reports INTEGER)""")
    cols = ', '.join(['id', *row])
    conn.execute(f"INSERT INTO games ({cols}) VALUES ({', '.join('?' * (len(row) + 1))})", (1, *row.values()))
    return conn


def _row(conn):
    return dict(conn.execute('SELECT * FROM games WHERE id = 1').fetchone())


def _write(conn, **kw):
    from services.hltb_service import write_match
    args = dict(playtime='Main: 5 hrs', match_name='Game', match_platform=['NES', 'SNES'],
                confidence=90, hltb_id=7, players=12, reviewed=False)
    args.update(kw)
    write_match(conn.execute, 1, **args)


def test_every_match_write_goes_through_write_match():
    assert 'hltb_match_name = ?' not in _read('services/jobs/hltb_bulk.py')
    assert _read('services/hltb_service.py').count('hltb_match_name = ?') == 1


def test_bulk_job_has_no_playtime_text_or_platform_join_of_its_own():
    bulk = _read('services/jobs/hltb_bulk.py')
    assert 'Main+Extras' not in bulk
    assert "', '.join" not in bulk
    assert '_format_playtime_str' not in bulk


def test_playtime_text_is_built_once_on_the_server():
    assert _read('services/hltb_service.py').count('f"Main+Extras:') == 1


def test_write_match_sets_every_column_and_joins_the_platform():
    conn = _db()
    _write(conn)
    assert _row(conn) == {
        'id': 1, 'playtime_estimate': 'Main: 5 hrs', 'hltb_match_name': 'Game',
        'hltb_match_platform': 'NES, SNES', 'hltb_match_confidence': 0.9,
        'hltb_match_reviewed': 0, 'hltb_id': 7, 'hltb_players': 12,
        'playtime_source': None, 'playtime_source_id': None, 'playtime_reports': None}


def test_an_empty_platform_is_stored_as_null_whatever_its_shape():
    for empty in ([], '', None):
        conn = _db()
        _write(conn, match_platform=empty)
        assert _row(conn)['hltb_match_platform'] is None


def test_keep_old_keeps_the_stored_value_only_where_the_new_one_is_null():
    conn = _db(playtime_estimate='old', hltb_id=3, hltb_players=4)
    _write(conn, playtime=None, hltb_id=None, players=9, reviewed=True,
           keep_old=('playtime_estimate', 'hltb_id', 'hltb_players'))
    row = _row(conn)
    assert (row['playtime_estimate'], row['hltb_id'], row['hltb_players']) == ('old', 3, 9)
    assert row['hltb_match_reviewed'] == 1


def test_without_keep_old_a_null_erases_the_stored_value():
    conn = _db(hltb_id=3, hltb_players=4)
    _write(conn, hltb_id=None, players=None)
    row = _row(conn)
    assert (row['hltb_id'], row['hltb_players']) == (None, None)


def test_only_unreviewed_leaves_a_confirmed_match_alone():
    conn = _db(hltb_match_name='mine', hltb_match_reviewed=1)
    _write(conn, only_unreviewed=True)
    assert _row(conn)['hltb_match_name'] == 'mine'


def test_write_match_refuses_a_column_it_may_not_keep():
    conn = _db()
    with pytest.raises(ValueError):
        _write(conn, keep_old=('hltb_match_name',))


def test_applying_a_queued_row_keeps_the_stored_id_and_player_count(monkeypatch):
    from services import hltb_service
    conn = _db(hltb_id=3, hltb_players=4)
    conn.execute('CREATE TABLE hltb_pending_matches (id INTEGER PRIMARY KEY)')
    monkeypatch.setattr(hltb_service, 'execute', lambda sql, params=(): conn.execute(sql, params))
    monkeypatch.setattr(hltb_service, '_drop_listing_caches', lambda: None)
    hltb_service.HLTBPendingQueue()._apply({
        'id': 5, 'game_id': 1, 'playtime': 'Main: 1 hrs', 'match_name': 'G',
        'match_platform': 'NES', 'confidence': 80, 'hltb_id': None, 'players': None,
            'reason': 'stored_title'})
    row = _row(conn)
    assert (row['hltb_id'], row['hltb_players'], row['hltb_match_reviewed']) == (3, 4, 1)


def test_apply_says_why_it_keeps_the_old_id():
    src = _read('services/hltb_service.py')
    at = src.index('def _apply')
    assert 'queue_stored_suspects' in src[at:at + 400]


def test_playtime_text_leaves_a_missing_time_out():
    from services.hltb_service import playtime_text
    assert playtime_text(6.5, None, 12) == 'Main: 6.5 hrs | 100%: 12 hrs'
    assert playtime_text(None, None, None) is None


# --- the page's copy ---------------------------------------------------------

def test_pages_build_the_playtime_text_through_the_one_helper():
    assert _read('static/js/utils.js').count('Main+Extras: ${') == 1
    for rel in ('static/js/game-modals.js', 'static/js/game-detail.js',
                'templates/psn_trophy_detail.html'):
        assert 'Main+Extras: $' not in _read(rel), rel
    # The PSN page saves through HLTBManager's own save, which uses the helper.
    for rel in ('static/js/game-modals.js', 'static/js/game-detail.js'):
        assert 'formatHltbPlaytime(' in _read(rel), rel
    assert 'bindPanel(' in _read('templates/psn_trophy_detail.html')
    assert 'customSave' not in _read('templates/psn_trophy_detail.html')
    assert 'RetroDB.formatHltbPlaytime = formatHltbPlaytime;' in _read('static/js/utils.js')
    # The bundle wraps utils.js in a function, and the pages call the bare
    # name, so it must be exported on window too (missed until a browser walk).
    assert 'window.formatHltbPlaytime = formatHltbPlaytime;' in _read('static/js/utils.js')


@pytest.mark.skipif(NODE is None, reason='node not available')
def test_the_helper_gives_the_text_the_pages_always_sent():
    script = r"""
    const fs = require('fs');
    const src = fs.readFileSync('static/js/utils.js', 'utf8');
    const fn = /function formatHltbPlaytime[\s\S]*?\n}\n/.exec(src)[0];
    eval(fn + 'globalThis.F = formatHltbPlaytime;');
    console.log(JSON.stringify([
      F({main_story: '6.5 hrs', main_extra: '8 hrs', completionist: '12 hrs'}),
      F({main_story: '6.5 hrs', main_extra: '--', completionist: '--'})]));
    """
    res = subprocess.run([NODE, '-e', script], cwd=REPO_ROOT, capture_output=True, text=True, timeout=60)
    assert res.returncode == 0, res.stderr[-1500:]
    assert json.loads(res.stdout.strip().splitlines()[-1]) == [
        'Main: 6.5 hrs | Main+Extras: 8 hrs | 100%: 12 hrs',
        'Main: 6.5 hrs | Main+Extras: -- | 100%: --']
