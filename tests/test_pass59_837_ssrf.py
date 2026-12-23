"""PASS-59-837: the host that is checked is the host that is connected to."""
import socket

import pytest

from services import ssrf

PUBLIC = '93.184.216.34'
SHARP_S_URL = 'http://fa\xdf.example/p'


@pytest.fixture
def names(monkeypatch):
    """Every name resolves to a public address; the names asked are recorded."""
    asked = []

    def resolve(host, port, *a, **k):
        asked.append(host)
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, '', (PUBLIC, port or 0))]
    monkeypatch.setattr(ssrf, '_orig_getaddrinfo', resolve)
    return asked


@pytest.mark.parametrize('url', [
    'http://127.0.0.1:631\\@public.example/',
    'http://public.example\\@127.0.0.1/',
    'http://user@public.example/',
    'http://user:pw@public.example/',
    'http://@public.example/',
    'http://public.example /',
    'http://public.example/a\tb',
    'http://public.example/a\r\nHost: x',
    'http://public.example/\x00',
    'http://public.example\xa0/',
    'http://127%2e0.0.1/',
    'http://[::1/',
    'http://public.example:99999/',
    'http://public.example:abc/',
    'http://' + 'a' * 70 + '\xe9.example/',
    'http://\N{ACCOUNT OF}.example/',
])
def test_an_odd_or_malformed_url_is_refused_not_raised(names, url):
    ok, reason, ips = ssrf.validate_outbound_url(url)

    assert (ok, ips) == (False, []), reason


@pytest.mark.parametrize('url', [
    'https://public.example/media%20one.png?softname=a+b&x=%C3%A9',
    'https://Public.Example:8443/a(1)_[2].jpg#top',
    'http://under_score.example./x',
    'http://[2606:2800:220:1:248:1893:25c8:1946]:80/',
])
def test_a_real_url_passes_unchanged(names, url):
    ok, checked, ips = ssrf.validate_outbound_url(url)

    assert (ok, checked, ips) == (True, url, [PUBLIC])


@pytest.mark.parametrize('url,host,expected', [
    (SHARP_S_URL, 'xn--fa-hia.example', 'http://xn--fa-hia.example/p'),
    # requests sends a space as %20; a scraped picture address may hold one
    (' http://public.example/a b.png ', 'public.example', 'http://public.example/a%20b.png'),
    ('https://B\xdcCHER.example:8443/b%20c?q=1', 'xn--bcher-kva.example',
     'https://xn--bcher-kva.example:8443/b%20c?q=1'),
])
def test_a_unicode_host_is_checked_and_requested_as_requests_would(names, url, host, expected):
    ok, checked, _ = ssrf.validate_outbound_url(url)

    assert (ok, checked) == (True, expected)
    assert names == [host]


def test_the_pin_holds_for_the_name_requests_looks_up(names):
    """requests turns a sharp s into xn--fa-hia, not into "ss"."""
    with ssrf.pin_host_ip('fa\xdf.example', PUBLIC):
        socket.getaddrinfo('xn--fa-hia.example', 80)

    assert names == []


def test_a_get_is_sent_to_the_converted_name(names):
    sent = []

    class Reply:
        status_code = 200

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    class Session:
        def get(self, url, **kwargs):
            sent.append(url)
            return Reply()

    with ssrf.pinned_get(Session(), SHARP_S_URL):
        pass

    assert sent == ['http://xn--fa-hia.example/p']
