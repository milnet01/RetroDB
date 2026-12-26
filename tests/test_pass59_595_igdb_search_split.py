"""PASS-59-595: the IGDB search is split into named steps.

search_games keeps its behaviour (pinned through a fake igdb_request); the
remaster retry's check and the result formatting each have a name now.
"""
import pytest

import scraper.scrape_igdb as si


def _search(monkeypatch, replies, **kw):
    """Run search_games with igdb_request answering from replies in order."""
    bodies = []

    def request(endpoint, body, token):
        bodies.append(body)
        return replies.pop(0) if replies else []
    monkeypatch.setattr(si, 'igdb_auth', lambda: 'token')
    monkeypatch.setattr(si, 'igdb_request', request)
    monkeypatch.setattr(si, 'get_platform_id', lambda name: 18)
    out = si.search_games('Alan Wake Remastered', 'pc', **kw)
    return out, bodies


def test_good_first_match_does_not_retry(monkeypatch):
    first = [{'id': 1, 'name': 'Alan Wake Remastered', 'platforms': [{'id': 18, 'name': 'NES'}]}]
    out, bodies = _search(monkeypatch, [first])
    assert len(bodies) == 1
    assert out[0]['id'] == '1' and out[0]['platform_match'] is True
    assert out[0]['matched_platform'] == 'NES'


def test_poor_first_match_retries_without_version_filter_and_merges(monkeypatch):
    first = [{'id': 1, 'name': 'Something Else'}]
    second = [{'id': 1, 'name': 'Something Else'}, {'id': 2, 'name': 'Alan Wake Remastered'}]
    out, bodies = _search(monkeypatch, [first, second])
    assert len(bodies) == 2
    assert 'version_parent' in bodies[0] and 'version_parent' not in bodies[1]
    assert [r['id'] for r in out] == ['1', '2']


def test_loose_score_tiers():
    cleaned = si._clean_search_title
    assert si._best_loose_title_score(cleaned("Kirby's Dream"), [{'name': "Kirbys Dream"}]) == 300
    assert si._best_loose_title_score('alan wake', [{'name': 'Alan Wake Remastered'}]) == 250
    assert si._best_loose_title_score('alan wake', [{'name': 'Zelda'}]) == 0
    assert si._best_loose_title_score('final fantasy 2', [{'name': 'Final Fantasy II'}]) == 300


def test_format_search_result_region_and_alt_titles():
    game = {'id': 7, 'name': 'X', 'release_dates': [{'release_region': 5}, {'release_region': 8}],
            'alternative_names': [{'name': ' Ekusu ', 'comment': ' JP '}, {'name': ''}]}
    r = si._format_search_result(game, None)
    assert r['region'] == 'World'
    assert r['alternate_titles'] == [{'title': 'Ekusu', 'region': 'JP'}]
    assert r['platform_match'] is False
    only_jp = si._format_search_result({'id': 8, 'release_dates': [{'release_region': 5}]}, None)
    assert only_jp['region'] == 'Japan'


def test_header_says_igdb_can_be_primary():
    head = open(si.__file__, encoding='utf-8').read()[:900]
    assert 'primary source' in head and 'secondary' in head
