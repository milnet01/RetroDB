# Batch 11 connecting edits (PASS-59-410 A08#4, PASS-59-411 PF03b#7,
# PASS-59-408 A09b#5, PASS-59-378 PF02#7, PASS-59-408 A08#3).

from collections import defaultdict

import pytest


def test_full_rescrape_asks_tgdb_to_replace_its_pictures(monkeypatch):
    from scraper import metadata_merger, scrape_thegamesdb
    calls = []
    monkeypatch.setattr(scrape_thegamesdb, '_download_tgdb_image',
                        lambda *a, **k: calls.append(k) or 'x.jpg')
    for force in (False, True):
        calls.clear()
        metadata_merger.apply_tgdb_to_metadata(
            defaultdict(lambda: None), {'boxart_url': 'https://cdn.thegamesdb.net/a.jpg'},
            1, defaultdict(list), media_force=force)
        assert calls and all(c.get('overwrite') is force for c in calls)


def test_hybrid_passes_media_force_to_tgdb():
    import inspect
    from scraper import hybrid_scraper
    src = inspect.getsource(hybrid_scraper)
    assert 'apply_tgdb_to_metadata(metadata, tgdb_data, db_game_id, result,\n' \
           '                                           media_force=media_force)' in src
    assert 'fill_only=True,\n                               media_force=force_overwrite)' in src


def test_rawg_fallback_names_the_library_game(monkeypatch):
    from scraper import hybrid_scraper, scrape_rawg
    seen = {}
    monkeypatch.setattr(hybrid_scraper, '_fallback_id', lambda *a, **k: 'r1')
    monkeypatch.setattr(scrape_rawg, 'get_game_details',
                        lambda gid, **k: seen.update(k, gid=gid) or {})
    hybrid_scraper._fetch_rawg({'api_keys': {'rawg_api_key': 'k'}, 'title': 'Tetris',
                                'system_folder': 'gb', 'game_id': 42})
    assert seen == {'gid': 'r1', 'db_game_id': 42}


@pytest.mark.parametrize('call', ['search'])
def test_single_hltb_search_says_the_site_is_down(monkeypatch, call):
    from scraper import hltb_lookup
    from services.hltb_service import HLTBLookup, HLTBNotAnswering

    def down(*a, **k):
        assert k.get('raise_unavailable') is True
        raise hltb_lookup.HLTBUnavailable('down')

    monkeypatch.setattr(hltb_lookup, 'lookup_playtime', down)
    with pytest.raises(HLTBNotAnswering) as e:
        HLTBLookup().search('Tetris', 'gb')
    assert e.value.status_code == 503


def test_bulk_outcomes_name_the_new_skip_reasons():
    import inspect
    from services.jobs import bulk_scrape
    assert {'nothing_new', 'no_source'} <= set(bulk_scrape.OUTCOME_REASONS)
    src = inspect.getsource(bulk_scrape)
    assert "_count('skipped_count', game_id, 'nothing_new', title)" in src
    assert "'no_source' if result.get('no_source') else 'no_updates'" in src


# --- Cold-review fixes ---------------------------------------------------------

from tests.test_batch11_scrape_orchestration import stub_sources  # noqa: F401,E402 — fixture


def test_a_stopped_source_that_answers_empty_is_not_noted(stub_sources, monkeypatch):
    from scraper import scraper_manager as sm
    monkeypatch.setattr(sm, 'search_igdb', lambda *a, **k: [])
    # A stop answers empty; an outage raises (PASS-59-694).
    monkeypatch.setattr(sm, 'search_tgdb', lambda *a, **k: [])
    monkeypatch.setattr(sm.service_limits, 'stopped',
                        lambda name: {'reason': 'limit'} if name == 'tgdb' else None)
    empty = []
    sm.ScraperManager().search_games('Zelda', system_name='SNES', system_folder='snes',
                                     searched_empty=empty)
    assert empty == ['igdb']


def test_overwrite_keeps_the_old_picture_when_finalizing_the_new_fails(tmp_path, monkeypatch):
    from scraper import base_scraper
    from services import image_utils
    from tests.test_batch11_c_scrapers import _png
    from tests.test_pass59_368_scrape_keeps_data import _fake_network
    dest = tmp_path / 'boxart' / '1_tgdb.png'
    dest.parent.mkdir()
    old = _png((255, 0, 0))
    dest.write_bytes(old)
    _fake_network(monkeypatch, _png((0, 0, 255)))

    def broken(*a, **k):
        raise OSError('disk full')
    monkeypatch.setattr(image_utils, 'finalize_downloaded_image', broken)
    assert base_scraper.download_image('https://example.com/x.png', str(dest), overwrite=True) is False
    assert dest.read_bytes() == old
    assert sorted(p.name for p in dest.parent.iterdir()) == ['1_tgdb.png']


def test_a_refused_old_developer_id_does_not_hold_back_a_new_one():
    from scraper import scrape_screenscraper as ss
    from scraper import service_limits
    service_limits.clear()
    try:
        service_limits.remember(ss._dev_note('old-id'), 3600)
        assert ss._usable_dev_creds('old-id', 'pw') == (None, None)
        assert ss._usable_dev_creds('new-id', 'pw') == ('new-id', 'pw')
    finally:
        service_limits.clear()


def test_one_game_auto_scrape_reports_no_source_as_an_error():
    # Source check: the route needs a full scrape to reach this branch.
    import inspect
    from routes import bulk_scrape
    src = inspect.getsource(bulk_scrape)
    assert src.index("result.get('no_source')") < src.index("message=f\"Scraped from")
