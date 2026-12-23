"""PASS-59-664: accent colours and their tints follow the theme from one place."""
import glob
import os
import re
import sys
from pathlib import Path

from tests._util import REPO_ROOT, read_source

sys.path.insert(0, str(Path(REPO_ROOT) / 'scripts'))
import audit_contrast  # noqa: E402

ACCENT_TOKENS = ('--neon-cyan', '--primary-cyan-glow', '--shadow-glow-cyan',
                 '--secondary-magenta-glow', '--shadow-glow-magenta')
# The default values of --neon-green, -orange, -red and -purple, --primary-cyan,
# --secondary-magenta and --accent-purple, typed out.
NEON_COPY = re.compile(
    r'rgba?\(\s*(34\s*,\s*197\s*,\s*94|245\s*,\s*158\s*,\s*11|239\s*,\s*68\s*,\s*68'
    r'|168\s*,\s*85\s*,\s*247|76\s*,\s*201\s*,\s*240|247\s*,\s*37\s*,\s*133|114\s*,\s*9\s*,\s*183)'
    r'|(#|%23)(22c55e|f59e0b|ef4444|a855f7|4cc9f0|f72585|7209b7)([0-9a-f]{2})?\b', re.I)
# Lines that may type one of those colours: the file they are in, and a piece
# of the line. Each is a colour that does not stand for the theme's accent.
DELIBERATE = {
    # the names' own definitions, and the age rating boards' colours
    'static/css/core/variables.css': (
        '--primary-cyan:', '--secondary-magenta:', '--accent-purple:', '--neon-', '--toast-', '--rating-age-'),
    'static/css/components/badges.css': ('.platform-vita',),  # PlayStation's own
    'templates/tags.html': ('tag-color-swatch',),  # the colours a tag can be given
    'templates/_settings_tabs/account.html': ('theme-swatch',),  # each theme's preview
}


def _css(rel):
    return re.sub(r'/\*.*?\*/', '', read_source('static/css/' + rel), flags=re.S)


def test_no_theme_types_an_accent_or_its_glow_again():
    themes = _css('core/themes.css')
    for token in ACCENT_TOKENS:
        assert not re.search(rf'{token}\s*:', themes), token
    root = audit_contrast.parse_root_vars(_css('core/variables.css'))
    for token in ACCENT_TOKENS:
        source = '--secondary-magenta' if 'magenta' in token else '--primary-cyan'
        assert f'var({source})' in root[token], token


def _styled_sources():
    """Each stylesheet, and each template's <style> blocks and style= attributes,
    as (path, text). themes.css holds the themes' own colours."""
    def files(pattern):
        found = glob.glob(os.path.join(REPO_ROOT, pattern), recursive=True)
        assert found, pattern
        return sorted(os.path.relpath(f, REPO_ROOT).replace(os.sep, '/') for f in found)

    for rel in files('static/css/**/*.css'):
        if not rel.endswith(('.min.css', 'core/themes.css')):
            yield rel, re.sub(r'/\*.*?\*/', '', read_source(rel), flags=re.S)
    for rel in files('templates/**/*.html'):
        html = read_source(rel)
        styles = re.findall(r'<style[^>]*>(.*?)</style>', html, re.S)
        styles += re.findall(r'<[^<>]*\sstyle="[^"]*"[^<>]*>', html)
        yield rel, '\n'.join(styles)


def test_no_style_types_an_accent_colour():
    bad = {}
    for rel, text in _styled_sources():
        allowed = DELIBERATE.get(rel, ())
        hits = [line.strip()[:120] for line in text.splitlines()
                if NEON_COPY.search(line) and not any(a in line for a in allowed)]
        if hits:
            bad[rel] = hits
    assert bad == {}


TOASTS = ('success', 'error', 'warning', 'info')


def test_toast_status_colours_are_the_same_in_every_theme():
    themes = _css('core/themes.css')
    root = audit_contrast.parse_root_vars(_css('core/variables.css'))
    for kind in TOASTS:
        assert audit_contrast.parse_color(root[f'--toast-{kind}']), kind
        assert f'--toast-{kind}:' not in themes, kind
    # The rules that say what happened. The other rules colour a job by name.
    status = re.compile(r'\.notification-(success|error|warning|info)|\.paused|is-paused'
                        r'|\.pause:hover|\.cancel:hover|\.toast-completed|stat[-.](success|failed|skipped)')
    rules = [(sel.strip(), body) for sel, body in
             re.findall(r'([^{}]+)\{([^{}]*)\}', _css('components/toasts.css'))
             if status.search(sel)]
    assert len(rules) >= 10
    theme_names = re.compile(r'var\(--(neon|primary|secondary|status|accent)')
    assert [sel for sel, body in rules if theme_names.search(body)] == []


