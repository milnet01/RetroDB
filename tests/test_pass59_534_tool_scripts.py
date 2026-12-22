"""PASS-59-534: the maintainer scripts derive lists instead of repeating them."""
import os
import sys

from tests._util import REPO_ROOT

sys.path.insert(0, os.path.join(REPO_ROOT, 'scripts'))
import apply_po_translations  # noqa: E402
import audit_contrast  # noqa: E402
import gen_pseudolocale  # noqa: E402


def test_the_audited_themes_come_from_the_stylesheet():
    css = ('/* [data-theme="gone"] */ [data-theme="neo"] body::before {}\n'
           '[data-theme="neo"] {} [data-theme="other"] {}')
    assert audit_contrast.theme_slugs(css) == ['neo', 'other']
    real = audit_contrast.THEMES_CSS.read_text()
    assert audit_contrast.THEMES == ['cyberpunk', *audit_contrast.theme_slugs(real)]


def test_both_translation_scripts_know_the_same_placeholders():
    text = '%(n)s %.1f %-5s %% {name} {size:.1f}'
    found = ['%(n)s', '%.1f', '%-5s', '%%', '{name}', '{size:.1f}']
    assert apply_po_translations._placeholders(text) == sorted(found)
    assert gen_pseudolocale.PLACEHOLDER_RE.findall(text) == found


def test_a_percent_followed_by_a_word_is_not_a_format():
    assert apply_po_translations._placeholders('50% off') == ['%']
