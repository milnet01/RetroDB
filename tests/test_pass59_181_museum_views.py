"""PASS-59-181: what the three museum views work out from the stored facts.

services/museum_views.py reads launch years from the catalogue's release text,
lines each maker's consoles up in order, finds the rival among the library's
systems, and reads processor speed and memory as numbers for comparison bars.
"""
import pytest

from services import museum_views as mv


@pytest.mark.parametrize('released, expected', [
    ('1983 (JP), 1985 (NA)', [(1983, 'JP'), (1985, 'NA')]),
    ('1994 (JP), 1995 (NA, EU)', [(1994, 'JP'), (1995, 'NA, EU')]),
    ('1996', [(1996, '')]),
    ('November 1998', [(1998, '')]),
    ('', []),
    (None, []),
])
def test_launches_are_read_from_the_release_text(released, expected):
    assert mv.launches(released) == expected


def test_the_life_of_a_console_ends_when_it_stopped():
    events = mv.life_events('1994 (JP), 1995 (NA, EU)', 2006)
    assert [(e['year'], e['kind'], e['regions']) for e in events] == [
        (1994, 'launch', 'JP'), (1995, 'launch', 'NA, EU'), (2006, 'end', '')]
    assert [e['kind'] for e in mv.life_events('1996', None)] == ['launch']


def _e(id_, name, maker, year, kind='Console'):
    return {'id': id_, 'name': name, 'manufacturer': maker, 'first_year': year, 'system_type': kind}


LIB = [
    _e(1, 'Nintendo Entertainment System', 'Nintendo', 1983),
    _e(2, 'Super Nintendo', 'Nintendo', 1990),
    _e(3, 'Nintendo 64', 'Nintendo', 1996),
    _e(4, 'Game Boy', 'Nintendo', 1989, 'Handheld'),
    _e(5, 'Game Boy Advance', 'Nintendo', 2001, 'Handheld'),
    _e(6, 'Sega Genesis', 'Sega', 1988),
    _e(7, 'Unknown Box', 'Nintendo', None),
]


def test_a_family_line_is_one_maker_and_kind_in_order():
    assert [e['id'] for e in mv.family_line(LIB, LIB[1])] == [1, 2, 3]
    assert [e['id'] for e in mv.family_line(LIB, LIB[4])] == [4, 5]


def test_before_and_after_in_the_family():
    before, after = mv.neighbours(LIB, LIB[1])
    assert (before['id'], after['id']) == (1, 3)
    assert mv.neighbours(LIB, LIB[0]) == (None, LIB[1])
    assert mv.neighbours(LIB, LIB[6]) == (None, None)


@pytest.mark.parametrize('rival, expected', [
    ('Sega Genesis (Mega Drive)', 6),
    ('Game Boy Advance', 5),      # the longer name wins over "Game Boy"
    ('sega genesis', 6),
    ('Atari Jaguar', None),
    ('', None),
    (None, None),
])
def test_the_rival_is_found_in_the_library(rival, expected):
    found = mv.find_rival(rival, LIB)
    assert (found['id'] if found else None) == expected


@pytest.mark.parametrize('cpu, mhz', [
    ('Ricoh 2A03 @ 1.79 MHz', 1.79),
    ('IBM PowerPC "Gekko" @ 486 MHz', 486),
    ('Cell Broadband Engine @ 3.2 GHz', 3200),
    ('Motorola 68000 @ 7.67 MHz + Zilog Z80 @ 3.58 MHz', 7.67),
    ('Custom 8-bit', None),
])
def test_processor_speed_as_a_number(cpu, mhz):
    assert mv.cpu_mhz(cpu) == mhz


@pytest.mark.parametrize('ram, kb', [
    ('2 KB', 2),
    ('4 MB (expandable to 8 MB)', 4096),
    ('512 MB XDR + 256 MB GDDR3', 512 * 1024),
    ('1 GB', 1024 * 1024),
    ('128 bytes', 0.125),
    ('None', None),
])
def test_memory_as_a_number(ram, kb):
    assert mv.ram_kb(ram) == kb


def test_the_chart_packs_bars_into_shared_rows():
    def s(id_, start, end, maker='A'):
        return {'id': id_, 'name': str(id_), 'manufacturer': maker,
                'first_year': start, 'discontinued': end}
    chart = mv.lifespan_chart([s(1, 1983, 1995), s(2, 1996, 2002), s(3, 1990, 1997),
                               s(4, 1990, None), s(5, None, 2000)])
    assert chart['start'] == 1983 and chart['end'] == 2002
    assert [[b['id'] for b in row] for row in chart['rows']] == [[1, 2], [3]]
    assert chart['undated'] == 2
    bar = chart['rows'][0][0]
    assert (bar['left'], bar['width']) == (0.0, round(13 / 20 * 100, 2))


