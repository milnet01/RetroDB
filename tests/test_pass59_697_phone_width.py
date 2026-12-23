"""PASS-59-697: translated text and buttons keep a page within a phone's width."""
import re

from tests._util import read_source


def _rules(rel):
    css = re.sub(r'/\*.*?\*/', '', read_source(rel), flags=re.S)
    return [(' '.join(names.split()), body) for names, body in re.findall(r'([^{}]+)\{([^{}]*)\}', css)]


def _body(rel, names):
    return ''.join(body for found, body in _rules(rel) if found == names)


def test_header_buttons_wrap():
    assert 'flex-wrap: wrap' in _body('static/css/core/typography.css', '.page-actions')


def test_a_long_title_word_breaks():
    assert any(names == '.page-title' and 'overflow-wrap: anywhere' in body
               for names, body in _rules('static/css/layout/responsive.css'))


def test_a_hidden_tab_label_stays_inside_its_tab():
    body = _body('static/css/layout/responsive.css',
                 '.tool-tab, .dashboard-nav-link, .analytics-nav-link')
    assert 'position: relative' in body


def test_a_long_chart_heading_breaks():
    assert any('.metadata-radar-section h4' in names and 'overflow-wrap: anywhere' in body
               for names, body in _rules('templates/analytics.html'))
