"""PASS-59-848: Broken Discs points a playlist at its renamed files."""
import pytest

from routes import reports
from services.disc_files import playlist_repair, repair_playlist


@pytest.fixture
def disc_set(tmp_path):
    """make(entries, files) -> Set.m3u in a psx folder holding those files."""
    def make(entries, files, ending='\n'):
        psx = tmp_path / 'psx'
        for name in files:
            (psx / name).parent.mkdir(parents=True, exist_ok=True)
            (psx / name).write_bytes(b'x')
        m3u = psx / 'Set.m3u'
        m3u.write_bytes(''.join(e + ending for e in entries).encode())
        return m3u
    return make


def test_a_renamed_folder(disc_set):
    m3u = disc_set(['# my set', 'Old/1.chd', 'Old/2.chd'], ['Set/1.chd', 'Set/2.chd'], '\r\n')
    repair_playlist(str(m3u), playlist_repair(str(m3u)))
    assert m3u.read_bytes() == b'# my set\r\nSet/1.chd\r\nSet/2.chd\r\n'


def test_renamed_files_pair_by_disc_number_and_type(disc_set):
    m3u = disc_set(['Set/A (1 Play Disc).iso', 'Set/A (2 Install Disc).iso'],
                   ['Set/A (En,Fr) (Disc 2) (Install Disc).iso', 'Set/A (En,Fr) (Disc 1) (Play Disc).iso',
                    'Set/A (1 Play Disc).7z', 'Set/._A (Disc 1).iso'])
    repair_playlist(str(m3u), playlist_repair(str(m3u)))
    assert m3u.read_text().splitlines() == [
        'Set/A (En,Fr) (Disc 1) (Play Disc).iso', 'Set/A (En,Fr) (Disc 2) (Install Disc).iso']


@pytest.mark.parametrize('entries,files', [
    (['Set/1.chd'], ['Set/1.chd']),
    (['Set/A (Disc 1).chd', 'Set/A (Disc 2).chd'], ['Set/B (Disc 1).chd']),
    (['Set/A (Disc 1).chd', 'Set/A (Disc 2).chd'], ['Set/B (Disc 1).chd', 'Set/B (Disc 3).chd']),
    (['Set/A.chd', 'Set/B.chd'], ['Set/C.chd', 'Set/D.chd']),
    (['A (Disc 1).chd'], ['Other (Disc 1).chd']),
    (['../out/A (Disc 1).chd'], ['../out/B (Disc 1).chd']),
], ids=['nothing missing', 'a disc short', 'other numbers', 'no numbers', 'another game', 'outside'])
def test_no_repair_when_it_is_not_certain(disc_set, entries, files):
    assert playlist_repair(str(disc_set(entries, files))) == {}


def test_a_disc_still_in_place_is_not_offered_again(disc_set):
    m3u = disc_set(['Set/A (Disc 1).chd', 'Set/A (Disc 2).chd'],
                   ['Set/A (Disc 1).chd', 'Set/New (Disc 2).chd'])
    assert [p.rsplit('/', 1)[-1] for p in playlist_repair(str(m3u)).values()] == ['New (Disc 2).chd']


def test_the_page_offers_it_and_the_route_repairs(disc_set, admin_test_client, monkeypatch, tmp_path):
    m3u = disc_set(['Old/1.chd'], ['Set/1.chd'])
    client, csrf = admin_test_client()
    monkeypatch.setattr(reports, '_get_rom_path', lambda: str(tmp_path))
    [row] = client.get('/api/reports/broken-discs').get_json()['rows']
    assert row['repair'] == ['1.chd']

    def post(**body):
        return client.post('/api/reports/repair-playlist', headers={'X-CSRF-Token': csrf},
                           json={'system': 'psx', 'filename': 'Set.m3u', 'repair': ['1.chd'], **body}).status_code
    assert post(repair=['other.chd']) == 409
    assert post(filename='../../x.m3u') == 404
    assert post(filename='Set/1.chd') == 400
    assert m3u.read_text() == 'Old/1.chd\n'
    assert post() == 200
    assert m3u.read_text() == 'Set/1.chd\n'
    assert post() == 409
