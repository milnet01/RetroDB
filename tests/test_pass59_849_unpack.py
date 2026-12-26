"""PASS-59-849: Skipped Files unpacks an archive its system cannot read."""
import types
import zipfile

import pytest

from routes import reports, tools
from scraper import rom_tools

GAME = {'0123 - Game (Group).nds': b'game', 'group.nfo': b'x', '__MACOSX/._Game.nds': b'x'}


@pytest.fixture
def nds(tmp_path, admin_test_client, monkeypatch):
    """add(members) -> nds/Game (USA).zip, on a system that reads only .nds."""
    folder = tmp_path / 'nds'
    folder.mkdir()
    (folder / 'systeminfo.txt').write_text('Supported file extensions:\n.nds\n')
    client, csrf = admin_test_client()
    for module in (reports, tools):
        monkeypatch.setattr(module, '_get_rom_path', lambda: str(tmp_path))
    monkeypatch.setattr(tools, '_recycle_days', lambda: 30)

    def add(members, name='Game (USA).zip'):
        with zipfile.ZipFile(folder / name, 'w') as z:
            for member, data in members.items():
                z.writestr(member, data)
        return folder / name

    def unpack(filename='Game (USA).zip', system='nds'):
        reply = client.post('/api/rom-tools/unpack-game', headers={'X-CSRF-Token': csrf},
                            json={'system': system, 'filename': filename})
        return reply.status_code, reply.get_json()
    return types.SimpleNamespace(folder=folder, root=tmp_path, client=client, add=add, unpack=unpack)


def _names(folder):
    return sorted(p.name for p in folder.iterdir() if p.name != 'systeminfo.txt')


def test_the_game_keeps_the_archives_name_and_the_archive_can_come_back(nds):
    nds.add(GAME)
    [row] = nds.client.get('/api/reports/skipped-files').get_json()['rows']
    assert row['archive'] is True
    status, reply = nds.unpack(row['filename'])
    assert (status, reply['filename'], reply['archive_kept']) == (200, 'Game (USA).nds', False)
    assert _names(nds.folder) == ['Game (USA).nds']
    assert (nds.folder / 'Game (USA).nds').read_bytes() == b'game'
    [entry] = tools.rom_recycle.listing(str(nds.root), 30)
    tools.rom_recycle.restore(str(nds.root), entry['id'])
    assert _names(nds.folder) == ['Game (USA).nds', 'Game (USA).zip']


@pytest.mark.parametrize('there,status,left', [
    (b'game', 200, ['Game (USA).nds']),
    (b'mine', 409, ['Game (USA).nds', 'Game (USA).zip'])], ids=['the same game', 'another file'])
def test_a_file_already_there_is_never_replaced(nds, there, status, left):
    nds.add(GAME)
    (nds.folder / 'Game (USA).nds').write_bytes(there)
    assert nds.unpack()[0] == status
    assert _names(nds.folder) == left
    assert (nds.folder / 'Game (USA).nds').read_bytes() == there


@pytest.mark.parametrize('members', [
    {'A.nds': b'a', 'B.nds': b'b'}, {'A.gba': b'a'}, {'readme.txt': b'a'},
    {'A.nds': b'a', 'patch.xdelta': b'b'}],
    ids=['two games', 'another type', 'no game', 'an unknown file'])
def test_anything_but_one_game_is_left_alone(nds, members):
    nds.add(members)
    assert nds.unpack()[0] == 409
    assert _names(nds.folder) == ['Game (USA).zip']


def test_a_damaged_archive_stays(nds):
    path = nds.add({'A.nds': b'game' * 500})
    path.write_bytes(path.read_bytes().replace(b'gamegame', b'gameGAME', 1))
    assert nds.unpack()[0] == 409
    assert _names(nds.folder) == ['Game (USA).zip']


def test_an_archive_that_cannot_move_is_said_to_stay(nds, monkeypatch):
    nds.add(GAME)

    def refuse(_paths):
        raise OSError('read-only')
    monkeypatch.setattr(tools, '_discard', lambda _tool: refuse)
    assert nds.unpack()[1]['archive_kept'] is True


def test_only_a_skipped_archive_inside_the_rom_folder(nds):
    nds.add(GAME)
    (nds.folder / 'Loose.nds').write_bytes(b'x')
    assert nds.unpack('Loose.nds')[0] == 400
    assert nds.unpack('Gone.zip')[0] == 404
    assert nds.unpack(system='..')[0] in (400, 404)
    (nds.folder / 'systeminfo.txt').write_text('Supported file extensions:\n.nds .zip\n')
    assert nds.unpack()[0] == 400  # the system reads it as it is


def test_a_listed_type_is_a_game_even_when_it_is_also_a_readme_type():
    assert not rom_tools._is_side_file('Game.md', {'.md'})
    assert rom_tools._is_side_file('README.md', {'.nds'})


def test_a_rar_lists_files_and_not_its_own_records():
    """RAR 5 lists its quick-open record as a member, of type Service."""
    listing = ('        Name: Game.rom\n        Type: File\n        Size: 32768\n\n'
               '        Name: QO\n        Type: Service\n        Size: 74\n')
    assert [m['name'] for m in rom_tools._parse_rar_listing(listing)] == ['Game.rom']
