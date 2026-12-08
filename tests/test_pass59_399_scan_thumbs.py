"""PASS-59-399: the open box's scan strip shows small copies of the scans,
made the first time each is asked for and deleted with their scan."""
import os

import pytest
from PIL import Image


@pytest.fixture
def scans(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config, 'IMAGE_PATH', str(tmp_path))
    folder = tmp_path / 'box_scans'
    folder.mkdir()
    Image.new('RGB', (1600, 2000), 'red').save(folder / '7_manual_0_ab.webp', 'WEBP')
    return folder


def test_a_small_copy_is_made_once(scans):
    from services import box_scans
    path = box_scans.thumb_of('7_manual_0_ab.webp')
    assert path == os.path.join(str(scans), 'thumbs', '7_manual_0_ab.webp')
    with Image.open(path) as image:
        assert max(image.size) <= box_scans.THUMB_EDGE
    made = os.stat(path).st_mtime_ns
    assert box_scans.thumb_of('7_manual_0_ab.webp') == path
    assert os.stat(path).st_mtime_ns == made


@pytest.mark.parametrize('name', ['missing.webp', '../7_manual_0_ab.webp',
                                  'thumbs/7_manual_0_ab.webp', ''])
def test_no_copy_for_a_name_that_is_not_a_stored_scan(scans, name):
    from services import box_scans
    assert box_scans.thumb_of(name) is None


def test_a_linked_copy_is_not_served(scans, tmp_path):
    from services import box_scans
    (scans / 'thumbs').mkdir()
    (scans / 'thumbs' / '7_manual_0_ab.webp').symlink_to(tmp_path / 'elsewhere.webp')
    assert box_scans.thumb_of('7_manual_0_ab.webp') is None


def test_deleting_a_scan_deletes_its_copy(scans):
    from services import box_scans
    path = box_scans.thumb_of('7_manual_0_ab.webp')
    box_scans.delete_scans('{"version": 1, "mobygames": {"items": '
                           '[{"kind": "manual", "file": "7_manual_0_ab.webp"}]}}')
    assert not os.path.exists(path)
    assert not os.path.exists(scans / '7_manual_0_ab.webp')


def test_the_route_serves_the_copy(scans, admin_test_client):
    client, _csrf = admin_test_client()
    reply = client.get('/api/box-scans/7_manual_0_ab.webp/thumb')
    assert reply.status_code == 200
    assert reply.mimetype == 'image/webp'
    assert client.get('/api/box-scans/nothing.webp/thumb').status_code == 404
