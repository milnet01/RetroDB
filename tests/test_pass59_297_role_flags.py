"""PASS-59-297: base.html tells page scripts whether the user is an editor.

toast-controller.js polls /api/ai-fill-bulk/status (editor_required) only
when window.IS_EDITOR is true, so a viewer's pages stop logging 403s.
The flag must let through exactly the roles editor_required does.
"""
import pytest


ROLES = ['viewer', 'player', 'editor', 'admin']

# One route behind each guard the flags stand for.
EDITOR_GUARDED = '/api/ai-fill-bulk/status'   # @editor_required
ADMIN_GUARDED = '/api/users'                  # @admin_required


def _js_bool(allowed):
    return 'true' if allowed else 'false'


@pytest.mark.parametrize('role', ROLES)
def test_role_flags_match_the_route_guards(admin_test_client, role):
    """Ask the guards themselves: the flag must be true exactly when the
    guarded route lets that role in (anything but its 403), so the page flag
    and the guard cannot drift apart."""
    client, _csrf = admin_test_client(
        user={'id': 1, 'username': f'{role}-stub', 'role': role})
    editor_in = client.get(EDITOR_GUARDED).status_code != 403
    admin_in = client.get(ADMIN_GUARDED).status_code != 403
    html = client.get('/help').get_data(as_text=True)
    assert f'window.IS_EDITOR = {_js_bool(editor_in)};' in html
    assert f'window.IS_ADMIN = {_js_bool(admin_in)};' in html


def test_the_guards_really_tell_roles_apart(admin_test_client):
    """Control: the routes above refuse a viewer and admit an admin, so the
    comparison above is not between two constants."""
    viewer, _ = admin_test_client(user={'id': 1, 'username': 'v', 'role': 'viewer'})
    assert viewer.get(EDITOR_GUARDED).status_code == 403
    assert viewer.get(ADMIN_GUARDED).status_code == 403
    admin, _ = admin_test_client()
    assert admin.get(EDITOR_GUARDED).status_code == 200
    assert admin.get(ADMIN_GUARDED).status_code == 200
