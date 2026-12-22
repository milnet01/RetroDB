"""PASS-59-372: museum jobs never overwrite the user's photos or text.

A15#1  the startup seed leaves a controller photo the user fetched alone.
A05#11 the bulk photo fetch fills only an empty photo and marks it edited.
A15#3  regenerating keeps stored text the AI did not give again.
A15#4  a failed controller photo save leaves the old picture whole.
A15#6  a photo shared with same-named controllers keeps its credit.
"""
import io
import json
import os
import sqlite3

import pytest
from PIL import Image

import config
from tests.test_pass59_181_museum_seed import _db
from tests.test_pass59_63_routes import db  # noqa: F401

PAD = {'catalog_id': 'snes/super-scope', 'key': 6, 'name': 'Super Scope', 'kind': 'light_gun',
       'manufacturer': 'Nintendo', 'release_year': 1992, 'description': 'A bazooka-shaped gun.',
       'image': '6.webp', 'system': 'snes', 'links': [{'folder': 'snes'}]}


@pytest.fixture
def source_install(tmp_path, monkeypatch):
    """A source install: the user's pictures and the shipped ones share a folder."""
    folder = tmp_path / 'static' / 'images' / 'controllers'
    folder.mkdir(parents=True)
    for name in ('5.webp', '6.webp'):
        (folder / name).write_bytes(name.encode())
    monkeypatch.setattr(config, 'STATIC_PATH', str(tmp_path / 'static'))
    monkeypatch.setattr(config, 'IMAGE_PATH', str(tmp_path / 'static' / 'images'))
    return folder


def test_a15_1_the_seed_keeps_a_photo_the_user_fetched(source_install):
    from services.museum_seed import apply_museum_seed
    conn = _db()
    # Stored before catalogue ids, its text as shipped (so not counted as
    # edited), with a photo the bulk fetch saved as <id>.webp.
    (source_install / '40.webp').write_bytes(b'my own photo')
    conn.execute("INSERT INTO controllers (id, name, manufacturer, release_year, description, image) "
                 "VALUES (40, 'Super Scope', 'Nintendo', 1992, 'A bazooka-shaped gun.', '40.webp')")
    apply_museum_seed(conn, {'systems': {}, 'controllers': [PAD]})
    assert conn.execute("SELECT image FROM controllers WHERE id = 40").fetchone()[0] == '40.webp'
    assert (source_install / '40.webp').read_bytes() == b'my own photo'


def test_a15_1_a_photo_copy_never_writes_over_an_existing_file(source_install):
    from services.museum_seed import apply_museum_seed
    conn = _db()
    # Key 5 is taken, so the shipped pad is stored as id 6, whose name is
    # the Super Scope's shipped photo in this folder.
    conn.execute("INSERT INTO controllers (id, name) VALUES (5, 'My arcade stick')")
    apply_museum_seed(conn, {'systems': {}, 'controllers': [
        {'key': 5, 'name': 'SNES Controller', 'image': '5.webp', 'system': 'snes',
         'links': [{'folder': 'snes'}]},
        {'key': 6, 'name': 'Super Scope', 'image': '6.webp', 'system': 'snes',
         'links': [{'folder': 'snes'}]}]})
    assert (source_install / '6.webp').read_bytes() == b'6.webp'
    scope = conn.execute("SELECT image FROM controllers WHERE name = 'Super Scope'").fetchone()[0]
    assert (source_install / scope).read_bytes() == b'6.webp'


# --- A05#11: the bulk fetch ------------------------------------------------

@pytest.fixture
def bulk_db():
    import app  # noqa: F401 — builds the throwaway schema
    conn = sqlite3.connect(os.environ['RETRODB_DB_PATH'])
    conn.row_factory = sqlite3.Row
    sys_id = conn.execute("INSERT INTO systems (name, folder) VALUES ('Museum 372', 'm372')").lastrowid
    ids = []
    for name in ('Pad A 372', 'Pad B 372'):
        cid = conn.execute("INSERT INTO controllers (name) VALUES (?)", (name,)).lastrowid
        conn.execute("INSERT INTO system_controllers (system_id, controller_id) VALUES (?, ?)",
                     (sys_id, cid))
        ids.append(cid)
    # Same-named as A, on no console here: one with its own photo, one without.
    for image in ('own.webp', None):
        ids.append(conn.execute("INSERT INTO controllers (name, image) VALUES ('Pad A 372', ?)",
                                (image,)).lastrowid)
    conn.commit()
    yield conn, sys_id, ids
    conn.execute("DELETE FROM system_controllers WHERE system_id = ?", (sys_id,))
    conn.execute(f"DELETE FROM controllers WHERE id IN ({', '.join('?' * len(ids))})", ids)
    conn.execute("DELETE FROM systems WHERE id = ?", (sys_id,))
    conn.commit()
    conn.close()


