"""One copy of the AI provider facts and the scraper probe helpers (PASS-59-575).

Pins: the provider-to-call lookup, the Gemini key test sending its key in a
header (not the address), the rate-limit header reading, the shared API-key
defaults, and the way a probe turns an error reply into a reason.
"""

import io
import json
import urllib.error

import pytest

from scraper import scrape_ai


# ---- provider_call: the provider-to-function table, written once ----------

@pytest.mark.parametrize('provider,fn_name', [
    ('gemini', '_call_gemini'), ('openai', '_call_openai'), ('claude', '_call_claude')])
def test_provider_call_picks_the_function(provider, fn_name):
    fn, kwargs = scrape_ai.provider_call({'provider': provider, 'project_id': ''})
    assert fn is getattr(scrape_ai, fn_name)
    assert kwargs == {}


def test_provider_call_passes_the_gemini_project_only():
    _fn, kwargs = scrape_ai.provider_call({'provider': 'gemini', 'project_id': 'p1'})
    assert kwargs == {'project_id': 'p1'}
    _fn, kwargs = scrape_ai.provider_call({'provider': 'openai', 'project_id': 'p1'})
    assert kwargs == {}


def test_provider_call_unknown_provider_has_no_function():
    assert scrape_ai.provider_call({'provider': 'nope'}) == (None, {})


# ---- the AI key test: key in a header, one rate-limit reader ---------------

class _Reply:
    status_code = 200

    def __init__(self, headers=None):
        self.headers = headers or {}


def _probe(admin_test_client, monkeypatch, cfg, headers=None):
    import routes.scraper as rs
    sent = {}

    def fake_post(url, json=None, headers=None, timeout=None):
        sent.update(url=url, headers=headers or {})
        return _Reply(sent_headers)

    sent_headers = headers
    monkeypatch.setattr(scrape_ai, '_get_active_provider', lambda: cfg)
    monkeypatch.setattr(rs.requests, 'post', fake_post)
    client, _csrf = admin_test_client()
    body = client.get('/api/scraper-allowance/ai').get_json()
    return body, sent


def test_gemini_key_test_keeps_the_key_out_of_the_address(
        admin_test_client, setup_complete, monkeypatch):
    cfg = {'provider': 'gemini', 'api_key': 'SECRETKEY', 'model': 'gemini-2.5-flash',
           'project_id': 'proj'}
    _body, sent = _probe(admin_test_client, monkeypatch, cfg)
    assert 'SECRETKEY' not in sent['url'] and 'key=' not in sent['url']
    assert sent['headers']['x-goog-api-key'] == 'SECRETKEY'
    assert sent['headers']['x-goog-user-project'] == 'proj'


def test_claude_limits_read_from_headers(admin_test_client, setup_complete, monkeypatch):
    cfg = {'provider': 'claude', 'api_key': 'k', 'model': 'claude-haiku-5-5', 'project_id': ''}
    hdrs = {
        'anthropic-ratelimit-requests-limit': '50',
        'anthropic-ratelimit-requests-remaining': '49',
        'anthropic-ratelimit-requests-reset': '2026-01-01T00:00:00Z',
        'anthropic-ratelimit-tokens-limit': '1000',
        'anthropic-ratelimit-tokens-remaining': '900',
        'anthropic-ratelimit-tokens-reset': '2026-01-01T00:01:00Z',
        'anthropic-ratelimit-input-tokens-limit': '800',
        'anthropic-ratelimit-input-tokens-remaining': '700',
    }
    body, _sent = _probe(admin_test_client, monkeypatch, cfg, hdrs)
    assert body['requests_limit'] == 50 and body['requests_remaining'] == 49
    assert body['requests_reset'] == '2026-01-01T00:00:00Z'
    assert body['tokens_limit'] == 1000 and body['tokens_remaining'] == 900
    assert body['tokens_reset'] == '2026-01-01T00:01:00Z'
    assert body['input_tokens_limit'] == 800 and body['input_tokens_remaining'] == 700


def test_openai_limits_read_from_headers(admin_test_client, setup_complete, monkeypatch):
    cfg = {'provider': 'openai', 'api_key': 'k', 'model': 'gpt-4o-mini', 'project_id': ''}
    hdrs = {
        'x-ratelimit-limit-requests': '500', 'x-ratelimit-remaining-requests': '499',
        'x-ratelimit-reset-requests': '1s', 'x-ratelimit-limit-tokens': '9',
        'x-ratelimit-remaining-tokens': '8', 'x-ratelimit-reset-tokens': '2s',
    }
    body, _sent = _probe(admin_test_client, monkeypatch, cfg, hdrs)
    assert (body['requests_limit'], body['requests_remaining'], body['requests_reset']) == (500, 499, '1s')
    assert (body['tokens_limit'], body['tokens_remaining'], body['tokens_reset']) == (9, 8, '2s')
    assert 'input_tokens_limit' not in body


