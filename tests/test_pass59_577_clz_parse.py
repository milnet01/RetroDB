"""The CLZ PDF reader keeps its output while its long function is split (PASS-59-577).

A pin over a fake multi-page PDF: header on page 1 only, a row split over a
page break, a cell with line breaks, 'None' cells, rows too short or without
a title, a table with no title column, and the game cap.
"""
import io
import sys
import types

from tests._versions_util import vdb  # noqa: F401  (a fixture)

HEADER = ['Platform', 'Title', 'Release Date', 'Publisher', 'Developer', 'Genre']


def _fake_pdf(monkeypatch, pages):
    pdf = types.SimpleNamespace(pages=[
        types.SimpleNamespace(extract_tables=(lambda t=tables: t)) for tables in pages])

    class _Open:
        def __init__(self, _path):
            pass

        def __enter__(self):
            return pdf

        def __exit__(self, *a):
            return False
    monkeypatch.setitem(sys.modules, 'pdfplumber', types.SimpleNamespace(open=_Open))


def _parse(client, csrf):
    return client.post('/api/clz-import/parse', headers={'X-CSRF-Token': csrf},
                       data={'file': (io.BytesIO(b'%PDF-1.4'), 'x.pdf')},
                       content_type='multipart/form-data')


def _fields(reply):
    return [(g['title'], g['clz_platform'], g['release_date'], g['publisher'],
             g['developer'], g['genre']) for g in reply.get_json()['games']]


PAGES = [
    [[HEADER,
      ['PlayStation', "Assassin's Creed: Rogue", 'Mar 20,', 'Ubisoft', 'Ubi\nSoft', 'Action'],
      ['4', 'Remastered', '2018', None, None, None],
      ['Xbox 360', 'Halo  3\t', '2007', 'None', 'Bungie', 'FPS'],
      ['Wii', 'None', '2008', 'x', 'y', 'z'],
      ['Wii', '', '2008', 'x', 'y', 'z'],
      ['Wii', 'Short row'],
      None]],
    [],
    [[['Wii', 'Mario Kart', '2008', 'Nintendo', 'Nintendo EAD', 'Racing'],
      ['Wii', 'Wii Sports', None, None, None, None]]],
    [[['Platform', 'Release Date'], ['Wii', '2009']]],
    [[['Wii', 'Still Uses Page 1 Columns', '2010', 'P', 'D', 'G']]],
]


def test_pdf_rows_become_games(vdb, monkeypatch, admin_test_client):  # noqa: F811
    _fake_pdf(monkeypatch, PAGES)
    client, csrf = admin_test_client()
    assert _fields(_parse(client, csrf)) == [
        ("Assassin's Creed: Rogue Remastered", 'PlayStation 4', 'Mar 20, 2018',
         'Ubisoft', 'Ubi Soft', 'Action'),
        ('Halo 3', 'Xbox 360', '2007', '', 'Bungie', 'FPS'),
        ('Mario Kart', 'Wii', '2008', 'Nintendo', 'Nintendo EAD', 'Racing'),
        ('Wii Sports', 'Wii', '', '', '', ''),
        ('Still Uses Page 1 Columns', 'Wii', '2010', 'P', 'D', 'G'),
    ]


def test_game_cap_stops_the_read(vdb, monkeypatch, admin_test_client):  # noqa: F811
    import config
    monkeypatch.setattr(config, 'CLZ_PDF_MAX_GAMES', 2, raising=False)
    _fake_pdf(monkeypatch, PAGES)
    client, csrf = admin_test_client()
    got = _fields(_parse(client, csrf))
    # Two rows are read, and the second continues the first across the page break.
    assert got == [("Assassin's Creed: Rogue Remastered", 'PlayStation 4', 'Mar 20, 2018',
                    'Ubisoft', 'Ubi Soft', 'Action')]


def test_page_cap_and_missing_columns(vdb, monkeypatch, admin_test_client):  # noqa: F811
    import config
    monkeypatch.setattr(config, 'CLZ_PDF_MAX_PAGES', 1, raising=False)
    _fake_pdf(monkeypatch, PAGES)
    client, csrf = admin_test_client()
    reply = _parse(client, csrf)
    assert reply.status_code == 400
    # No header on the first page: nothing can be read.
    monkeypatch.setattr(config, 'CLZ_PDF_MAX_PAGES', 500, raising=False)
    _fake_pdf(monkeypatch, [[[['Wii', 'No Header Yet', '2010']]]])
    assert _fields(_parse(client, csrf)) == []
