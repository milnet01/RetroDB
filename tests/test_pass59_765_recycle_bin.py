"""PASS-59-765: what a ROM tool deletes waits in a recycle bin and can be put back."""
import json
import shutil
import zipfile
from pathlib import Path

import pytest

from routes import tools
from scraper import rom_tools
from services import rom_recycle
from tests.test_pass59_767_folder_check import ISO_CUE, roms  # noqa: F401

API = '/api/rom-tools/recycle-bin'


@pytest.fixture
def root(roms, monkeypatch):  # noqa: F811
    monkeypatch.setattr(tools, '_get_rom_path', lambda: roms.root)
    monkeypatch.setattr(tools, 'load_rom_tools_config', tools.rom_tools_defaults)
    return Path(roms.root)


def _listing(root):
    return rom_recycle.listing(str(root), 30)


def _age(root, days):
    [entry] = (root / rom_recycle.BIN_NAME).glob('*/entry.json')
    data = json.loads(entry.read_text())
    data['deleted_at'] -= days * 86400
    entry.write_text(json.dumps(data))


def test_a_deletion_goes_back_whole(root, roms):  # noqa: F811
    roms('psx/sub/Game.cue', 'sheet')
    roms('psx/sub/Game.bin', 'track')
    paths = [str(root / 'psx/sub/Game.cue'), str(root / 'psx/sub/Game.bin')]
    rom_recycle.discard(paths, 'duplicate', str(root), 30)
    shutil.rmtree(root / 'psx')
    [entry] = _listing(root)
    assert (entry['tool'], entry['size'], entry['days_left']) == ('duplicate', 10, 30)
    assert entry['files'] == ['psx/sub/Game.cue', 'psx/sub/Game.bin']
    assert rom_recycle.restore(str(root), entry['id']) == paths
    assert (root / 'psx/sub/Game.bin').read_text() == 'track'
    assert _listing(root) == []


def test_a_move_that_fails_puts_the_others_back(root, roms, monkeypatch):  # noqa: F811
    roms('psx/A.cue')
    roms('psx/A.bin')
    real = shutil.move

    def move(src, dst):
        if src.endswith('A.bin'):
            raise OSError('disk full')
        return real(src, dst)
    monkeypatch.setattr(rom_recycle.shutil, 'move', move)
    with pytest.raises(OSError):
        rom_recycle.discard([str(root / 'psx/A.cue'), str(root / 'psx/A.bin')], 'chd', str(root), 30)
    assert (root / 'psx/A.cue').exists() and (root / 'psx/A.bin').exists()
    assert _listing(root) == []


def test_restore_never_writes_over_a_file(root, roms):  # noqa: F811
    roms('nes/A.nes', 'old')
    rom_recycle.discard([str(root / 'nes/A.nes')], 'duplicate', str(root), 30)
    roms('nes/A.nes', 'new')
    with pytest.raises(rom_recycle.RecycleError, match='exists'):
        rom_recycle.restore(str(root), _listing(root)[0]['id'])
    assert (root / 'nes/A.nes').read_text() == 'new' and len(_listing(root)) == 1


def test_an_entry_naming_a_path_outside_the_library_is_refused(root, roms):  # noqa: F811
    roms('nes/A.nes')
    rom_recycle.discard([str(root / 'nes/A.nes')], 'duplicate', str(root), 30)
    [entry] = (root / rom_recycle.BIN_NAME).glob('*/entry.json')
    data = json.loads(entry.read_text())
    data['files'][0]['path'] = '../escaped.nes'
    entry.write_text(json.dumps(data))
    with pytest.raises(rom_recycle.RecycleError):
        rom_recycle.restore(str(root), entry.parent.name)
    assert not (root.parent / 'escaped.nes').exists()


def test_only_what_is_past_its_days_is_purged(root, roms):  # noqa: F811
    roms('nes/A.nes')
    rom_recycle.discard([str(root / 'nes/A.nes')], 'duplicate', str(root), 30)
    _age(root, 29)
    rom_recycle.purge(str(root), 30)
    assert len(_listing(root)) == 1
    _age(root, 2)
    rom_recycle.purge(str(root), 30)
    assert _listing(root) == []


def test_zero_days_deletes_at_once(root, roms):  # noqa: F811
    roms('nes/A.nes')
    rom_recycle.discard([str(root / 'nes/A.nes')], 'duplicate', str(root), 0)
    assert not (root / 'nes/A.nes').exists() and not (root / rom_recycle.BIN_NAME).exists()


