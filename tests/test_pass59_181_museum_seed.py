"""PASS-59-181: the museum ships with the app.

data/museum_seed.json fills a new install's museum (history, summary, top
games, facts, controllers and their photos) with no download and no AI. It
only fills gaps: stored text, an editor's corrected facts and a controller
that already exists are kept.
"""
import json
import os
import sqlite3

import pytest

import config
from tests.test_migration_015 import _load

SEED = {
    'systems': {
        'snes': {'history': 'Shipped history.', 'summary': 'Shipped summary.',
                 'top_games': [{'title': 'Super Metroid', 'rank': 1}],
                 'discontinued': 2003, 'units_sold': 49100000,
                 'launch_price': 'US$199', 'rival': 'Sega Genesis'},
        'notinlibrary': {'history': 'Nobody has this one.'},
    },
    'controllers': [
        {'key': 5, 'name': 'SNES Controller', 'manufacturer': 'Nintendo',
         'release_year': 1990, 'sort_order': 1, 'image': '5.webp', 'system': 'snes',
         'links': [{'folder': 'snes', 'is_default': True},
                   {'folder': 'notinlibrary', 'is_default': False}]},
        {'key': 6, 'name': 'Super Scope', 'image': '6.webp', 'system': 'snes',
         'links': [{'folder': 'snes'}]},
    ],
}


def _db():
    conn = sqlite3.connect(':memory:')
    conn.row_factory = sqlite3.Row
    conn.executescript("""
        CREATE TABLE systems (id INTEGER PRIMARY KEY, name TEXT, folder TEXT UNIQUE);
        CREATE TABLE system_museum (id INTEGER PRIMARY KEY, system_id INTEGER UNIQUE,
            history TEXT, summary TEXT, top_games TEXT, generated_at TEXT, generated_by TEXT);
        CREATE TABLE controllers (id INTEGER PRIMARY KEY AUTOINCREMENT, system_id INTEGER,
            name TEXT NOT NULL, sort_order INTEGER DEFAULT 0, manufacturer TEXT,
            release_year INTEGER, description TEXT, button_layout TEXT, image TEXT);
        CREATE TABLE system_controllers (id INTEGER PRIMARY KEY AUTOINCREMENT,
            system_id INTEGER NOT NULL, controller_id INTEGER NOT NULL,
            is_default BOOLEAN DEFAULT 0, UNIQUE(system_id, controller_id));
        INSERT INTO systems (id, name, folder) VALUES (3, 'Super Nintendo', 'snes');
    """)
    _load('051_system_museum_facts').apply(conn)
    _load('052_controller_catalog').apply(conn)
    return conn


@pytest.fixture
def photos(tmp_path, monkeypatch):
    shipped = tmp_path / 'static' / 'images' / 'controllers'
    shipped.mkdir(parents=True)
    for name in ('5.webp', '6.webp'):
        (shipped / name).write_bytes(name.encode())
    monkeypatch.setattr(config, 'STATIC_PATH', str(tmp_path / 'static'))
    monkeypatch.setattr(config, 'IMAGE_PATH', str(tmp_path / 'user'))
    return tmp_path


def test_a_new_install_gets_the_whole_museum(photos):
    from services.museum_seed import apply_museum_seed
    conn = _db()
    apply_museum_seed(conn, SEED)
    row = conn.execute("SELECT * FROM system_museum WHERE system_id = 3").fetchone()
    assert row['history'] == 'Shipped history.'
    assert json.loads(row['top_games'])[0]['title'] == 'Super Metroid'
    assert (row['discontinued'], row['units_sold'], row['launch_price'], row['rival']) == \
        (2003, 49100000, 'US$199', 'Sega Genesis')
    assert conn.execute("SELECT COUNT(*) FROM system_museum").fetchone()[0] == 1
    pads = conn.execute("SELECT id, system_id, image FROM controllers ORDER BY id").fetchall()
    assert [tuple(p) for p in pads] == [(5, 3, '5.webp'), (6, 3, '6.webp')]
    links = conn.execute("SELECT system_id, controller_id, is_default FROM system_controllers "
                         "ORDER BY controller_id").fetchall()
    assert [tuple(link) for link in links] == [(3, 5, 1), (3, 6, 0)]


