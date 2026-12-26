"""PASS-59-845 batch G7: review findings on scraping and matching."""
import json
import os
import sqlite3
import threading

import pytest
from PIL import Image

import config
from scraper import (image_dedup, match_scorer, metadata_merger, metadata_normalizer, platform_names,
                     scrape_igdb, scrape_mobygames, scrape_rawg, scrape_screenscraper,
                     scrape_steam, scrape_thegamesdb, title_normalizer)
from services import field_sources, normalization


def _record(**filled):
    return {**metadata_merger.empty_metadata(), **filled}


def _result():
    return {'filled_fields': []}


@pytest.fixture(autouse=True)
def _fresh_maps():
    normalization.invalidate_normalization_cache()
    yield
    normalization.invalidate_normalization_cache()


# --- per-source mergers -------------------------------------------------------

def test_an_empty_screenscraper_company_fills_and_credits_nothing():
    metadata, result = _record(), _result()
    metadata_merger.apply_screenscraper_to_metadata(
        metadata, {'developpeur': {'id': 1}, 'editeur': {'text': ''}, 'joueurs': {}}, 1, result)

    assert metadata['publisher'] is None and metadata['developer'] is None
    assert metadata['players'] is None
    assert result['filled_fields'] == []


@pytest.mark.parametrize('rating, expected', [
    ('E10+ / PEGI 12', 'PEGI 12'), ('PEGI: 7', 'PEGI 7'), ('PEGI 99', None)])
def test_the_pegi_age_is_the_one_after_pegi(rating, expected):
    metadata = _record()
    metadata_merger.apply_tgdb_to_metadata(metadata, {'rating': rating}, 1, _result())

    assert metadata['pegi_rating'] == expected


@pytest.mark.parametrize('text, expected', [('MA 15+', 'MA15+'), ('R 18+', 'R18+')])
def test_an_acb_rating_with_a_space_is_recognised(text, expected):
    assert metadata_merger._board_rating_value('acb_rating', text) == expected


def test_modes_from_tgdb_player_count_and_the_igdb_title_are_credited():
    tgdb = _result()
    metadata_merger.apply_tgdb_to_metadata(_record(), {'players': 2}, 1, tgdb)
    igdb = _result()
    metadata_merger.apply_igdb_to_metadata(_record(), {'name': 'Pong'}, 1, igdb)

    assert 'modes (TGDB)' in tgdb['filled_fields']
    assert 'title (IGDB)' in igdb['filled_fields']


# --- screenshots --------------------------------------------------------------

def _shot(folder, name):
    os.makedirs(folder, exist_ok=True)
    Image.new('RGB', (64, 48), (9, 8, 7)).save(os.path.join(folder, name))


@pytest.mark.parametrize('refused', [False, True])
def test_a_failed_full_rescrape_download_is_not_recorded_as_kept(tmp_path, monkeypatch, refused):
    monkeypatch.setattr(metadata_merger, 'IMAGE_PATH', str(tmp_path))
    _shot(str(tmp_path / 'screenshots'), '1_ss1.png')
    remembered = []
    monkeypatch.setattr(metadata_merger, 'remember_screenshot_urls',
                        lambda _game, rows: remembered.extend(rows))
    monkeypatch.setattr(metadata_merger, 'get_existing_screenshot_hashes', lambda *a: [])

    def fail(url, _path):
        if refused:
            metadata_merger._refused_screenshots.get().append(url)
        return False

    names = metadata_merger._fetch_new_screenshots(
        1, [], [('http://x/a.png', '1_ss1.png')], 'TGDB', fail, overwrite=True)

    assert names == ['1_ss1.png']  # the old picture stays on the game
    assert remembered == ([('http://x/a.png', 'refused', None)] if refused else [])


def test_download_image_reports_a_shot_refused_for_its_system(tmp_path, monkeypatch):
    from contextlib import contextmanager

    from scraper import base_scraper
    from services import ssrf

    picture = tmp_path / 'source.png'
    _shot(str(tmp_path), 'source.png')

    class Reply:
        status_code = 200
        headers = {}

        def iter_content(self, chunk_size):
            yield picture.read_bytes()

    @contextmanager
    def fake_get(*_a, **_k):
        yield Reply()

    monkeypatch.setattr(ssrf, 'pinned_get', fake_get)
    monkeypatch.setattr(base_scraper, 'screenshot_impossible_for_game', lambda *a: True)
    refused = []
    token = base_scraper._refused_screenshots.set(refused)
    try:
        assert not base_scraper.download_image('//x/a.png', str(tmp_path / 'b.png'), screenshot_of=1)
    finally:
        base_scraper._refused_screenshots.reset(token)

    assert refused == ['//x/a.png']


