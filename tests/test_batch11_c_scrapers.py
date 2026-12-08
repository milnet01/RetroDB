"""Batch 11, group C: per-source scrapers and pacing (PASS-59-408/410/411)."""
import io
import logging

import pytest

from scraper import base_scraper, scrape_ai, scrape_screenscraper as ss
from scraper import scrape_thegamesdb as tgdb
from scraper import service_limits
from tests.test_pass59_368_scrape_keeps_data import _Reply, _fake_network


@pytest.fixture(autouse=True)
def _fresh_limits():
    service_limits.clear()
    yield
    service_limits.clear()


class _Text:
    """A reply holding plain text, as ScreenScraper sends its refusals."""
    def __init__(self, text, status=200):
        self.text = text
        self.status_code = status
        self.headers = {}

    def json(self):
        raise ValueError('not json')

    def close(self):
        pass


def _png(color):
    from PIL import Image
    buf = io.BytesIO()
    Image.new('RGB', (8, 8), color).save(buf, 'PNG')
    return buf.getvalue()


# --- L11-C03 / A09b#3: a worded quota reply stops file and id lookups ---------

def test_a_worded_quota_reply_to_an_id_lookup_stops_screenscraper(monkeypatch):
    monkeypatch.setattr(ss, '_request_with_dev_fallback',
                        lambda *a, **k: _Text('Votre quota de requetes est depasse'))
    assert ss.get_game_by_id(1, 'u', 'p') is None
    assert service_limits.stopped(service_limits.SCREENSCRAPER)


def test_a_worded_quota_reply_to_a_file_lookup_stops_screenscraper():
    assert ss._jeu_from_reply(_Text('API closed: maximum reached')) is None
    assert service_limits.stopped(service_limits.SCREENSCRAPER)


def test_a_plain_non_quota_reply_does_not_stop_screenscraper():
    assert ss._jeu_from_reply(_Text('Erreur : jeu non trouve')) is None
    assert not service_limits.stopped(service_limits.SCREENSCRAPER)


# --- A09b#10: an error body is read a chunk at a time -------------------------

def test_an_error_body_is_read_one_bounded_chunk():
    class Big:
        closed = False
        text = 'never read whole'

        def iter_content(self, chunk_size=1):
            yield b'x' * chunk_size
            raise AssertionError('read past the first chunk')

        def close(self):
            self.closed = True

    reply = Big()
    assert ss._body_start(reply) == 'x' * 200
    assert reply.closed


# --- PF03a#9: a refused developer login is remembered -------------------------

def test_refused_developer_login_is_not_sent_again_until_keys_are_saved(monkeypatch):
    sent = []

    def fake(url, params, timeout=60, retries=2):
        sent.append(any(k == 'devid' for k, _ in params))
        if sent[-1]:
            return _Text('Erreur : identifiants développeur incorrects')
        return _Text('Erreur : aucun jeu trouve')

    monkeypatch.setattr(ss, '_ss_request_with_retry', fake)
    ss._search_once('Contra', 1, 'u', 'p', 'dev', 'devpw')
    assert sent == [True, False]
    sent.clear()
    ss._search_once('Contra', 1, 'u', 'p', 'dev', 'devpw')
    assert sent == [False]            # no refused call first
    service_limits.clear_stops()      # what saving the keys does
    sent.clear()
    ss._search_once('Contra', 1, 'u', 'p', 'dev', 'devpw')
    assert sent == [True, False]


def test_remembered_notes_expire(monkeypatch):
    service_limits.remember('x', 60)
    assert service_limits.remembered('x')
    now = service_limits.time.time()
    monkeypatch.setattr(service_limits.time, 'time', lambda: now + 61)
    assert not service_limits.remembered('x')


# --- L12-C04 / A09b#8: an HTTP error is not "no keys available" ---------------

def test_a_tgdb_http_error_is_logged_as_the_status(monkeypatch, caplog):
    class Err:
        status_code = 500
        def __bool__(self):
            return False   # a requests.Response is false for 4xx and 5xx
    monkeypatch.setattr(tgdb, '_tgdb_request', lambda *a, **k: Err())
    with caplog.at_level(logging.WARNING):
        assert tgdb._search_platform('Contra', 'NES', 7, 5) == []
    assert 'returned status 500' in caplog.text
    assert 'no keys available' not in caplog.text


# --- A09b#9: a bad allowance reply is logged, not swallowed -------------------

