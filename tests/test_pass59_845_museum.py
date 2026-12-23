"""PASS-59-845: a top-ten list the AI did not give does not replace a full one."""
import json

from tests.test_pass59_181_museum_seed import _db

STORED = json.dumps([{'title': f'Game {n}', 'rank': n} for n in range(1, 11)])
LIBRARY = [{'title': 'Only One', 'critic_score': 90}]


def _no_answer(*_a, **_k):
    return ''


def _list(call_fn):
    from services.jobs.museum import top_games_json
    return top_games_json(LIBRARY, 'Console', call_fn, 'key', 'model')


def test_a_failed_list_keeps_the_stored_one():
    from services.jobs.museum import save_museum_content
    conn = _db()
    conn.execute("INSERT INTO system_museum (system_id, history, top_games) "
                 "VALUES (3, 'h', ?)", (STORED,))
    save_museum_content(conn, 3, 'h2', 's', _list(_no_answer), 'test', {})
    assert conn.execute("SELECT top_games FROM system_museum").fetchone()[0] == STORED


def test_a_failed_list_still_fills_a_console_with_none():
    from services.jobs.museum import save_museum_content
    conn = _db()
    save_museum_content(conn, 3, 'h', 's', _list(_no_answer), 'test', {})
    stored = conn.execute("SELECT top_games FROM system_museum").fetchone()[0]
    assert [g['title'] for g in json.loads(stored)] == ['Only One']
