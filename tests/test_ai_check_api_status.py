"""check_api_status asks for model info (free); it never sends a generation."""

import pytest

from scraper import scrape_ai


class _Resp:
    def __init__(self, code, body=None):
        self.status_code = code
        self._body = body or {}

    def json(self):
        return self._body


def _setup(monkeypatch, provider, resp, project_id=''):
    seen = {}
    monkeypatch.setattr(scrape_ai, '_get_active_provider', lambda: {
        'provider': provider, 'api_key': 'k', 'model': 'm1', 'project_id': project_id})

    def fake_get(url, **kw):
        seen['url'] = url
        seen['headers'] = kw.get('headers')
        return resp

    def no_post(*a, **kw):
        raise AssertionError('status check must not generate')

    monkeypatch.setattr(scrape_ai, 'http_get', fake_get)
    monkeypatch.setattr(scrape_ai, 'http_post', no_post)
    return seen


@pytest.mark.parametrize('provider,url,header', [
    ('gemini', 'https://generativelanguage.googleapis.com/v1beta/models/m1', 'x-goog-api-key'),
    ('openai', 'https://api.openai.com/v1/models/m1', 'Authorization'),
    ('claude', 'https://api.anthropic.com/v1/models/m1', 'x-api-key'),
])
def test_ok_uses_free_model_lookup(monkeypatch, provider, url, header):
    seen = _setup(monkeypatch, provider, _Resp(200))
    assert scrape_ai.check_api_status()['online'] is True
    assert seen['url'] == url
    assert header in seen['headers']


def test_gemini_project_header(monkeypatch):
    seen = _setup(monkeypatch, 'gemini', _Resp(200), project_id='p1')
    scrape_ai.check_api_status()
    assert seen['headers']['x-goog-user-project'] == 'p1'


def test_claude_sends_version(monkeypatch):
    seen = _setup(monkeypatch, 'claude', _Resp(200))
    scrape_ai.check_api_status()
    assert seen['headers']['anthropic-version'] == '2023-06-01'


@pytest.mark.parametrize('code', [401, 403])
def test_rejected_key(monkeypatch, code):
    _setup(monkeypatch, 'openai', _Resp(code))
    r = scrape_ai.check_api_status()
    assert r == {'online': False, 'reason': 'API key rejected'}


def test_model_not_found(monkeypatch):
    _setup(monkeypatch, 'claude', _Resp(404))
    r = scrape_ai.check_api_status()
    assert r['online'] is False and 'm1' in r['reason']


def test_rate_limited_keeps_provider_message(monkeypatch):
    _setup(monkeypatch, 'openai', _Resp(429, {'error': {'message': 'slow down'}}))
    assert scrape_ai.check_api_status() == {'online': False, 'reason': 'slow down'}


def test_connection_failed(monkeypatch):
    _setup(monkeypatch, 'gemini', None)
    assert scrape_ai.check_api_status()['reason'] == 'Connection failed'
