"""PASS-59-752: the PSN profile bar and mini-badges are styled in trophies.css only."""
import re

from tests._util import read_source

SELECTOR = re.compile(r'\.(psn-profile-bar|psn-avatar|trophy-mini-badge|tmb-\w+)(?![-\w])[^{}]*\{')


def test_the_page_keeps_no_copy():
    page = read_source('templates/psn_trophies.html')
    styles = '\n'.join(re.findall(r'<style>(.*?)</style>', page, re.S))
    assert not SELECTOR.findall(styles)


def test_the_shared_file_holds_the_look_that_showed():
    css = read_source('static/css/features/trophies.css')
    for text in ('border: 2px solid var(--accent-psn);', 'gap: var(--spacing-md);',
                 'border: 1px solid color-mix(in srgb, var(--trophy-gold) 25%, transparent);',
                 '.trophy-mini-badge .t-icon', '.psn-avatar img'):
        assert text in css, text
