"""Batch 12 lane C: wishlist scraper fixes (PASS-59-414, PASS-59-417)."""
import threading

import pytest

from services import wishlist_scraper as ws


class _Conn:
    def __init__(self):
        self.sql = []

    def execute(self, sql, params=()):
        self.sql.append((sql, params))

    def commit(self):
        pass

    def close(self):
        pass


class _Manager:
    def __init__(self):
        self.calls = []

    def search_games(self, title, system_name=None, system_folder=None, limit=10, **kw):
        self.calls.append(kw)
        if len(kw.get('sources') or []) == 1:
            return [{'source': kw['sources'][0], 'id': 9, 'name': title, 'score': 90}]
        return [{'source': 'tgdb', 'id': 1, 'name': title, 'score': 100}]


@pytest.fixture
def env(monkeypatch):
    import scraper.scraper_manager as sm
    import scraper.metadata_merger as mm
    mgr = _Manager()
    conn = _Conn()
    monkeypatch.setattr(sm, 'scraper_manager', mgr)
    monkeypatch.setattr(mm, 'load_scraper_settings', lambda: {'enabled': {}})
    monkeypatch.setattr(ws, 'query', lambda *a, **k: {'id': 5, 'title': 'Game', 'system_id': None,
                                                       'system_name': 'NES'})
    monkeypatch.setattr(ws, 'execute', lambda *a, **k: None)
    monkeypatch.setattr(ws, 'get_db', lambda: conn)
    monkeypatch.setattr(ws, '_set_status', lambda *a: None)
    return mgr, conn


def test_gap_fill_asks_only_the_wanted_source(env, monkeypatch):
    mgr, _ = env
    monkeypatch.setattr(ws, '_apply_source', lambda *a: True)
    ws.scrape_wishlist_item(5)
    first, gap = mgr.calls[0], mgr.calls[1:]
    # The first search asks only the sources it can use (PASS-59-700).
    assert first['sources'] == ['tgdb', 'igdb', 'rawg']
    assert gap and all(len(c['sources']) == 1 for c in gap)
    assert {c['sources'][0] for c in gap} == {'igdb', 'rawg'}


def test_scrape_stops_once_the_three_sources_fields_are_filled(env, monkeypatch):
    mgr, _ = env

    def fill(source, metadata, *a):
        for col in ws._FILLABLE_COLUMNS:
            metadata[col] = 'x'
        return True
    monkeypatch.setattr(ws, '_apply_source', fill)
    ws.scrape_wishlist_item(5)
    # boxart_3d / video / manual stay empty, yet no gap-fill search runs
    assert len(mgr.calls) == 1


def test_wishlist_scrape_defers_the_upscaler(env, monkeypatch):
    from services.image_utils import defer_upscale
    seen = []

    def spy(*a):
        seen.append(defer_upscale.get())
        return True
    monkeypatch.setattr(ws, '_apply_source', spy)
    assert defer_upscale.get() is False
    ws.scrape_wishlist_item(5)
    assert seen and all(seen)
    assert defer_upscale.get() is False


def test_scrape_with_no_source_data_is_failed_and_keeps_source_null(env, monkeypatch):
    _, conn = env
    monkeypatch.setattr(ws, '_apply_source', lambda *a: False)
    out = ws.scrape_wishlist_item(5)
    assert out['status'] == 'failed' and out['success'] is False
    sql, params = conn.sql[-1]
    assert 'failed' in params and 'scraped' not in params
    assert params[-5:-3] == (None, None)  # source, source_id


def test_scrape_with_data_is_still_scraped(env, monkeypatch):
    _, conn = env
    monkeypatch.setattr(ws, '_apply_source', lambda *a: True)
    assert ws.scrape_wishlist_item(5)['status'] == 'scraped'
    assert 'scraped' in conn.sql[-1][1]


def test_second_start_for_the_same_item_runs_no_second_thread(monkeypatch):
    gate, runs = threading.Event(), []
    monkeypatch.setattr(ws, '_set_status', lambda *a: None)
    monkeypatch.setattr(ws, 'scrape_wishlist_item',
                        lambda i: runs.append(i) or gate.wait(5))
    first = ws.scrape_wishlist_item_async(77)
    second = ws.scrape_wishlist_item_async(77)
    other = ws.scrape_wishlist_item_async(78)
    gate.set()
    first.join(5)
    other.join(5)
    assert second is None
    assert sorted(runs) == [77, 78]
    again = ws.scrape_wishlist_item_async(77)
    again.join(5)
    assert runs.count(77) == 2


def test_scrape_all_and_single_scrape_never_overlap(monkeypatch):
    monkeypatch.setattr(ws, '_set_status', lambda *a: None)
    monkeypatch.setattr(ws, 'query', lambda *a, **k: [{'id': 81}, {'id': 82}])
    seen = []

    def scrape(i):
        seen.append(i)
        if i == 82:  # while scrape-all holds 82, a single start is refused
            assert ws.scrape_wishlist_item_async(82) is None
        return {'success': True, 'status': 'scraped'}
    monkeypatch.setattr(ws, 'scrape_wishlist_item', scrape)
    with ws._in_flight_lock:
        ws._in_flight.add(81)  # a single-item scrape of 81 is running
    try:
        assert ws.scrape_unscraped_items() == 1
    finally:
        with ws._in_flight_lock:
            ws._in_flight.discard(81)
    assert seen == [82]
    assert 82 not in ws._in_flight


def test_failed_rescrape_keeps_the_earlier_source(env, monkeypatch):
    _, conn = env
    monkeypatch.setattr(ws, '_apply_source', lambda *a: False)
    ws.scrape_wishlist_item(5)
    sql = conn.sql[-1][0]
    assert 'COALESCE(?, source)' in sql and 'COALESCE(?, source_id)' in sql
