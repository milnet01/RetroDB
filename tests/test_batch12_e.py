"""Batch 12 (E): review findings PASS-59-436 A16#2, 3, 5, 9, 10, 11, 12, 13, 14."""
import json
import re
from pathlib import Path

import pytest

from services import analytics, normalization, release_dates
from tests._versions_util import vdb  # noqa: F401  (fixture)
from tests.test_pass59_205_esde_merge import library  # noqa: F401  (fixture)
from tests.test_pass59_242_user_edits import _ai_fill, _history
from tests._util import REPO_ROOT as _ROOT

REPO_ROOT = Path(_ROOT)


def test_tzdata_is_installed_on_windows_and_locked():
    # A16#2: Windows has no time-zone database, so ZoneInfo fails without tzdata.
    assert re.search(r'^tzdata\b.*win32', (REPO_ROOT / 'requirements.txt').read_text(), re.M)
    assert re.search(r'^tzdata==.*win32.*\\$', (REPO_ROOT / 'requirements.lock').read_text(), re.M)


def test_compound_genre_suggests_canonical_names_only(vdb):
    # A16#3: "Vertical" is a perspective word; it must not land in genre.
    vdb.game('Mixed12e', genre="Shoot'em Up / Vertical")
    vdb.game('OnlyMove12e', genre='Vertical / Zzzunknown12e')
    normalization.invalidate_normalization_cache()
    rows = {r['value']: r for r in normalization.get_unique_values('genre')}
    mixed = rows["Shoot'em Up / Vertical"]
    assert mixed['suggested'] == 'Shoot-em-up' and mixed['needs_change']
    nothing = rows['Vertical / Zzzunknown12e']
    assert nothing['needs_change'] is False
    assert nothing['suggested'] == 'Vertical / Zzzunknown12e'


def test_analytics_returns_keys_not_english_labels(vdb):
    # A16#5: the context cache is shared across locales; the template words them.
    vdb.game('Dec12e', release_date='1994-05-01', players=3)
    assert all(isinstance(d, int) for d in analytics._get_decade_data()[0])
    assert 1990 in analytics._get_decade_data()[0]
    assert set(analytics._get_playtime_data()[0]) == {
        'lt5', '5-10', '10-20', '20-40', '40-60', '60-100', '100+'}
    player_labels = analytics._get_gameplay_data()[6]
    assert '3-4' in player_labels and set(player_labels) <= {'1', '2', '3-4', '5+'}


def test_top_rating_is_none_when_no_game_has_one(monkeypatch):
    monkeypatch.setattr(analytics, 'query', lambda *a, **k: [] if not k.get('one') else {'count': 0})
    assert analytics._get_rating_data()[5] is None


def test_analytics_template_words_the_keys():
    html = (REPO_ROOT / 'templates' / 'analytics.html').read_text()
    assert "_('%(decade)ss'" in html and 'player_group_names[k]' in html
    assert 'length_bucket_names[k]' in html and "top_rating or _('N/A')" in html


def test_all_platform_sales_list_a_version_group_once(vdb):
    # A16#9: regional versions carry different titles but one version group.
    group = vdb.conn.execute("INSERT INTO version_groups (created_at) VALUES ('x')").lastrowid
    vdb.conn.commit()
    sales = json.dumps({'units': 9_000_000_000_000, 'platforms': 'All'})
    for title in ('Regional Title One 12e', 'Zweiter Titel 12e'):
        vdb.game(title, sales_all_platforms=sales, version_group_id=group)
    listed = [g['title'] for g in analytics._get_sales_data()[2] if g['title'].endswith('12e')]
    assert len(listed) == 1


@pytest.fixture
def cache_drops(monkeypatch):
    calls = []
    monkeypatch.setattr('services.game_query.invalidate_filter_cache', lambda: calls.append('filter'))
    monkeypatch.setattr('services.analytics.invalidate_analytics_cache', lambda: calls.append('analytics'))
    return calls


def test_renaming_names_drops_the_filter_and_analytics_caches(vdb, cache_drops):
    # A16#10 (normalization side)
    vdb.game('Pub12e', publisher='Acme12e')
    vdb.game('Pub12e b', publisher='ACME12e')
    normalization.apply_spellings('publisher', [{'chosen': 'Acme12e', 'names': ['ACME12e']}])
    assert {'filter', 'analytics'} <= set(cache_drops)
    del cache_drops[:]
    normalization.merge_companies('Acme12e', ['Acmeco12e'])
    assert {'filter', 'analytics'} <= set(cache_drops)
    normalization.apply_normalization('genre', [])
    assert 'filter' in cache_drops


def test_saving_play_time_drops_the_filter_and_analytics_caches(vdb, cache_drops):
    from services.hltb_service import lookup_service
    gid = vdb.game('Hltb12e')
    lookup_service.save_result(gid, {'playtime': '10 Hours'})
    assert {'filter', 'analytics'} <= set(cache_drops)
    del cache_drops[:]
    lookup_service.clear(gid)
    assert {'filter', 'analytics'} <= set(cache_drops)


def test_company_alias_cache_cleared_mid_read_does_not_raise(monkeypatch):
    # A16#11: another thread clears the cache between the check and the reads.
    class Vanishing(dict):
        def __bool__(self):
            self.clear()
            return True

    cache = Vanishing(map={'x': 'X'}, time=10 ** 12)
    monkeypatch.setattr(normalization, '_company_alias_cache', cache)
    assert normalization.company_aliases() is not None


def test_a_description_line_starting_with_hash_number_keeps_it():
    # A16#12
    assert normalization.clean_description('#1 best-selling game') == '#1 best-selling game'
    assert normalization.clean_description('## Heading\nbody') == 'Heading\nbody'


@pytest.mark.parametrize('order', [('2002', '2002-11-17'), ('2002-11-17', '2002')])
def test_a_region_listed_twice_keeps_the_fuller_date(order):
    # A16#13
    def entry(date):
        year = int(date[:4])
        if len(date) == 4:
            return {'release_region': 5, 'date_format': 2, 'y': year}
        return {'release_region': 5, 'date_format': 0, 'y': year, 'date': 1037491200}
    found = release_dates.igdb_regional_dates([entry(d) for d in order])
    assert found == {'JP': '2002-11-17'}


def test_ai_fill_keeps_a_franchise_typed_as_standalone(library, monkeypatch):
    # A16#14
    library.add_game(franchise='Standalone', scrape_history=_history('franchise (manual)'))
    _ai_fill(monkeypatch, {'franchise': 'Standalone'})
    assert library.row()['franchise'] == 'Standalone'


def test_score_scatter_keeps_a_low_user_score(monkeypatch):
    from services import analytics
    monkeypatch.setattr(analytics, 'query', lambda *a, **k: [
        {'title': 'Low', 'critic_score': 70, 'user_score': 8}])
    point = analytics._get_score_scatter()[0]
    assert 8 in point.values() and 80 not in point.values()
