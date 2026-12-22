"""Both default-controller endpoints replace a system's defaults the same way."""
import pytest

from tests.test_pass59_63_routes import db  # noqa: F401


def _state(db, cid):
    link = db.conn.execute("SELECT is_default FROM system_controllers "
                           "WHERE system_id = ? AND controller_id = ?", (db.sid, cid)).fetchone()
    return link['is_default'] if link else None


@pytest.mark.parametrize('url, body', [
    ('default-controllers', lambda cid: {'controller_ids': [cid]}),
    ('default-controller', lambda cid: {'controller_id': cid}),
])
def test_setting_and_clearing_defaults(db, admin_test_client, url, body):  # noqa: F811
    old, new = (db.conn.execute("INSERT INTO controllers (name) VALUES (?)",
                                (f'P5963 {url} {n}',)).lastrowid for n in ('old', 'new'))
    db.conn.execute("INSERT INTO system_controllers (system_id, controller_id, is_default) "
                    "VALUES (?, ?, 1)", (db.sid, old))
    db.conn.execute("UPDATE systems SET default_controller_id = ? WHERE id = ?", (old, db.sid))
    db.conn.commit()
    client, csrf = admin_test_client()
    post = lambda payload: client.post(f'/api/systems/{db.sid}/{url}', json=payload,
                                       headers={'X-CSRF-Token': csrf})

    assert post(body(987654321)).status_code == 404
    assert _state(db, old) == 1

    assert post(body(new)).status_code == 200
    assert (_state(db, old), _state(db, new)) == (0, 1)
    column = db.conn.execute("SELECT default_controller_id FROM systems WHERE id = ?",
                             (db.sid,)).fetchone()
    assert column['default_controller_id'] is None

    assert post({}).status_code == 200
    assert _state(db, new) == 0


def test_several_defaults_are_set_and_blanks_skipped(db, admin_test_client):  # noqa: F811
    first, second = (db.conn.execute("INSERT INTO controllers (name) VALUES (?)",
                                     (f'P5963 several {n}',)).lastrowid for n in (1, 2))
    db.conn.commit()
    client, csrf = admin_test_client()
    resp = client.post(f'/api/systems/{db.sid}/default-controllers',
                       json={'controller_ids': [first, None, second]},
                       headers={'X-CSRF-Token': csrf})
    assert resp.status_code == 200
    assert (_state(db, first), _state(db, second)) == (1, 1)
