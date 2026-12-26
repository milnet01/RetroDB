"""PASS-59-341: an editor's own pictures of the inside of the box."""
import io
import json

import pytest
from PIL import Image

from services import box_scans
from services.database import execute, query
from tests.test_box_auto import _picture, images, make_game  # noqa: F401


def _png(w=400, h=600, colour=(20, 90, 200)):
    buf = io.BytesIO()
    Image.new('RGB', (w, h), colour).save(buf, 'PNG')
    return buf.getvalue()


def _value(gid):
    return query("SELECT box_scans FROM games WHERE id = ?", (gid,), one=True)['box_scans']


def _shown(gid):
    return [(s['kind'], s['url'].split('/')[-1]) for s in box_scans.scans_for({'box_scans': _value(gid)})]


@pytest.fixture
def scraped(make_game, images):  # noqa: F811
    """A game with two scraped inside covers and a manual."""
    items = [{'kind': kind, 'caption': None, 'width': 40, 'height': 60,
              'file': _picture(images / 'box_scans' / f's{n}.webp', 40, 60)}
             for n, kind in enumerate(('inside', 'inside', 'manual'))]
    return make_game(scans={'version': 1, 'mobygames': {'items': items}})


def test_an_own_picture_shows_instead_of_the_scraped_ones_until_removed(scraped, images):  # noqa: F811
    box_scans.set_own(scraped, 'inside', _png())
    (kind, own), manual = _shown(scraped)
    assert kind == 'inside' and own.startswith(f'{scraped}_inside_') and manual == ('manual', 's2.webp')
    box_scans.set_own(scraped, 'inside')
    assert not (images / 'box_scans' / own).exists()
    assert _shown(scraped) == [('inside', 's0.webp'), ('inside', 's1.webp'), ('manual', 's2.webp')]


def test_a_second_picture_of_a_kind_replaces_the_first(make_game, images):  # noqa: F811
    gid = make_game()
    box_scans.set_own(gid, 'manual', _png())
    first = _shown(gid)[0][1]
    box_scans.set_own(gid, 'inside', _png())
    box_scans.set_own(gid, 'manual', _png())
    assert not (images / 'box_scans' / first).exists()
    assert sorted(k for k, _n in _shown(gid)) == ['inside', 'manual']
    box_scans.set_own(gid, 'manual')
    box_scans.set_own(gid, 'inside')
    assert _value(gid) is None


def test_a_full_rescrape_keeps_the_own_picture(scraped):
    box_scans.set_own(scraped, 'inside', _png())
    old = _value(scraped)
    new = box_scans.merged(old, json.dumps({'version': 1, 'mobygames': {'items': []}}))
    execute("UPDATE games SET box_scans = ? WHERE id = ?", (new, scraped))
    box_scans.drop_replaced(old, new)
    assert [k for k, _n in _shown(scraped)] == ['inside']


def test_a_sideways_phone_photo_is_turned_upright_and_made_smaller(make_game, images):  # noqa: F811
    gid = make_game()
    buf = io.BytesIO()
    exif = Image.Exif()
    exif[0x0112] = 6
    Image.new('RGB', (5000, 2500)).save(buf, 'JPEG', exif=exif)
    box_scans.set_own(gid, 'inside', buf.getvalue())
    with Image.open(images / 'box_scans' / _shown(gid)[0][1]) as im:
        assert im.size == (2048, 4096)


def _send(client, csrf, gid, kind, raw):
    return client.post(f'/api/games/{gid}/box-scans/{kind}', headers={'X-CSRF-Token': csrf},
                       data={'file': (io.BytesIO(raw), 'a.png')}, content_type='multipart/form-data')


def test_route_adds_and_removes(make_game, images, admin_test_client):  # noqa: F811
    gid = make_game()
    client, csrf = admin_test_client()
    data = _send(client, csrf, gid, 'media', _png()).get_json()['data']
    assert data['own_kinds'] == ['media'] and data['box_scans'][0]['kind'] == 'media'
    gone = client.delete(f'/api/games/{gid}/box-scans/media', headers={'X-CSRF-Token': csrf})
    assert gone.get_json()['data'] == {'box_scans': [], 'own_kinds': []}


def test_route_refuses_what_it_should(make_game, images, admin_test_client):  # noqa: F811
    gid = make_game()
    client, csrf = admin_test_client()
    assert _send(client, csrf, gid, 'media', b'not a picture').status_code == 400
    assert _send(client, csrf, gid, 'media', b'x' * (10 * 1024 * 1024 + 1)).status_code == 400
    assert _send(client, csrf, gid, 'front', _png()).status_code == 404
    assert _send(client, csrf, 99999999, 'media', _png()).status_code == 404
    viewer, csrf = admin_test_client(user={'id': 2, 'username': 'viewer-stub', 'role': 'viewer'})
    assert _send(viewer, csrf, gid, 'media', _png()).status_code == 403
    assert _value(gid) is None and not list((images / 'box_scans').glob('*.webp'))