def test_a_bad_tgdb_allowance_reply_is_logged(monkeypatch, caplog):
    class Reply:
        status_code = 200
        def json(self):
            return {'remaining_monthly_allowance': 'many'}
    monkeypatch.setattr(tgdb, 'http_get', lambda *a, **k: Reply())
    monkeypatch.setattr(tgdb, 'get_api_keys', lambda: ('k', ''))
    with caplog.at_level(logging.WARNING):
        response = tgdb._tgdb_request('https://example.com/x')
    assert response is not None
    assert 'allowance reply unreadable' in caplog.text


# --- A08#4 / L10-C02: Full Re-scrape replaces a stored picture ----------------

def test_overwrite_replaces_a_stored_picture_and_default_keeps_it(tmp_path, monkeypatch):
    dest = tmp_path / 'boxart' / '1_tgdb.png'
    dest.parent.mkdir()
    old = _png((255, 0, 0))
    dest.write_bytes(old)
    _fake_network(monkeypatch, _png((0, 0, 255)))
    assert base_scraper.download_image('https://example.com/x.png', str(dest)) is True
    assert dest.read_bytes() == old
    assert base_scraper.download_image('https://example.com/x.png', str(dest), overwrite=True) is True
    assert dest.read_bytes() != old


def test_overwrite_with_a_bad_reply_keeps_the_old_picture(tmp_path, monkeypatch):
    dest = tmp_path / 'boxart' / '1_tgdb.png'
    dest.parent.mkdir()
    old = _png((255, 0, 0))
    dest.write_bytes(old)
    _fake_network(monkeypatch, b'NOMEDIA')
    assert base_scraper.download_image('https://example.com/x.png', str(dest), overwrite=True) is False
    assert dest.read_bytes() == old


def test_tgdb_image_download_passes_overwrite_on(monkeypatch, tmp_path):
    seen = {}
    monkeypatch.setattr(tgdb, 'IMAGE_PATH', str(tmp_path))
    monkeypatch.setattr(tgdb, 'download_image',
                        lambda url, path, **k: seen.update(k) or True)
    assert tgdb._download_tgdb_image(5, 'https://cdn.example.com/a.png', 'boxart', overwrite=True)
    assert seen['overwrite'] is True


# --- A08#7: a stop set while a call queued is honoured ------------------------

def test_a_stop_set_during_the_wait_refuses_the_queued_call(monkeypatch):
    monkeypatch.setattr(service_limits, 'take_turn',
                        lambda source: service_limits.stop(source, 60))
    assert service_limits.wait_for_turn(service_limits.RAWG) is False


# --- PF03a#3: AI providers are paced by service_limits, not a plain sleep -----

@pytest.mark.parametrize('provider', service_limits.AI_SOURCES)
def test_each_ai_provider_has_a_pace(provider):
    assert service_limits._DEFAULT_PACE[provider] > 0


def test_ai_fill_sleeps_nowhere(monkeypatch):
    assert not hasattr(scrape_ai, 'rate_limit')


# --- A09a#5: a saved model no longer offered falls back to the default --------

def test_a_saved_model_not_offered_is_replaced_by_the_default(tmp_path, monkeypatch):
    import json
    path = tmp_path / 'scraper_settings.json'
    path.write_text(json.dumps({'api_keys': {
        'ai_provider': 'claude', 'ai_claude_api_key': 'k',
        'ai_claude_model': 'claude-haiku-4-5-20251001'}}))
    monkeypatch.setattr(scrape_ai, 'SCRAPER_SETTINGS_FILE', str(path))
    assert scrape_ai._get_active_provider()['model'] == scrape_ai.PROVIDERS['claude']['default_model']


def test_a_saved_model_that_is_offered_is_kept(tmp_path, monkeypatch):
    import json
    keep = next(iter(scrape_ai.PROVIDERS['claude']['models']))
    path = tmp_path / 'scraper_settings.json'
    path.write_text(json.dumps({'api_keys': {
        'ai_provider': 'claude', 'ai_claude_api_key': 'k', 'ai_claude_model': keep}}))
    monkeypatch.setattr(scrape_ai, 'SCRAPER_SETTINGS_FILE', str(path))
    assert scrape_ai._get_active_provider()['model'] == keep


# --- A09a#11: the shared extractor reads replies with words and braces --------

def test_an_ai_reply_with_prose_braces_and_deep_nesting_is_read():
    reply = 'Sure {as asked}. Here: {"genre": "Action", "x": {"a": {"b": {"c": 1}}}} done {ok}'
    assert scrape_ai._json_object(reply)['genre'] == 'Action'
    parsed = scrape_ai._parse_ai_response(reply)
    assert parsed.get('genre')
