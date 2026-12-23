"""PASS-59-788: a viewer who types an editor tool's address is refused, as on
the other editor-only pages.
"""
import pytest

VIEWER = {'id': 2, 'username': 'vd-viewer', 'role': 'viewer'}
EDITOR = {'id': 3, 'username': 'vd-editor', 'role': 'editor'}
PAGES = ('/tools/archive-scanner', '/tools/chd-converter', '/tools/chd-verify',
         '/tools/duplicate-finder', '/tools/screenshot-dedup')


@pytest.mark.parametrize('path', PAGES)
def test_a_viewer_is_refused(admin_test_client, path):
    client, _csrf = admin_test_client(user=VIEWER)
    assert client.get(path).status_code != 200


@pytest.mark.parametrize('path', PAGES)
def test_an_editor_is_let_in(admin_test_client, path):
    client, _csrf = admin_test_client(user=EDITOR)
    assert client.get(path).status_code == 200