def test_running_twice_changes_nothing(photos):
    from services.museum_seed import apply_museum_seed
    conn = _db()
    apply_museum_seed(conn, SEED)
    assert apply_museum_seed(conn, SEED)[1] == 0
    assert conn.execute("SELECT COUNT(*) FROM controllers").fetchone()[0] == 2
    assert conn.execute("SELECT COUNT(*) FROM system_controllers").fetchone()[0] == 2


def test_stored_text_and_corrected_facts_are_kept(photos):
    from services.museum_seed import apply_museum_seed
    conn = _db()
    conn.execute("""INSERT INTO system_museum (system_id, history, summary, top_games,
                        rival, launch_price, facts_manual)
                    VALUES (3, 'My own history.', '', '[]', 'Neo Geo', NULL, 1)""")
    apply_museum_seed(conn, SEED)
    row = conn.execute("SELECT * FROM system_museum WHERE system_id = 3").fetchone()
    assert row['history'] == 'My own history.'
    assert row['summary'] == 'Shipped summary.'
    assert json.loads(row['top_games'])[0]['title'] == 'Super Metroid'
    assert row['rival'] == 'Neo Geo'
    assert row['launch_price'] is None


def test_uncorrected_facts_fill_only_the_gaps(photos):
    from services.museum_seed import apply_museum_seed
    conn = _db()
    conn.execute("INSERT INTO system_museum (system_id, history, rival) VALUES (3, 'x', 'Neo Geo')")
    apply_museum_seed(conn, SEED)
    row = conn.execute("SELECT rival, units_sold FROM system_museum").fetchone()
    assert tuple(row) == ('Neo Geo', 49100000)


def test_a_controller_whose_id_is_taken_gets_its_own_photo_copy(photos):
    from services.museum_seed import apply_museum_seed
    conn = _db()
    conn.execute("INSERT INTO controllers (id, name, image) VALUES (5, 'My arcade stick', '5.webp')")
    apply_museum_seed(conn, SEED)
    pad = conn.execute("SELECT id, image FROM controllers WHERE name = 'SNES Controller'").fetchone()
    assert pad['id'] != 5
    assert pad['image'] == f"{pad['id']}.webp"
    copy = photos / 'user' / 'controllers' / pad['image']
    assert copy.read_bytes() == b'5.webp'


def test_an_existing_controller_is_kept_and_linked(photos):
    from services.museum_seed import apply_museum_seed
    conn = _db()
    conn.execute("INSERT INTO controllers (id, name, description) VALUES (40, 'Super Scope', 'mine')")
    apply_museum_seed(conn, SEED)
    assert conn.execute("SELECT description FROM controllers WHERE id = 40").fetchone()[0] == 'mine'
    assert conn.execute("SELECT 1 FROM system_controllers WHERE controller_id = 40").fetchone()


def test_a_missing_seed_file_is_harmless(tmp_path):
    from services.museum_seed import apply_museum_seed, load_seed
    assert load_seed(str(tmp_path / 'absent.json')) is None
    assert apply_museum_seed(_db(), {}) == (0, 0)


def test_the_shipped_seed_is_complete():
    """The file the app ships: every console with text, every photo it names on disk."""
    from services.museum_seed import SEED_PATH, load_seed
    seed = load_seed(SEED_PATH)
    assert seed and len(seed['systems']) >= 150
    for folder, item in seed['systems'].items():
        assert item.get('history'), folder
    shipped = os.path.join(config.BASE_DIR, 'static', 'images', 'controllers')
    named = [pad for pad in seed['controllers'] if pad.get('image')]
    assert named, 'the shipped seed names no controller photo'
    for pad in named:
        assert os.path.isfile(os.path.join(shipped, pad['image'])), pad['name']