def test_job_toasts_take_their_status_colours_from_the_fixed_names():
    js = read_source('static/js/toast-controller.js')
    for name, token in (('completedColor', '--toast-success'), ('pausedColor', '--toast-warning')):
        values = re.findall(rf"{name}: '([^']+)'", js)
        assert values and set(values) == {f'var({token})'}, name
    assert "failedText ? 'var(--toast-error)'" in js
    assert re.search(r"summary\.failed \? 'var\(--toast-warning\)' : 'var\(--toast-success\)'",
                     read_source('static/js/bulk-scrape-outcomes.js'))


def test_toast_status_text_reads_on_every_theme():
    """4.5:1 on each theme's toast, over the lightest page behind it."""
    themes = _css('core/themes.css')
    base = audit_contrast.parse_root_vars(_css('core/variables.css'))
    default_toast = ((0x14, 0x1a, 0x23, 0.95), (30, 40, 55, 0.95),
                     (25, 30, 40, 0.90), (35, 45, 60, 0.90))
    low = []
    for theme in audit_contrast.THEMES:
        over = {} if theme == 'cyberpunk' else audit_contrast.parse_theme_vars(themes, theme)
        merged = {**base, **over}
        colour = lambda name: audit_contrast.parse_color(audit_contrast.resolve(name, merged))
        layers = default_toast
        if over:
            layers = [tuple(float(n) for n in re.findall(r'[\d.]+', over[name]))
                      for name in ('--toast-bg-from', '--toast-bg-to',
                                   '--toast-queued-bg-from', '--toast-queued-bg-to')]
        backgrounds = [_over(layer[:3], layer[3], colour('--bg-lighter')) for layer in layers]
        backgrounds.append(colour('--card-bg'))  # the pop-up notification's
        for kind in TOASTS:
            worst = min(audit_contrast.contrast_ratio(colour(f'--toast-{kind}'), b)
                        for b in backgrounds)
            if worst < 4.5:
                low.append((theme, kind, round(worst, 2)))
    assert low == []


def _over(colour, alpha, background):
    return tuple(round(c * alpha + b * (1 - alpha)) for c, b in zip(colour, background))


def test_accent_text_on_its_own_tint_reads_as_well_as_it_did():
    """A theme's accent can be lighter or darker than the default's, and its
    tint moves with it, so themed pages lift the text. Where the old fixed tint
    gave 4.5:1, the theme's still does."""
    themes = _css('core/themes.css')
    root = _css('core/variables.css')
    base = audit_contrast.parse_root_vars(root)
    cases = (  # accent, the tint's old fixed colour, its strongest use
        ('neon-red', (239, 68, 68), 0.25),
        ('neon-purple', (168, 85, 247), 0.22),
    )
    failures = []
    for accent, fixed, alpha in cases:
        assert base[f'--{accent}-text'] == f'var(--{accent})'  # default: no lift
        share = int(re.search(rf'--{accent}-text: color-mix\(in srgb, var\(--{accent}\) (\d+)%, white',
                              themes).group(1)) / 100
        for theme in audit_contrast.THEMES[1:]:
            merged = {**base, **audit_contrast.parse_theme_vars(themes, theme)}
            colour = lambda name: audit_contrast.parse_color(audit_contrast.resolve(name, merged))
            neon = colour(f'--{accent}')
            text = _over(neon, share, (255, 255, 255))
            for bg in ('--bg-darkest', '--card-bg'):
                before = audit_contrast.contrast_ratio(neon, _over(fixed, alpha, colour(bg)))
                after = audit_contrast.contrast_ratio(text, _over(neon, alpha, colour(bg)))
                if before >= 4.5 > after:
                    failures.append((theme, accent, bg, round(after, 2)))
    assert failures == []


def test_nothing_names_the_dropped_tint_variables():
    assert not re.search(r'--(green|red|orange|purple)-bg\b', _css('core/variables.css'))
