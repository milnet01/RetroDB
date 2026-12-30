"""PASS-59-876: how each console evolved, version by version.

data/museum_versions.json ships the facts, services/museum_versions.py reads
them, and /museum/<id>/versions shows a row of versions or two side by side.
"""
import json
import os
import sqlite3

import pytest

from services import museum_versions as mv

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PS2_ID, OTHER_ID, PSX_ID, GB_ID = 918761, 918762, 918763, 918764


def _shipped():
    with open(mv.DATA_PATH, encoding='utf-8') as f:
        return json.load(f)


def test_every_shipped_change_names_a_source_and_every_photo_its_credit():
    data = _shipped()
    for source in data['sources'].values():
        assert source['name'] and source['url'].startswith('https://')
    seen = set()
    for console in data['consoles']:
        assert not seen & set(console['systems']), 'a system folder is listed twice'
        seen |= set(console['systems'])
        ids = [v['id'] for v in console['versions']]
        assert len(ids) == len(set(ids)) >= 2, console['systems']
        years = [v['year'] for v in console['versions']]
        assert years == sorted(years), console['systems']
        for v in console['versions']:
            assert v['name'] and v['model']
            assert set(v.get('features', {})) <= {key for key, _label in mv.FEATURES}
            assert v.get('size') is None or len(v['size']) == 3
            if v.get('size') or v.get('weight_kg') or v.get('watts'):
                assert v['figures'] in data['sources'], v['model']
            for change in v['outside'] + v['inside']:
                assert change['kind'] in ('new', 'changed', 'gone') and change['text']
                assert change['source'] in data['sources'], change
            assert set(v['photos']) <= {key for key, _label in mv.PHOTOS}
            for photo in v['photos'].values():
                assert photo['author'] and photo['licence']
                assert photo['page'].startswith('https://')
                assert os.path.isfile(os.path.join(HERE, 'static', mv.PHOTO_DIR, photo['file']))


V = [{'id': 'a', 'size': [300, 80, 180], 'weight_kg': 2.4, 'features': {'network': 'None'}, 'outside': ['a-out']},
     {'id': 'b', 'size': [300, 80, 180], 'features': {'network': 'Built in'}, 'outside': ['b-out']},
     {'id': 'c', 'features': {}, 'outside': ['c-out']}]


def test_a_row_marks_a_difference_only_when_both_values_are_known():
    rows = {label: (x, y, differ) for label, x, y, differ in mv.compare_rows(V[0], V[1])}
    assert rows['Size'][2] is False
    assert rows['Weight'] == (2.4, None, False)
    assert rows['Network socket'] == ('None', 'Built in', True)
    assert 'Power' not in rows                       # neither version has it


@pytest.mark.parametrize('i, j', [(0, 2), (2, 0)])
def test_changes_between_leave_out_the_older_versions_own(i, j):
    assert [c for _v, c in mv.changes_between(V, i, j, 'outside')] == ['b-out', 'c-out']


def test_an_unknown_version_falls_back():
    assert mv.position(V, 'c') == 2
    assert mv.position(V, 'nope') == 0
    assert mv.position(V, None, default=2) == 2


@pytest.fixture
def client(admin_test_client):
    import app  # noqa: F401 — builds the throwaway schema
    conn = sqlite3.connect(os.environ['RETRODB_DB_PATH'])
    conn.executemany("INSERT OR REPLACE INTO systems (id, name, folder) VALUES (?, ?, ?)",
                     [(PS2_ID, 'Sony PlayStation 2', 'ps2'), (OTHER_ID, 'No Versions', 'p876none'),
                      (PSX_ID, 'Sony PlayStation', 'psx'), (GB_ID, 'Game Boy', 'gb')])
    conn.commit()
    yield admin_test_client(user={'id': 1, 'username': 'p876', 'role': 'viewer'})[0]
    conn.execute("DELETE FROM systems WHERE id IN (?, ?, ?, ?)", (PS2_ID, OTHER_ID, PSX_ID, GB_ID))
    conn.commit()
    conn.close()


@pytest.mark.parametrize('view', ['hall', 'gallery', 'encyclopedia'])
def test_the_console_page_links_to_its_versions(client, view):
    link = f'href="/museum/{PS2_ID}/versions"'
    assert link in client.get(f'/museum/{PS2_ID}?view={view}').get_data(as_text=True)
    other = client.get(f'/museum/{OTHER_ID}?view={view}').get_data(as_text=True)
    assert '/versions"' not in other


def test_every_version_opens(client):
    for v in mv.for_system('ps2'):
        page = client.get(f"/museum/{PS2_ID}/versions?v={v['id']}")
        html = page.get_data(as_text=True)
        assert page.status_code == 200
        assert v['name'] in html and 'trademark-notice' in html
        assert html.count('aria-current="page"') >= 1
        for key in v['photos']:
            shown = client.get(f"/museum/{PS2_ID}/versions?v={v['id']}&photo={key}").get_data(as_text=True)
            assert f"versions/{v['photos'][key]['file']}\" alt=\"{v['model']}" in shown


def test_the_row_shows_any_photo_a_version_has(client):
    v = next(v for v in mv.for_system('psx') if v['photos'] and 'front' not in v['photos'])
    rail = client.get(f'/museum/{PSX_ID}/versions').get_data(as_text=True).split('museum-version-rail')[1].split('</nav>')[0]
    assert next(iter(v['photos'].values()))['file'] in rail


def test_a_light_console_is_weighed_in_grams(client):
    v = next(v for v in mv.for_system('gb') if v.get('weight_kg') == 0.125)
    assert '125 g' in client.get(f"/museum/{GB_ID}/versions?v={v['id']}").get_data(as_text=True)


def test_two_versions_compare(client):
    first, last = mv.for_system('ps2')[0], mv.for_system('ps2')[-1]
    html = client.get(f"/museum/{PS2_ID}/versions?a={first['id']}&b={last['id']}").get_data(as_text=True)
    assert 'class="differs"' in html
    assert last['outside'][0]['source']['url'] in html
    same = client.get(f"/museum/{PS2_ID}/versions?a={last['id']}&b={last['id']}").get_data(as_text=True)
    assert 'Choose two different versions.' in same and 'class="differs"' not in same


def test_a_console_without_versions_is_not_found(client):
    assert client.get(f'/museum/{OTHER_ID}/versions').status_code == 404
    assert client.get('/museum/999999991/versions').status_code == 404