def test_an_empty_chart():
    assert mv.lifespan_chart([]) == {'rows': [], 'start': None, 'end': None,
                                     'undated': 0, 'makers': []}


def test_each_maker_keeps_one_colour():
    entries = [{'name': 'A', 'manufacturer': 'Sega'}, {'name': 'B', 'manufacturer': 'Atari'},
               {'name': 'C', 'manufacturer': 'Sega'}, {'name': 'D', 'manufacturer': ''}]
    mv.add_maker_tones(entries)
    assert [e['tone'] for e in entries] == [1, 0, 1, mv.TONES - 1]
    many = [{'name': str(i), 'manufacturer': f'M{i:02}'} for i in range(mv.TONES + 1)]
    assert mv.add_maker_tones(many)[-1]['tone'] == 0          # the colours repeat


def test_entries_are_grouped_by_first_letter():
    entries = [{'name': n} for n in ('sega CD', '3DO', 'Amiga', 'Saturn')]
    groups = mv.letter_groups(entries)
    assert [(letter, [e['name'] for e in group]) for letter, group in groups] == [
        ('#', ['3DO']), ('A', ['Amiga']), ('S', ['Saturn', 'sega CD'])]


def test_family_lines_need_two_dated_systems():
    def e(name, maker, kind, year):
        return {'name': name, 'manufacturer': maker, 'system_type': kind, 'first_year': year}
    entries = [e('SNES', 'Nintendo', 'Console', 1990), e('NES', 'Nintendo', 'Console', 1983),
               e('N64', 'Nintendo', 'Console', 1996), e('Game Boy', 'Nintendo', 'Handheld', 1989),
               e('Saturn', 'Sega', 'Console', 1994), e('Mega Drive', 'Sega', 'Console', 1988),
               e('Pico', 'Sega', 'Console', None)]
    lines = mv.family_lines(entries)
    assert [(maker, kind, [x['name'] for x in line]) for maker, kind, line in lines] == [
        ('Nintendo', 'Console', ['NES', 'SNES', 'N64']),
        ('Sega', 'Console', ['Mega Drive', 'Saturn'])]


# --- The pages, in each view ------------------------------------------------

PSX_ID, SATURN_ID = 918101, 918102


@pytest.fixture
def two_consoles():
    import os
    import sqlite3
    import app  # noqa: F401 — builds the throwaway schema
    conn = sqlite3.connect(os.environ['RETRODB_DB_PATH'])
    conn.executemany("INSERT OR REPLACE INTO systems (id, name, folder) VALUES (?, ?, ?)",
                     [(PSX_ID, 'Sony PlayStation', 'psx'), (SATURN_ID, 'Sega Saturn', 'saturn')])
    conn.executemany(
        "INSERT OR REPLACE INTO system_museum (system_id, summary, history, discontinued, units_sold, rival) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        [(PSX_ID, 'P181 summary', 'P181 history', 2006, 102490000, 'Sega Saturn'),
         (SATURN_ID, 'Saturn summary', '', 2000, 9260000, 'Sony PlayStation')])
    conn.commit()
    conn.close()
    yield
    conn = sqlite3.connect(os.environ['RETRODB_DB_PATH'])
    conn.execute("DELETE FROM system_museum WHERE system_id IN (?, ?)", (PSX_ID, SATURN_ID))
    conn.execute("DELETE FROM systems WHERE id IN (?, ?)", (PSX_ID, SATURN_ID))
    conn.commit()
    conn.close()


@pytest.mark.parametrize('view', ['hall', 'gallery', 'encyclopedia'])
def test_each_view_shows_its_pages(two_consoles, admin_test_client, view):
    client, _csrf = admin_test_client(user={'id': 1, 'username': 'p181', 'role': 'editor'})
    for url in (f'/museum?view={view}', f'/museum/{PSX_ID}?view={view}'):
        page = client.get(url)
        assert page.status_code == 200, url
        html = page.get_data(as_text=True)
        assert f'museum-view-{view}' in html, url
        assert 'class="museum-view-switch"' in html, url
        assert 'trademark-notice' in html, url          # owners credited on every museum page
    console = client.get(f'/museum/{PSX_ID}?view={view}').get_data(as_text=True)
    assert 'P181 history' in console
    assert f'href="/museum/{SATURN_ID}"' in console     # the rival is a link
    assert 'id="museumFactsDialog"' in console          # an editor can correct the facts


def test_a_missing_console_is_not_found_in_every_view(admin_test_client):
    client, _csrf = admin_test_client(user={'id': 1, 'username': 'p181', 'role': 'viewer'})
    for view in ('hall', 'gallery', 'encyclopedia'):
        assert client.get(f'/museum/999999991?view={view}').status_code == 404
