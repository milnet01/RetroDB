"""PASS-59-350: shipped controllers and peripherals stay up to date.

Each one in data/museum_seed.json has a catalog_id. At startup a release
corrects any that nobody edited; an edited one is left alone, and one an
editor deleted stays deleted. A copy stored before keys existed is adopted by
name, counted as edited where it differs from the release.
"""
import json
from unittest.mock import MagicMock

import pytest

from tests.test_pass59_181_museum_seed import _db, photos  # noqa: F401 — fixture

PAD = {'catalog_id': 'snes/super-scope', 'key': 6, 'name': 'Super Scope', 'kind': 'light_gun',
       'manufacturer': 'Nintendo', 'release_year': 1992, 'description': 'A bazooka-shaped gun.',
       'image': '6.webp', 'system': 'snes', 'links': [{'folder': 'snes'}],
       'photo_credit': {'author': 'Evan-Amos', 'licence': 'CC0', 'page': 'https://commons.example/6'}}


def _seed(**changes):
    return {'systems': {}, 'controllers': [dict(PAD, **changes)]}


def _row(conn):
    return conn.execute("SELECT * FROM controllers WHERE catalog_id = 'snes/super-scope'").fetchone()


def test_a_shipped_item_arrives_with_its_key_kind_and_credit(photos):  # noqa: F811
    from services.museum_seed import apply_museum_seed
    conn = _db()
    apply_museum_seed(conn, _seed())
    row = _row(conn)
    assert (row['kind'], row['edited'], row['image']) == ('light_gun', 0, '6.webp')
    assert json.loads(row['photo_credit'])['author'] == 'Evan-Amos'


def test_a_release_corrects_an_item_nobody_edited(photos):  # noqa: F811
    from services.museum_seed import apply_museum_seed
    conn = _db()
    apply_museum_seed(conn, _seed())
    apply_museum_seed(conn, _seed(release_year=1993, description='Corrected.'))
    row = _row(conn)
    assert (row['release_year'], row['description']) == (1993, 'Corrected.')


def test_an_edited_item_is_left_alone(photos):  # noqa: F811
    from services.museum_seed import apply_museum_seed
    conn = _db()
    apply_museum_seed(conn, _seed())
    conn.execute("UPDATE controllers SET description = 'Mine.', edited = 1")
    apply_museum_seed(conn, _seed(description='Corrected.'))
    assert _row(conn)['description'] == 'Mine.'


def test_a_deleted_item_stays_deleted(photos):  # noqa: F811
    from services.museum_seed import apply_museum_seed
    conn = _db()
    apply_museum_seed(conn, _seed())
    conn.execute("INSERT INTO controllers_removed (catalog_id) VALUES ('snes/super-scope')")
    conn.execute("DELETE FROM controllers")
    apply_museum_seed(conn, _seed())
    assert conn.execute("SELECT COUNT(*) FROM controllers").fetchone()[0] == 0


@pytest.mark.parametrize('description, edited', [('A bazooka-shaped gun.', 0), ('Someone wrote this.', 1)])
def test_an_older_copy_is_adopted_by_name(photos, description, edited):  # noqa: F811
    from services.museum_seed import apply_museum_seed
    conn = _db()
    # Stored before keys existed: kind is still the column's default.
    conn.execute("INSERT INTO controllers (id, name, manufacturer, release_year, description, image) "
                 "VALUES (40, 'Super Scope', 'Nintendo', 1992, ?, '6.webp')", (description,))
    apply_museum_seed(conn, _seed())
    row = _row(conn)
    assert (row['id'], row['edited'], row['description']) == (40, edited, description)
    assert row['kind'] == ('light_gun' if not edited else 'controller')   # corrected when unedited
    assert conn.execute("SELECT COUNT(*) FROM controllers").fetchone()[0] == 1


def test_a_name_taken_by_another_shipped_item_changes_neither(photos):  # noqa: F811
    from services.museum_seed import apply_museum_seed
    conn = _db()
    apply_museum_seed(conn, _seed())
    apply_museum_seed(conn, _seed(catalog_id='sfc/super-scope', description='Another one.'))
    rows = conn.execute("SELECT catalog_id, description FROM controllers").fetchall()
    assert [tuple(r) for r in rows] == [('snes/super-scope', 'A bazooka-shaped gun.')]


def test_a_photo_someone_chose_is_kept(photos):  # noqa: F811
    from services.museum_seed import apply_museum_seed
    conn = _db()
    apply_museum_seed(conn, _seed())
    conn.execute("UPDATE controllers SET image = 'mine.webp'")      # not a shipped file
    apply_museum_seed(conn, _seed(description='Corrected.'))
    row = _row(conn)
    assert (row['description'], row['image']) == ('Corrected.', 'mine.webp')


