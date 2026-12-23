"""PASS-59-802: a figure on a stat card stays on one line and inside the card."""
import re

from tests._util import read_source


def _body(selector):
    css = re.sub(r'/\*.*?\*/', '', read_source('static/css/features/stat-boxes.css'), flags=re.S)
    return ' '.join(body for name, body in re.findall(r'([^{}]+)\{([^{}]*)\}', css)
                    if name.strip() == selector)


def test_a_stat_figure_does_not_wrap():
    assert 'white-space: nowrap' in _body('.stat-value')


def test_every_stat_card_figure_shrinks_to_its_card():
    assert 'container-type: inline-size' in _body('.stat-card')
    assert 'var(--chars, 1)' in _body('.stat-card .stat-value')
    assert '--chars: {{ text|string|length }}' in read_source('templates/_macros/stat_figure.html')
    for page in ('templates/dashboard.html', 'templates/analytics.html'):
        html = read_source(page)
        cards = len(re.findall(r'class="stat-card[ "]', html))
        assert cards and html.count('{{ stat_figure(') == cards, page
        assert 'class="stat-value' not in html, page
