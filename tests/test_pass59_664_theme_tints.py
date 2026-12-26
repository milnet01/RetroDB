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


# PASS-59-809: accent text reads at 4.5:1 on its own tint in every theme.
TEXT_BGS = ('--bg-darkest', '--card-bg', '--bg-medium')
MIX = re.compile(r'color-mix\(in srgb,\s*var\((--[a-z0-9-]+)\)\s+(\d+)%,\s*(white|black|transparent)\)')


def _theme_vars(theme):
    """What html carries under this theme: :root, then themes.css's shared
    block, then the theme's own (equal specificity, so the later one wins)."""
    themes = _css('core/themes.css')
    merged = audit_contrast.parse_root_vars(_css('core/variables.css'))
    if theme != 'cyberpunk':
        shared = re.search(r'^\[data-theme\]\s*\{([^}]*)\}', themes, re.M).group(1)
        merged.update(audit_contrast._parse_decl_block(shared))
        merged.update(audit_contrast.parse_theme_vars(themes, theme))
    return merged


def _colour(value, variables):
    """(rgb, alpha) of a colour value: hex, white, black, var() or color-mix()."""
    value = value.replace('!important', '').strip()
    if value in ('white', 'black'):
        return ((255,) * 3 if value == 'white' else (0,) * 3), 1
    if m := MIX.fullmatch(value):
        rgb = _colour(f'var({m[1]})', variables)[0]
        share = int(m[2]) / 100
        if m[3] == 'transparent':
            return rgb, share
        return _over(rgb, share, _colour(m[3], variables)[0]), 1
    if m := re.fullmatch(r'var\((--[a-z0-9-]+)\)', value):
        return _colour(variables[m[1]], variables)
    rgb = audit_contrast.parse_color(value)
    assert rgb, value
    return rgb, 1


def _rule(rel, selector):
    """The declarations of every rule in the file that names the selector."""
    text = read_source(rel)
    if rel.endswith('.html'):
        text = '\n'.join(re.findall(r'<style[^>]*>(.*?)</style>', text, re.S))
    text = re.sub(r'/\*.*?\*/', '', text, flags=re.S)
    decls = {}
    for selectors, body in re.findall(r'([^{};]+)\{([^{}]*)\}', text):
        if selector in (' '.join(s.split()) for s in selectors.split(',')):
            for line in body.split(';'):
                name, _, value = line.partition(':')
                decls[name.strip()] = value.strip()
    assert decls, (rel, selector)
    return decls


def _text_colour(theme, rel, selector):
    themes = _css('core/themes.css')
    value = _rule(rel, selector)['color']
    if theme != 'cyberpunk':  # themes.css may recolour the element itself
        for prefix in ('[data-theme]', f'[data-theme="{theme}"]'):
            for body in re.findall(re.escape(f'{prefix} {selector}') + r'\s*\{([^}]*)\}', themes):
                if m := re.search(r'(?<![-\w])color:\s*([^;]+)', body):
                    value = m[1]
    return value


def _ratios(text_value, background_value, variables, bases=TEXT_BGS):
    """The text's ratio on each tint of the background, over each page colour."""
    tints = [m[0] for m in MIX.finditer(background_value)]
    assert tints, background_value
    text = _colour(text_value, variables)[0]
    out = []
    for base in bases:
        under = _colour(f'var({base})', variables)[0]
        for tint in tints:
            rgb, alpha = _colour(tint, variables)
            out.append(audit_contrast.contrast_ratio(text, _over(rgb, alpha, under)))
    return out


