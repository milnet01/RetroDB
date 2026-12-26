"""PASS-59-769: disk space per system, and what CHD could save."""
import pytest

from services import rom_storage
from tests.test_pass59_767_folder_check import ISO_CUE, roms  # noqa: F401


def _system(roms, name):  # noqa: F811
    return next(s for s in rom_storage.storage_report(roms.root)['systems'] if s['system'] == name)


def _chd(unpacked, size=100, version=5):
    header = b'MComprHD' + (124).to_bytes(4, 'big') + version.to_bytes(4, 'big') + b'none' * 4
    return (header + unpacked.to_bytes(8, 'big')).ljust(size, b'0').decode('latin-1')


@pytest.fixture
def chd(roms):  # noqa: F811
    def add(name, unpacked, **kwargs):
        roms(name)
        with open(f'{roms.root}/{name}', 'w', encoding='latin-1') as f:
            f.write(_chd(unpacked, **kwargs))
    return add


def test_sizes_and_the_part_already_compressed(roms):  # noqa: F811
    roms.types('nes', '.nes .zip')
    roms('nes/A.nes', 'x' * 10)
    roms('nes/sub/B.zip', 'x' * 30)
    roms('nes/.hidden/C.nes', 'x' * 99)
    roms.types('empty', '.nes')
    report = rom_storage.storage_report(roms.root)
    assert report['systems'] == [
        {'system': 'nes', 'files': 2, 'bytes': 40, 'compressed': 30, 'saving': 0}]
    [drive] = report['drives']
    assert 0 < drive['free'] <= drive['total']


def test_the_saving_follows_the_systems_own_chds(roms, chd):  # noqa: F811
    chd('psx/Old.chd', 400)  # 100 bytes on disk: it saved three quarters
    roms('psx/New.iso', 'x' * 1000)
    assert _system(roms, 'psx')['saving'] == 750


def test_with_no_readable_chd_the_saving_is_the_low_end(roms, chd):  # noqa: F811
    chd('psx/Old.chd', 400, version=4)
    roms('psx/New.iso', 'x' * 1000)
    assert _system(roms, 'psx')['saving'] == 300


def test_a_disc_counts_its_tracks_once_and_never_a_lone_track(roms):  # noqa: F811
    cue = ISO_CUE.format('Game.iso')
    roms('psx/Game.cue', cue)
    roms('psx/Game (again).cue', cue)
    roms('psx/Game.iso', 'x' * 1000)
    roms('psx/Lone.bin', 'x' * 5000)
    assert _system(roms, 'psx')['saving'] == round((1000 + 2 * len(cue)) * 0.3)


def test_nothing_to_save_where_a_chd_exists_or_cannot_be_read(roms):  # noqa: F811
    roms('psx/Done.iso', 'x' * 1000)
    roms('psx/Done.chd')
    roms('gc/Game.iso', 'x' * 1000)
    assert _system(roms, 'psx')['saving'] == _system(roms, 'gc')['saving'] == 0


def test_the_route(admin_test_client, monkeypatch, roms):  # noqa: F811
    from routes import reports
    roms('nes/A.nes')
    client, _csrf = admin_test_client()
    monkeypatch.setattr(reports, '_get_rom_path', lambda: roms.root)
    assert client.get('/api/reports/storage').get_json()['systems'][0]['system'] == 'nes'
    monkeypatch.setattr(reports, '_get_rom_path', lambda: roms.root + '/unplugged')
    assert client.get('/api/reports/storage').status_code == 400
