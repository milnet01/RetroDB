"""PASS-59-475: the cleanup routes (Clean Missing ROMs, Clear CLZ Imports,
Normalize Apply, Archive Scanner remove-files) are exercised through the
real routes and a real database, with a control row beside each target."""
import os
import sqlite3
import zipfile

import pytest

H = 'X-CSRF-Token'


@pytest.fixture
def lib(admin_test_client):
    import app  # noqa: F401 — builds the throwaway schema
    conn = sqlite3.connect(os.environ['RETRODB_DB_PATH'])
    conn.execute("INSERT OR IGNORE INTO systems (name, folder) VALUES ('Test 475', 'p475_sys')")
    sid = conn.execute("SELECT id FROM systems WHERE folder = 'p475_sys'").fetchone()[0]

    def add(rom_path, title='G475', **cols):
        cols = {'system_id': sid, 'title': title, 'rom_path': rom_path, **cols}
        gid = conn.execute(f"INSERT INTO games ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                           tuple(cols.values())).lastrowid
        conn.commit()
        return gid

    def exists(gid):
        return conn.execute("SELECT 1 FROM games WHERE id = ?", (gid,)).fetchone() is not None
    yield conn, add, exists
    conn.execute("DELETE FROM games WHERE system_id = ?", (sid,))
    conn.execute("DELETE FROM normalization_rules WHERE from_value LIKE '%475%'")
    conn.execute("DELETE FROM systems WHERE id = ?", (sid,))
    conn.commit()
    conn.close()


def test_clean_missing_route_deletes_only_a_really_gone_rom(lib, admin_test_client, tmp_path):
    _conn, add, exists = lib
    client, csrf = admin_test_client()
    empty_mount = tmp_path / 'usb_drive'
    empty_mount.mkdir()                       # unplugged drive: empty mount folder
    live = tmp_path / 'nes'
    live.mkdir()
    (live / 'present.nes').write_bytes(b'x')
    offline = add(str(empty_mount / 'a.nes'))
    no_folder = add(str(tmp_path / 'gone' / 'b.nes'))
    present = add(str(live / 'present.nes'))
    virtual = add('steam_import/475')
    really_gone = add(str(live / 'deleted.nes'))

    reply = client.post('/api/clean-missing-roms', headers={H: csrf})
    body = reply.get_json()
    assert reply.status_code == 200 and body['success'] is True
    assert body['removed'] >= 1
    assert really_gone in [g['id'] for g in body['removed_games']]
    assert not exists(really_gone)
    assert all(exists(g) for g in (offline, no_folder, present, virtual))


def test_clear_clz_route_removes_only_games_starting_with_clz_import(lib, admin_test_client):
    _conn, add, exists = lib
    client, csrf = admin_test_client()
    clz = add('clz_import/475-a', title='Clz475')
    real = add('/roms/clz_import/475.bin', title='Real475')   # folder name, not the prefix
    other = add('/roms/nes/475.nes', title='Other475')

    reply = client.post('/api/clear-clz-imports', headers={H: csrf})
    body = reply.get_json()
    assert reply.status_code == 200 and body['success'] is True
    assert body['removed'] >= 1 and clz in [g['id'] for g in body['removed_games']]
    assert not exists(clz)
    assert exists(real) and exists(other)

    again = client.post('/api/clear-clz-imports', headers={H: csrf}).get_json()
    assert again['removed'] == 0 and again['removed_games'] == []


def _genre(conn, gid):
    return conn.execute("SELECT genre FROM games WHERE id = ?", (gid,)).fetchone()[0]


def test_normalize_apply_rewrites_the_matching_value_and_saves_the_rule(lib, admin_test_client):
    conn, add, _exists = lib
    client, csrf = admin_test_client()
    plain = add('/r/475a', genre='Plat475, Puzzle')
    dupe = add('/r/475b', genre='Action, plat475')          # case-insensitive, no duplicate
    near = add('/r/475c', genre='Plat475x, Puzzle')         # contains the text, not the value
    untouched = add('/r/475d', genre='Puzzle')

    reply = client.post('/api/normalize/apply', headers={H: csrf},
                        json={'field': 'genre', 'mappings': [{'old': 'Plat475', 'new': 'Action'}]})
    body = reply.get_json()
    assert reply.status_code == 200 and body['success'] is True
    assert body['games_updated'] == 2 and body['rules_saved'] == 1 and body['skipped'] == []
    assert _genre(conn, plain) == 'Action, Puzzle'
    assert _genre(conn, dupe) == 'Action'
    assert _genre(conn, near) == 'Plat475x, Puzzle'
    assert _genre(conn, untouched) == 'Puzzle'
    rule = conn.execute("SELECT to_value FROM normalization_rules WHERE category = 'genre' "
                        "AND from_value = 'plat475'").fetchone()
    assert rule == ('Action',)


def test_normalize_apply_skips_a_target_that_is_not_a_genre(lib, admin_test_client):
    conn, add, _exists = lib
    client, csrf = admin_test_client()
    gid = add('/r/475e', genre='Plat475')
    body = client.post('/api/normalize/apply', headers={H: csrf},
                       json={'field': 'genre',
                             'mappings': [{'old': 'Plat475', 'new': 'Not475Genre'}]}).get_json()
    assert body['skipped'] == ['Not475Genre']
    assert body['games_updated'] == 0 and body['rules_saved'] == 0
    assert _genre(conn, gid) == 'Plat475'
    assert conn.execute("SELECT 1 FROM normalization_rules WHERE from_value = 'plat475'").fetchone() is None


@pytest.mark.parametrize('payload, status, text', [
    ({'field': 'title', 'mappings': [{'old': 'a', 'new': 'b'}]}, 400, 'Invalid field'),
    ({'field': 'genre', 'mappings': []}, 400, 'No mappings provided'),
])
def test_normalize_apply_refuses_bad_input(admin_test_client, payload, status, text):
    client, csrf = admin_test_client()
    reply = client.post('/api/normalize/apply', headers={H: csrf}, json=payload)
    assert reply.status_code == status
    assert text in reply.get_json()['error']


def _zip(path, names):
    with zipfile.ZipFile(path, 'w') as z:
        for n in names:
            z.writestr(n, b'data')


def _names(path):
    with zipfile.ZipFile(path) as z:
        return sorted(z.namelist())


def test_remove_files_route_removes_only_the_named_member(admin_test_client, tmp_path):
    roms = tmp_path / 'roms'
    roms.mkdir()
    archive = roms / 'game.zip'
    _zip(archive, ['game.sfc', 'readme.txt', 'keep.txt'])
    client, csrf = admin_test_client(settings={'setup_completed': True, 'rom_path': str(roms)})
    reply = client.post('/api/rom-tools/archive-scanner/remove-files', headers={H: csrf},
                        json={'archive_path': str(archive), 'files': ['readme.txt']})
    assert reply.status_code == 200
    assert reply.get_json() == {'success': True, 'removed_count': 1}
    assert _names(archive) == ['game.sfc', 'keep.txt']


def test_remove_files_route_refuses_an_archive_outside_the_rom_folder(admin_test_client, tmp_path):
    roms = tmp_path / 'roms'
    roms.mkdir()
    outside = tmp_path / 'elsewhere.zip'
    _zip(outside, ['a.txt', 'b.txt'])
    client, csrf = admin_test_client(settings={'setup_completed': True, 'rom_path': str(roms)})
    reply = client.post('/api/rom-tools/archive-scanner/remove-files', headers={H: csrf},
                        json={'archive_path': str(outside), 'files': ['a.txt']})
    assert reply.status_code == 400
    assert reply.get_json()['error'] == 'Invalid archive path'
    assert _names(outside) == ['a.txt', 'b.txt']


def test_remove_files_route_refuses_a_missing_path_or_empty_list(admin_test_client, tmp_path):
    roms = tmp_path / 'roms'
    roms.mkdir()
    archive = roms / 'g.zip'
    _zip(archive, ['a.txt'])
    client, csrf = admin_test_client(settings={'setup_completed': True, 'rom_path': str(roms)})
    url = '/api/rom-tools/archive-scanner/remove-files'
    none = client.post(url, headers={H: csrf}, json={'files': ['a.txt']})
    assert (none.status_code, none.get_json()['error']) == (400, 'No archive path provided')
    empty = client.post(url, headers={H: csrf}, json={'archive_path': str(archive), 'files': []})
    assert (empty.status_code, empty.get_json()['error']) == (400, 'No files to remove')
    assert _names(archive) == ['a.txt']
