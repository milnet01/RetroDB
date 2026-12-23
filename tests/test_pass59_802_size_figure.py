"""PASS-59-802: a size on a stat card stays on one line and inside the card."""
import re

from tests._util import read_source


def _body(selector):
    css = re.sub(r'/\*.*?\*/', '', read_source('static/css/features/stat-boxes.css'), flags=re.S)
    return ' '.join(body for name, body in re.findall(r'([^{}]+)\{([^{}]*)\}', css)
                    if name.strip() == selector)


def test_a_stat_figure_does_not_wrap():
    assert 'white-space: nowrap' in _body('.stat-value')


def test_a_size_figure_shrinks_to_its_card():
    assert 'container-type: inline-size' in _body('.stat-card')
    assert 'var(--chars)' in _body('.stat-card .stat-value.stat-value-size')
    for page in ('templates/dashboard.html', 'templates/analytics.html'):
        line = next(x for x in read_source(page).splitlines()
                    if 'stat-value' in x and 'storage' in x and '<div' in x)
        assert 'stat-value-size' in line and '--chars' in line, page
