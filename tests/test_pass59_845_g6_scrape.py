"""PASS-59-845 batch G6: scrape matching, saving and the scraper settings."""
import json
import sqlite3

import pytest

import config
from scraper import hybrid_scraper, scraper_manager, service_limits
from tests.test_pass59_205_esde_merge import library  # noqa: F401  (a fixture)
from tests.test_pass59_257_credits import page_game  # noqa: F401  (a fixture)


def _post(page_game, url, **kwargs):  # noqa: F811
    client, csrf, _gid, _conn = page_game
    return client.post(url, headers={'X-CSRF-Token': csrf}, **kwargs)


# --- scraping ----------------------------------------------------------------

def test_a_secondary_is_scored_against_the_selected_title():
    candidates = [{'source': 'tgdb', 'id': 1, 'name': 'Star Wars Trilogy', 'title_score': 159}]
    assert hybrid_scraper._pick_best_secondary(candidates, 'Star Wars Arcade') is None


def test_rawg_fallback_runs_with_the_key_in_config_only(monkeypatch):
    asked = []
    monkeypatch.setattr(config, 'RAWG_API_KEY', 'k', raising=False)
    monkeypatch.setattr(hybrid_scraper, '_fallback_id', lambda *args: asked.append(args[0]))
    hybrid_scraper._fetch_rawg({'api_keys': {}, 'title': 'x'})
    assert asked == ['rawg']


def test_an_esde_search_result_keeps_its_rating(library):  # noqa: F811
    library.add_game()
    hybrid_scraper.apply_hybrid_metadata(
        1, 'esde', './x', 'atari2600', fill_gaps=False,
        primary_data={'source': 'esde', 'name': 'Fatal Run', 'rating': '0.8'})
    assert library.row()['user_score'] == 80


def test_a_locked_title_is_searched_when_the_primary_has_nothing(library, monkeypatch):  # noqa: F811
    library.add_game(rom='fr2.zip', title='Fatal Run', title_locked=1)
    titles = []

    def _capture(source, lookup):
        titles.append(lookup['title'])
    monkeypatch.setattr(hybrid_scraper, '_fetch_fallback', _capture)
    hybrid_scraper.apply_hybrid_metadata(1, 'esde', 'nothing', 'atari2600', force_overwrite=True)
    assert titles and set(titles) == {'Fatal Run'}


def test_no_edit_can_land_between_the_re_read_and_the_save(library, monkeypatch):  # noqa: F811
    library.add_game()
    real = hybrid_scraper._build_scrape_history_json
    locked = []

    def _edit_now(*args):
        other = sqlite3.connect(library.db, timeout=0)
        try:
            other.execute("UPDATE games SET publisher = 'typed' WHERE id = 1")
            other.commit()
        except sqlite3.OperationalError:
            locked.append(True)
        finally:
            other.close()
        return real(*args)
    monkeypatch.setattr(hybrid_scraper, '_build_scrape_history_json', _edit_now)
    hybrid_scraper.apply_hybrid_metadata(1, 'esde', 'nothing', 'atari2600', fill_gaps=False)
    assert locked == [True]


@pytest.mark.parametrize('name,fetch', [('igdb_request', 'fetch_igdb_extended'),
                                        ('fetch_tgdb_details', 'fetch_tgdb_extended')])
def test_a_detail_fetch_outage_reaches_the_breaker(monkeypatch, name, fetch):
    def _down(*_args, **_kwargs):
        raise ConnectionError('down')
    monkeypatch.setattr(hybrid_scraper, 'igdb_auth', lambda: 't')
    monkeypatch.setattr(hybrid_scraper, name, _down)
    with pytest.raises(ConnectionError):
        getattr(hybrid_scraper, fetch)(1)


def test_tgdb_details_raise_on_an_outage(monkeypatch):
    from scraper import scrape_thegamesdb

    def _down(*_args, raise_on_outage=False, **_kwargs):
        if raise_on_outage:
            raise scrape_thegamesdb.SourceDown('down')
    monkeypatch.setattr(scrape_thegamesdb, '_tgdb_request', _down)
    with pytest.raises(OSError):
        scrape_thegamesdb.fetch_game_details(1)


def test_rawg_sends_the_key_the_status_check_reads(monkeypatch):
    from scraper import scrape_rawg
    monkeypatch.setattr(scraper_manager, 'load_scraper_settings',
                        lambda: {'api_keys': {'rawg_api_key': 'older'}})
    assert scrape_rawg._get_api_key() == 'older'


def test_a_stopped_rawg_is_not_noted_as_finding_nothing():
    assert scraper_manager._STOP_NAMES['rawg'] == service_limits.RAWG


def test_held_back_inferred_ratings_are_not_credited():
    metadata = {'esrb_rating': 'T', 'pegi_rating': 'PEGI 12'}
    held = dict.fromkeys(metadata)
    assert hybrid_scraper._left_out('ratings', metadata, held) is True
    assert hybrid_scraper._left_out('ratings', metadata, metadata) is False


def test_a_history_that_is_not_a_list_starts_afresh(library):  # noqa: F811
    library.add_game(scrape_history='{"a": 1}')
    result = hybrid_scraper.apply_hybrid_metadata(1, 'esde', 'nothing', 'atari2600',
                                                  fill_gaps=False)
    assert result['success'] is True, result
    assert len(json.loads(library.row()['scrape_history'])) == 1


# --- settings ----------------------------------------------------------------

def test_stops_are_lifted_after_the_new_keys_are_written(page_game, monkeypatch, tmp_path):  # noqa: F811
    import routes.scraper
    path = tmp_path / 'scraper_settings.json'
    monkeypatch.setattr(routes.scraper, 'SCRAPER_SETTINGS_FILE', str(path))
    written = []
    monkeypatch.setattr(service_limits, 'clear_stops', lambda: written.append(path.exists()))
    assert _post(page_game, '/api/scraper-api-keys', json={'rawg': 'new'}).status_code == 200
    assert written == [True]


@pytest.mark.parametrize('status', [401, None])
def test_a_failed_rawg_allowance_check_is_an_error(page_game, monkeypatch, status):  # noqa: F811
    import routes.scraper
    client = page_game[0]

    def _reply(*_args, **_kwargs):
        if status is None:
            raise routes.scraper.requests.ConnectionError('down')
        return type('Reply', (), {'status_code': status, 'headers': {}})()
    monkeypatch.setattr(routes.scraper.requests, 'get', _reply)
    monkeypatch.setattr(routes.scraper, 'rawg_key_from', lambda keys: 'k')
    reply = client.get('/api/scraper-allowance/rawg')
    assert reply.status_code == 502 and reply.get_json()['success'] is False
