"""PASS-59-590: constants and setup the scraper core defines once.

Each test pins today's behaviour where the change is a pure refactor, and the
new single source where it is not (wishlist seed, Settings default, 'exact').
"""
import os
import re
import sqlite3

import pytest

import config
from tests.test_pass59_248_hardening import _drop_made_users  # noqa: F401  (cleans up the users it makes)
from tests._util import REPO_ROOT  # noqa: F401  (ensures sys.path is set)

DETAILS_FIELDS = ["age_ratings.category","age_ratings.organization.name","age_ratings.rating","age_ratings.rating_category.rating","aggregated_rating","aggregated_rating_count","alternative_names.comment","alternative_names.name","artworks.artwork_type","artworks.url","cover.url","first_release_date","game_modes.name","genres.name","involved_companies.company.name","involved_companies.developer","involved_companies.publisher","multiplayer_modes.campaigncoop","multiplayer_modes.offlinecoop","multiplayer_modes.offlinemax","multiplayer_modes.onlinecoop","multiplayer_modes.onlinemax","multiplayer_modes.platform","multiplayer_modes.splitscreen","name","platforms.name","player_perspectives.name","rating","rating_count","release_dates.date","release_dates.date_format","release_dates.m","release_dates.platform","release_dates.release_region","release_dates.y","screenshots.url","storyline","summary","videos.video_id"]
EXTENDED_ONLY = ["collections.name","franchise.name","franchises.name","game_engines.name","game_localizations.name","game_localizations.region.name","similar_games.cover.url","similar_games.name"]


def _fields(body):
    text = re.search(r'fields(.*?);', body, re.S).group(1)
    return sorted(x.strip() for x in text.split(',') if x.strip())


def _igdb_bodies(monkeypatch):
    import scraper.scrape_igdb as si
    import scraper.hybrid_scraper as hs
    bodies = {}

    def fake(name):
        def request(endpoint, body, token):
            bodies[name] = body
            return []
        return request
    for mod in (si, hs):
        monkeypatch.setattr(mod, 'igdb_auth', lambda: 'token')
    monkeypatch.setattr(si, 'igdb_request', fake('details'))
    monkeypatch.setattr(hs, 'igdb_request', fake('extended'))
    si.fetch_game_details(1)
    hs.fetch_igdb_extended(1)
    return bodies


def test_igdb_detail_fields_are_unchanged_and_the_extended_query_adds_to_them(monkeypatch):
    bodies = _igdb_bodies(monkeypatch)
    assert _fields(bodies['details']) == DETAILS_FIELDS
    assert _fields(bodies['extended']) == sorted(DETAILS_FIELDS + EXTENDED_ONLY)


def test_the_extended_query_is_built_from_the_one_field_list(monkeypatch):
    import scraper.scrape_igdb as si
    bodies = _igdb_bodies(monkeypatch)
    assert sorted(x.strip() for x in si.GAME_DETAIL_FIELDS.split(',')) == DETAILS_FIELDS
    assert ' '.join(si.GAME_DETAIL_FIELDS.split()) in re.sub(r'\s+', ' ', bodies['extended'])


PRAGMAS = {"db":{"busy_timeout":5000,"cache_size":-64000,"foreign_keys":1,"journal_mode":"wal","journal_size_limit":67108864,"mmap_size":268435456,"synchronous":1,"temp_store":2},"jobs":{"busy_timeout":30000,"cache_size":-2000,"foreign_keys":1,"journal_mode":"wal","journal_size_limit":67108864,"mmap_size":268435456,"synchronous":1,"temp_store":2},"scraper":{"busy_timeout":30000,"cache_size":-2000,"foreign_keys":1,"journal_mode":"wal","journal_size_limit":67108864,"mmap_size":268435456,"synchronous":1,"temp_store":2}}


def _pragmas(conn):
    names = ['journal_mode', 'busy_timeout', 'synchronous', 'foreign_keys', 'temp_store',
             'mmap_size', 'journal_size_limit', 'cache_size']
    return {n: conn.execute('PRAGMA ' + n).fetchone()[0] for n in names}