def test_a_catalogue_photo_is_used_without_a_copy(photos):  # noqa: F811
    from services.museum_seed import apply_museum_seed
    (photos / 'static' / 'images' / 'controllers' / 'cat-snes-mouse.webp').write_bytes(b'x')
    conn = _db()
    apply_museum_seed(conn, {'systems': {}, 'controllers': [
        {'catalog_id': 'snes/mouse', 'name': 'Super NES Mouse', 'kind': 'controller',
         'image': 'cat-snes-mouse.webp', 'links': [{'folder': 'snes'}]}]})
    assert conn.execute("SELECT image FROM controllers").fetchone()[0] == 'cat-snes-mouse.webp'
    assert not (photos / 'user').exists()


@pytest.fixture
def editor_over_memory_db(photos, admin_test_client, monkeypatch):  # noqa: F811
    """The controller routes, signed in as an admin, run against the in-memory
    catalogue database instead of the shared one. Returns (conn, put, delete, listing)."""
    import routes.controllers as controllers
    conn = _db()
    conn.execute("ALTER TABLE systems ADD COLUMN default_controller_id INTEGER")

    def fake_query(sql, args=(), one=False):
        rows = [dict(r) for r in conn.execute(sql, args).fetchall()]
        return (rows[0] if rows else None) if one else rows

    def fake_execute(sql, args=()):
        cur = conn.execute(sql, args)
        conn.commit()
        return cur.lastrowid
    monkeypatch.setattr(controllers, 'query', fake_query)
    monkeypatch.setattr(controllers, 'execute', fake_execute)
    monkeypatch.setattr(controllers, 'get_db_with_context', lambda: conn)
    # The edit route's own connection: the same database, left open afterwards.
    monkeypatch.setattr(controllers, 'get_db', lambda: MagicMock(
        wraps=conn, __enter__=lambda _s: conn.__enter__(),
        __exit__=lambda _s, *exc: conn.__exit__(*exc), close=lambda: None))
    client, csrf = admin_test_client()
    hdr = {'X-CSRF-Token': csrf}
    return (conn,
            lambda cid, body: client.put(f'/api/controllers/{cid}', json=body, headers=hdr),
            lambda cid: client.delete(f'/api/controllers/{cid}', headers=hdr),
            lambda: {c['id']: c for c in client.get('/api/controllers').get_json()['controllers']})


def test_the_edit_route_marks_a_shipped_item_edited_so_a_release_keeps_it(editor_over_memory_db):
    from services.museum_seed import apply_museum_seed
    conn, put, _delete, listing = editor_over_memory_db
    apply_museum_seed(conn, _seed())
    cid = _row(conn)['id']
    assert not listing()[cid]['edited']                       # control: shipped, untouched
    resp = put(cid, {'name': 'Super Scope', 'manufacturer': 'Nintendo', 'release_year': 1992,
                     'description': 'Mine.'})
    assert resp.status_code == 200 and resp.get_json()['success'] is True
    assert listing()[cid]['edited']
    apply_museum_seed(conn, _seed(description='Corrected.'))  # the next release
    assert _row(conn)['description'] == 'Mine.'


def test_the_delete_route_keeps_a_shipped_item_deleted_across_a_release(editor_over_memory_db):
    from services.museum_seed import apply_museum_seed
    conn, _put, delete, _listing = editor_over_memory_db
    apply_museum_seed(conn, _seed())
    assert conn.execute("SELECT COUNT(*) FROM controllers").fetchone()[0] == 1   # control
    resp = delete(_row(conn)['id'])
    assert resp.status_code == 200 and resp.get_json()['success'] is True
    assert conn.execute("SELECT COUNT(*) FROM controllers").fetchone()[0] == 0
    apply_museum_seed(conn, _seed())
    assert conn.execute("SELECT COUNT(*) FROM controllers").fetchone()[0] == 0


def test_the_museum_stores_photos_through_one_helper():
    from tests._util import read_source
    # _store_controller_photo marks the row edited and settles its credit
    # (test_pass59_372_museum.py); the other write shares it with siblings.
    assert read_source('routes/museum.py').count('UPDATE controllers SET image = ?') == 2
    assert 'UPDATE controllers SET image' not in read_source('services/jobs/museum_images.py')


def test_the_shipped_catalogue_is_consistent():
    """Every shipped item has its own key and name, a known kind, and every
    catalogue photo (cat-*.webp) its credit."""
    from services.museum_seed import SEED_PATH, load_seed
    pads = load_seed(SEED_PATH)['controllers']
    assert len(pads) > 20, 'the shipped catalogue is missing or nearly empty'
    keys = [p['catalog_id'] for p in pads]
    names = [p['name'] for p in pads]
    assert len(set(keys)) == len(keys) and all(keys)
    assert len(set(names)) == len(names)
    assert {p['kind'] for p in pads} <= {'controller', 'light_gun', 'peripheral'}
    for p in pads:
        if (p.get('image') or '').startswith('cat-'):
            credit = p.get('photo_credit') or {}
            assert credit.get('licence') and credit.get('page'), p['catalog_id']
