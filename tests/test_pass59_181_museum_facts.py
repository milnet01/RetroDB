"""PASS-59-181: the museum's new console facts and each person's museum view.

Migration 051 gives system_museum the year a console stopped being made, its
units sold, launch price and main rival. The AI history writer fills them;
an editor's correction sets facts_manual, and the AI never writes over it.
Each person's chosen museum view is user_settings.museum_view.
"""
import sqlite3

import pytest

import config
from tests.test_migration_015 import _load

UID = 1  # ADMIN_STUB_USER's id (tests/conftest.py)
FACTS = ('discontinued', 'units_sold', 'launch_price', 'rival', 'facts_manual')


def test_migration_adds_the_facts_and_runs_twice():
    conn = sqlite3.connect(':memory:')
    conn.execute("CREATE TABLE system_museum (id INTEGER PRIMARY KEY, system_id INTEGER UNIQUE)")
    conn.execute("INSERT INTO system_museum (system_id) VALUES (7)")
    migration = _load('051_system_museum_facts')
    migration.apply(conn)
    migration.apply(conn)
    row = conn.execute(f"SELECT {', '.join(FACTS)} FROM system_museum").fetchone()
    assert row == (None, None, None, None, 0)


def test_the_prompt_asks_for_every_fact():
    from services.jobs.museum import _build_museum_prompt
    prompt = _build_museum_prompt('Super Nintendo', {})
    for key in ('"discontinued"', '"units_sold"', '"launch_price"', '"rival"'):
        assert key in prompt


@pytest.mark.parametrize('raw, expected', [
    ({'discontinued': 2003, 'units_sold': '49.1 million', 'launch_price': ' US$199 ',
      'rival': 'Sega Genesis'},
     {'discontinued': 2003, 'units_sold': 49100000, 'launch_price': 'US$199',
      'rival': 'Sega Genesis'}),
    ({'discontinued': '1995 (NA)'}, {'discontinued': 1995}),
    ({'discontinued': 'still sold', 'units_sold': 'unknown', 'rival': ''}, {}),
    ({'discontinued': 1850, 'rival': ['x'], 'launch_price': 5}, {}),
    ({}, {}),
])
def test_ai_facts_are_cleaned(raw, expected):
    from services.jobs.museum import clean_museum_facts
    assert clean_museum_facts(raw) == expected


def _db():
    conn = sqlite3.connect(':memory:')
    conn.row_factory = sqlite3.Row
    conn.execute("""CREATE TABLE system_museum (id INTEGER PRIMARY KEY, system_id INTEGER UNIQUE,
        history TEXT, summary TEXT, top_games TEXT, generated_at TEXT, generated_by TEXT)""")
    _load('051_system_museum_facts').apply(conn)
    return conn


def test_the_ai_fills_the_facts():
    from services.jobs.museum import save_museum_content
    conn = _db()
    save_museum_content(conn, 7, 'History.', 'Summary.', '[]', 'claude',
                        {'discontinued': 2003, 'rival': 'Sega Genesis'})
    row = conn.execute("SELECT * FROM system_museum WHERE system_id = 7").fetchone()
    assert (row['history'], row['discontinued'], row['rival'], row['units_sold']) == \
        ('History.', 2003, 'Sega Genesis', None)


def test_the_ai_never_writes_over_a_hand_correction():
    from services.jobs.museum import save_museum_content
    conn = _db()
    conn.execute("""INSERT INTO system_museum (system_id, discontinued, rival, facts_manual)
                    VALUES (7, 1999, 'Hand rival', 1)""")
    save_museum_content(conn, 7, 'New history.', 'S.', '[]', 'claude',
                        {'discontinued': 2003, 'rival': 'AI rival', 'units_sold': 5000000})
    row = conn.execute("SELECT * FROM system_museum WHERE system_id = 7").fetchone()
    assert (row['history'], row['discontinued'], row['rival'], row['units_sold']) == \
        ('New history.', 1999, 'Hand rival', None)


# ---- the editor's correction --------------------------------------------------

@pytest.fixture(scope='module')
def _schema():
    import app  # noqa: F401  (builds the throwaway DB's schema)


@pytest.fixture
def system_id(_schema):
    conn = sqlite3.connect(config.DB_PATH)
    cur = conn.execute("INSERT INTO systems (name, folder) VALUES ('Facts Test', 'factstest')")
    sid = cur.lastrowid
    conn.commit()
    conn.close()
    yield sid
    conn = sqlite3.connect(config.DB_PATH)
    conn.execute("DELETE FROM system_museum WHERE system_id = ?", (sid,))
    conn.execute("DELETE FROM systems WHERE id = ?", (sid,))
    conn.commit()
    conn.close()


def _facts(sid):
    conn = sqlite3.connect(config.DB_PATH)
    try:
        return conn.execute(f"SELECT {', '.join(FACTS)} FROM system_museum WHERE system_id = ?",
                            (sid,)).fetchone()
    finally:
        conn.close()