@pytest.fixture
def scratch_db(tmp_path, monkeypatch):
    path = str(tmp_path / 'pragmas.db')
    # init_database() makes the file WAL once; get_db() does not set it again.
    first = sqlite3.connect(path)
    first.execute('PRAGMA journal_mode = WAL')
    first.close()
    monkeypatch.setattr(config, 'DB_PATH', path)
    import scraper.base_scraper as bs
    monkeypatch.setattr(bs, 'DB_PATH', path)
    return path


@pytest.mark.parametrize('which', ['scraper', 'jobs', 'db'])
def test_connection_settings_are_unchanged(scratch_db, which):
    import scraper.base_scraper as bs
    import services.jobs.base as jb
    import services.database as db
    conn = {'scraper': bs.get_scraper_conn, 'jobs': jb._get_conn, 'db': db.get_db}[which]()
    try:
        assert _pragmas(conn) == PRAGMAS[which]
    finally:
        conn.close()


def test_the_three_connection_openers_share_one_setup():
    import inspect
    import scraper.base_scraper as bs
    import services.jobs.base as jb
    import services.database as db
    assert callable(db.configure_connection)
    for fn in (bs.get_scraper_conn, jb._get_conn, db.get_db):
        assert 'configure_connection' in inspect.getsource(fn)
        assert 'PRAGMA mmap_size' not in inspect.getsource(fn)


def test_wishlist_seed_comes_from_the_merger_dict_minus_what_it_does_not_keep():
    from scraper import metadata_merger
    from services.wishlist_scraper import _empty_metadata
    full = metadata_merger.empty_metadata()
    assert set(full) - set(_empty_metadata()) == {'game_logo', 'boxart_back', 'box_scans'}
    assert set(_empty_metadata()) <= set(full)
    assert all(v is None for v in full.values())


def test_hybrid_scraper_starts_from_the_same_dict(monkeypatch):
    import inspect
    from scraper import hybrid_scraper
    assert 'empty_metadata()' in inspect.getsource(hybrid_scraper.apply_hybrid_metadata)


def test_settings_page_default_match_score_is_the_scraper_constant(setup_complete, monkeypatch, tmp_path):
    import scraper.scraper_manager as sm
    from tests.test_pass59_311_settings_fixes import _admin
    assert sm.MIN_MATCH_SCORE == 200
    monkeypatch.setattr(sm, 'MIN_MATCH_SCORE', 123)
    monkeypatch.setattr(sm, 'SCRAPER_SETTINGS_FILE', str(tmp_path / 'none.json'))
    sm.invalidate_scraper_settings_cache()
    from routes import settings as settings_routes
    seen = {}

    def capture(template, **context):
        seen.update(context)
        return ''
    monkeypatch.setattr(settings_routes, 'render_template', capture)
    try:
        client, _csrf = _admin(monkeypatch, 'pass59590-admin', '10.59.590.1')
        assert client.get('/settings').status_code == 200
    finally:
        sm.invalidate_scraper_settings_cache()
    # The default for a user who never saved one, and the Reset button's.
    assert seen['scraper_settings']['minimum_match_score'] == 123
    assert seen['default_min_match_score'] == 123
    template = open(os.path.join(REPO_ROOT, 'templates', 'settings.html'), encoding='utf-8').read()
    assert 'scraperSettings.minimum_match_score = {{ default_min_match_score' in template


def test_exact_scores_come_from_the_named_constants(monkeypatch):
    import scraper.match_scorer as ms
    import scraper.scraper_manager as sm
    assert sm._TITLE_QUALITY_THRESHOLDS['exact'] == ms.EXACT_WORDS_SCORE == 280
    assert ms.calculate_title_match_score('Sonic (USA)', 'Sonic') == ms.EXACT_TITLE_SCORE == 300
    assert ms.calculate_title_match_score('Sonic', 'Sonic') == ms.EXACT_TITLE_SCORE + 50
    monkeypatch.setattr(ms, 'EXACT_TITLE_SCORE', 301)
    assert ms.calculate_title_match_score('Sonic (USA)', 'Sonic') == 301
    assert ms.calculate_title_match_score('Sonic', 'Sonic') == 301 + ms.RAW_EXACT_BONUS
