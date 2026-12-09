"""Batch 13 scraper fixes: PASS-59-585, 599, 692, 693, 694."""
import json
import os

import pytest

from scraper import service_limits
from scraper.base_scraper import SourceDown
from tests.test_ai_fill_bulk import _game, _row, db  # noqa: F401  (a fixture)
from tests.test_batch11_c_scrapers import _png
from tests.test_pass59_368_scrape_keeps_data import _fake_network
from tests.test_scraper_parallel import stub_sources  # noqa: F401  (a fixture)


# --- PASS-59-585 (L10-C01): a downloaded picture is readable by others --------

# A file the picture step re-saves gets a fresh mode anyway, so these use
# files it leaves as downloaded: a folder it does not finalize, and a video.

def test_base_download_leaves_the_file_readable(tmp_path, monkeypatch):
    from scraper import base_scraper
    dest = tmp_path / 'manuals' / '1_tgdb.png'
    dest.parent.mkdir()
    _fake_network(monkeypatch, _png((0, 0, 255)))
    assert base_scraper.download_image('https://example.com/x.png', str(dest)) is True
    assert os.stat(dest).st_mode & 0o777 == 0o644


def test_merger_download_leaves_the_file_readable(tmp_path, monkeypatch):
    from scraper.metadata_merger import _download_and_finalize
    dest = tmp_path / '1_video.mp4'
    _fake_network(monkeypatch, b'\x00\x00\x00\x18ftypmp42' + b'\x00' * 64)
    assert _download_and_finalize('https://example.com/v.mp4', str(dest), 'video') is True
    assert os.stat(dest).st_mode & 0o777 == 0o644


# --- PASS-59-599 -------------------------------------------------------------

def test_igdb_search_drops_curly_quotes():  # L11-C02
    from scraper.scrape_igdb import _clean_search_title
    cleaned = _clean_search_title('Kirby’s “Dream” Land')
    assert not set(cleaned) & {'‘', '’', '“', '”'}
    assert 'Kirbys' in cleaned


@pytest.mark.parametrize('tag', ['backcover', 'boxback'])
def test_esde_reads_a_back_cover_under_either_tag(tmp_path, tag):  # L12-C01
    from scraper.scrape_esde import parse_gamelist_xml
    xml = tmp_path / 'gamelist.xml'
    xml.write_text(f'<gameList><game><path>./a.zip</path><name>A</name>'
                   f'<{tag}>./back.png</{tag}></game></gameList>')
    game = parse_gamelist_xml(str(xml))[0]
    assert game['backcover'] == './back.png'
    assert 'boxback' not in game


def test_esde_with_no_rom_folder_guesses_no_relative_path(monkeypatch, tmp_path):  # L12-C02
    from scraper import scrape_esde
    monkeypatch.setattr(scrape_esde, '_get_rom_path', lambda: '')
    monkeypatch.setattr(scrape_esde, '_get_esde_gamelists_path', lambda: '')
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'snes').mkdir()
    (tmp_path / 'snes' / 'gamelist.xml').write_text('<gameList/>')
    checked = []
    real_exists = os.path.exists
    monkeypatch.setattr(scrape_esde.os.path, 'exists',
                        lambda p: checked.append(p) or real_exists(p))
    assert scrape_esde.find_gamelist_xml('snes') is None
    assert all(os.path.isabs(p) for p in checked)


@pytest.mark.parametrize('bad', [None, '', 'everything'])
def test_hltb_bulk_refuses_an_unknown_filter(bad, monkeypatch):  # L12-C05
    from services import hltb_service
    touched = []
    monkeypatch.setattr(hltb_service, 'query', lambda *a, **k: touched.append(a) or [])
    monkeypatch.setattr(hltb_service, 'execute', lambda *a, **k: touched.append(a))
    for bulk in (hltb_service.pending_queue.approve_all, hltb_service.pending_queue.reject_all):
        with pytest.raises(hltb_service.HLTBError):
            bulk(bad)
    assert touched == []


def test_hltb_bulk_still_takes_the_page_filters(monkeypatch):
    from services import hltb_service
    monkeypatch.setattr(hltb_service, 'query', lambda *a, **k: [])
    monkeypatch.setattr(hltb_service, 'execute', lambda *a, **k: None)
    for name in ('all', 'alt_title', 'low_confidence', 'other_game', 'stored'):
        assert hltb_service.pending_queue.reject_all(name) == 0


def test_wishlist_scrape_all_counts_only_real_scrapes(monkeypatch):  # L12-C07
    from services import wishlist_scraper as ws
    monkeypatch.setattr(ws, '_set_status', lambda *a: None)
    monkeypatch.setattr(ws, 'query', lambda *a, **k: [{'id': 91}, {'id': 92}, {'id': 93}])
    replies = {91: {'success': True, 'status': 'scraped'},
               92: {'success': False, 'status': 'no_match'},
               93: {'success': False, 'status': 'failed'}}
    monkeypatch.setattr(ws, 'scrape_wishlist_item', lambda i: replies[i])
    assert ws.scrape_unscraped_items() == 1


