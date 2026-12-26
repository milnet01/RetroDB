#!/usr/bin/env python3
"""
RetroDB CSS Build Script
Concatenates and minifies all modular CSS files into a single production file.

Usage:
    python build_css.py         # Build main.min.css (minified)
    python build_css.py --dev   # Just verify all files exist
    python build_css.py --no-minify  # Concatenate without minifying
    python build_css.py --force      # Rebuild even when up to date
"""

import re
import sys
from pathlib import Path

from build_js import (_content_hash, manifest_holds, outputs_hold,
                      update_manifest_entries)

# CSS files in load order: later files override earlier ones
CSS_ORDER = [
    # 1. Core
    'core/variables.css',
    'core/reset.css',
    'core/typography.css',
    'core/themes.css',

    # 2. Layout
    'layout/layout.css',
    'layout/sidebar.css',

    # 3. Base Components
    'components/buttons.css',
    'components/forms.css',
    'components/cards.css',
    'components/badges.css',
    'components/tables.css',
    'components/tabs.css',
    'components/modals.css',
    'components/toasts.css',
    'components/progress.css',
    'components/tags.css',
    'components/queue-manager.css',
    'components/launch-indicator.css',
    'components/global-search.css',

    # 4. Features
    'features/game-cards.css',
    'features/game-modals.css',
    'features/trophies.css',
    'features/achievements.css',
    'features/stat-boxes.css',
    'features/filters.css',
    'features/hltb.css',
    'features/manual-reader.css',
    'features/updates.css',
    'features/review-groups.css',

    # 5. Pages
    'pages/game-list.css',
    'pages/pages.css',
    'pages/museum-views.css',

    # 6. Effects
    'effects/backgrounds.css',
    'effects/animations.css',

    # 7. Utilities
    'utilities.css',

    # 8. Phone header and bottom bar (overrides fixed-bottom components)
    'layout/mobile-nav.css',

    # 9. Responsive (last)
    'layout/responsive.css',
]

def get_css_dir():
    """Get the CSS directory path."""
    script_dir = Path(__file__).parent
    return script_dir / 'static' / 'css'

def verify_files():
    """Verify all CSS files exist."""
    css_dir = get_css_dir()
    missing = []

    for css_file in CSS_ORDER:
        path = css_dir / css_file
        if not path.exists():
            missing.append(css_file)

    return missing


def render_bundle(css_dir, do_minify=True):
    """The text a build writes to main.min.css; a missing source is left out."""
    combined = '\n'.join(
        (css_dir / name).read_text(encoding='utf-8')
        for name in CSS_ORDER if (css_dir / name).exists())
    return minify_css(combined) if do_minify else combined


def _hashes(css_dir):
    """The cache-bust entries for main.min.css and the files served on their
    own (not bundled): fonts.css and the game page's sheet. Hashed per file, so
    a change propagates without an APP_VERSION bump."""
    paths = {'css/main.min.css': css_dir / 'main.min.css',
             'css/core/fonts.css': css_dir / 'core' / 'fonts.css',
             'css/pages/game-detail.css': css_dir / 'pages' / 'game-detail.css'}
    return {key: _content_hash(path) for key, path in paths.items() if path.exists()}


def is_output_fresh(do_minify=True):
    """Return True when main.min.css and the recorded hashes are what a build
    would write. Makes the mandatory "rebuild CSS after edits" step a no-op
    when nothing changed (see build_js.outputs_hold)."""
    css_dir = get_css_dir()
    expected = {css_dir / 'main.min.css': render_bundle(css_dir, do_minify)}
    return outputs_hold(expected) and manifest_holds(_hashes(css_dir))


def _extract_calc_expressions(css_text):
    """Extract calc() expressions and replace with placeholders to protect them.

    calc() needs spaces around + and - operators to be valid CSS,
    so we must protect these from whitespace stripping.
    """
    placeholders = []
    result = []
    i = 0
    while i < len(css_text):
        # Look for calc(
        if css_text[i:i+5] == 'calc(':
            # Find matching closing paren (handle nested parens)
            depth = 0
            start = i
            i += 4  # move to the '('
            while i < len(css_text):
                if css_text[i] == '(':
                    depth += 1
                elif css_text[i] == ')':
                    depth -= 1
                    if depth == 0:
                        i += 1
                        break
                i += 1
            expr = css_text[start:i]
            # Collapse internal whitespace but preserve spaces around + and -
            expr = re.sub(r'\s+', ' ', expr)
            placeholder = f'__CALC_{len(placeholders)}__'
            placeholders.append(expr)
            result.append(placeholder)
        else:
            result.append(css_text[i])
            i += 1
    return ''.join(result), placeholders


