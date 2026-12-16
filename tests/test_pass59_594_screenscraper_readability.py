"""PASS-59-594: ScreenScraper reads a reply one way and builds its login
parameters one way (L11-F03, F04, F30)."""
import pytest

from scraper import scrape_screenscraper as ss


class Reply:
    def __init__(self, text, status=200):
        self.text = text
        self.status_code = status
        self.headers = {}

    def json(self):
        import json
        return json.loads(self.text)


@pytest.fixture(autouse=True)
def _no_stop(monkeypatch):
    monkeypatch.setattr(ss.service_limits, 'stop', lambda *a, **k: None)
    monkeypatch.setattr(ss.service_limits, 'stopped', lambda *a, **k: False)


@pytest.mark.parametrize('text,kind', [
    ('', 'empty'),
    ('  ', 'empty'),
    ('{"response": {}}', 'json'),
    ('[1]', 'json'),
    ('Erreur : Aucun jeu trouve', 'not_found'),
    ('No game found', 'not_found'),
    ('API fermé pour les non membres', 'quota'),
    ('Maximum threads reached', 'quota'),
    ('Erreur de login : Vérifier vos identifiants développeur !', 'dev_login'),
    ('Erreur inconnue', 'error'),
    ('something else', 'other'),
])
def test_classifier_kinds(text, kind):
    assert ss._classify_reply(Reply(text)) == kind


def test_quota_reply_stops_service(monkeypatch):
    stops = []
    monkeypatch.setattr(ss.service_limits, 'stop', lambda *a, **k: stops.append(a))
    assert ss._classify_reply(Reply('quota depasse')) == ss.REPLY_QUOTA
    assert stops


def test_every_live_reader_uses_the_one_classifier(monkeypatch):
    """A quota verdict from the classifier alone ends all three live paths."""
    monkeypatch.setattr(ss, '_classify_reply', lambda r: ss.REPLY_QUOTA)
    ok = Reply('{"response": {"jeu": {"id": 1}, "jeux": [{"id": 1}]}}')
    assert ss._jeu_from_reply(ok) is None
    monkeypatch.setattr(ss, '_request_with_dev_fallback', lambda *a, **k: ok)
    assert ss.get_game_by_id(1, 'u', 'p') is None
    monkeypatch.setattr(ss, '_ss_request_with_retry', lambda *a, **k: ok)
    assert ss._search_once('x', 5, 'u', 'p', None, None) is None


def test_auth_params_order_and_routes_share_it():
    assert ss.auth_params('u', 'p', 'd', 'dp')[:2] == [('devid', 'd'), ('devpassword', 'dp')]
    assert ss.auth_params('u', 'p', 'd', None)[0][0] == 'softname'
    from routes.scraper import _screenscraper_params
    keys = {'screenscraper_username': 'u', 'screenscraper_password': 'p',
            'screenscraper_devid': 'd', 'screenscraper_devpassword': 'dp'}
    assert _screenscraper_params(keys) == ss.auth_params('u', 'p', 'd', 'dp')


def test_search_and_credential_requests_use_auth_params(monkeypatch):
    seen = []

    def fake(url, params, **k):
        seen.append(params)
        return Reply('')

    monkeypatch.setattr(ss, '_ss_request_with_retry', fake)
    monkeypatch.setattr(ss, 'http_get', lambda url, params=None, **k: seen.append(params))
    ss._search_once('x', 5, 'u', 'p', 'd', 'dp')
    ss.check_credentials('u', 'p', 'd', 'dp')
    base = ss.auth_params('u', 'p', 'd', 'dp')
    assert seen[0] == base + [('recherche', 'x'), ('systemeid', '5')]
    assert seen[1] == base


def test_localized_text_prefers_region_only_by_switch(monkeypatch):
    items = [{'region': 'jp', 'text': 'JP'}, {'region': 'us', 'text': 'US'}]
    monkeypatch.setattr(ss, 'by_region', lambda found: list(reversed(found)))
    assert ss.get_localized_text(items, prefer_region=True) == 'US'
    assert ss.get_localized_text(items) == 'JP'


MIXED = 'Erreur : Aucun jeu trouve (quota depasse)'


def test_not_found_wins_over_quota_words(monkeypatch):
    """A not-found reply that also names the quota is not-found and stops
    nothing, on every live path (the one intended change of PASS-59-594)."""
    stops = []
    monkeypatch.setattr(ss.service_limits, 'stop', lambda *a, **k: stops.append(a))
    assert ss._classify_reply(Reply(MIXED)) == ss.REPLY_NOT_FOUND
    assert ss._jeu_from_reply(Reply(MIXED)) is None
    monkeypatch.setattr(ss, '_request_with_dev_fallback', lambda *a, **k: Reply(MIXED))
    assert ss.get_game_by_id(1, 'u', 'p') is None
    assert stops == []
