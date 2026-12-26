"""ROM Tools shows each role only the buttons and tabs its routes allow (PASS-59-777).

The route decorators decide who may act. The pages must show a control only
to those roles; the denial tests below tie the two together: a role a route
refuses is a role whose page does not show the control.
"""
import pytest

VIEWER = {'id': 2, 'username': 'vd-viewer', 'role': 'viewer'}
EDITOR = {'id': 3, 'username': 'vd-editor', 'role': 'editor'}

# Endpoints of the tabs whose scan route is editor_required.
EDITOR_TABS = (
    'tools.archive_scanner', 'tools.chd_converter', 'tools.chd_verify',
    'tools.duplicate_finder', 'tools.screenshot_dedup',
    'maintenance.ss_region_repair_page',
)
# Routes behind those tabs, all editor_required.
EDITOR_ROUTES = [
    '/api/rom-tools/archive-scanner/scan',
    '/api/rom-tools/chd-converter/scan',
    '/api/rom-tools/chd-verify/scan',
    '/api/rom-tools/duplicate-finder/scan',
    '/api/rom-tools/screenshot-dedup/scan',
    '/api/maintenance/ss-region-repair/start',
    '/api/reports/organize-multidisc',
]
# Routes behind the admin-only buttons.
ADMIN_ROUTES = [
    '/api/rom-tools/archive-scanner/remove-files',
    '/api/rom-tools/archive-scanner/clean',
    '/api/rom-tools/archive-scanner/create-m3u',
    '/api/rom-tools/archive-scanner/batch-create-m3u',
]


def _page(admin_test_client, path, user):
    client, _csrf = admin_test_client(user=user) if user else admin_test_client()
    resp = client.get(path)
    assert resp.status_code == 200, path
    return resp.get_data(as_text=True)


def _tab_hrefs(html):
    import re
    nav = html[html.index('class="tool-tabs"'):]
    return set(re.findall(r'<a href="([^"]+)" class="tool-tab', nav[:nav.index('</nav>')]))


def test_viewer_tab_row_has_only_read_only_pages(admin_test_client):
    import app as app_module
    html = _page(admin_test_client, '/tools/multi-disc-organizer', VIEWER)
    hrefs = _tab_hrefs(html)
    with app_module.app.test_request_context():
        gated = {app_module.app.url_for(ep) for ep in
                 (*EDITOR_TABS, 'tools.rom_tools_settings')}
        shown = {app_module.app.url_for(ep) for ep in (
            'tools.multi_disc_organizer', 'reports.reports')}
    assert not (hrefs & gated)
    assert shown <= hrefs


def test_editor_tab_row_has_the_editor_tools(admin_test_client):
    import app as app_module
    hrefs = _tab_hrefs(_page(admin_test_client, '/tools/settings', EDITOR))
    with app_module.app.test_request_context():
        gated = {app_module.app.url_for(ep) for ep in EDITOR_TABS}
    assert gated <= hrefs


@pytest.mark.parametrize('path', EDITOR_ROUTES)
def test_viewer_is_refused_by_every_route_behind_an_editor_tab(admin_test_client, path):
    client, csrf = admin_test_client(user=VIEWER)
    resp = client.post(path, json={}, headers={'X-CSRF-Token': csrf})
    assert resp.status_code == 403, path


@pytest.mark.parametrize('path', ADMIN_ROUTES)
def test_editor_is_refused_by_every_admin_only_route(admin_test_client, path):
    client, csrf = admin_test_client(user=EDITOR)
    resp = client.post(path, json={}, headers={'X-CSRF-Token': csrf})
    assert resp.status_code == 403, path


def test_organize_buttons_only_for_editors(admin_test_client):
    viewer = _page(admin_test_client, '/tools/multi-disc-organizer', VIEWER)
    editor = _page(admin_test_client, '/tools/multi-disc-organizer', EDITOR)
    assert 'id="organizeAllBtn"' not in viewer
    assert 'const CAN_ORGANIZE = false' in viewer
    assert 'id="organizeAllBtn"' in editor
    assert 'const CAN_ORGANIZE = true' in editor


def test_batch_buttons_only_for_admins(admin_test_client):
    editor = _page(admin_test_client, '/tools/archive-scanner', EDITOR)
    admin = _page(admin_test_client, '/tools/archive-scanner', None)
    for button in ('batchRemoveBtn', 'batchM3uBtn'):
        assert f'id="{button}"' not in editor
        assert f'id="{button}"' in admin
    assert 'const IS_ADMIN_USER = false' in editor
    assert 'const IS_ADMIN_USER = true' in admin


def test_settings_save_only_for_admins(admin_test_client):
    editor = _page(admin_test_client, '/tools/settings', EDITOR)
    admin = _page(admin_test_client, '/tools/settings', None)
    assert 'id="settingsForm"' in editor
    assert 'Save Settings' not in editor
    assert 'data-on-click="resetDefaults"' not in editor
    assert 'Save Settings' in admin


@pytest.mark.parametrize('path,marker', [
    ('/tools/chd-converter', 'id="convertBtn"'),
    ('/tools/chd-verify', 'id="verifyBtn"'),
    ('/tools/duplicate-finder', 'data-on-click="deleteUnselected"'),
    ('/tools/screenshot-dedup', 'data-on-click="deleteUnselected"'),
])
def test_admin_only_action_buttons_hidden_from_editors(admin_test_client, path, marker):
    editor = _page(admin_test_client, path, EDITOR)
    admin = _page(admin_test_client, path, None)
    assert marker not in editor
    assert marker in admin