def test_ai_fill_keeps_a_hand_set_rating_pending(db, monkeypatch):  # noqa: F811 (L11-C05)
    from scraper import scrape_ai
    from services import ai_fill
    history = json.dumps([{'primary_source': 'manual', 'sources_used': ['Manual edit'],
                           'fields_filled': ['esrb_rating (manual)'], 'fields_missing': []}])
    gid = _game(db, 'Hand RP', esrb_rating='RP', pegi_rating='PEGI 12',
                scrape_history=history)
    monkeypatch.setattr(scrape_ai, 'get_game_details',
                        lambda game_id, title, *a, **k: {'genre': 'Action'})
    ai_fill.fill_game(ai_fill.load_game(gid))
    row = _row(db, gid)
    assert row['esrb_rating'] == 'RP'
    assert row['cero_rating'] == 'B'  # other empty boards still fill


# --- PASS-59-694: searches raise on an outage ----------------------------------

@pytest.fixture
def not_stopped(monkeypatch):
    monkeypatch.setattr(service_limits, 'stopped', lambda name: None)
    monkeypatch.setattr(service_limits, 'wait_for_turn', lambda name: True)
    monkeypatch.setattr(service_limits, 'stop', lambda *a, **k: None)


class _Status:
    def __init__(self, status, payload=None):
        self.status_code, self._payload, self.headers = status, payload, {}
        self.text = json.dumps(payload) if payload is not None else ''

    def json(self):
        return self._payload


@pytest.mark.parametrize('reply', [None, _Status(503)])
def test_tgdb_search_raises_when_tgdb_is_down(reply, not_stopped, monkeypatch):
    from scraper import scrape_thegamesdb as tgdb
    monkeypatch.setattr(tgdb, 'get_api_keys', lambda: ('pub', None))
    monkeypatch.setattr(tgdb, 'http_get', lambda *a, **k: reply)
    with pytest.raises(SourceDown):
        tgdb.search_games('Sonic')


def test_tgdb_search_that_finds_nothing_or_has_no_key_does_not_raise(not_stopped, monkeypatch):
    from scraper import scrape_thegamesdb as tgdb
    monkeypatch.setattr(tgdb, 'get_api_keys', lambda: ('pub', None))
    monkeypatch.setattr(tgdb, 'http_get',
                        lambda *a, **k: _Status(200, {'code': 200, 'data': {'games': []}}))
    assert tgdb.search_games('Sonic') == []
    monkeypatch.setattr(tgdb, 'get_api_keys', lambda: (None, None))
    assert tgdb.search_games('Sonic') == []


@pytest.mark.parametrize('reply', [None, _Status(502)])
def test_mobygames_search_raises_when_mobygames_is_down(reply, not_stopped, monkeypatch):
    from scraper import scrape_mobygames as moby
    stops = []
    monkeypatch.setattr(service_limits, 'stop', lambda *a, **k: stops.append(a))
    monkeypatch.setattr(moby, '_get_api_key', lambda: 'key')
    monkeypatch.setattr(moby, 'http_get', lambda *a, **k: reply)
    with pytest.raises(SourceDown):
        moby.search_games('Sonic', 'megadrive')
    assert stops and stops[0][0] == service_limits.MOBYGAMES  # still stopped for a while


def test_mobygames_search_while_stopped_does_not_raise(monkeypatch):
    from scraper import scrape_mobygames as moby
    monkeypatch.setattr(moby, '_get_api_key', lambda: 'key')
    monkeypatch.setattr(service_limits, 'wait_for_turn', lambda name: False)
    assert moby.search_games('Sonic', 'megadrive') == []


@pytest.mark.parametrize('reply', [None, _Status(500)])
def test_screenscraper_search_raises_when_it_is_down(reply, not_stopped, monkeypatch):
    from scraper import scrape_screenscraper as ss
    monkeypatch.setattr(ss, '_ss_request_with_retry', lambda *a, **k: reply)
    with pytest.raises(SourceDown):
        ss.search_game('Sonic', 'megadrive', 'u', 'p')


def test_screenscraper_search_while_stopped_does_not_raise(monkeypatch):
    from scraper import scrape_screenscraper as ss
    monkeypatch.setattr(service_limits, 'stopped', lambda name: {'reason': 'limit'})
    monkeypatch.setattr(ss, '_ss_request_with_retry', lambda *a, **k: None)
    assert ss.search_game('Sonic', 'megadrive', 'u', 'p') is None