B, BADGES, BTN = 'static/css/', 'static/css/components/badges.css', 'static/css/components/buttons.css'
LIST, SIDE = 'static/css/pages/game-list.css', 'static/css/layout/sidebar.css'
LOGS, TAGS = 'templates/logs.html', 'static/css/components/tags.css'
DETAIL, SETTINGS = 'static/css/pages/game-detail.css', 'templates/settings.html'
# (file, the rule that paints the tint, the rule that colours the text if another)
TINTED = [
    (BADGES, '.badge-danger'), (BADGES, '.badge-purple'), (BADGES, '.game-badge.genre'),
    (BTN, '.btn-danger'), (BTN, '.btn-danger:hover', '.btn-danger'),
    (BTN, '.btn-danger-outline'), (BTN, '.btn-danger-outline:hover', '.btn-danger-outline'),
    (B + 'components/queue-manager.css', '#queueManagerModal .queue-btn.danger:hover'),
    (TAGS, '.genre-tag'), (TAGS, '.genre-option.selected'),
    (B + 'features/game-modals.css', '.gdm-ratings .rating-badge.esrb'),
    (B + 'pages/museum-views.css', '.museum-ai-badge'),
    (B + 'pages/pages.css', '.alert-danger'),
    (SIDE, '.user-indicator-role.admin'), (SIDE, '.user-indicator-rank.rank-tier-6'),
    (SIDE, '.user-indicator-rank.rank-tier-7'), (SIDE, '.user-indicator-rank.rank-tier-8'),
    (LIST, '.bulk-option-label'), (LIST, '.bulk-option-label:hover', '.bulk-option-label'),
    (LIST, '.has-bonus-badge'), (LIST, '.filter-tag-exclude'),
    (LIST, '.filter-mode-btn.active[data-mode="exclude"]'),
    ('templates/compare_games.html', '.slot-remove'),
    ('templates/compare_games.html', '.slot-remove:hover', '.slot-remove'),
    ('templates/systems.html', '.filter-clear-btn'),
    ('templates/systems.html', '.filter-clear-btn:hover', '.filter-clear-btn'),
    ('templates/systems.html', '.system-feature-badge.ra-badge'),
    ('templates/dashboard.html', '.health-pill.bad'),
    ('templates/dashboard.html', '.completion-badge.played'),
    ('templates/login.html', '.user-role.admin'),
    (LOGS, '.category-tab[data-category="rom_tools"].active'),
    (LOGS, '.category-tab[data-category="system"].active'),
    (LOGS, '.log-file-btn.delete-btn:hover'), (LOGS, '.log-reset-btn:hover'),
    (LOGS, '.level-btn[data-level="ERROR"].active'), (LOGS, '.session-badge.error'),
    (DETAIL, '.clz-import-badge'), (DETAIL, '.tag-region'), (DETAIL, '.result-region'),
    (DETAIL, '.source-badge.source-igdb'),
    (SETTINGS, '.log-badge.rom_tools'), (SETTINGS, '.log-badge.image_resize'),
    ('templates/psn_trophy_detail.html', '.trophy-group-divider'),
    ('templates/psn_trophy_detail.html', '.trophy-group-divider.base-game'),
    ('templates/multi_disc_organizer.html', '.system-badge'),
    ('templates/chd_verify.html', '.status-invalid'),
    ('templates/wishlist.html', '.scrape-status.failed'),
    ('templates/wishlist.html', '.wishlist-action-btn.danger:hover'),
    ('templates/tags.html', '.tag-action-btn.danger:hover'),
    ('templates/lists.html', '.list-action-btn.danger:hover'),
    ('templates/list_detail.html', '.list-action-btn.danger:hover'),
    (B + 'features/stat-boxes.css', '.stat-icon'),
]
# The same, for a style= attribute: the file and a piece of the line it is on.
INLINE = [
    ('templates/setup.html', 'id="error-banner"'),
    ('templates/force_change_password.html', 'id="error-message"'),
    ('static/js/all-games-controller.js', "t('Showing Bonus Discs')"),
]


