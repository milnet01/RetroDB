"""PASS-59-837: only a path on this site is redirected to."""
import pytest

from services.auth import hash_password
from services.database import execute

_CSRF = 'tok'

ELSEWHERE = [
    '///evil.example', '//evil.example', '////evil.example', 'http://evil.example/',
    'https:evil.example', 'javascript:alert(1)', 'evil.example', '/\\evil.example',
    '\\\\evil.example', '/\t//evil.example', '/\n/evil.example', '\t//evil.example',
    ' //evil.example', '/games\x00', '/games\x7f',
]


@pytest.fixture
def sign_in(setup_complete):
    """Sign a throwaway account in and return where it was sent."""
    import app as app_module
    uid = execute(
        "INSERT INTO users (username, display_name, password_hash, role, is_active) "
        "VALUES ('pass59837', 'x', ?, 'viewer', 1)", (hash_password('open sesame 837'),))

    def go(next_url):
        if app_module.limiter:
            app_module.limiter.reset()
        client = app_module.app.test_client()
        with client.session_transaction() as sess:
            sess['_csrf_token'] = _CSRF
        resp = client.post('/api/login', headers={'X-CSRF-Token': _CSRF}, json={
            'user_id': uid, 'password': 'open sesame 837', 'next': next_url})
        body = resp.get_json()
        assert body['success'], body
        return body['redirect']

    yield go
    execute("DELETE FROM users WHERE id = ?", (uid,))


@pytest.mark.parametrize('next_url', ELSEWHERE)
def test_sign_in_never_sends_the_browser_elsewhere(sign_in, next_url):
    assert sign_in(next_url) == '/dashboard'


@pytest.mark.parametrize('next_url', ['/games?system=snes', '/game/12', '/', '/a//b'])
def test_sign_in_keeps_a_path_on_this_site(sign_in, next_url):
    assert sign_in(next_url) == next_url


def test_an_oversized_upload_never_redirects_elsewhere(setup_complete):
    import app as app_module
    from werkzeug.exceptions import RequestEntityTooLarge
    with app_module.app.test_request_context('/x', base_url='http://localhost') as ctx:
        ctx.request.path = '//evil.example/x'
        resp = app_module.handle_request_too_large(RequestEntityTooLarge())
    assert resp.headers['Location'] == '/dashboard'
