"""PASS-59-845, imports and disc reading: medium findings of the December review."""
import stat
import sys

from tests._versions_util import vdb  # noqa: F401  (a fixture)
from tests.test_disc_serial import SECTOR, _iso


def _rows(*rows):
    from routes.clz_import import _clz_game, _merge_split_rows
    col_map = {'platform': 0, 'title': 1}
    games = [_clz_game(list(row), col_map, 200) for row in rows]
    return _merge_split_rows([game for game in games if game])


def test_a_split_row_with_no_second_title_cell_keeps_its_platform():
    games = _rows(('PlayStation', 'Ridge Racer'), ('4', None), (None, None))
    assert [(g['clz_platform'], g['title']) for g in games] == [('PlayStation 4', 'Ridge Racer')]


def _pdf_games(monkeypatch, *pages):
    """What the parser makes of a PDF with these pages of rows."""
    from types import SimpleNamespace

    import pdfplumber

    from routes.clz_import import _merge_split_rows, _read_clz_pdf

    class Pdf(SimpleNamespace):
        def __enter__(self):
            return self

        def __exit__(self, *_a):
            return False

    tables = [[list(row) for row in page] for page in pages]
    tables[0].insert(0, ['Platform', 'Title'])
    monkeypatch.setattr(pdfplumber, 'open', lambda _path: Pdf(
        pages=[SimpleNamespace(extract_tables=lambda table=table: [table])
               for table in tables]))
    games = _merge_split_rows(_read_clz_pdf('x.pdf', 100, 200))
    return [(g['clz_platform'], g['title']) for g in games]


def test_a_split_platform_whose_second_half_is_a_platform_is_joined(monkeypatch):
    games = _pdf_games(monkeypatch, [('Nintendo', 'Zelda')],
                       [('Switch', 'Remastered'), ('Sega', 'Sonic')],
                       [('Genesis', None)])
    assert games == [('Nintendo Switch', 'Zelda Remastered'), ('Sega Genesis', 'Sonic')]


def test_two_whole_rows_are_not_joined(monkeypatch):
    games = _pdf_games(monkeypatch, [('Nintendo', 'Mario'), ('Switch', 'Zelda')])
    assert games == [('Nintendo', 'Mario'), ('Switch', 'Zelda')]


def test_a_renamed_clz_game_is_known_when_imported_again(vdb, admin_test_client):  # noqa: F811
    from routes.clz_import import _attach_systems
    vdb.game('New Name', clz_title='Old Name')
    previewed = [{'title': 'Old Name', 'clz_platform': 'PlayStation 4'}]
    _attach_systems(previewed, {'ps4': {'id': vdb.sid, 'name': 'PS4'}}, False)
    assert previewed[0]['existing'] is True

    client, csrf = admin_test_client()
    reply = client.post('/api/clz-import/import', headers={'X-CSRF-Token': csrf}, json={
        'games': [{'title': 'Old Name', 'system_id': vdb.sid, 'system_folder': 'ps4'}]}).get_json()
    assert (reply['imported'], reply['skipped']) == (0, 1)


def test_the_psn_import_uses_the_trophy_syncs_link(vdb, monkeypatch,  # noqa: F811
                                                   admin_test_client):
    import routes.platform_import as pi
    monkeypatch.setattr(pi, '_ensure_system_exists', lambda folder, name=None: {
        'id': vdb.sid, 'name': folder, 'folder': folder})
    npwr = f'NPWR845-{vdb.sid}'
    mine = vdb.game('My Own Name For It')
    vdb.conn.execute("INSERT INTO psn_games (npwr_id, user_id, title, linked_game_id) "
                     "VALUES (?, 1, 'Trophy List Name', ?)", (npwr, mine))
    vdb.conn.commit()
    client, csrf = admin_test_client()
    reply = client.post('/api/psn/import', headers={'X-CSRF-Token': csrf}, json={'games': [
        {'npwr_id': npwr, 'name': 'Trophy List Name', 'platform': 'ps3'}]}).get_json()
    assert (reply['imported'], reply['linked']) == (0, 1)
    row = vdb.conn.execute("SELECT psn_npwr_id FROM games WHERE id = ?", (mine,)).fetchone()
    assert row['psn_npwr_id'] == npwr


