"""PASS-59-607 — the ROM scan uses the shared rules instead of its own copies.

L13-F05/F06/F08/F09/F23: one systeminfo reader, one title cleaner, one
insert path. L13-F10: the serial reader reads cue sheets and playlists the way
services/disc_files.py does.
"""
import os
import sqlite3

import pytest


def _scan_setup(tmp_path, monkeypatch, files_by_folder, ext='.zip'):
    import scraper.scan_roms as scan_mod
    rom_root = tmp_path / 'roms'
    for folder, names in files_by_folder.items():
        (rom_root / folder).mkdir(parents=True)
        (rom_root / folder / 'systeminfo.txt').write_text(
            f'Supported file extensions:\n{ext} .iso .chd .PS3\n')
        for name in names:
            if name.endswith('.PS3'):
                (rom_root / folder / name).mkdir()
            else:
                (rom_root / folder / name).write_bytes(b'')
    db = tmp_path / 'scan.db'
    setup = sqlite3.connect(db)
    setup.executescript(
        "CREATE TABLE systems (id INTEGER PRIMARY KEY, name TEXT, folder TEXT UNIQUE, logo TEXT);"
        "CREATE TABLE games (id INTEGER PRIMARY KEY, system_id INTEGER, title TEXT,"
        " rom_path TEXT UNIQUE, scraped INTEGER, created_at TEXT);")
    setup.close()
    monkeypatch.setattr(scan_mod.settings_manager, 'get_effective_path',
                        lambda *_a, **_k: str(rom_root))
    monkeypatch.setattr(scan_mod.config, 'STATIC_PATH', str(tmp_path))
    monkeypatch.setattr(scan_mod, 'get_scraper_conn', lambda: sqlite3.connect(db))
    monkeypatch.setattr('services.museum_seed.apply_museum_seed_at', lambda *_a: None)
    return scan_mod, db


def _titles(db):
    conn = sqlite3.connect(db)
    try:
        return sorted(r[0] for r in conn.execute('SELECT title FROM games'))
    finally:
        conn.close()


def test_the_scan_uses_the_shared_systeminfo_reader():
    """L13-F05: one reader, so the scan and the rename/launch checks agree."""
    import scraper.scan_roms as scan_mod
    from services import rom_scanner
    assert scan_mod.parse_systeminfo is rom_scanner.parse_systeminfo


def test_an_unreadable_systeminfo_skips_that_system_only(tmp_path, monkeypatch):
    """The shared reader raises; the scan still logs it and goes on."""
    scan_mod, db = _scan_setup(tmp_path, monkeypatch,
                               {'aaa': [], 'bbb': ['Two (USA).zip']})
    info = tmp_path / 'roms' / 'aaa' / 'systeminfo.txt'
    info.unlink()
    info.mkdir()  # exists, but cannot be opened as a file
    assert scan_mod.scan_roms() == 1
    assert _titles(db) == ['Two']


def test_the_scan_names_games_with_derive_title_from_filename(tmp_path, monkeypatch):
    """L13-F06/F23: the cleaner PASS-59-106 names, and a disc number is dropped
    with the other tags instead of the name being cut at the first tag."""
    from services.game_utils import derive_title_from_filename
    names = ['Game (USA, Europe).zip', 'Game Two (Greatest Hits) (USA).iso',
             'Game Three (USA) (Disc 2).chd', 'Zelda - Link (En,Fr).zip']
    scan_mod, db = _scan_setup(tmp_path, monkeypatch, {'sys': names})
    assert scan_mod.scan_roms() == 4
    assert _titles(db) == sorted(derive_title_from_filename(n) for n in names)
    assert _titles(db) == ['Game', 'Game Three', 'Game Two', 'Zelda: Link']