def test_a05_11_the_bulk_fetch_never_replaces_a_photo_the_user_saves(
        bulk_db, monkeypatch, tmp_path):
    import routes.museum as museum
    import services.jobs.museum_images as job_mod
    conn, sys_id, (a, b, own, empty) = bulk_db
    monkeypatch.setattr(config, 'IMAGE_PATH', str(tmp_path))
    folder = tmp_path / 'controllers'
    folder.mkdir()
    monkeypatch.setattr(museum, '_get_removebg_key', lambda: '')
    monkeypatch.setattr(job_mod, 'shutdown_requested',
                        type('E', (), {'wait': staticmethod(lambda s: None)})())

    def fetch(cid, name, maker, system, key, filename=None):
        if cid == b:     # the user uploads a photo for B while its fetch runs
            (folder / f'{b}.webp').write_bytes(b'user photo')
            other = sqlite3.connect(os.environ['RETRODB_DB_PATH'])
            other.execute("UPDATE controllers SET image = ?, edited = 1 WHERE id = ?",
                          (f'{b}.webp', b))
            other.commit()
            other.close()
        name = filename or f'{cid}.webp'
        (folder / name).write_bytes(b'fetched')
        return name
    monkeypatch.setattr(museum, '_fetch_and_process_image', fetch)
    job_mod.MuseumImageFetchJob()._worker(sys_id)
    rows = {r['id']: (r['image'], r['edited']) for r in conn.execute(
        "SELECT id, image, edited FROM controllers WHERE id IN (?, ?, ?, ?)", (a, b, own, empty))}
    assert rows == {a: (f'{a}.webp', 1), b: (f'{b}.webp', 1),
                    own: ('own.webp', 0), empty: (f'{a}.webp', 1)}
    assert (folder / f'{a}.webp').read_bytes() == b'fetched'
    assert (folder / f'{b}.webp').read_bytes() == b'user photo'
    assert sorted(os.listdir(folder)) == sorted([f'{a}.webp', f'{b}.webp'])


# --- A15#3: regenerating the text -------------------------------------------

def test_a15_3_regenerating_keeps_text_the_ai_did_not_give():
    from services.jobs.museum import save_museum_content
    conn = _db()
    conn.execute("INSERT INTO system_museum (system_id, history, summary, top_games) "
                 "VALUES (3, 'Old history.', 'Old summary.', ?)", (json.dumps([{'title': 'X'}]),))
    save_museum_content(conn, 3, 'New history.', '', '[]', 'test', {})
    row = conn.execute("SELECT history, summary, top_games FROM system_museum").fetchone()
    assert tuple(row) == ('New history.', 'Old summary.', json.dumps([{'title': 'X'}]))
    save_museum_content(conn, 3, None, 'New summary.', json.dumps([{'title': 'Y'}]), 'test', {})
    row = conn.execute("SELECT history, summary, top_games FROM system_museum").fetchone()
    assert tuple(row) == ('New history.', 'New summary.', json.dumps([{'title': 'Y'}]))


# --- A15#4: saving a controller photo ---------------------------------------

def _png():
    buf = io.BytesIO()
    Image.new('RGBA', (40, 30), (200, 30, 30, 255)).save(buf, 'PNG')
    return buf.getvalue()


def test_a15_4_a_failed_save_leaves_the_old_photo_whole(tmp_path, monkeypatch):
    import routes.museum as museum
    monkeypatch.setattr(config, 'IMAGE_PATH', str(tmp_path))
    folder = tmp_path / 'controllers'
    folder.mkdir()
    (folder / '9.webp').write_bytes(b'the good photo')
    picture = _png()

    def full_disk(self, fp, *args, **kwargs):
        with open(fp, 'wb') as f:
            f.write(b'half a pic')
        raise OSError('No space left on device')
    monkeypatch.setattr(Image.Image, 'save', full_disk)
    assert museum._persist_controller_image(9, picture) is None
    assert (folder / '9.webp').read_bytes() == b'the good photo'
    assert sorted(os.listdir(folder)) == ['9.webp']


