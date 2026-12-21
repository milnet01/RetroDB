"""PASS-59-602: scraper/hltb_lookup.py reads in order, and its comments are true.

L12-F10: lookup_playtime no longer stacks closures over its own locals.
L12-F11, F22: the endpoint comments describe the current token-only init.
L12-F13: 'players' is documented as HLTB's count of users who timed the game.
"""
import ast
import re

from tests._util import REPO_ROOT

PATH = f'{REPO_ROOT}/scraper/hltb_lookup.py'


def _source():
    with open(PATH, encoding='utf-8') as fh:
        return fh.read()


def test_lookup_playtime_defines_no_nested_functions():
    tree = ast.parse(_source())
    func = next(n for n in tree.body
                if isinstance(n, ast.FunctionDef) and n.name == 'lookup_playtime')
    nested = [n.name for n in ast.walk(func)
              if isinstance(n, ast.FunctionDef) and n is not func]
    assert nested == []


def test_good_match_bar_is_one_module_constant():
    # The bar moved to the play-time module with the scorer (PASS-59-786).
    with open(f'{REPO_ROOT}/scraper/playtime_sources.py', encoding='utf-8') as fh:
        src = fh.read()
    assert re.search(r'^GOOD_MATCH = 0\.95$', src, re.M)
    assert src.count('GOOD_MATCH = ') == 1
    assert 'GOOD_MATCH = ' not in _source()


def test_no_comment_claims_init_returns_hp_fingerprint_fields():
    src = _source()
    assert 'returns three fields' not in src
    assert 'token + hpKey + hpVal' not in src


def test_endpoint_comment_names_the_current_endpoint_first():
    src = _source()
    start = src.index('HLTB endpoint')
    block = src[start:start + 900]
    assert block.index('/api/search/site/init') < block.index('/api/bleed/init')


def test_players_is_documented_as_users_who_timed_the_game():
    src = _source()
    at = src.index("'players': found.get('comp_all_count')")
    assert 'timed the game' in src[at - 300:at]