def test_a_deleted_shot_number_is_not_given_to_a_new_address(tmp_path, monkeypatch):
    monkeypatch.setattr(metadata_merger, 'IMAGE_PATH', str(tmp_path))
    asked = []
    monkeypatch.setattr(metadata_merger, '_fetch_new_screenshots',
                        lambda _g, _e, candidates, *a, **k: asked.extend(candidates) or [])
    metadata = _record(screenshots='1_rawg_ss2.webp')

    metadata_merger.apply_rawg_to_metadata(metadata, {'screenshot_urls': ['http://x/n.jpg']}, 1, _result())

    assert asked[0][1].startswith('1_rawg_ss3.')


# --- matching -----------------------------------------------------------------

def test_ampersand_and_the_word_and_are_the_same():
    score = match_scorer.calculate_title_match_score('Command & Conquer', 'Command and Conquer')

    assert score >= match_scorer.EXACT_TITLE_SCORE


def test_igdb_is_scored_on_every_name():
    result = {'name': 'Castlevania', 'alternate_titles': [{'title': 'Akumajou Dracula'}]}
    match_scorer.calculate_igdb_score(result, 'Akumajou Dracula')

    assert result['title_score'] >= match_scorer.EXACT_TITLE_SCORE


def test_trademark_signs_and_japanese_marks():
    assert title_normalizer.without_accents('Tetris™') == 'Tetris'
    assert title_normalizer.without_accents('ガンダム Yōtei') == 'ガンダム Yotei'


@pytest.mark.parametrize('raw, code', [('UK', 'GB'), ('EU', '150'), ('JP', 'JP')])
def test_region_tags_uk_and_eu(raw, code):
    assert metadata_normalizer.alt_title_region(raw) == (code, None)


def test_a_stored_title_of_spaces_is_dropped():
    merged = metadata_normalizer.merge_alt_titles([{'title': '  '}], [{'title': 'Pong'}])

    assert [e['title'] for e in merged] == ['Pong']


@pytest.mark.parametrize('name, shown', [
    ('PC (Microsoft Windows)', 'PC'), ('TurboGrafx-CD', 'TurboGrafx-CD'), ('zzz SYS', 'zzz SYS')])
def test_platform_names_keep_their_capitals(name, shown):
    assert platform_names.normalize_external_platform_name(name) == shown


# --- normalization ------------------------------------------------------------

@pytest.mark.parametrize('name', ['Co-operative', 'Split screen'])
def test_online_only_details_replace_the_couch_names(name):
    modes = normalization.modes_from_igdb(
        [name], [{'platform': 6, 'onlinecoop': True, 'onlinemax': 4}], 6)

    assert 'Online' in modes and 'Local' not in modes and 'Split' not in modes


def test_co_operative_is_dropped_when_details_cover_other_consoles():
    modes = normalization.modes_from_igdb(
        ['Single player', 'Co-operative'], [{'platform': 7, 'offlinecoop': True}], 6)

    assert modes == 'Single-Player'


def test_a_failed_dropdown_read_is_not_cached(monkeypatch):
    def locked(*_a, **_k):
        raise sqlite3.OperationalError('database is locked')

    real = normalization.query
    monkeypatch.setattr(normalization, 'query', locked)
    normalization.split_labels('genre', 'Action')
    normalization.company_aliases()

    assert 'genre' not in normalization._canonical_cache
    assert 'genre' not in normalization._combined_map_cache
    assert not normalization._company_alias_cache
    monkeypatch.setattr(normalization, 'query', real)


def test_a_dropdown_value_holding_a_slash_survives(monkeypatch):
    monkeypatch.setattr(normalization, 'query', lambda sql, *a: (
        [{'value': 'Run/Gun'}] if 'dropdown_options' in sql else []))

    text, _moved = normalization.split_labels('genre', 'Run/Gun, Action')

    assert text == 'Run/Gun, Action'


def test_an_unreadable_history_is_kept():
    assert field_sources.hand_edit_history('not json', {'similar_games': ''}, {'similar_games': 'x'}) is None


# --- sources ------------------------------------------------------------------

class _Reply:
    def __init__(self, status, text='', data=None):
        self.status_code = status
        self.text = text
        self._data = data
        self._content = text.encode()

    def json(self):
        return self._data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise OSError(self.status_code)


def test_a_403_developer_refusal_is_retried_without_the_developer_login(monkeypatch):
    sent = []

    def fake(_url, params):
        sent.append(dict(params))
        return (_Reply(403, 'Erreur de login : identifiants developpeur !') if len(sent) == 1
                else _Reply(200, '{}', {'response': {'jeux': []}}))

    monkeypatch.setattr(scrape_screenscraper, '_ss_request_with_retry', lambda u, p, timeout=60: fake(u, p))
    monkeypatch.setattr(scrape_screenscraper, '_usable_dev_creds', lambda i, p: (i, p))

    assert scrape_screenscraper._search_once('pong', 1, 'u', 'p', 'dev', 'pw') == []
    assert len(sent) == 2 and 'devid' not in sent[1]


