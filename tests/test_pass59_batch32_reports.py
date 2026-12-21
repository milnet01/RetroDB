"""Batch 32 (PASS-59-416, PASS-59-547): ROM renames and the naming reports.

Review 2026-12-07, findings A13#3, A13#5, A13#8, A13#9, L07-C01, L07-C02,
L07-C04, L07-C05.
"""
import os
import stat

import pytest

from tests.test_pass59_rom_tools import rom_client  # noqa: F401
from tests.test_pass59_370_rom_records import _path, psx, playlist  # noqa: F401
from tests.test_pass59_63_routes import db, _game, FOLDER  # noqa: F401
from tests._versions_util import vdb  # noqa: F401


# --- L07-C04: the game page renames a playlist and refuses an arcade set ---

def test_game_page_playlist_rename_moves_its_folder(playlist, vdb):  # noqa: F811
    post, psx_dir, gid, disc_ids = playlist
    resp = post(f'/api/rename-rom/{gid}', {'new_filename': 'Renamed (USA).m3u'})
    assert resp.status_code == 200, resp.get_json()
    assert (psx_dir / 'Renamed (USA)').is_dir()
    assert (psx_dir / 'Renamed (USA).m3u').read_text() == (
        'Renamed (USA)/Game (Disc 1).bin\nRenamed (USA)/Game (Disc 2).bin\n')
    for disc_id in disc_ids:
        assert os.path.exists(_path(vdb, disc_id))


@pytest.fixture
def mame_sid():
    """A 'mame' system for the test; it and its games go afterwards."""
    import app  # noqa: F401 — builds the throwaway schema
    import sqlite3
    conn = sqlite3.connect(os.environ['RETRODB_DB_PATH'])
    had = conn.execute("SELECT id FROM systems WHERE folder = 'mame'").fetchone()
    if not had:
        conn.execute("INSERT INTO systems (name, folder) VALUES ('MAME', 'mame')")
        conn.commit()
    sid = conn.execute("SELECT id FROM systems WHERE folder = 'mame'").fetchone()[0]
    before = {r[0] for r in conn.execute("SELECT id FROM games WHERE system_id = ?", (sid,))}
    yield sid
    for (gid,) in conn.execute("SELECT id FROM games WHERE system_id = ?", (sid,)).fetchall():
        if gid not in before:
            conn.execute("DELETE FROM games WHERE id = ?", (gid,))
    if not had:
        conn.execute("DELETE FROM systems WHERE id = ?", (sid,))
    conn.commit()
    conn.close()


def test_game_page_refuses_an_arcade_set(rom_client, vdb, mame_sid):  # noqa: F811
    post, roms = rom_client
    sid = mame_sid
    (roms / 'mame').mkdir()
    (roms / 'mame' / 'systeminfo.txt').write_text('Supported file extensions:\n.zip\n')
    rom = roms / 'mame' / 'sf2.zip'
    rom.write_bytes(b'x')
    gid = vdb.game('Street Fighter II', sid=sid, rom_path=str(rom))
    resp = post(f'/api/rename-rom/{gid}', {'new_filename': 'Street Fighter II.zip'})
    assert resp.status_code == 400, resp.get_json()
    assert 'MAME' in resp.get_json()['error']
    assert rom.exists()


# --- A13#3: a playlist that cannot be rewritten undoes the folder rename ---

@pytest.mark.parametrize('route', ['reports', 'game page'])
def test_unwritable_playlist_undoes_the_rename(playlist, vdb, route):  # noqa: F811
    post, psx_dir, gid, _discs = playlist
    m3u = psx_dir / 'Game.m3u'
    m3u.chmod(0)
    try:
        if route == 'reports':
            resp = post('/api/reports/rename-rom', {'game_id': gid, 'new_name': 'Renamed (USA).m3u'})
        else:
            resp = post(f'/api/rename-rom/{gid}', {'new_filename': 'Renamed (USA).m3u'})
    finally:
        for f in psx_dir.glob('*.m3u'):
            f.chmod(stat.S_IRUSR | stat.S_IWUSR)
    assert resp.get_json()['success'] is False
    assert sorted(p.name for p in psx_dir.iterdir()) == ['Game', 'Game.m3u', 'systeminfo.txt']
    assert _path(vdb, gid) == str(m3u)


