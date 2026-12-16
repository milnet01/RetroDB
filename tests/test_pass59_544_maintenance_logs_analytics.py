"""PASS-59-544: one rule in one place for cache clearing, the log-name guard,
the comma-list counts and the rating columns."""
import os
import sqlite3

import pytest

import log_manager
from services import analytics

H = 'X-CSRF-Token'


@pytest.fixture
def lib(admin_test_client):
    import app  # noqa: F401 — builds the throwaway schema
    conn = sqlite3.connect(os.environ['RETRODB_DB_PATH'])
    conn.execute("INSERT OR IGNORE INTO systems (name, folder) VALUES ('Test 544', 'p544_sys')")
    sid = conn.execute("SELECT id FROM systems WHERE folder = 'p544_sys'").fetchone()[0]

    def add(rom_path, title='G544', **cols):
        cols = {'system_id': sid, 'title': title, 'rom_path': rom_path, **cols}
        conn.execute(f"INSERT INTO games ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                     tuple(cols.values()))
        conn.commit()
    yield add
    conn.execute("DELETE FROM games WHERE system_id = ?", (sid,))
    conn.execute("DELETE FROM systems WHERE id = ?", (sid,))
    conn.commit()
    conn.close()


@pytest.fixture
def cache_calls(monkeypatch):
    import routes.maintenance as maint
    calls = []
    monkeypatch.setattr(maint, 'invalidate_analytics_cache', lambda: calls.append('analytics'))
    monkeypatch.setattr(maint, 'invalidate_filter_cache', lambda: calls.append('filters'))
    return calls


def test_clear_clz_clears_both_caches(lib, admin_test_client, cache_calls):
    lib('clz_import/544-a', title='Clz544')
    client, csrf = admin_test_client()
    assert client.post('/api/clear-clz-imports', headers={H: csrf}).get_json()['removed'] >= 1
    assert sorted(cache_calls) == ['analytics', 'filters']


def test_clean_missing_clears_both_caches(lib, admin_test_client, cache_calls, tmp_path):
    (tmp_path / 'present.nes').write_bytes(b'x')   # the folder is really there
    lib(str(tmp_path / 'deleted.nes'), title='Gone544')
    client, csrf = admin_test_client()
    assert client.post('/api/clean-missing-roms', headers={H: csrf}).get_json()['removed'] >= 1
    assert sorted(cache_calls) == ['analytics', 'filters']


def test_scan_clears_both_caches(admin_test_client, monkeypatch, cache_calls):
    import scraper.scan_roms as scan_mod
    monkeypatch.setattr(scan_mod, 'scan_roms', lambda failed=None: 3)
    client, csrf = admin_test_client()
    assert client.post('/api/scan', headers={H: csrf}).get_json()['new_games'] == 3
    assert sorted(cache_calls) == ['analytics', 'filters']


def test_every_log_route_refuses_a_bad_name_the_same_way(
        tmp_path, monkeypatch, admin_test_client):
    monkeypatch.setattr(log_manager, 'LOGS_DIR', str(tmp_path))
    client, _csrf = admin_test_client()
    for route in ('content', 'download', 'view'):
        # outside VALID_PREFIXES: 403 on all (the compat view used to say 400)
        assert client.get(f'/api/logs/{route}/other_2026.log').status_code == 403, route
        # a prefix followed by ".." is a path trick: 400 on all (content skipped the check)
        assert client.get(f'/api/logs/{route}/scraping_..x.log').status_code == 400, route


def test_old_system_log_is_still_readable(tmp_path, monkeypatch, admin_test_client):
    monkeypatch.setattr(log_manager, 'LOGS_DIR', str(tmp_path))
    (tmp_path / 'system_2026-01-01.log').write_text('old\n')
    client, _csrf = admin_test_client()
    assert client.get('/api/logs/content/system_2026-01-01.log').status_code == 200


def test_count_listed_values_splits_strips_and_ranks(lib):
    lib('/r/a.nes', genre='RPG, Action', region='USA')
    lib('/r/b.nes', genre='Action,  ,RPG,Puzzle', region='')
    lib('/r/c.nes', genre='Action')
    labels, counts = analytics._count_listed_values('genre')
    assert (labels[:2], counts[:2]) == (['Action', 'RPG'], [3, 2])
    assert 'Puzzle' in labels and '' not in labels
    assert len(analytics._count_listed_values('genre', 1)[0]) == 1
    assert analytics._count_listed_values('region')[0] == ['USA']


def test_no_rating_count_follows_rating_system_keys(lib, monkeypatch):
    lib('/r/china.nes', title='China544', china_rating='8+')
    before = analytics._get_rating_data()[7]
    # A board dropped from RATING_SYSTEM_KEYS no longer counts as a rating.
    monkeypatch.setattr(analytics, 'RATING_SYSTEM_KEYS',
                        [k for k in analytics.RATING_SYSTEM_KEYS if k != 'china'])
    after = analytics._get_rating_data()[7]
    assert after == before + 1
