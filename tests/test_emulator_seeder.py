# Pass 44 — emulator seed loader.
import importlib.util
import pathlib
import sqlite3

import pytest

from tests._util import REPO_ROOT as _REPO_ROOT_STR

_REPO_ROOT = pathlib.Path(_REPO_ROOT_STR)


_SEEDS_PATH = str(_REPO_ROOT / 'data' / 'emulator_seeds.json')


@pytest.fixture(scope="module")
def db():
    """In-memory DB with baseline systems + the new emulator tables already applied.

    Module-scoped: schema setup is read-only relative to test logic (no test
    in this file mutates the schema), so running the 012_emulators.py
    migration once per module is enough. The `seeded_db` fixture stays
    function-scoped because it writes seed data."""
    conn = sqlite3.connect(':memory:')
    c = conn.cursor()
    c.execute("CREATE TABLE systems (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, folder TEXT UNIQUE)")
    c.execute("INSERT INTO systems (name, folder) VALUES ('Sony PlayStation', 'psx')")
    c.execute("INSERT INTO systems (name, folder) VALUES ('Sony PlayStation 2', 'ps2')")
    p = _REPO_ROOT / 'services' / 'migrations' / 'scripts' / '012_emulators.py'
    spec = importlib.util.spec_from_file_location('m012', p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.apply(conn)
    yield conn
    conn.close()


@pytest.fixture
def seeded_db(db):
    """`db` with emulator seed data loaded — common setup for three tests
    that previously each repeated the seed call inline.

    `db` is module-scoped and the seeder commits, so a rollback cannot undo
    the seed: teardown deletes the seeded rows instead, leaving `db` empty
    for the next test whatever the run order."""
    from services.emulator_seeder import seed_emulators_from_file
    seed_emulators_from_file(db, _SEEDS_PATH)
    yield db
    db.execute("DELETE FROM system_emulators")
    db.execute("DELETE FROM emulators")
    db.commit()


def test_seeder_inserts_emulators(seeded_db):
    c = seeded_db.cursor()
    rows = c.execute("SELECT name FROM emulators ORDER BY name").fetchall()
    names = {r[0] for r in rows}
    assert 'RetroArch' in names
    assert 'DuckStation' in names
    assert 'PCSX2' in names


def test_seeder_inserts_system_emulators(seeded_db):
    c = seeded_db.cursor()
    psx_default = c.execute("""
        SELECT e.name FROM system_emulators se
        JOIN emulators e ON e.id = se.emulator_id
        JOIN systems s ON s.id = se.system_id
        WHERE s.folder = 'psx' AND se.is_default = 1
    """).fetchone()
    assert psx_default[0] == 'DuckStation'


def test_seeder_writes_each_mapping_to_its_own_system_only(seeded_db):
    """The fixture holds only psx and ps2: the seed's mappings for those two
    land on them, and every other folder's mapping (wiiu, ...) is skipped."""
    import json
    with open(_SEEDS_PATH, encoding='utf-8') as f:
        seed = json.load(f)
    expected = {(m['system_folder'], m['emulator_name'])
                for m in seed['system_emulators'] if m['system_folder'] in ('psx', 'ps2')}
    assert any(m['system_folder'] == 'wiiu' for m in seed['system_emulators'])
    assert expected
    got = {(r[0], r[1]) for r in seeded_db.execute("""
        SELECT s.folder, e.name FROM system_emulators se
        JOIN systems s ON s.id = se.system_id
        JOIN emulators e ON e.id = se.emulator_id""")}
    assert got == expected


def test_seeder_configures_c64_with_vice():
    """C64 ships a default emulator mapping (RetroArch + VICE x64sc core) so
    Commodore 64 games launch out of the box — regression for the reported
    'No emulator configured for system Commodore 64'."""
    conn = sqlite3.connect(':memory:')
    c = conn.cursor()
    c.execute("CREATE TABLE systems (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, folder TEXT UNIQUE)")
    c.execute("INSERT INTO systems (name, folder) VALUES ('Commodore 64', 'c64')")
    p = _REPO_ROOT / 'services' / 'migrations' / 'scripts' / '012_emulators.py'
    spec = importlib.util.spec_from_file_location('m012_c64', p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.apply(conn)

    from services.emulator_seeder import seed_emulators_from_file
    seed_emulators_from_file(conn, _SEEDS_PATH)

    row = c.execute("""
        SELECT e.name, se.retroarch_core FROM system_emulators se
        JOIN emulators e ON e.id = se.emulator_id
        JOIN systems s ON s.id = se.system_id
        WHERE s.folder = 'c64' AND se.is_default = 1
    """).fetchone()
    conn.close()
    assert row is not None, "C64 has no default emulator mapping in the seed"
    assert row[0] == 'RetroArch'
    assert row[1] == 'vice_x64sc_libretro.so'


def test_seeder_is_idempotent(db):
    """The intent is 'running seed twice doesn't double-insert' — assert
    count equality before/after the second run, not a hardcoded literal
    that breaks every time someone adds an emulator to the seed file."""
    from services.emulator_seeder import seed_emulators_from_file

    c = db.cursor()
    # Precondition: start from empty tables, so the first call below is a
    # real first seed and not a repeat of a sibling test's seed.
    assert c.execute("SELECT COUNT(*) FROM emulators").fetchone()[0] == 0
    assert c.execute("SELECT COUNT(*) FROM system_emulators").fetchone()[0] == 0

    try:
        seed_emulators_from_file(db, _SEEDS_PATH)
        emu_before = c.execute("SELECT COUNT(*) FROM emulators").fetchone()[0]
        se_before = c.execute("SELECT COUNT(*) FROM system_emulators").fetchone()[0]
        # Sanity floor — seed file isn't empty.
        assert emu_before > 0

        seed_emulators_from_file(db, _SEEDS_PATH)
        emu_after = c.execute("SELECT COUNT(*) FROM emulators").fetchone()[0]
        se_after = c.execute("SELECT COUNT(*) FROM system_emulators").fetchone()[0]

        assert emu_after == emu_before
        assert se_after == se_before
    finally:
        # `db` is module-scoped and the seeder commits: leave it empty.
        db.execute("DELETE FROM system_emulators")
        db.execute("DELETE FROM emulators")
        db.commit()


def test_every_seeded_and_adapter_folder_is_a_known_system():
    """PASS-59-122: the seeds and the emulator adapters named folders no
    library uses (gamecube, 3ds, superfamicom); ES-DE and
    SYSTEM_NAME_MAP call them gc, n3ds and sfc, so those emulators were
    never wired to a system."""
    import json
    from services.emulator_adapters import ADAPTERS
    from services.system_catalog import SYSTEM_NAME_MAP
    # SYSTEM_NAME_MAP lacks scummvm, which ES-DE and the adapters both use.
    known = set(SYSTEM_NAME_MAP) | {'scummvm'}
    with open(_SEEDS_PATH, encoding='utf-8') as f:
        seeds = json.load(f)
    unknown = sorted({m['system_folder'] for m in seeds['system_emulators']} - known)
    unknown += sorted({s for a in ADAPTERS.values() for s in a.systems} - known)
    assert not unknown, f"folders not in SYSTEM_NAME_MAP: {unknown}"


def test_inv12_seeded_core_names_carry_the_host_suffix(db, monkeypatch):
    """PASS-59-81 INV-12: the seeds' `.so` core names become `.dll` on
    Windows, so a Windows install's RetroArch rows name real files."""
    from services.emulator_seeder import seed_emulators_from_file
    monkeypatch.setattr('platform_utils.IS_WINDOWS', True)
    monkeypatch.setattr('platform_utils.IS_MACOS', False)
    monkeypatch.setattr('platform_utils.IS_LINUX', False)
    db.execute("INSERT INTO systems (name, folder) VALUES ('Super Nintendo', 'snes')")
    try:
        seed_emulators_from_file(db, _SEEDS_PATH)
        row = db.execute("""SELECT se.retroarch_core FROM system_emulators se
                            JOIN systems s ON s.id = se.system_id
                            JOIN emulators e ON e.id = se.emulator_id
                            WHERE s.folder = 'snes' AND e.name = 'RetroArch'""").fetchone()
        assert row[0] == 'snes9x_libretro.dll'
    finally:
        db.execute("DELETE FROM system_emulators")
        db.execute("DELETE FROM emulators")
        db.execute("DELETE FROM systems WHERE folder = 'snes'")
        db.commit()


def test_seeder_never_adds_a_second_default(db):
    """PASS-59-280: a system whose default the user changed keeps one
    default. Before, a re-seed put back the seed's mapping still marked
    default beside the user's choice."""
    from services.emulator_seeder import seed_emulators_from_file

    c = db.cursor()
    try:
        seed_emulators_from_file(db, _SEEDS_PATH)
        psx = c.execute("SELECT id FROM systems WHERE folder = 'psx'").fetchone()[0]
        # The user removes the seeded default and picks their own emulator.
        c.execute("DELETE FROM system_emulators WHERE system_id = ?", (psx,))
        mine = c.execute("INSERT INTO emulators (name, binary_name, args_template) "
                         "VALUES ('Mine', 'mine', '{rom}')").lastrowid
        c.execute("INSERT INTO system_emulators (system_id, emulator_id, is_default) "
                  "VALUES (?, ?, 1)", (psx, mine))
        db.commit()

        seed_emulators_from_file(db, _SEEDS_PATH)
        defaults = c.execute("SELECT emulator_id FROM system_emulators "
                             "WHERE system_id = ? AND is_default = 1", (psx,)).fetchall()
        assert defaults == [(mine,)]
    finally:
        db.execute("DELETE FROM system_emulators")
        db.execute("DELETE FROM emulators")
        db.commit()