def test_an_empty_answer_from_any_source_is_noted_unless_stopped(stub_sources, monkeypatch):  # noqa: F811
    from scraper import scraper_manager as sm
    for name in ('search_igdb', 'search_tgdb', 'search_screenscraper'):
        monkeypatch.setattr(sm, name, lambda *a, **k: [])
    monkeypatch.setattr(sm.service_limits, 'stopped',
                        lambda name: {'reason': 'limit'} if name == 'screenscraper' else None)
    empty = []
    sm.ScraperManager().search_games('Zelda', system_name='SNES', system_folder='snes',
                                     searched_empty=empty)
    assert sorted(empty) == ['igdb', 'tgdb']


def test_mobygames_fallback_down_still_queues_catch_up_then_raises(monkeypatch):
    from scraper import hybrid_scraper, scrape_mobygames
    from services.jobs import mobygames_catch_up
    stop = {'reason': service_limits.UNAVAILABLE}
    calls = iter([None, stop])
    monkeypatch.setattr(service_limits, 'stopped', lambda name: next(calls))
    queued = []
    monkeypatch.setattr(mobygames_catch_up, 'add_pending', queued.append)

    def down(*a, **k):
        raise SourceDown('MobyGames did not answer')
    monkeypatch.setattr(scrape_mobygames, 'search_games', down)
    lookup = {'api_keys': {'mobygames_apikey': 'k'}, 'title': 'Sonic',
              'system_folder': 'megadrive', 'game_id': 7, 'secondary_sources': []}
    with pytest.raises(SourceDown):
        hybrid_scraper._fetch_mobygames(lookup)
    assert queued == [7]


# --- PASS-59-692: the developer-login refusal check ---------------------------

@pytest.mark.parametrize('text, refused', [
    ('Erreur de login : Vérifier vos identifiants développeur !', True),
    ('error: developer login refused', True),
    ('Erreur : le jeu est introuvable pour ce developer', False),
    ('The developer of this game is unknown', False),
])
def test_only_a_refused_developer_login_counts(text, refused):
    from scraper.scrape_screenscraper import _dev_creds_rejected
    reply = _Status(200)
    reply.text = text
    assert _dev_creds_rejected(reply) is refused


def test_the_refusal_check_reads_only_the_start_of_an_error_page():
    from scraper.scrape_screenscraper import _dev_creds_rejected

    class Huge:
        status_code = 403
        _content = False
        encoding = 'utf-8'
        read = 0

        def iter_content(self, chunk_size):
            while True:
                Huge.read += chunk_size
                yield b'x' * chunk_size

        def close(self):
            pass

        @property
        def text(self):
            return self._content.decode()

    assert _dev_creds_rejected(Huge()) is False
    assert Huge.read <= 4096


# --- PASS-59-693: an empty AI answer is not an outage --------------------------

@pytest.fixture
def ai(monkeypatch):
    from scraper import scrape_ai
    monkeypatch.setattr(scrape_ai, '_get_active_provider',
                        lambda: {'provider': 'gemini', 'api_key': 'k', 'model': 'm'})
    monkeypatch.setattr(scrape_ai, '_official_title_context', lambda game_id: None)
    monkeypatch.setattr(service_limits, 'stopped', lambda source: None)
    return scrape_ai


def test_an_empty_ai_answer_does_not_raise_for_the_breaker(ai, monkeypatch):
    # The provider answered, but with no text (a safety block).
    monkeypatch.setattr(ai, '_call_gemini', lambda *a, **k: None)
    assert ai.get_game_details(1, 'Zelda', 'SNES', existing_metadata={},
                               only_fields=['genre'], raise_on_failure=True) is None


@pytest.mark.parametrize('reply, down', [(None, True), (_Status(503), True),
                                         (_Status(200), False), (_Status(400), False)])
def test_post_to_ai_records_an_outage(reply, down, ai, monkeypatch):
    monkeypatch.setattr(service_limits, 'wait_for_turn', lambda name: True)
    monkeypatch.setattr(ai, 'http_post', lambda *a, **k: reply)
    ai._post_to_ai(service_limits.GEMINI, 'https://example.com')
    assert ai._provider_was_down() is down


@pytest.mark.parametrize('body, status', [({}, 400), ({'filter': 'bogus'}, 400),
                                          ({'filter': 'stored'}, 200)])
def test_hltb_bulk_route_answers_400_for_an_unknown_filter(body, status, monkeypatch):
    from services import hltb_service
    from tests.test_shutdown_route import _CSRF_TOKEN, _make_client
    monkeypatch.setattr(hltb_service, 'query', lambda *a, **k: [])
    monkeypatch.setattr(hltb_service, 'execute', lambda *a, **k: None)
    client = _make_client(monkeypatch, 'admin')
    for url in ('/api/hltb/pending/approve-all', '/api/hltb/pending/reject-all'):
        reply = client.post(url, json=body, headers={'X-CSRF-Token': _CSRF_TOKEN})
        assert reply.status_code == status, (url, reply.get_data(as_text=True)[:200])
