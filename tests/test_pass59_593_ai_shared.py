"""One copy of the AI plumbing, public names for what other modules import (PASS-59-593).

Pins: no other module imports an underscored name from scraper.scrape_ai, the
museum reply parser is the shared `json_object`, the three provider callers
share one reply check, and every provider in PROVIDERS is wired everywhere a
provider name is looked up.
"""

import ast
import inspect
import logging
import pathlib

import pytest

from scraper import scrape_ai

ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_public_names_exist():
    for name in ('get_active_provider', 'call_gemini', 'call_openai', 'call_claude',
                 'json_object'):
        assert callable(getattr(scrape_ai, name)), name
    for old in ('_get_active_provider', '_call_gemini', '_call_openai', '_call_claude',
                '_json_object'):
        assert not hasattr(scrape_ai, old), old


def test_no_module_imports_a_private_name_from_scrape_ai():
    offenders = []
    for path in ROOT.rglob('*.py'):
        rel = path.relative_to(ROOT)
        if rel.parts[0] in ('tests', 'venv', '.venv', 'node_modules', '.git') or \
                rel == pathlib.Path('scraper/scrape_ai.py'):
            continue
        try:
            tree = ast.parse(path.read_text(encoding='utf-8'))
        except (SyntaxError, UnicodeDecodeError):
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module == 'scraper.scrape_ai':
                offenders += [f'{rel}: {a.name}' for a in node.names if a.name.startswith('_')]
    assert offenders == []


def test_museum_reply_parser_is_the_shared_extractor():
    from services.jobs import museum
    assert 'json_object' in inspect.getsource(museum._parse_museum_response)
    reply = 'Here you go {not json} then {"history": "h", "facts": {"rival": "x"}} done'
    assert museum._parse_museum_response(reply)['history'] == 'h'
    assert museum._parse_museum_response('no json here') == {}


class _Reply:
    def __init__(self, status, body):
        self.status_code = status
        self._body = body

    def json(self):
        return self._body

    @property
    def text(self):
        return str(self._body)

    content = b'{}'


def test_reply_data_gives_the_body_or_none(caplog):
    assert hasattr(scrape_ai, '_reply_data')
    with caplog.at_level(logging.ERROR):
        assert scrape_ai._reply_data(None, 'Zed') is None
        assert scrape_ai._reply_data(_Reply(500, {}), 'Zed') is None
    assert 'Zed API error: No response' in caplog.text
    assert 'Zed API error: 500' in caplog.text
    assert scrape_ai._reply_data(_Reply(200, {'a': 1}), 'Zed') == {'a': 1}


@pytest.mark.parametrize('provider', sorted(scrape_ai.PROVIDERS))
def test_every_provider_is_wired_everywhere(provider):
    from routes import scraper as scraper_routes
    fn, _kw = scrape_ai.provider_call({'provider': provider, 'project_id': ''})
    assert fn is getattr(scrape_ai, f'call_{provider}')
    assert scrape_ai.provider_auth_headers(provider, 'k') is not None
    assert scrape_ai.PROVIDERS[provider]['info_url'].format(model='m')
    assert scraper_routes._ai_test_request(provider, 'm', 'p') is not None
    assert provider in scraper_routes._AI_LIMIT_HEADERS


@pytest.mark.parametrize('provider', sorted(scrape_ai.PROVIDERS))
def test_setting_names_follow_the_provider_name(provider):
    from services.scraper_settings_validators import _ALLOWED_API_KEY_FIELDS
    assert f'ai_{provider}_api_key' in _ALLOWED_API_KEY_FIELDS
    assert f'ai_{provider}_model' in _ALLOWED_API_KEY_FIELDS


def test_museum_reply_as_a_one_object_list_still_reads():
    """A museum reply that is a list holding the object reads as that object,
    as it did before the shared extractor (cold review, Batch 50)."""
    from services.jobs import museum
    assert museum._parse_museum_response('[{"history": "h"}]') == {'history': 'h'}
    assert museum._parse_museum_response('```json\n[{"history": "h"}]\n```') == {'history': 'h'}
    assert museum._parse_museum_response('[1, 2]') == {}
