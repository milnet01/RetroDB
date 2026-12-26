"""PASS-59-698: a handed address is fetched by pinned_get, one request a file."""
import re
import subprocess
from pathlib import Path

import pytest

from services import ssrf

REPO = Path(__file__).resolve().parent.parent
PNG = (b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02'
       b'\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc```\x00\x00\x00\x04\x00\x01'
       b'\xf6\x178U\x00\x00\x00\x00IEND\xaeB`\x82')


class _Reply:
    status_code = 200
    headers = {'Content-Type': 'image/png'}

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False

    def raise_for_status(self):
        pass

    def iter_content(self, chunk_size=0):
        yield PNG


@pytest.fixture
def asked(monkeypatch):
    """Every request made, as (method, url, kwargs)."""
    import requests

    from scraper import base_scraper
    calls = []

    def answer(method):
        return lambda url, **kw: calls.append((method, url, kw)) or _Reply()

    monkeypatch.setattr(ssrf, 'validate_outbound_url',
                        lambda url, **k: (True, url, ['93.184.216.34']))
    for owner in (requests, base_scraper._download_session):
        for method in ('get', 'head'):
            monkeypatch.setattr(owner, method, answer(method))
    return calls


URL = 'https://pictures.example/a.png'


def _scraper(tmp_path):
    from scraper import base_scraper
    base_scraper.download_image(URL, str(tmp_path / 'a.png'))


def _psn(tmp_path):
    from services.jobs import base
    base._fetch_psn_image(URL, str(tmp_path / 'a.png'), headers={'User-Agent': 'x'})


def _museum(_tmp_path):
    from routes import museum
    museum._download_image_bytes(URL, 10_000)


def _model(tmp_path):
    from services import image_utils
    image_utils._download_model(URL, str(tmp_path / 'a.onnx'))


@pytest.mark.parametrize('fetch', [_scraper, _psn, _museum, _model])
def test_one_download_is_one_request(fetch, tmp_path, asked):
    fetch(tmp_path)
    assert [(method, url) for method, url, _kw in asked] == [('get', URL)]
    assert asked[0][2]['allow_redirects'] is False


def test_the_browser_name_is_still_sent(tmp_path, asked):
    _museum(tmp_path)
    assert 'Mozilla' in asked[0][2]['headers']['User-Agent']


def test_nothing_probes_with_head_outside_the_core_downloader():
    files = subprocess.run(['git', 'ls-files', 'scraper/*.py', 'services/*.py', 'routes/*.py'],
                           cwd=REPO, check=True, capture_output=True, text=True).stdout.split()
    probes = [f for f in files if re.search(r'(requests|session)\.head\(', (REPO / f).read_text(encoding='utf-8'))]
    assert probes == ['services/player_cores.py']
