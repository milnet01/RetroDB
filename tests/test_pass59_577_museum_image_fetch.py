"""The museum image fetch keeps its behaviour while it is split (PASS-59-577).

Pins _fetch_and_process_image over fake search results and replies: which
candidate is taken, what each refusal skips, and how the result is saved.
"""
import io
import os

from PIL import Image

import routes.museum as museum
from services import ssrf


def _png(size):
    img = Image.frombytes('RGB', (size, size), os.urandom(size * size * 3))
    out = io.BytesIO()
    img.save(out, 'PNG')
    return out.getvalue()


class _Reply:
    def __init__(self, body=b'', status=200, content_type='image/png', length=None):
        self.status_code = status
        self.headers = {'Content-Type': content_type}
        if length is not None:
            self.headers['Content-Length'] = str(length)
        self._body = body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def iter_content(self, chunk_size=0):
        for i in range(0, len(self._body), 4096):
            yield self._body[i:i + 4096]


def _setup(monkeypatch, replies, urls=None, cut=b'CUT'):
    saved = []
    asked = []
    urls = urls if urls is not None else list(replies)
    monkeypatch.setattr(museum, '_build_controller_search_queries', lambda *a: ['q1', 'q2'])

    def search(query):
        asked.append(query)
        return urls if query == 'q2' else []

    monkeypatch.setattr(museum, '_bing_image_search', search)
    monkeypatch.setattr(ssrf, 'validate_outbound_url',
                        lambda u, **k: (False, 'private', None) if 'private' in u else (True, u, ['93.184.216.34']))
    monkeypatch.setattr(museum.requests, 'get', lambda url, **kw: replies[url])
    monkeypatch.setattr(museum, '_remove_background', lambda data, key=None: cut)
    monkeypatch.setattr(museum, '_persist_controller_image',
                        lambda cid, data, filename=None, cut_out=False:
                        saved.append((cid, data, filename, cut_out)) or 'saved.webp')
    return saved, asked


def _run():
    return museum._fetch_and_process_image(7, 'Pad', 'Maker', 'System', None, filename='f')


def test_the_first_usable_candidate_is_saved_cut_out(monkeypatch):
    good = _png(300)
    replies = {
        'https://private.example/a.png': _Reply(good),
        'https://e.example/notfound.png': _Reply(good, status=404),
        'https://e.example/page.html': _Reply(good, content_type='text/html'),
        'https://e.example/declared.png': _Reply(good, length=10**9),
        'https://e.example/tiny.png': _Reply(b'x' * 100),
        'https://e.example/small.png': _Reply(_png(100)),
        'https://e.example/notanimage.png': _Reply(b'x' * 6000),
        'https://e.example/good.png': _Reply(good),
        'https://e.example/second.png': _Reply(_png(250)),
    }
    saved, asked = _setup(monkeypatch, replies)
    assert _run() == 'saved.webp'
    assert asked == ['q1', 'q2']
    assert saved == [(7, b'CUT', 'f', True)]


def test_a_streamed_body_over_the_budget_is_skipped(monkeypatch):
    import config
    monkeypatch.setattr(config, 'MAX_MEDIA_DOWNLOAD_BYTES', 8000, raising=False)
    big = _png(300)
    assert len(big) > 8000
    saved, _asked = _setup(monkeypatch, {'https://e.example/big.png': _Reply(big)})
    assert _run() is None
    assert saved == []


def test_a_failed_removal_saves_the_original(monkeypatch):
    good = _png(300)
    saved, _asked = _setup(monkeypatch, {'https://e.example/good.png': _Reply(good)}, cut=None)
    assert _run() == 'saved.webp'
    assert saved == [(7, good, 'f', False)]


def test_no_results_and_no_download_return_none(monkeypatch):
    saved, _asked = _setup(monkeypatch, {}, urls=[])
    assert _run() is None
    saved, _asked = _setup(monkeypatch, {'https://e.example/n.png': _Reply(b'', status=500)})
    assert _run() is None
    assert saved == []


def test_a_request_error_skips_to_the_next_candidate(monkeypatch):
    good = _png(300)
    saved, _asked = _setup(monkeypatch, {'https://e.example/good.png': _Reply(good)},
                           urls=['https://e.example/boom.png', 'https://e.example/good.png'])
    real_get = museum.requests.get

    def get(url, **kw):
        if 'boom' in url:
            raise OSError('down')
        return real_get(url, **kw)

    monkeypatch.setattr(museum.requests, 'get', get)
    assert _run() == 'saved.webp'
    assert saved[0][1] == b'CUT'
