"""PASS-59-753: a big trophy count stays on one line inside its box."""
import re

from tests._util import read_source


def test_each_count_says_how_long_it_is():
    page = read_source('templates/psn_trophies.html')
    values = re.findall(r'<div class="stat-value (?:platinum|gold|silver|bronze)"([^>]*)>', page)
    assert len(values) == 4
    assert all('--chars:' in attrs for attrs in values)


def test_the_count_shrinks_to_its_box_and_the_box_to_its_column():
    css = read_source('templates/psn_trophies.html')
    assert 'calc(100cqi / (var(--chars, 1) * 0.68))' in css
    assert not re.search(r'\.psn-stats-bar \{[^}]*repeat\(\d, 1fr\)', css)
