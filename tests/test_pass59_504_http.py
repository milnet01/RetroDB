"""PASS-59-504: the real http_get / http_post, with only the session and the clock faked."""
import pytest
import requests

import scraper.base_scraper as bs


class Reply:
    def __init__(self, status=200, body=b'ok', headers=None):
        self.status_code = status
        self.content = body
        self.headers = headers or {}


@pytest.fixture
def wire(monkeypatch):
    """Queue replies for the session; record each sleep instead of sleeping."""
    state = {'queue': [], 'calls': 0, 'sleeps': []}

    def pop(*_a, **_k):
        state['calls'] += 1
        item = state['queue'].pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    monkeypatch.setattr(bs._http_session, 'get', pop)
    monkeypatch.setattr(bs._http_session, 'post', pop)
    monkeypatch.setattr(bs.time, 'sleep', lambda s: state['sleeps'].append(s))
    return state


CALLS = [('http_get', {}), ('http_post', {'json_data': {'a': 1}})]


@pytest.mark.parametrize('name, extra', CALLS)
def test_a_server_error_is_retried_until_it_answers(wire, name, extra):
    wire['queue'] = [Reply(503), Reply(502), Reply(200, b'fine')]
    reply = getattr(bs, name)('http://x.test/', **extra)
    assert reply.content == b'fine'
    assert wire['calls'] == 3
    assert len(wire['sleeps']) == 2


@pytest.mark.parametrize('name, extra', CALLS)
def test_a_server_error_with_no_retries_left_is_handed_back(wire, name, extra):
    wire['queue'] = [Reply(500), Reply(500)]
    reply = getattr(bs, name)('http://x.test/', retries=1, **extra)
    assert reply.status_code == 500
    assert wire['calls'] == 2


@pytest.mark.parametrize('name, extra', CALLS)
def test_a_429_waits_as_long_as_retry_after_says(wire, name, extra):
    wire['queue'] = [Reply(429, headers={'Retry-After': '7'}), Reply(200)]
    assert getattr(bs, name)('http://x.test/', **extra).status_code == 200
    assert wire['sleeps'] == [7]


@pytest.mark.parametrize('name, extra', CALLS)
def test_a_429_wait_is_capped_at_a_minute(wire, name, extra):
    wire['queue'] = [Reply(429, headers={'Retry-After': '9999'}), Reply(200)]
    getattr(bs, name)('http://x.test/', **extra)
    assert wire['sleeps'] == [60]


@pytest.mark.parametrize('name, extra', CALLS)
def test_a_client_error_is_not_retried(wire, name, extra):
    wire['queue'] = [Reply(404)]
    assert getattr(bs, name)('http://x.test/', **extra).status_code == 404
    assert wire['calls'] == 1


@pytest.mark.parametrize('name, extra', CALLS)
def test_a_reply_over_the_size_cap_is_refused(wire, name, extra):
    wire['queue'] = [Reply(200, b'x' * 50)]
    assert getattr(bs, name)('http://x.test/', max_bytes=10, **extra) is None


@pytest.mark.parametrize('name, extra', CALLS)
def test_a_reply_inside_the_size_cap_is_returned(wire, name, extra):
    wire['queue'] = [Reply(200, b'x' * 5)]
    assert getattr(bs, name)('http://x.test/', max_bytes=10, **extra).content == b'x' * 5


@pytest.mark.parametrize('name, extra', CALLS)
def test_a_timeout_is_retried_then_gives_up_with_none(wire, name, extra):
    wire['queue'] = [requests.exceptions.Timeout('t')] * 3
    assert getattr(bs, name)('http://x.test/', **extra) is None
    assert wire['calls'] == 3
