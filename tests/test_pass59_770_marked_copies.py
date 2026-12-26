"""PASS-59-770: ROM Reports lists files whose names mark a bad or unfinished copy."""
import pytest

from services.game_utils import copy_marks


@pytest.mark.parametrize('name, marks', [
    ('Game (USA) [b1].zip', ['bad']),
    ('Game [bf].nes', ['bad']),
    ('Prince of Persia (1995)(MC Software)(ru)[h Phantasy][128K].zip', ['hack']),
    ('Game [h1C].gb', ['hack']),
    ('Game (1988)(Ocean)[cr Hotline][t +2].tap', ['hack', 'trainer']),
    ('Game [o2].sfc', ['overdump']),
    ('Game [p1].gb', ['pirate']),
    ('Game (Beta 2) (USA).zip', ['beta']),
    ('Game (Possible Proto).md', ['prototype']),
    ('Game (demo-playable).adf', ['demo']),
    ('Game (Kiosk Demo).gba', ['demo']),
])
def test_marks_are_read_from_the_file_name(name, marks):
    assert copy_marks('/roms/x/' + name) == marks


@pytest.mark.parametrize('name', [
    'Game (USA) [!].zip',
    'Game (Japan) [T+Eng1.0_Someone].sfc',
    'Game [hyper].zip',
    'Jetpac (1983) (Ultimate Play The Game) [16K] (tzx).zip',
    'Poogaboo (1991)(Opera Soft)(es)[48-128K][passworded].zip',
    'Phantomas (1986)(Codemasters)[re-release].zip',
    'Hack (1984) (Beta Soft).tap',
    'Demolition Man (USA).md',
])
def test_an_ordinary_name_has_no_mark(name):
    assert copy_marks(name) == []


def test_the_report_leaves_out_unmarked_files_and_imports(admin_test_client, monkeypatch):
    from routes import reports
    asked = {}

    def fake_query(sql, args=(), **_kwargs):
        asked['sql'], asked['args'] = sql, args
        return [{'id': 1, 'system': 'nes', 'rom_path': '/roms/nes/A [b1].nes'},
                {'id': 2, 'system': 'nes', 'rom_path': '/roms/nes/B (USA).nes'}]

    client, _csrf = admin_test_client()
    monkeypatch.setattr(reports, 'query', fake_query)
    data = client.get('/api/reports/marked-copies').get_json()
    assert data['copies'] == [{'game_id': 1, 'system': 'nes', 'filename': 'A [b1].nes', 'marks': ['bad']}]
    assert data['total_checked'] == 2
    assert reports._NOT_IMPORTED in asked['sql'] and asked['args'] == reports._IMPORT_LIKES