def test_listed_accent_text_reads_on_its_tint_in_every_theme():
    low = []
    for theme in audit_contrast.THEMES:
        variables = _theme_vars(theme)
        for rel, tinted, *coloured in TINTED:
            rule = _rule(rel, tinted)
            worst = min(_ratios(_text_colour(theme, rel, *(coloured or [tinted])),
                                rule.get('background', ''), variables))
            if worst < 4.5:
                low.append((theme, rel, tinted, round(worst, 2)))
        for rel, needle in INLINE:
            lines = read_source(rel).splitlines()
            at = next(i for i, line in enumerate(lines) if needle in line)
            style = next(line for line in reversed(lines[:at + 1]) if 'background' in line)
            text = re.search(r'(?<![-\w])color:\s*(var\([^)]*\))', style)[1]
            back = re.search(r'background:([^;]+)', style)[1]
            worst = min(_ratios(text, back, variables))
            if worst < 4.5:
                low.append((theme, rel, needle, round(worst, 2)))
    assert low == []


def test_delete_screenshot_cross_reads_on_its_disc_in_every_theme():
    low = []
    for theme in audit_contrast.THEMES:
        variables = _theme_vars(theme)
        for selector in ('.screenshot-delete-btn', '.screenshot-delete-btn:hover'):
            disc = _rule(DETAIL, selector)['background']
            themes = _css('core/themes.css')
            if theme != 'cyberpunk' and (m := re.search(
                    r'\[data-theme\] ' + re.escape(selector) + r'\s*\{[^}]*background:\s*([^;]+)', themes)):
                disc = m[1]
            rgb = _colour(disc, variables)[0]  # a see-through disc counts as solid
            ratio = audit_contrast.contrast_ratio((255, 255, 255), rgb)
            if ratio < 4.5:
                low.append((theme, selector, round(ratio, 2)))
    assert low == []


def test_hovered_job_toast_title_reads_on_every_theme():
    """The failed job's title keeps 4.5:1 while the pointer is on the toast."""
    toasts = 'static/css/components/toasts.css'
    hover = _rule(toasts, '.toast-main:hover')['background']
    low = []
    for theme in audit_contrast.THEMES:
        variables = _theme_vars(theme)
        colour = lambda name: _colour(f'var({name})', variables)[0]
        layers = ((0x14, 0x1a, 0x23, 0.95), (30, 40, 55, 0.95))
        if theme != 'cyberpunk':
            layers = [tuple(float(n) for n in re.findall(r'[\d.]+', variables[name]))
                      for name in ('--toast-bg-from', '--toast-bg-to')]
        for layer in layers:
            under = _over(layer[:3], layer[3], colour('--bg-lighter'))
            value = hover.replace('var(--toast-color, var(--primary-cyan))', 'var(--toast-error)')
            if m := re.fullmatch(r'color-mix\(in srgb,\s*(color-mix\(.*\))\s+(\d+)%,\s*transparent\)', value):
                under = _over(_colour(m[1], variables)[0], int(m[2]) / 100, under)
            else:
                rgb, alpha = _colour(value, variables)
                under = _over(rgb, alpha, under)
            ratio = audit_contrast.contrast_ratio(colour('--toast-error'), under)
            if ratio < 4.5:
                low.append((theme, round(ratio, 2)))
    assert low == []


def test_no_style_colours_text_with_a_plain_red_or_purple():
    """Text takes the -text name, which the theme lifts as far as it needs."""
    plain = re.compile(r'(?<![-\w])color:\s*var\(--(neon-red|neon-purple|accent-purple)\)')
    scripts = [(os.path.relpath(f, REPO_ROOT), Path(f).read_text(encoding='utf-8'))
               for f in glob.glob(os.path.join(REPO_ROOT, 'static/js/*.js'))
               if not f.endswith(('.min.js', '.bundle.js'))]
    templates = [(rel, read_source(rel)) for rel, _ in _styled_sources() if rel.endswith('.html')]
    bad = {rel: n for rel, text in [*_styled_sources(), *scripts, *templates]
           if (n := len(plain.findall(text)))}
    assert bad == {}