# --- Review of the change: odd playlists, a half-done rename ---------------

def test_playlist_with_backslashes_and_latin1_is_rewritten(playlist, vdb):  # noqa: F811
    post, psx_dir, gid, _discs = playlist
    m3u = psx_dir / 'Game.m3u'
    m3u.write_bytes(b'Game\\Game (Disc 1).bin\r\nGame/Game (Disc 2).bin\r\n# caf\xe9\r\n')
    resp = post('/api/reports/rename-rom', {'game_id': gid, 'new_name': 'Renamed (USA).m3u'})
    assert resp.status_code == 200, resp.get_json()
    assert (psx_dir / 'Renamed (USA).m3u').read_bytes() == (
        b'Renamed (USA)\\Game (Disc 1).bin\r\nRenamed (USA)/Game (Disc 2).bin\r\n# caf\xe9\r\n')


def test_a_rename_whose_playlist_repoint_fails_is_undone(psx, vdb, monkeypatch):  # noqa: F811
    import services.disc_files as disc_files
    post, psx_dir = psx
    rom = psx_dir / 'Game.bin'
    rom.write_bytes(b'x')
    gid = vdb.game('Renamed', rom_path=str(rom))
    real = disc_files.repoint_playlists
    calls = []

    def fail_once(old, new):
        calls.append(old)
        if len(calls) == 1:
            raise OSError('read-only playlist')
        return real(old, new)
    monkeypatch.setattr(disc_files, 'repoint_playlists', fail_once)
    resp = post('/api/reports/rename-rom', {'game_id': gid, 'new_name': 'Renamed (USA).bin'})
    assert resp.get_json()['success'] is False
    assert rom.exists() and not (psx_dir / 'Renamed (USA).bin').exists()
    assert _path(vdb, gid) == str(rom)


# --- A13#9: the organise error names the folder, not the server path ---

def test_organise_error_names_only_the_folder(rom_client):  # noqa: F811
    post, roms = rom_client
    (roms / 'psx').mkdir()
    resp = post('/api/reports/organize-multidisc',
                {'system': 'psx', 'name': 'Missing', 'files': ['a.bin'], 'in_folder': True})
    assert resp.status_code == 400
    assert str(roms) not in resp.get_json()['error']


# --- The reports ------------------------------------------------------------

class _Tags(dict):
    """naming_convention: these tags for every system type."""
    def __init__(self, tags):
        super().__init__()
        self.tags = tags

    def get(self, _key, _default=None):
        return self.tags


@pytest.fixture
def reports(db, admin_test_client, monkeypatch):  # noqa: F811
    import settings_manager
    real = settings_manager.get_setting
    tags = []

    def setting(key, default=None):
        return _Tags(tags) if key == 'naming_convention' else real(key, default)
    monkeypatch.setattr(settings_manager, 'get_setting', setting)
    client, _csrf = admin_test_client()

    def get(endpoint, *convention):
        tags[:] = convention
        return client.get(endpoint).get_json()
    return get


def _issues(body, gid):
    return next((i for i in body['issues'] if i['game_id'] == gid), None)


def _mismatch(body, gid):
    return next((m for m in body['mismatches'] if m['game_id'] == gid), None)


def test_multi_region_tag_counts_as_a_region(db, reports):  # noqa: F811
    gid = _game(db, 'Region Game', rom_path=f'/roms/{FOLDER}/Region Game (USA, Europe).zip')
    found = _issues(reports('/api/reports/naming-check', 'region'), gid)
    assert found is None or 'missing-region' not in found['issues']


def test_multi_region_tag_is_compared(db, reports):  # noqa: F811
    gid = _game(db, 'Region Game', region='Europe',
                rom_path=f'/roms/{FOLDER}/Region Game (USA, Japan).zip')
    found = _mismatch(reports('/api/reports/name-mismatch', 'region'), gid)
    assert found and 'region' in found['mismatch_types']
    ok = _game(db, 'Region Game Two', region='Europe',
               rom_path=f'/roms/{FOLDER}/Region Game Two (USA, Europe).zip')
    found = _mismatch(reports('/api/reports/name-mismatch', 'region'), ok)
    assert not found or 'region' not in found['mismatch_types']