def test_numbered_dump_marks_are_dropped_but_words_and_translations_stay():
    from services.game_utils import derive_title_from_filename as d
    assert d('Game [b1].zip') == 'Game'
    assert d('Game [h1C] [o1].zip') == 'Game'
    assert d('Space [hyper].zip') == 'Space [hyper]'
    assert d('Game [T+Eng].zip') == 'Game [T+Eng]'


def test_ps3_folders_and_isos_are_named_and_added_the_same_way(tmp_path, monkeypatch):
    """L13-F08/F09: one insert path for a PS3 folder, a PS3 ISO and a file."""
    scan_mod, db = _scan_setup(tmp_path, monkeypatch,
                               {'ps3': ['Mr. Driller (USA).PS3', 'Other (Europe).iso', '.hidden.iso', 'x.zip']})
    assert scan_mod.scan_roms() == 2
    assert _titles(db) == ['Mr. Driller', 'Other']
    # A second scan finds both already there.
    assert scan_mod.scan_roms() == 0


def test_there_is_no_second_title_cleaner_in_the_scan():
    import scraper.scan_roms as scan_mod
    assert not hasattr(scan_mod, 'clean_title')


# --- L13-F10 -----------------------------------------------------------------

def _cooked_disc(path):
    from tests.test_disc_serial import _iso, _write_iso
    return _write_iso(path, _iso())


def test_a_cue_naming_a_non_utf8_file_is_read(tmp_path):
    from services.disc_serial import read_disc_ids
    name = os.fsdecode(b'game\xe9.bin')
    _cooked_disc(tmp_path / name)
    cue = tmp_path / 'game.cue'
    cue.write_bytes(b'FILE "game\xe9.bin" BINARY\n  TRACK 01 MODE1/2048\n    INDEX 01 00:00:00\n')
    assert read_disc_ids(cue, 'psx') == ('SLUS-12345', None)


def test_a_cue_with_an_unquoted_file_name_is_read(tmp_path):
    from services.disc_serial import read_disc_ids
    _cooked_disc(tmp_path / 'game.bin')
    cue = tmp_path / 'game.cue'
    cue.write_text('FILE game.bin BINARY\n  TRACK 01 MODE1/2048\n    INDEX 01 00:00:00\n')
    assert read_disc_ids(cue, 'psx') == ('SLUS-12345', None)


def test_an_indented_comment_in_a_playlist_is_not_a_disc(tmp_path):
    from services.disc_serial import read_disc_ids
    _cooked_disc(tmp_path / 'disc1.iso')
    m3u = tmp_path / 'game.m3u'
    m3u.write_text('  # disc order\ndisc1.iso\n')
    assert read_disc_ids(m3u, 'ps2') == ('SLUS-12345', '33333333')


def test_a_playlist_naming_a_non_utf8_disc_is_read(tmp_path):
    from services.disc_serial import read_disc_ids
    _cooked_disc(tmp_path / os.fsdecode(b'disc\xe9.iso'))
    m3u = tmp_path / 'game.m3u'
    m3u.write_bytes(b'disc\xe9.iso\n')
    assert read_disc_ids(m3u, 'ps2') == ('SLUS-12345', '33333333')


def test_a_computer_system_scan_drops_year_and_publisher_tags(tmp_path, monkeypatch):
    """L3: the scan passes is_computer_system as Reset Title does."""
    import scraper.scan_roms as scan_mod
    name = 'Alien 8 (UK) (1985) (Ultimate).zip'
    scan_mod, db = _scan_setup(tmp_path, monkeypatch, {'zxspectrum': [name], 'nes': [name]})
    monkeypatch.setattr(scan_mod, 'get_system_type',
                        lambda folder: 'computer' if folder == 'zxspectrum' else 'console')
    assert scan_mod.scan_roms() == 2
    conn = sqlite3.connect(db)
    rows = dict(conn.execute('SELECT s.folder, g.title FROM games g JOIN systems s ON s.id = g.system_id'))
    conn.close()
    assert rows['zxspectrum'] == 'Alien 8'
    assert rows['nes'] != 'Alien 8'