def test_a_converted_disc_goes_to_the_bin_with_its_tracks(root, roms):  # noqa: F811
    roms('psx/Game.cue', ISO_CUE.format('Game.bin'))
    roms('psx/Game.bin')
    roms('psx/Shared.cue', ISO_CUE.format('Other.bin'))
    roms('psx/Game.chd')
    rom_tools._delete_converted_source(root / 'psx/Game.cue', root / 'psx/Game.chd', tools._discard('chd'))
    assert _listing(root)[0]['files'] == ['psx/Game.cue', 'psx/Game.bin']
    assert not (root / 'psx/Game.bin').exists() and (root / 'psx/Shared.cue').exists()


@pytest.mark.skipif(not (shutil.which('zip') and shutil.which('unzip')), reason='needs zip and unzip')
def test_a_cleaned_archive_can_be_put_back(root):
    (root / 'nes').mkdir()
    path = root / 'nes/Game.zip'
    with zipfile.ZipFile(path, 'w') as z:
        z.writestr('Game.nes', 'rom')
        z.writestr('ad.txt', 'ad')
    before = path.read_bytes()
    scanner = rom_tools.ArchiveScanner(rom_tools.ROMToolsConfig())
    keep = tools._keep_copy('archive')
    assert not scanner.remove_files_from_archive(str(path), ['absent.txt'], keep_copy=keep)['success']
    assert _listing(root) == []  # nothing changed, so nothing to put back
    assert scanner.clean_archive(str(path), ['.txt'], keep_copy=keep)['success']
    assert zipfile.ZipFile(path).namelist() == ['Game.nes']
    [entry] = _listing(root)
    assert entry['changed']
    rom_recycle.restore(str(root), entry['id'])
    assert path.read_bytes() == before


def test_an_archive_changed_since_is_not_replaced(root, roms):  # noqa: F811
    roms('nes/Game.zip', 'first')
    path = root / 'nes/Game.zip'
    settle = rom_recycle.keep_copy(str(path), 'archive', str(root), 30)
    path.write_text('cleaned')
    settle()
    path.write_text('edited by hand')
    with pytest.raises(rom_recycle.RecycleError, match='changed'):
        rom_recycle.restore(str(root), _listing(root)[0]['id'])
    assert path.read_text() == 'edited by hand'


def test_scans_leave_the_bin_out(root, roms):  # noqa: F811
    roms('nes/A.nes')
    rom_recycle.discard([str(root / 'nes/A.nes')], 'duplicate', str(root), 30)
    roms('nes/B.nes')
    found = rom_tools.find_files_by_suffix(root, ['.nes'])
    assert [p.name for p in found] == ['B.nes']


def test_the_routes_list_restore_and_empty(admin_test_client, root, roms):  # noqa: F811
    client, csrf = admin_test_client()
    headers = {'X-CSRF-Token': csrf}
    for name in 'AB':
        roms(f'nes/{name}.nes')
        rom_recycle.discard([str(root / f'nes/{name}.nes')], 'duplicate', str(root), 30)
    ids = {e['files'][0]: e['id'] for e in client.get(API).get_json()['entries']}
    assert client.post(f'{API}/restore', json={'id': ids['nes/A.nes']}, headers=headers).get_json()['restored'] == 1
    assert (root / 'nes/A.nes').exists()
    assert client.post(f'{API}/restore', json={'id': '../../nes'}, headers=headers).status_code == 409
    assert client.post(f'{API}/delete', json={'id': '..'}, headers=headers).status_code == 409
    assert client.post(f'{API}/empty', json={}, headers=headers).get_json()['deleted'] == 1
    assert client.get(API).get_json()['entries'] == [] and (root / 'nes/A.nes').exists()


@pytest.mark.parametrize('role', ['viewer', 'editor'])
def test_only_an_admin_may_use_the_bin(admin_test_client, role):
    client, csrf = admin_test_client(user={'id': 2, 'username': 'u', 'role': role})
    assert client.get(API).status_code == 403
    for action in ('restore', 'delete', 'empty'):
        assert client.post(f'{API}/{action}', json={'id': 'x'},
                           headers={'X-CSRF-Token': csrf}).status_code == 403
    assert '/tools/recycle-bin' not in client.get('/tools/').get_data(as_text=True)
