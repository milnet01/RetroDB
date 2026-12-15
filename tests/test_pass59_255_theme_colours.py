"""PASS-59-255: page styles use the theme's colour, never the Cyberpunk cyan by value."""
import glob
import os
import re

from tests._util import REPO_ROOT, read_source

# rgba(76, 201, 240, …) or #4cc9f0 (also %234cc9f0 in a data: URL), except
# as a var() fallback. Drop-down arrows use var(--select-arrow) (PASS-59-334).
FIXED = re.compile(r'rgba\(\s*(76\s*,\s*201\s*,\s*240|20\s*,\s*26\s*,\s*35)'
                   r'|(?<!--primary-cyan, )#4cc9f0|%234cc9f0', re.I)
# The swatches show one theme's or one tag's own colour, whatever theme is on.
SWATCH = re.compile(r'class="(theme-swatch|tag-color-swatch|tag-pill)')


def _hits(text):
    return [line.strip() for line in text.splitlines() if FIXED.search(line) and not SWATCH.search(line)]


def _repo_files(pattern):
    """Files under the repo whatever the working folder, never an empty list."""
    files = sorted(glob.glob(os.path.join(REPO_ROOT, pattern), recursive=True))
    assert files, f'no files match {pattern} under {REPO_ROOT}'
    return files


def test_stylesheets_name_no_fixed_cyan():
    skip = {os.path.join(REPO_ROOT, 'static/css/core/variables.css'),
            os.path.join(REPO_ROOT, 'static/css/core/themes.css')}
    css = [f for f in _repo_files('static/css/*/*.css') if f not in skip]
    assert len(css) > 10
    bad = {f: _hits(open(f, encoding='utf-8').read()) for f in css}
    assert {f: h for f, h in bad.items() if h} == {}


def test_page_styles_name_no_fixed_cyan():
    bad = {}
    pages = _repo_files('templates/**/*.html')
    assert len(pages) > 10
    for f in pages:
        html = open(f, encoding='utf-8').read()
        styles = re.findall(r'<style[^>]*>(.*?)</style>', html, re.S)
        styles += re.findall(r'<[^>]*style="[^"]*"[^>]*>', html)
        hits = [h for s in styles for h in _hits(s)]
        if hits:
            bad[f] = hits
    assert bad == {}


def test_the_analytics_charts_take_the_theme_colours():
    # Chart.js cannot read CSS variables; the page reads them as it builds the charts.
    html = read_source('templates/analytics.html')
    assert "themeColor('--primary-cyan'" in html
    assert _hits(html) == []


def test_wishlist_badges_mix_a_valid_colour():
    # `${color}20` on a var() colour is not CSS, so the badge lost its background.
    html = read_source('templates/wishlist.html')
    assert '${color}20' not in html and '${color}40' not in html


def test_the_cyan_background_tokens_follow_the_theme():
    css = read_source('static/css/core/variables.css')
    for token in ('--cyan-bg', '--cyan-bg-light', '--cyan-bg-strong'):
        value = re.search(rf'{token}:\s*([^;]+);', css).group(1)
        assert 'var(--primary-cyan)' in value, token
