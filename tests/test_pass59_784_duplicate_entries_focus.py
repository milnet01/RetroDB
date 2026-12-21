"""PASS-59-784: after a merge or "Not duplicates" on Duplicate Entries, keyboard
focus moves to the next pair's first button, or the status line when none is
left. The buttons are disabled before the card goes, so DOM.keepFocus (which
follows the focused control) found nothing to follow and focus fell to the body.
"""
import shutil
import subprocess

import pytest

from tests._util import read_source


def test_focus_is_moved_by_hand_not_through_keep_focus():
    src = read_source('static/js/duplicate-entries.js')
    assert 'DOM.keepFocus' not in src
    assert 'card.nextElementSibling || card.previousElementSibling' in src
    assert "neighbour.querySelector('button') : status" in src


@pytest.mark.skipif(not shutil.which('node'), reason='node not installed')
def test_focus_lands_on_next_pair_button_then_status_line():
    # The removal block runs for real against minimal DOM stand-ins.
    src = read_source('static/js/duplicate-entries.js')
    start = src.index('const neighbour =')
    end = src.index('target.focus();') + len('target.focus();')
    block = src[start:end]
    script = f"""
function run(next, prev) {{
  let focused = null, removed = false, shown = 2;
  const status = {{ tabIndex: 0, focus() {{ focused = 'status'; }} }};
  const setCount = () => {{}};
  const mk = name => ({{ querySelector: () => ({{ focus() {{ focused = name; }} }}) }});
  const card = {{ nextElementSibling: next ? mk('next') : null,
                 previousElementSibling: prev ? mk('prev') : null,
                 remove() {{ removed = true; }} }};
  {block}
  return [focused, removed, status.tabIndex];
}}
console.log(JSON.stringify([run(true, true), run(false, true), run(false, false)]));
"""
    out = subprocess.run(['node', '-e', script], capture_output=True, text=True, check=True).stdout
    assert out.strip() == '[["next",true,0],["prev",true,0],["status",true,-1]]'