def _restore_calc_expressions(css_text, placeholders):
    """Restore calc() expressions from placeholders."""
    for idx, expr in enumerate(placeholders):
        css_text = css_text.replace(f'__CALC_{idx}__', expr)
    return css_text


def minify_css(css_text):
    """Minify CSS by removing comments, excess whitespace, and unnecessary characters.

    Preserves spaces inside calc() expressions (required for valid CSS).
    """
    # Remove multi-line comments (but preserve /*! ... */ license comments)
    css_text = re.sub(r'/\*(?!!)[^*]*\*+(?:[^/*][^*]*\*+)*/', '', css_text)
    # Remove single-line // comments (only at start of line)
    css_text = re.sub(r'(?m)^\s*//.*$', '', css_text)
    # Protect calc() expressions before whitespace stripping
    css_text, calc_placeholders = _extract_calc_expressions(css_text)
    # Collapse multiple whitespace (spaces, tabs) into single space
    css_text = re.sub(r'[ \t]+', ' ', css_text)
    # Remove spaces around braces, colons, semicolons, commas
    css_text = re.sub(r'\s*{\s*', '{', css_text)
    css_text = re.sub(r'\s*}\s*', '}', css_text)
    css_text = re.sub(r'\s*;\s*', ';', css_text)
    # Only after a colon: a space before one is a descendant combinator
    # (`html :is(...)`), and dropping it changes what the selector matches.
    css_text = re.sub(r':\s*', ':', css_text)
    css_text = re.sub(r'\s*,\s*', ',', css_text)
    # Remove trailing semicolons before closing braces
    css_text = css_text.replace(';}', '}')
    # Remove newlines
    css_text = re.sub(r'\n+', '', css_text)
    # Restore calc() expressions
    css_text = _restore_calc_expressions(css_text, calc_placeholders)
    # Remove leading/trailing whitespace
    css_text = css_text.strip()
    return css_text


def build(do_minify=True):
    """Concatenate all CSS files into main.min.css, optionally minifying."""
    css_dir = get_css_dir()
    output = []
    total_lines = 0

    print(f"Building CSS bundle{' (minified)' if do_minify else ''}...")
    print("-" * 50)

    for css_file in CSS_ORDER:
        path = css_dir / css_file
        if not path.exists():
            print(f"  ✗ Missing: {css_file}")
            continue

        with open(path, 'r', encoding='utf-8') as f:
            content = f.read()
            lines = content.count('\n') + 1
            total_lines += lines

        output.append(content)
        print(f"  ✓ {css_file} ({lines} lines)")

    combined = '\n'.join(output)
    original_size = len(combined.encode('utf-8'))

    if do_minify:
        combined = minify_css(combined)

    final_size = len(combined.encode('utf-8'))

    # Write combined output
    output_path = css_dir / 'main.min.css'
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(combined)

    # Record content hashes in the shared asset manifest (Pass 13.3).
    update_manifest_entries(_hashes(css_dir))

    print("-" * 50)
    print(f"Source: {total_lines} lines across {len(CSS_ORDER)} files")
    if do_minify:
        reduction = (1 - final_size / original_size) * 100 if original_size else 0
        print(f"Size: {original_size:,} → {final_size:,} bytes ({reduction:.1f}% reduction)")
    print(f"Output: {output_path}")
    print("Build complete!")


def main():
    """Main entry point."""
    dev_mode = '--dev' in sys.argv
    no_minify = '--no-minify' in sys.argv
    force = '--force' in sys.argv

    # Verify all files exist
    missing = verify_files()

    if missing:
        print("Missing CSS files:")
        for f in missing:
            print(f"  - {f}")
        print("\nBuild aborted. Create missing files first.")
        sys.exit(1)

    if dev_mode:
        print("All CSS files verified!")
        return

    if not force and is_output_fresh(do_minify=not no_minify):
        print("main.min.css is up-to-date — no source changes detected. (use --force to rebuild)")
        return

    # Build concatenated (and optionally minified) file
    build(do_minify=not no_minify)

if __name__ == '__main__':
    main()