def test_marking_keeps_bonus_discs_one_level_deep(vdb, admin_test_client):  # noqa: F811
    main = vdb.game('Main Game')
    vdb.game('Main Game Bonus Disc', is_bonus_disc=1, parent_game_id=main)
    client, csrf = admin_test_client()

    def mark(game_id):
        return client.post('/api/bonus-discs/mark', json={'game_id': game_id},
                           headers={'X-CSRF-Token': csrf}).status_code

    assert (mark(main), mark(999999999)) == (400, 404)
    assert vdb.conn.execute("SELECT is_bonus_disc FROM games WHERE id = ?",
                            (main,)).fetchone()[0] in (0, None)


def _auto_link(vdb, admin_test_client):  # noqa: F811
    client, csrf = admin_test_client()
    client.post(f'/api/bonus-discs/auto-link?system_id={vdb.sid}', headers={'X-CSRF-Token': csrf})


def _parent_of(vdb, game_id):  # noqa: F811
    return vdb.conn.execute("SELECT parent_game_id FROM games WHERE id = ?",
                            (game_id,)).fetchone()[0]


def test_auto_link_does_not_take_a_sequel(vdb, admin_test_client):  # noqa: F811
    vdb.game('God of War II')
    disc = vdb.game('God of War (Bonus Disc)')
    _auto_link(vdb, admin_test_client)
    assert _parent_of(vdb, disc) is None


def test_auto_link_still_takes_the_same_title_written_another_way(vdb, admin_test_client):  # noqa: F811
    main = vdb.game('Persona 2: Eternal Punishment')
    disc = vdb.game('Persona 2 Eternal Punishment (Bonus Disc)')
    _auto_link(vdb, admin_test_client)
    assert _parent_of(vdb, disc) == main


def _stub_dvd_chdman(bin_dir):
    """`chdman info` as it answers for a `createdvd` CHD: no track type, a
    'DVD ' metadata tag; `extractraw` copies the asked bytes of the file."""
    script = bin_dir / 'chdman'
    script.write_text(f'''#!{sys.executable}
import sys
args = sys.argv[1:]
opt = {{args[i]: args[i + 1] for i in range(1, len(args) - 1) if args[i].startswith('-')}}
if args[0] == 'info':
    print("Unit Size:    2,048 bytes")
    print("Metadata:     Tag='DVD '  Index=0  Length=1 bytes")
elif args[0] == 'extractraw':
    with open(opt['-i'], 'rb') as f:
        f.seek(int(opt['--inputstartbyte']))
        data = f.read(int(opt['--inputbytes']))
    open(opt['-o'], 'wb').write(data)
''')
    script.chmod(script.stat().st_mode | stat.S_IXUSR)


def test_a_dvd_chd_gives_its_serial(tmp_path, monkeypatch):
    from services.disc_serial import read_disc_ids
    bin_dir = tmp_path / 'bin'
    bin_dir.mkdir()
    _stub_dvd_chdman(bin_dir)
    monkeypatch.setenv('PATH', str(bin_dir))
    chd = tmp_path / 'game.chd'
    chd.write_bytes(b''.join(s.ljust(SECTOR, b'\x00') for s in _iso()))
    assert read_disc_ids(chd, 'ps2') == ('SLUS-12345', '33333333')


def test_a_ps2_chd_stored_as_blank_is_read_again(tmp_path, monkeypatch):
    from services import standalone_settings
    chd = tmp_path / 'game.chd'
    chd.write_bytes(b'x')
    monkeypatch.setattr(standalone_settings, 'read_disc_ids',
                        lambda *_a: ('SLUS-12345', '33333333'))
    game = {'id': -1, 'rom_path': str(chd), 'system_folder': 'ps2',
            'disc_serial': '', 'disc_crc': None}
    assert standalone_settings.disc_ids(game) == ('SLUS-12345', '33333333')
