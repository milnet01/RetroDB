"""PASS-59-845: "Assign default controllers" stores a pad only for a folder it
knows, run against the shipped controller list."""
import sqlite3

from services.museum_seed import load_seed

EXPECTED = {
    'nes': 'NES Controller (NES-004)',
    'snes': 'SNES Control Pad (SNS-005 / SHVC-005)',
    'n64': 'Nintendo 64 Controller (NUS-005)',
    'gc': 'GameCube Controller (DOL-003)',
    'wii': 'Wii Remote (RVL-001)',
    'wiiu': 'Wii U GamePad (WUP-010)',
    'switch': 'Nintendo Switch Pro Controller',
    'gb': 'Game Boy Built-In Controls (DMG-001 / MGB-001)',
    'gba': 'Game Boy Advance Built-In Controls (AGB-001 / AGS-001 / AGS-101 / OXY-001)',
    'genesis': '3-Button Control Pad (1650 / 1653 / MK-1650)',
    'mastersystem': 'Sega Control Pad (3020 / 3021 / MK-1391 / MK-1470)',
    'saturn': 'Control Pad (HSS-0101 / MK-80100 / MK-80116)',
    'dreamcast': 'Dreamcast Controller (HKT-7700 / MK-80101)',
    'psx': 'DualShock (SCPH-1200)',
    'ps2': 'DualShock 2 (SCPH-10010)',
    'ps3': 'DualShock 3 (CECHZC2)',
    'ps4': 'DualShock 4 (CUH-ZCT1 / CUH-ZCT2)',
    'ps5': 'DualSense Wireless Controller (CFI-ZCT1W)',
    'tg-cd': 'PC Engine Pad / TurboPad',
    'xbox': 'The Duke (M02668-ANWH)',
    'xbox360': 'Xbox 360 Controller (52645 / 1403 / 1424)',
    'xboxone': 'Xbox One Wireless Controller (1537 / 1697 / 1708)',
    # No sure match: left unset.
    'xboxseriesx': None,
    'wonderswan': None,
    'gameandwatch': None,
    'pcfxtest': None,
}


def test_each_folder_gets_its_own_pad_or_none(admin_test_client, monkeypatch):
    from routes import controllers
    conn = sqlite3.connect(':memory:', check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.executescript("""
        CREATE TABLE controllers (id INTEGER PRIMARY KEY, name TEXT, kind TEXT);
        CREATE TABLE systems (id INTEGER PRIMARY KEY, name TEXT, folder TEXT,
                              default_controller_id INT);
        CREATE TABLE system_controllers (system_id INT, controller_id INT, is_default INT);
    """)
    seed = load_seed()['controllers']
    conn.executemany("INSERT INTO controllers (name, kind) VALUES (?, ?)",
                     [(c['name'], c.get('kind', 'controller')) for c in seed])
    conn.executemany("INSERT INTO systems (name, folder) VALUES (?, ?)",
                     [(f, f) for f in EXPECTED])

    def query(sql, args=(), one=False):
        rows = conn.execute(sql, args).fetchall()
        return (rows[0] if rows else None) if one else rows

    monkeypatch.setattr(controllers, 'query', query)
    monkeypatch.setattr(controllers, 'execute', lambda sql, args=(): conn.execute(sql, args))
    client, csrf = admin_test_client()
    resp = client.post('/api/systems/assign-default-controllers', headers={'X-CSRF-Token': csrf})
    assert resp.status_code == 200
    got = dict(conn.execute("SELECT s.folder, c.name FROM systems s LEFT JOIN controllers c "
                            "ON c.id = s.default_controller_id").fetchall())
    assert got == EXPECTED
