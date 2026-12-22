"""PASS-59-664: accent colours and their tints follow the theme from one place."""
import re
import sys
from pathlib import Path

from tests._util import REPO_ROOT, read_source

sys.path.insert(0, str(Path(REPO_ROOT) / 'scripts'))
import audit_contrast  # noqa: E402

ACCENT_TOKENS = ('--neon-cyan', '--primary-cyan-glow', '--shadow-glow-cyan')
# The default values of --neon-green, -orange, -red and -purple, typed out.
NEON_COPY = re.compile(
    r'rgba?\(\s*(34\s*,\s*197\s*,\s*94|245\s*,\s*158\s*,\s*11|239\s*,\s*68\s*,\s*68'
    r'|168\s*,\s*85\s*,\s*247)|#(22c55e|f59e0b|ef4444|a855f7)\b', re.I)


def _css(rel):
    return re.sub(r'/\*.*?\*/', '', read_source('static/css/' + rel), flags=re.S)


def test_no_theme_types_the_accent_cyan_again():
    themes = _css('core/themes.css')
    for token in ACCENT_TOKENS:
        assert not re.search(rf'{token}\s*:', themes), token
    root = audit_contrast.parse_root_vars(_css('core/variables.css'))
    for token in ACCENT_TOKENS:
        assert 'var(--primary-cyan)' in root[token], token


def test_badge_button_and_tag_tints_copy_no_neon_colour():
    bad = {}
    for rel in ('components/badges.css', 'components/buttons.css', 'components/tags.css'):
        # .platform-vita is the PlayStation platform badge's own colour.
        hits = [line.strip() for line in _css(rel).splitlines()
                if NEON_COPY.search(line) and '.platform-vita' not in line]
        if hits:
            bad[rel] = hits
    assert bad == {}
    root = audit_contrast.parse_root_vars(_css('core/variables.css'))
    for hue in ('green', 'red', 'orange', 'purple'):
        assert f'var(--neon-{hue})' in root[f'--{hue}-bg'], hue


def _over(colour, alpha, background):
    return tuple(round(c * alpha + b * (1 - alpha)) for c, b in zip(colour, background))


def test_the_tinted_hover_states_read_as_well_as_they_did():
    """A theme's lighter red or purple makes a lighter tint than the fixed one
    did, so the text on it is lifted. Where the fixed tint gave 4.5:1, the
    theme's still does."""
    themes = _css('core/themes.css')
    base = audit_contrast.parse_root_vars(_css('core/variables.css'))
    cases = (  # selector, hue, tint strength, the tint's old fixed colour
        ('.btn-danger:hover', 'red', 0.25, (239, 68, 68)),
        ('.btn-danger-outline:hover', 'red', 0.20, (239, 68, 68)),
        ('.genre-option.selected', 'purple', 0.20, (168, 85, 247)),
    )
    failures = []
    for selector, hue, alpha, fixed in cases:
        rule = re.search(rf'\[data-theme\] {re.escape(selector)}[^{{]*\{{([^}}]*)\}}', themes)
        assert rule, selector
        share = int(re.search(rf'var\(--neon-{hue}\) (\d+)%, white', rule.group(1))[1]) / 100
        for theme in audit_contrast.THEMES[1:]:
            merged = {**base, **audit_contrast.parse_theme_vars(themes, theme)}
            colour = lambda name: audit_contrast.parse_color(audit_contrast.resolve(name, merged))
            neon = colour(f'--neon-{hue}')
            text = _over(neon, share, (255, 255, 255))
            for bg in ('--bg-darkest', '--card-bg', '--bg-medium'):
                before = audit_contrast.contrast_ratio(neon, _over(fixed, alpha, colour(bg)))
                after = audit_contrast.contrast_ratio(text, _over(neon, alpha, colour(bg)))
                if before >= 4.5 > after:
                    failures.append((theme, selector, bg, round(after, 2)))
    assert failures == []
