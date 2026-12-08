"""Batch 11 group B: page JS fixes (B04#7, #10, #11, #12, #13; L21-C06).

The repo has no browser test setup, so these read the source; the fold
test runs the real fold() from help-search.js under node.
"""
import re
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parent.parent / 'static' / 'js'


def _src(name):
    return (JS / name).read_text(encoding='utf-8')


def test_bulk_scrape_starting_is_translated():
    assert "|| 'Starting...'" not in _src('bulk-scrape.js')
    assert "data.first_game || t('Starting...')" in _src('bulk-scrape.js')


def test_duplicate_radio_keeps_its_label_text():
    # An aria-label on the radio replaces the label text (link, source, file).
    assert 'aria-label' not in _src('duplicate-entries.js')


@pytest.mark.parametrize('name', ['duplicate-entries.js', 'versions.js'])
def test_card_removal_keeps_keyboard_focus(name):
    src = _src(name)
    assert 'DOM.keepFocus(card.parentElement, () => card.remove())' in src
    assert not re.search(r'^\s*card\.remove\(\);', src, re.M)


def test_update_overlay_is_a_focus_holding_dialog():
    src = _src('updates.js')
    assert "setAttribute('role', 'alertdialog')" in src
    assert 'ModalFocusTrap.activate(overlay' in src


@pytest.mark.skipif(not shutil.which('node'), reason='node not installed')
def test_help_search_fold_and_min_length():
    src = _src('help-search.js')
    fold = re.search(r'function fold\(s\) \{.*?\n    \}', src, re.S).group(0)
    script = fold + """
const cp = String.fromCodePoint;
console.log(JSON.stringify([
  fold(cp(0x304c)) !== fold(cp(0x304b)),   // voiced and plain kana differ
  fold(cp(0xc9) + 'cole'),                 // Latin accent still removed
  fold(cp(0x439)) === cp(0x438),           // Cyrillic accent still removed
]));
"""
    out = subprocess.run(['node', '-e', script], capture_output=True, text=True, check=True).stdout
    assert out.strip() == '[true,"ecole",true]'
    # one CJK character is enough to search
    assert 'minLength' in src and 'Script=Han' in src
