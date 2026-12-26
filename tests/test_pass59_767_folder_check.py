"""PASS-59-767 and PASS-59-768: files a scan passes over, and broken disc files."""
import re
from pathlib import Path

import pytest

from services import rom_folder_check
from services.game_utils import _COPY_MARKS
from tests._util import read_source

ISO_CUE = 'FILE "{0}" BINARY\n  TRACK 01 MODE2/2352\n'


@pytest.fixture
def roms(tmp_path):
    """add('nes/A.nes') makes a file; types('nes', '.nes') a system's list."""
    def add(name, text='x'):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def types(system, extensions):
        add(f'{system}/systeminfo.txt', f'Supported file extensions:\n{extensions}\n')
    add.types, add.root = types, str(tmp_path)
    return add


def _found(check, roms):
    return {(p['system'], p['filename'], p['kind']) for p in check(roms.root)}


def test_a_file_of_an_unlisted_type_names_the_systems_that_read_it(roms):
    roms.types('nes', '.nes .zip')
    roms.types('snes', '.sfc .zip')
    roms('nes/Right.nes')
    roms('nes/Wrong.sfc')
    roms('nes/readme.txt')
    roms('nes/.hidden.sfc')
    [problem] = rom_folder_check.skipped_files(roms.root)
    assert (problem['filename'], problem['kind']) == ('Wrong.sfc', 'wrong-type')
    assert problem['items'] == ['snes'] and problem['accepted'] == ['.nes', '.zip']


def test_tracks_and_discs_a_seen_file_names_are_not_skipped(roms):
    roms.types('psx', '.cue .m3u .chd')
    roms('psx/One.cue', ISO_CUE.format('One.bin'))
    roms('psx/One.bin')
    roms('psx/Two.m3u', 'Two/Two (Disc 1).chd\n')
    roms('psx/Two/Two (Disc 1).chd')
    assert rom_folder_check.skipped_files(roms.root) == []


def test_a_folder_of_games_no_playlist_names_is_listed_once(roms):
    roms.types('psx', '.chd')
    roms('psx/Loose/A.chd')
    roms('psx/Loose/deep/B.chd')
    roms('psx/media/C.chd')
    roms('psx/Notes/readme.txt')
    [problem] = rom_folder_check.skipped_files(roms.root)
    assert (problem['filename'], problem['kind'], problem['items']) == (
        'Loose/', 'subfolder', ['A.chd', 'B.chd'])


def test_a_system_with_no_list_is_reported_only_when_it_holds_files(roms):
    roms('nes/A.nes')
    roms('empty/readme.txt')
    roms('downloads/A.zip')
    assert _found(rom_folder_check.skipped_files, roms) == {('nes', '', 'no-list')}


def test_ps3_reads_iso_files_and_ps3_folders(roms):
    roms('ps3/Game.PS3/PS3_GAME/eboot.iso')
    roms('ps3/Other.iso')
    roms('ps3/Other.pkg')
    assert _found(rom_folder_check.skipped_files, roms) == {('ps3', 'Other.pkg', 'wrong-type')}


def test_broken_disc_files_are_found(roms):
    roms('psx/Half.cue', ISO_CUE.format('Half (Track 1).bin') + ISO_CUE.format('Half (Track 2).bin'))
    roms('psx/Half (Track 1).bin')
    roms('psx/Lone.bin')
    roms('psx/Set.m3u', '# comment\nSet/1.chd\nSet/2.chd\n')
    roms('psx/Set/1.chd')
    roms('nes/Cart.bin')
    (Path(roms.root) / 'psx' / 'Gone').mkdir()
    found = {p['filename']: (p['kind'], p['items']) for p in rom_folder_check.broken_discs(roms.root)}
    assert found == {
        'Half.cue': ('missing-track', ['Half (Track 2).bin']),
        'Lone.bin': ('no-sheet', []),
        'Set.m3u': ('missing-disc', ['2.chd']),
        'Gone': ('empty-folder', []),
    }


def test_a_whole_disc_is_not_broken(roms):
    roms('psx/Game/Game.cue', ISO_CUE.format('Game.bin'))
    roms('psx/Game/Game.bin')
    roms('psx/Up.cue', ISO_CUE.format('sub/Up.bin'))
    roms('psx/sub/Up.bin')
    assert rom_folder_check.broken_discs(roms.root) == []


@pytest.mark.parametrize('route', ['skipped-files', 'broken-discs'])
def test_a_missing_rom_folder_is_an_error_not_a_clean_report(route, admin_test_client, monkeypatch, tmp_path):
    from routes import reports
    client, _csrf = admin_test_client()
    monkeypatch.setattr(reports, '_get_rom_path', lambda: str(tmp_path / 'unplugged'))
    assert client.get(f'/api/reports/{route}').status_code == 400


def test_the_reports_describe_each_problem(admin_test_client, monkeypatch, roms):
    from routes import reports
    roms.types('nes', '.nes')
    roms.types('snes', '.sfc')
    roms('nes/Wrong.sfc')
    client, _csrf = admin_test_client()
    monkeypatch.setattr(reports, '_get_rom_path', lambda: roms.root)
    assert client.get('/api/reports/skipped-files').get_json()['rows'] == [
        {'system': 'nes', 'filename': 'Wrong.sfc', 'kinds': ['wrong-type'],
         'details': 'This system reads: .nes. Read by: snes'}]


def test_the_page_names_every_kind_the_server_sends():
    page = read_source('templates/reports.html')
    kinds = set(re.findall(r"^\s*(?:- )?``?([a-z-]+)``?:", rom_folder_check.skipped_files.__doc__
                           + rom_folder_check.broken_discs.__doc__, re.MULTILINE))
    assert len(kinds) == 7
    for kind in kinds | {kind for kind, _pattern in _COPY_MARKS}:
        assert f"('{kind}', _(" in page