def test_an_editor_corrects_the_facts(admin_test_client, system_id):
    client, csrf = admin_test_client()
    resp = client.post(f'/api/museum/facts/{system_id}', headers={'X-CSRF-Token': csrf},
                       json={'discontinued': 1996, 'units_sold': 49100000,
                             'launch_price': 'US$199', 'rival': 'Sega Genesis'})
    assert resp.status_code == 200
    assert _facts(system_id) == (1996, 49100000, 'US$199', 'Sega Genesis', 1)


def test_empty_values_clear_a_fact(admin_test_client, system_id):
    client, csrf = admin_test_client()
    first = client.post(f'/api/museum/facts/{system_id}', headers={'X-CSRF-Token': csrf},
                        json={'discontinued': 1996, 'rival': 'X'})
    assert first.status_code == 200
    assert _facts(system_id) == (1996, None, None, 'X', 1)
    second = client.post(f'/api/museum/facts/{system_id}', headers={'X-CSRF-Token': csrf},
                         json={'discontinued': None, 'units_sold': None, 'launch_price': '', 'rival': ''})
    assert second.status_code == 200
    assert _facts(system_id) == (None, None, None, None, 1)


@pytest.mark.parametrize('bad', [
    {'discontinued': 'soon'}, {'discontinued': 1850}, {'units_sold': -5},
    {'units_sold': 'lots'}, {'rival': 'x' * 121}, {'launch_price': 199},
])
def test_bad_facts_are_refused(admin_test_client, system_id, bad):
    client, csrf = admin_test_client()
    resp = client.post(f'/api/museum/facts/{system_id}', headers={'X-CSRF-Token': csrf}, json=bad)
    assert resp.status_code == 422
    assert _facts(system_id) is None


def test_a_missing_console_is_not_found(admin_test_client, _schema):
    client, csrf = admin_test_client()
    resp = client.post('/api/museum/facts/999999', headers={'X-CSRF-Token': csrf},
                       json={'rival': 'X'})
    assert resp.status_code == 404


# ---- each person's museum view ------------------------------------------------

def _view():
    conn = sqlite3.connect(config.DB_PATH)
    try:
        row = conn.execute("SELECT museum_view FROM user_settings WHERE user_id = ?", (UID,)).fetchone()
        return row[0] if row else None
    finally:
        conn.close()


@pytest.mark.parametrize('view', ['gallery', 'encyclopedia', 'hall'])
def test_the_view_is_saved_for_the_person(admin_test_client, _schema, view):
    client, csrf = admin_test_client()
    resp = client.post('/api/users/settings', json={'museum_view': view},
                       headers={'X-CSRF-Token': csrf})
    assert resp.status_code == 200
    assert _view() == view


@pytest.mark.parametrize('bad', ['timeline', '', None, 3])
def test_an_unknown_view_is_refused(admin_test_client, _schema, bad):
    client, csrf = admin_test_client()
    resp = client.post('/api/users/settings', json={'museum_view': bad},
                       headers={'X-CSRF-Token': csrf})
    assert resp.status_code == 422


# ---- consoles written before the facts existed ---------------------------------

def test_a_console_with_history_but_no_facts_gets_them_alone():
    from services.jobs.museum import fill_missing_facts
    conn = _db()
    conn.execute("INSERT INTO system_museum (system_id, history) VALUES (7, 'Kept history.')")
    prompts = []

    def call_fn(prompt, api_key, model, **kw):
        prompts.append(prompt)
        return '{"discontinued": 2003, "rival": "Sega Genesis"}'

    assert fill_missing_facts(conn, 7, 'Super Nintendo', {}, call_fn, 'k', 'm', {}) is True
    row = conn.execute("SELECT * FROM system_museum WHERE system_id = 7").fetchone()
    assert (row['history'], row['discontinued'], row['rival']) == ('Kept history.', 2003, 'Sega Genesis')
    assert '"history"' not in prompts[0] and '"rival"' in prompts[0]


@pytest.mark.parametrize('setup', [
    "INSERT INTO system_museum (system_id, history, rival) VALUES (7, 'H.', 'Sega Genesis')",
    "INSERT INTO system_museum (system_id, history, facts_manual) VALUES (7, 'H.', 1)",
])
def test_facts_already_there_or_corrected_are_not_asked_for(setup):
    from services.jobs.museum import fill_missing_facts
    conn = _db()
    conn.execute(setup)

    def call_fn(*a, **kw):
        raise AssertionError('the AI was asked')

    assert fill_missing_facts(conn, 7, 'Super Nintendo', {}, call_fn, 'k', 'm', {}) is None


def test_an_answer_with_no_facts_stores_nothing():
    from services.jobs.museum import fill_missing_facts
    conn = _db()
    conn.execute("INSERT INTO system_museum (system_id, history) VALUES (7, 'H.')")
    assert fill_missing_facts(conn, 7, 'X', {}, lambda *a, **k: 'not json', 'k', 'm', {}) is False
    row = conn.execute("SELECT discontinued, rival FROM system_museum WHERE system_id = 7").fetchone()
    assert tuple(row) == (None, None)
