"""PASS-59-358: a same-named game on another platform no longer wins.

HowLongToBeat lists Altered Beast (PS2, 2005) as "Project Altered Beast", with
"Altered Beast" only in game_alias. The lookup read names alone, so the
unfiltered search's 1988 arcade game won on an exact name. Rows below copy the
fields HLTB's /api/search/site returned on 2026-12-05.
"""
from unittest.mock import patch

from scraper import hltb_lookup, playtime_sources
from services import hltb_service


def _row(game_id, name, year, platforms, alias='', comp_main=3600):
    return {'game_id': game_id, 'game_name': name, 'game_alias': alias,
            'release_world': year, 'profile_platform': platforms,
            'comp_main': comp_main, 'comp_plus': comp_main, 'comp_100': comp_main,
            'comp_all_count': 10}


ARCADE_1988 = _row(409, 'Altered Beast', 1988,
                   'Amiga, Arcade, NES, PlayStation 3, Sega Mega Drive/Genesis', comp_main=3531)
PS2_2005 = _row(25912, 'Project Altered Beast', 2005, 'PlayStation 2',
                alias='Altered Beast, Jūōki: Project Altered Beast', comp_main=32659)
GBA_2002 = _row(410, 'Altered Beast: Guardian of the Realms', 2002, 'Game Boy Advance')


def _fake_site(rows):
    """A stand-in for _search_hltb that applies HLTB's platform and year filters."""
    def search(title, platform='', year=None):
        found = rows
        if platform:
            found = [r for r in found if hltb_lookup.on_platform(platform, r['profile_platform'])]
        if year:
            found = [r for r in found if str(r['release_world']) == str(year)]
        return list(found)
    return search


def _lookup(rows, title, folder, year=None):
    with patch.object(hltb_lookup, '_search_hltb', side_effect=_fake_site(rows)):
        return hltb_lookup.lookup_playtime(title, folder, year=year)


def test_ps2_altered_beast_gets_the_ps2_game():
    result = _lookup([ARCADE_1988, PS2_2005, GBA_2002], 'Altered Beast', 'ps2', '2005')
    assert result['game_id'] == 25912
    assert result['platform_mismatch'] is False
    assert result['match_confidence'] == 100
    assert not result.get('choices')


def test_own_platform_beats_an_exact_name_elsewhere():
    """Without a year the platform still decides."""
    result = _lookup([ARCADE_1988, PS2_2005], 'Altered Beast', 'ps2')
    assert result['game_id'] == 25912


def test_same_platform_takes_the_nearest_year():
    rows = [_row(1, 'Foo', 1991, 'PlayStation 2'), _row(2, 'Foo', 2004, 'PlayStation 2')]
    assert _lookup(rows, 'Foo', 'ps2', '2005')['game_id'] == 2


def test_several_same_named_games_off_platform_are_offered_as_choices():
    rows = [_row(1, 'Foo', 1988, 'Arcade'), _row(2, 'Foo', 2003, 'PC'), _row(3, 'Foobar', 2004, 'PC')]
    result = _lookup(rows, 'Foo', 'ps2', '2005')
    assert result['platform_mismatch'] is True
    assert result['game_id'] == 2  # nearest year first
    assert [c['game_id'] for c in result['choices']] == [2, 1]
    assert result['choices'][1]['release_world'] == 1988
    assert result['choices'][1]['match_platform'] == 'Arcade'


def test_own_platform_wins_when_the_site_ignores_its_filter():
    """The platform must win on rank alone: the arcade game comes first, and
    with no year to go by nothing else tells them apart."""
    rows = [ARCADE_1988, PS2_2005]
    with patch.object(hltb_lookup, '_search_hltb', side_effect=lambda *a, **k: list(rows)):
        result = hltb_lookup.lookup_playtime('Altered Beast', 'ps2')
    assert result['game_id'] == 25912


def test_a_same_year_game_elsewhere_still_lists_the_others():
    """The year-only search finds one same-named game on another platform; the
    wider search must still run, or the 1988 game is never offered."""
    rows = [_row(1, 'Foo', 1988, 'Arcade'), _row(2, 'Foo', 2005, 'PC')]
    result = _lookup(rows, 'Foo', 'ps2', '2005')
    assert [c['game_id'] for c in result.get('choices', [])] == [2, 1]


def test_one_same_named_game_off_platform_is_no_choice():
    result = _lookup([_row(1, 'Foo', 1988, 'Arcade')], 'Foo', 'ps2', '2005')
    assert result['platform_mismatch'] is True
    assert not result.get('choices')


def test_search_passes_the_choices_to_the_page():
    rows = [_row(1, 'Foo', 1988, 'Arcade'), _row(2, 'Foo', 2003, 'PC')]
    with patch.object(hltb_lookup, '_search_hltb', side_effect=_fake_site(rows)):
        found = hltb_lookup.lookup_playtime('Foo', 'ps2', year='2005')
    with patch.object(playtime_sources, 'lookup_playtime', lambda *a, **k: found):
        result = hltb_service.HLTBLookup().search('Foo', 'ps2', year='2005')
    assert [c['hltb_id'] for c in result['choices']] == [2, 1]
    first = result['choices'][0]
    assert first['release_year'] == 2003 and first['match_platform'] == 'PC'
    assert first['main_story'] == '1 hrs' and first['platform_mismatch'] is True