def test_region_tag_is_not_a_publisher(db, reports):  # noqa: F811
    gid = _game(db, 'Pub Game', rom_path=f'/roms/{FOLDER}/Pub Game (USA).zip')
    found = _issues(reports('/api/reports/naming-check', 'region', 'publisher'), gid)
    assert found and 'missing-publisher' in found['issues']


@pytest.mark.parametrize('tag', ['(En,Fr,De)', '(Rev 1)', '(Disc 1 of 2)', '(Beta)', '(v1.1)'])
def test_other_tags_are_not_a_publisher(db, reports, tag):  # noqa: F811
    gid = _game(db, 'Pub Game', rom_path=f'/roms/{FOLDER}/Pub Game (Europe) {tag}.zip')
    found = _issues(reports('/api/reports/naming-check', 'region', 'publisher'), gid)
    assert found and 'missing-publisher' in found['issues']


def test_suggestion_never_holds_a_placeholder(db, reports):  # noqa: F811
    gid = _game(db, 'Pub Game', rom_path=f'/roms/{FOLDER}/Pub_Game.zip')
    found = _issues(reports('/api/reports/naming-check', 'publisher', 'developer'), gid)
    assert found and found['suggested']
    assert '(Publisher)' not in found['suggested'] and '(Developer)' not in found['suggested']


def test_name_mismatch_skips_arcade_sets(db, reports, mame_sid):  # noqa: F811
    cur = db.conn.execute("INSERT INTO games (system_id, title, rom_path) VALUES (?, ?, ?)",
                          (mame_sid, 'Street Fighter II', '/roms/mame/sf2.zip'))
    db.conn.commit()
    assert _mismatch(reports('/api/reports/name-mismatch', 'region'), cur.lastrowid) is None


@pytest.mark.parametrize('endpoint', ['/api/reports/naming-check', '/api/reports/name-mismatch'])
def test_a_folder_named_import_is_still_checked(db, reports, endpoint):  # noqa: F811
    gid = _game(db, 'Imported Game', rom_path='/mnt/my_import/Totally_Other.zip')
    body = reports(endpoint, 'region')
    assert (_issues(body, gid) if 'naming' in endpoint else _mismatch(body, gid)) is not None


def test_unchanged_suggestion_is_not_offered(db, reports):  # noqa: F811
    """PASS-59-781: an underscore name the builder keeps as is has no rename."""
    gid = _game(db, 'Under_Score', rom_path=f'/roms/{FOLDER}/Under_Score (USA).zip')
    found = _issues(reports('/api/reports/naming-check', 'region'), gid)
    assert found and 'underscore' in found['issues']
    assert found['suggested'] is None


@pytest.mark.parametrize('name', ['Legend, The (USA).zip', 'Legend, The.zip', 'Legend, A [!].zip'])
def test_article_before_the_tags_is_flagged(db, reports, name):  # noqa: F811
    gid = _game(db, 'Legend', rom_path=f'/roms/{FOLDER}/{name}')
    found = _issues(reports('/api/reports/naming-check', 'region'), gid)
    assert found and 'moved-article' in found['issues']


def test_rename_to_the_same_name_says_nothing_to_rename(psx, vdb):  # noqa: F811
    """PASS-59-781: a rename to the current name is refused, not reported done."""
    post, psx_dir = psx
    (psx_dir / 'Same_Name.bin').write_bytes(b'x')
    gid = vdb.game('Same_Name', rom_path=str(psx_dir / 'Same_Name.bin'))
    resp = post('/api/reports/rename-rom', {'game_id': gid, 'new_name': 'Same_Name.bin'})
    assert resp.status_code == 400
    assert 'nothing to rename' in resp.get_json()['error']
    assert (psx_dir / 'Same_Name.bin').exists()
