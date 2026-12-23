"""PASS-59-707: busy labels on the trophy and achievement pages are translated."""
import re

import pytest

from tests._util import read_source

PAGES = ('achievement_game', 'steam_achievement_game', 'xbox_achievement_game',
         'local_trophy_detail', 'collector_trophies', 'psn_trophy_detail')


@pytest.mark.parametrize('page', PAGES)
def test_no_busy_label_is_an_english_literal(page):
    bare = [line.strip() for line in read_source(f'templates/{page}.html').splitlines()
            if re.search(r'(Refreshing|Syncing|Starting|Searching)\.\.\.', line)
            and '_(' not in line and not line.strip().startswith(('//', '{#', '<!--'))]
    assert not bare, bare
