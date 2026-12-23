"""Batch 73, the scrape lane: PASS-59-695, 696, 704, 737, 740, 742, 746, 747."""

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest


# --- PASS-59-695: pinned downloads have a connection pool of their own --------

@pytest.fixture
def local_server():
    """A keep-alive server that notes the client port of each request's path."""
    ports = {}

    class Handler(BaseHTTPRequestHandler):
        protocol_version = 'HTTP/1.1'

        def _reply(self, body):
            ports.setdefault(self.path, []).append(self.client_address[1])
            self.send_response(200)
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            if self.command != 'HEAD':
                self.wfile.write(body)

        def do_GET(self):
            self._reply(b'x' * 8)

        do_HEAD = do_GET

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f'http://127.0.0.1:{server.server_address[1]}', ports
    server.shutdown()
    server.server_close()


@pytest.mark.parametrize('downloader', ['download_image', '_fetch_atomic'])
def test_a_pinned_download_never_reuses_an_unpinned_connection(
        downloader, local_server, tmp_path, monkeypatch):
    from scraper import base_scraper, metadata_merger
    from services import ssrf
    base, ports = local_server
    monkeypatch.setenv('NO_PROXY', '*')
    monkeypatch.setattr(ssrf, '_ip_is_public', lambda ip: True)
    monkeypatch.setattr(base_scraper, 'downloaded_media_ok', lambda *a: True)

    assert base_scraper.http_get(f'{base}/api').content  # read, so it is pooled
    dest = str(tmp_path / 'manuals' / 'm.pdf')
    if downloader == 'download_image':
        assert base_scraper.download_image(f'{base}/media', dest)
    else:
        assert metadata_merger._fetch_atomic(f'{base}/media', dest, timeout=5)

    assert not set(ports['/media']) & set(ports['/api'])
