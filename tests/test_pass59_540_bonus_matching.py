"""PASS-59-540: the bonus-disc sweep matches parents as the manual link list
does, and the detail modal counts discs as the cards do (L05-F04, L05-F12,
L05-F13, L14-F24)."""
import inspect

from tests.test_pass59_249_bonus_discs import discs  # noqa: F401  (a fixture)


def _parent_of(conn, gid):
    return conn.execute("SELECT parent_game_id FROM games WHERE id = ?", (gid,)).fetchone()[0]


def test_auto_link_ignores_colons_and_dashes_like_the_manual_list(discs):  # noqa: F811
    client, csrf, add, conn, sid = discs
    parent = add('Persona 2: Eternal Punishment')
    disc = add('Persona 2 Eternal Punishment (Bonus Disc)')
    reply = client.post(f'/api/bonus-discs/auto-link?system_id={sid}', headers={'X-CSRF-Token': csrf})
    assert reply.status_code == 200
    assert _parent_of(conn, disc) == parent


def test_auto_link_never_picks_a_disc_flagged_in_the_same_sweep(discs):  # noqa: F811
    client, csrf, add, conn, sid = discs
    first = add('Saga (Bonus Disc)')
    second = add('Saga (Bonus Disc) Extras (Bonus Disc)')
    client.post(f'/api/bonus-discs/auto-link?system_id={sid}', headers={'X-CSRF-Token': csrf})
    assert _parent_of(conn, first) != second


def test_the_detail_modal_counts_only_bonus_discs(discs):  # noqa: F811
    client, _csrf, add, _conn, _sid = discs
    parent = add('Saga')
    add('Saga Extras', is_bonus_disc=1, parent_game_id=parent)
    add('Saga Stale Link', is_bonus_disc=0, parent_game_id=parent)
    body = client.get(f'/api/game/{parent}/detail').get_json()
    assert body['game']['bonus_disc_count'] == 1


def test_one_escape_like_serves_the_parent_search_and_the_library_search(monkeypatch):
    import routes.bonus_discs as bonus
    from services import game_query
    assert 'def escape_like' not in inspect.getsource(bonus.parent_candidates)
    seen = []
    real = game_query.escape_like
    monkeypatch.setattr(game_query, 'escape_like', lambda v: seen.append(v) or real(v))
    game_query._build_games_query({'search': '50%_off'}, count_only=True)
    assert seen == ['50%_off']