def test_tgdb_empty_lists_do_not_discard_the_record(monkeypatch):
    reply = {'code': 200, 'data': {'games': [{'id': 5, 'game_title': 'Pong'}]},
             'include': {'boxart': {'base_url': [], 'data': []}}}
    monkeypatch.setattr(scrape_thegamesdb, '_tgdb_request', lambda *a, **k: _Reply(200, data=reply))
    monkeypatch.setattr(scrape_thegamesdb, '_fetch_game_images', lambda _id: ([], [], []))

    assert scrape_thegamesdb.fetch_game_details(5)['name'] == 'Pong'


@pytest.mark.parametrize('name', ['Microsoft Xbox Series X|S', 'xboxseriesx'])
def test_series_x_is_searched_on_igdb_and_tgdb(name):
    assert scrape_igdb.get_platform_id(name) == 169
    assert scrape_thegamesdb.TGDB_SYSTEM_MAP[name.lower()] == 4981


def test_folder_aliases_reach_mobygames_and_rawg():
    for folder in ('megacd', 'megacdjp', 'mark3', 'snesna', 'amiga600', 'amiga1200'):
        assert scrape_mobygames.platform_id(folder), folder
    for folder in ('megadrivejp', 'saturnjp', 'megacdjp', 'sega32xjp', 'sega32xna', 'snesna',
                   'neogeocdjp'):
        assert scrape_rawg.platform_id(folder), folder


def test_igdb_add_ons_cannot_fill_every_place(monkeypatch):
    hacks = [{'id': i, 'name': f'Pong Deluxe Hack {i}', 'game_type': 5} for i in range(5)]
    everything = hacks + [{'id': 99, 'name': 'Pong', 'game_type': 0}]

    def fake(_endpoint, body, _token):
        limit = int(body.split('limit ')[1].split(';')[0])
        return everything[:limit]

    monkeypatch.setattr(scrape_igdb, 'igdb_auth', lambda: 't')
    monkeypatch.setattr(scrape_igdb, 'igdb_request', fake)

    assert [g['name'] for g in scrape_igdb.search_games('Pong', limit=5)] == ['Pong']


def test_igdb_search_region_is_this_consoles():
    found = scrape_igdb._format_search_result({'id': 1, 'name': 'Pong', 'release_dates': [
        {'platform': 6, 'release_region': 2}, {'platform': 29, 'release_region': 5}]}, 29)

    assert found['region'] == 'Japan'


def test_mobygames_sends_one_request_at_a_time(monkeypatch):
    held = []
    monkeypatch.setattr(scrape_mobygames, '_get_api_key', lambda: 'k')
    monkeypatch.setattr(scrape_mobygames, 'http_get',
                        lambda *a, **k: held.append(scrape_mobygames._one_at_a_time.locked()))

    scrape_mobygames._request({})

    assert held == [True]


def test_a_steam_outage_is_not_an_empty_library(monkeypatch, admin_test_client):
    client, csrf = admin_test_client()
    monkeypatch.setattr(scrape_steam, 'get_owned_games', lambda *a: None)

    reply = client.post('/api/steam/fetch-library', headers={'X-CSRF-Token': csrf},
                        json={'steam_api_key': 'k', 'steam_id': '76561198000000000'})

    assert reply.status_code == 502


def test_an_esde_physical_media_tag_must_name_a_picture(tmp_path, monkeypatch):
    from scraper import scrape_esde
    rom = tmp_path / 'game.rom'
    rom.write_bytes(b'not a picture')
    monkeypatch.setattr(scrape_esde, '_resolve_media_path',
                        lambda ref, *a: str(rom) if ref == 'disc' else None)
    monkeypatch.setattr(scrape_esde, '_find_media_by_rom_name', lambda *a: None)
    monkeypatch.setattr(config, 'IMAGE_PATH', str(tmp_path / 'images'))
    from services import box_scans
    monkeypatch.setattr(box_scans, 'scans_dir', lambda: str(tmp_path / 'scans'))

    class Conn:
        def execute(self, *_a):
            return self

        def fetchone(self):
            return ('game.rom', 'psx')

        def close(self):
            pass

    monkeypatch.setattr(scrape_esde, 'get_scraper_conn', Conn)

    copied = scrape_esde.copy_esde_media(1, {'physicalmedia': 'disc'}, 'psx', existing={})

    assert 'box_scans_media' not in copied