def test_a15_4_a_good_save_replaces_the_photo(tmp_path, monkeypatch):
    import routes.museum as museum
    monkeypatch.setattr(config, 'IMAGE_PATH', str(tmp_path))
    monkeypatch.setattr('services.image_utils.standardize_downloaded_image', lambda *a, **k: None)
    assert museum._persist_controller_image(9, _png()) == '9.webp'
    assert sorted(os.listdir(tmp_path / 'controllers')) == ['9.webp']
    with Image.open(tmp_path / 'controllers' / '9.webp') as im:
        assert im.format == 'WEBP'


# --- A15#6: sharing a photo with same-named controllers ---------------------

@pytest.mark.parametrize('keep_credit', [False, True])
def test_a_stored_photo_keeps_its_credit_only_when_it_is_the_same_photo(keep_credit):
    import routes.museum as museum
    conn = sqlite3.connect(':memory:')
    conn.row_factory = sqlite3.Row
    conn.execute("CREATE TABLE controllers (id INTEGER PRIMARY KEY, name TEXT, image TEXT, "
                 "photo_credit TEXT, edited INTEGER DEFAULT 0)")
    credit = json.dumps({'author': 'Evan-Amos'})
    conn.execute("INSERT INTO controllers VALUES (1, 'Pad', 'old.webp', ?, 0)", (credit,))
    conn.execute("INSERT INTO controllers VALUES (2, 'Pad', 'old.webp', ?, 0)", (credit,))
    assert museum._store_controller_photo(conn, 1, '1.webp', keep_credit=keep_credit)
    rows = [tuple(r) for r in conn.execute(
        "SELECT image, photo_credit, edited FROM controllers ORDER BY id")]
    assert rows == [('1.webp', credit if keep_credit else None, 1)] * 2


@pytest.mark.parametrize('route, keeps', [
    ('controller-image-removebg', True), ('controller-image-upload', False)])
def test_only_the_cut_out_route_keeps_the_credit(
        db, admin_test_client, monkeypatch, tmp_path, route, keeps):  # noqa: F811
    import routes.museum as museum
    photo = tmp_path / 'old.webp'
    photo.write_bytes(_png())
    monkeypatch.setattr(museum, '_controller_image_file', lambda name: str(photo))
    monkeypatch.setattr(museum, '_remove_background', lambda data, key: data)
    monkeypatch.setattr(museum, '_persist_controller_image', lambda *a, **k: 'new.webp')
    credit = json.dumps({'author': 'Evan-Amos'})
    cid = db.conn.execute("INSERT INTO controllers (name, image, photo_credit) "
                          "VALUES ('P5963 credit', 'old.webp', ?)", (credit,)).lastrowid
    db.conn.commit()
    client, csrf = admin_test_client()
    resp = client.post(f'/api/museum/{route}/{cid}', headers={'X-CSRF-Token': csrf},
                       data={'image': (io.BytesIO(_png()), 'mine.png')})
    assert resp.status_code == 200, resp.get_json()
    row = db.conn.execute("SELECT image, photo_credit FROM controllers WHERE id = ?",
                          (cid,)).fetchone()
    assert tuple(row) == ('new.webp', credit if keeps else None)


def test_a15_6_siblings_get_the_photos_credit():
    import routes.museum as museum
    conn = sqlite3.connect(':memory:')
    conn.row_factory = sqlite3.Row
    conn.execute("CREATE TABLE controllers (id INTEGER PRIMARY KEY, name TEXT, image TEXT, "
                 "photo_credit TEXT, edited INTEGER DEFAULT 0)")
    credit = json.dumps({'author': 'Evan-Amos'})
    conn.execute("INSERT INTO controllers VALUES (1, 'Pad', '1.webp', ?, 1)", (credit,))
    conn.execute("INSERT INTO controllers VALUES (2, 'Pad', 'old.webp', NULL, 0)")
    museum._propagate_controller_image(conn, 1, '1.webp')
    assert tuple(conn.execute("SELECT image, photo_credit, edited FROM controllers WHERE id = 2"
                              ).fetchone()) == ('1.webp', credit, 1)
