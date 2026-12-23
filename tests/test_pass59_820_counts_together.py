"""PASS-59-820: a flex row keeps a count and its brackets together."""
import re

from tests._util import read_source


def test_a_bulk_button_wraps_its_label_and_count_as_one():
    html = read_source('templates/_macros/library_controls.html')
    for label, count in (('Scrape Selected', 'selectedCount'), ('Edit Selected', 'selectedEditCount')):
        assert f"<span>{{{{ _('{label}') }}}} (<span id=\"{count}\">0</span>)</span>" in html, label


def test_a_job_notice_shows_its_count_and_percent_as_two_pieces():
    row = re.search(r'<div class="toast-progress-text">(.*?)</div>',
                    read_source('static/js/toast-controller.js'), re.S).group(1)
    depth, pieces = 0, 0
    for tag in re.findall(r'</?span', row):
        pieces += tag == '<span' and depth == 0
        depth += 1 if tag == '<span' else -1
    outside = re.sub(r'<span>.*?</span></span>|<span>\(.*?\)</span>', '', row, flags=re.S).strip()
    assert (pieces, outside) == (2, '')
