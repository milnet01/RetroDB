"""PASS-59-837: behind a trusted proxy, waitress leaves its headers for the app."""
import http.client
import threading

import pytest
from waitress import create_server
from werkzeug.middleware.proxy_fix import ProxyFix

from tests._util import read_source

FORWARDED = {'X-Forwarded-For': '192.168.1.77', 'X-Forwarded-Proto': 'https',
             'X-Forwarded-Host': 'retro.home'}


def _seen(environ, start_response):
    body = '{}|{}|{}'.format(environ['REMOTE_ADDR'], environ['wsgi.url_scheme'],
                             environ['HTTP_HOST']).encode()
    start_response('200 OK', [('Content-Length', str(len(body)))])
    return [body]


def _ask(wsgi_app, options):
    """One request with proxy headers, through a real waitress on loopback."""
    server = create_server(wsgi_app, host='127.0.0.1', port=0, **options)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        conn = http.client.HTTPConnection('127.0.0.1', server.effective_port, timeout=10)
        conn.request('GET', '/', headers=FORWARDED)
        answer = conn.getresponse().read().decode()
        conn.close()
        return answer, server.effective_port
    finally:
        server.close()
        thread.join(timeout=5)


def test_a_trusted_proxy_gives_the_visitor_its_own_address(monkeypatch):
    import app as app_module
    monkeypatch.setenv('RETRODB_TRUST_PROXY', '1')

    answer, _ = _ask(ProxyFix(_seen, x_for=1, x_proto=1, x_host=1),
                     app_module._waitress_proxy_options())

    assert answer == '192.168.1.77|https|retro.home'


@pytest.mark.parametrize('flag', [None, '0'])
def test_without_the_setting_waitress_drops_the_headers(monkeypatch, flag):
    import app as app_module
    if flag is None:
        monkeypatch.delenv('RETRODB_TRUST_PROXY', raising=False)
    else:
        monkeypatch.setenv('RETRODB_TRUST_PROXY', flag)

    # ProxyFix stays on here, so only waitress can have removed the headers.
    answer, port = _ask(ProxyFix(_seen, x_for=1, x_proto=1, x_host=1),
                        app_module._waitress_proxy_options())

    assert answer == f'127.0.0.1|http|127.0.0.1:{port}'


def test_the_server_is_started_with_those_options():
    assert '**_waitress_proxy_options()' in read_source('app.py').split('create_server(app,', 1)[1][:200]
