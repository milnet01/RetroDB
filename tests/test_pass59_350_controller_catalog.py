"""PASS-59-350: shipped controllers and peripherals stay up to date.

Each one in data/museum_seed.json has a catalog_id. At startup a release
corrects any that nobody edited; an edited one is left alone, and one an
editor deleted stays deleted. A copy stored before keys existed is adopted by
name, counted as edited where it differs from the release.
"""
import json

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


def test_the_editors_routes_mark_edits_and_deletions():
    from tests._util import read_source
    src = read_source('routes/controllers.py')
    assert 'edited = 1' in src
    assert 'INSERT OR IGNORE INTO controllers_removed' in src
    museum = read_source('routes/museum.py')
    # A new photo (fetched or uploaded) drops the old credit; the same photo
    # with its background removed keeps it, and sharing to a same-named item
    # copies the source's credit (PASS-59-372).
    assert museum.count('photo_credit = NULL, edited = 1') == 2
    assert museum.count('SET image = ?, edited = 1') == 2


def test_the_shipped_catalogue_is_consistent():
    """Every shipped item has its own key and name, a known kind, and every
    catalogue photo (cat-*.webp) its credit."""
    from services.museum_seed import SEED_PATH, load_seed
    pads = load_seed(SEED_PATH)['controllers']
    keys = [p['catalog_id'] for p in pads]
    names = [p['name'] for p in pads]
    assert len(set(keys)) == len(keys) and all(keys)
    assert len(set(names)) == len(names)
    assert {p['kind'] for p in pads} <= {'controller', 'light_gun', 'peripheral'}
    for p in pads:
        if (p.get('image') or '').startswith('cat-'):
            credit = p.get('photo_credit') or {}
            assert credit.get('licence') and credit.get('page'), p['catalog_id']