def test_gemini_limits_fall_back_to_the_free_tier_figures(
        admin_test_client, setup_complete, monkeypatch):
    cfg = {'provider': 'gemini', 'api_key': 'k', 'model': 'gemini-2.5-flash', 'project_id': ''}
    body, _sent = _probe(admin_test_client, monkeypatch, cfg)
    assert 'requests_limit' not in body
    assert (body['static_rpm'], body['static_rpd']) == (15, 1500)
    cfg['model'] = 'gemini-2.5-pro'
    body, _sent = _probe(admin_test_client, monkeypatch, cfg)
    assert (body['static_rpm'], body['static_rpd']) == (2, 50)
    body, _sent = _probe(admin_test_client, monkeypatch, cfg,
                         {'x-ratelimit-limit': '7', 'x-ratelimit-remaining': '6'})
    assert body['requests_limit'] == 7 and body['requests_remaining'] == 6
    assert 'static_rpm' not in body


# ---- the API-key defaults, written once -----------------------------------

def test_settings_page_uses_the_shared_key_defaults():
    import inspect
    import routes.scraper as rs
    import routes.settings as st
    assert 'tgdb_public' in rs.api_key_defaults()
    assert 'ai_gemini_project_id' in rs.api_key_defaults()
    assert 'api_key_defaults()' in inspect.getsource(st)
    assert 'THEGAMESDB_API_KEY' not in inspect.getsource(st)


# ---- a probe's reason for an error reply -----------------------------------

def _http_error(code, body=b''):
    return urllib.error.HTTPError('http://x', code, 'm', {}, io.BytesIO(body))


def _check(admin_test_client, monkeypatch, scraper, keys, error):
    import routes.scraper as rs
    monkeypatch.setattr(rs, 'get_saved_api_keys', lambda: keys)

    def boom(*_a, **_k):
        raise error

    monkeypatch.setattr(rs.urllib.request, 'urlopen', boom)
    client, _csrf = admin_test_client()
    return client.get(f'/api/check-scraper/{scraper}?force=1').get_json()


@pytest.mark.parametrize('scraper,keys,code,body,reason', [
    ('tgdb', {'tgdb': 'k'}, 401, b'', 'Invalid API key'),
    ('tgdb', {'tgdb': 'k'}, 500, b'{"status": "down"}', 'down'),
    ('tgdb', {'tgdb': 'k'}, 500, json.dumps({'message': 'm', 'error': 'e'}).encode(), 'm'),
    ('tgdb', {'tgdb': 'k'}, 500, b'nope', 'HTTP 500'),
    ('tgdb', {'tgdb': 'k'}, 403, b'', 'Private key: monthly limit reached or invalid'),
    ('igdb', {'igdb_client_id': 'a', 'igdb_client_secret': 'b'}, 401, b'',
     'Invalid client ID or secret'),
    ('igdb', {'igdb_client_id': 'a', 'igdb_client_secret': 'b'}, 403, b'', 'Access forbidden'),
    ('igdb', {'igdb_client_id': 'a', 'igdb_client_secret': 'b'}, 400, b'{"message": "bad"}', 'bad'),
    ('igdb', {'igdb_client_id': 'a', 'igdb_client_secret': 'b'}, 400, b'{"status": "x"}', 'HTTP 400'),
    ('rawg', {'rawg': 'k'}, 429, b'', 'Rate limit exceeded'),
    ('rawg', {'rawg': 'k'}, 401, b'', 'Invalid API key'),
    ('rawg', {'rawg': 'k'}, 403, b'', 'Access forbidden'),
    ('rawg', {'rawg': 'k'}, 400, b'{"detail": "d"}', 'd'),
    ('rawg', {'rawg': 'k'}, 400, b'{"error": "e", "detail": "d"}', 'e'),
    ('rawg', {'rawg': 'k'}, 418, b'', 'HTTP 418'),
])
def test_probe_reason_from_an_error_reply(admin_test_client, setup_complete, monkeypatch,
                                          scraper, keys, code, body, reason):
    out = _check(admin_test_client, monkeypatch, scraper, keys, _http_error(code, body))
    assert out['online'] is False
    assert out['reason'] == reason