def test_nothing_names_the_dropped_tint_variables():
    assert not re.search(r'--(green|red|orange|purple)-bg\b', _css('core/variables.css'))


# PASS-59-809: the same, where the colour comes through a variable.
# Accents that have a -text name (text-muted's readable stand-in is text-secondary).
LIFTED = r'(?:neon-red|neon-purple|accent-purple|secondary-magenta|primary-cyan|text-muted)'


def _scripted_sources():
    paths = glob.glob(os.path.join(REPO_ROOT, 'templates/**/*.html'), recursive=True)
    paths += [f for f in glob.glob(os.path.join(REPO_ROOT, 'static/js/*.js'))
              if not f.endswith(('.min.js', '.bundle.js'))]
    for path in paths:
        rel = os.path.relpath(path, REPO_ROOT).replace(os.sep, '/')
        if not rel.startswith('templates/help'):
            yield rel, read_source(rel)


def test_no_script_colours_text_with_a_variable_that_also_tints():
    bad = []
    for rel, text in _scripted_sources():
        # color:${name}  or  color:' + name
        used = set(re.findall(r'''(?<![-\w])color:\s*(?:\$\{|['"]\s*\+\s*)(\w+)''', text))
        for name in used:
            if re.search(rf'color-mix\(in srgb,\s*\$\{{{name}\}}', text):
                bad.append((rel, name, 'also the tint'))
            if re.search(rf'''\b{name}\s*=\s*['"]var\(--{LIFTED}\)''', text):
                bad.append((rel, name, 'a plain accent'))
    assert bad == []


def test_wishlist_priority_text_reads_on_its_tint_in_every_theme():
    html = read_source('templates/wishlist.html')
    priorities = re.findall(r"'color': '(var\(--[a-z-]+\))', 'text': '(var\(--[a-z-]+\))'", html)
    assert len(priorities) == 5
    share = re.search(r'background: color-mix\(in srgb, \$\{color\} (\d+)%', html)[1]
    low = [(theme, text, round(worst, 2))
           for theme in audit_contrast.THEMES for colour, text in priorities
           if (worst := min(_ratios(text, f'color-mix(in srgb, {colour} {share}%, transparent)',
                                    _theme_vars(theme)))) < 4.5]
    assert low == []


# (base rule, the classes that pick its colour)
VARIABLE_BADGES = [
    ('.system-type-badge', ['console', 'handheld', 'computer', 'arcade', 'engine'], '.{}'),
    ('.game-badge.rpcs3-compat', ['playable', 'ingame', 'intro', 'loadable'], '.compat-{}'),
]
AGE_BADGES = ['esrb-e', 'esrb-e10', 'esrb-t', 'esrb-m', 'esrb-ao']


def test_badge_text_set_by_a_variable_reads_on_its_tint_in_every_theme():
    cases = []
    for base, names, suffix in VARIABLE_BADGES:
        cases.append((base, _rule(BADGES, base)))
        cases += [(base + suffix.format(n), {**_rule(BADGES, base), **_rule(BADGES, base + suffix.format(n))})
                  for n in names]
    cases += [(n, {**_rule(BADGES, f'.game-badge.{n}')}) for n in AGE_BADGES]
    low = []
    for theme in audit_contrast.THEMES:
        for name, rule in cases:
            variables = {**_theme_vars(theme), **{k: v for k, v in rule.items() if k.startswith('--')}}
            text = rule['color']
            if m := re.fullmatch(r'var\((--[a-z-]+), var\((--[a-z-]+)\)\)', text):
                text = f'var({m[1] if m[1] in variables else m[2]})'
            if m := re.fullmatch(r'var\((--[a-z-]+)\)', text):
                text = variables[m[1]]
            worst = min(_ratios(text, rule['background'], variables))
            if worst < 4.5:
                low.append((theme, name, round(worst, 2)))
    assert low == []
