"""PASS-59-842 — editing a controller keeps it as a console's default."""
import pytest

from tests.test_pass59_63_routes import db  # noqa: F401


def _setup(db):  # noqa: F811
    cid = db.conn.execute("INSERT INTO controllers (name) VALUES ('P5963 842 pad')").lastrowid
    db.conn.execute("INSERT INTO system_controllers (system_id, controller_id, is_default) "
                    "VALUES (?, ?, 1)", (db.sid, cid))
    db.conn.commit()
    return cid


def _links(db, cid):  # noqa: F811
    return [tuple(r) for r in db.conn.execute(
        "SELECT system_id, is_default FROM system_controllers "
        "WHERE controller_id = ? ORDER BY system_id", (cid,))]


def _put(client, csrf, cid, **payload):
    return client.put(f'/api/controllers/{cid}', headers={'X-CSRF-Token': csrf},
                      json={'name': 'P5963 842 pad', **payload})


def test_edit_keeps_default_on_links_that_stay(db, admin_test_client):  # noqa: F811
    cid = _setup(db)
    client, csrf = admin_test_client()

    assert _put(client, csrf, cid, description='new', system_ids=[str(db.sid)]).status_code == 200
    assert _links(db, cid) == [(db.sid, 1)]

    assert _put(client, csrf, cid, system_ids=[]).status_code == 200
    assert _links(db, cid) == []

    assert _put(client, csrf, cid, system_ids=[db.sid, None]).status_code == 200
    assert _links(db, cid) == [(db.sid, 0)]


@pytest.mark.parametrize('system_ids', [['nonsense'], [987654321], [1.5], 'nonsense'])
def test_bad_system_id_changes_nothing(db, admin_test_client, system_ids):  # noqa: F811
    cid = _setup(db)
    client, csrf = admin_test_client()
    if isinstance(system_ids, list):
        system_ids = [db.sid, *system_ids]

    resp = _put(client, csrf, cid, description='new', system_ids=system_ids)

    assert resp.status_code == 404
    assert _links(db, cid) == [(db.sid, 1)]
    row = db.conn.execute("SELECT description FROM controllers WHERE id = ?", (cid,)).fetchone()
    assert row['description'] is None
