"""PASS-59-845 batch G9: controller routes refuse bad input and change nothing."""
import pytest

from tests.test_pass59_63_routes import db  # noqa: F401


def _post(client, csrf, url, **kwargs):
    return client.post(url, headers={'X-CSRF-Token': csrf}, **kwargs)


def _pads(db):  # noqa: F811
    return db.conn.execute(
        "SELECT COUNT(*) FROM controllers WHERE name = 'P5963 G9 pad'").fetchone()[0]


@pytest.mark.parametrize('system_ids', ['12', 5, [987654321], ['nonsense']])
def test_add_controller_refuses_bad_systems(db, admin_test_client, system_ids):  # noqa: F811
    client, csrf = admin_test_client()

    resp = _post(client, csrf, '/api/controllers',
                 json={'name': 'P5963 G9 pad', 'system_ids': system_ids})

    assert resp.status_code == 404, resp.get_json()
    assert _pads(db) == 0


def test_add_controller_links_its_systems(db, admin_test_client):  # noqa: F811
    client, csrf = admin_test_client()

    resp = _post(client, csrf, '/api/controllers',
                 json={'name': 'P5963 G9 pad', 'system_ids': [str(db.sid)]})

    links = db.conn.execute("SELECT system_id FROM system_controllers WHERE controller_id = ?",
                            (resp.get_json()['id'],)).fetchall()
    assert [r[0] for r in links] == [db.sid]


@pytest.mark.parametrize('year', ['²', '9' * 30, 10 ** 30])
def test_add_controller_refuses_an_impossible_year(db, admin_test_client, year):  # noqa: F811
    client, csrf = admin_test_client()

    resp = _post(client, csrf, '/api/controllers',
                 json={'name': 'P5963 G9 pad', 'release_year': year})

    assert resp.status_code == 400, resp.get_json()


def test_deleting_an_unknown_controller_is_not_found(admin_test_client):
    client, csrf = admin_test_client()

    resp = client.delete('/api/controllers/987654321', headers={'X-CSRF-Token': csrf})

    assert resp.status_code == 404


@pytest.mark.parametrize('ids', [12, '12', [10 ** 30], ['x']])
def test_defaults_want_a_list_of_controller_ids(db, admin_test_client, ids):  # noqa: F811
    client, csrf = admin_test_client()

    resp = _post(client, csrf, f'/api/systems/{db.sid}/default-controllers',
                 json={'controller_ids': ids})

    assert resp.status_code == 404, resp.get_json()
