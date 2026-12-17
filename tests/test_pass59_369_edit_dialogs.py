"""PASS-59-369: edit dialogs never erase or invent data on save.

Findings from the 2026-12-07 review: B01#5, B02#1/B06#2, B02#2, B02#3, B06#4,
B06#9, B06#10, B07#17, B08#2, B10b#2. The edit dialog's own code runs in Node
where that is practical; the rest are source checks on the exact guard.
"""
import json
import re
import shutil
import subprocess

import pytest

from tests._util import REPO_ROOT, read_source

NODE = shutil.which('node')
needs_node = pytest.mark.skipif(NODE is None, reason='node not available')


def _method_block(source, first, last):
    """The text of GameEditModal's methods from `first` up to `last`'s end."""
    start = source.index(f'    {first}(')
    end_start = source.index(f'    {last}(', start)
    end = source.index('\n    },\n', end_start) + len('\n    },\n')
    return source[start:end]


_RUN = r"""
const els = {};
function el(id, extra) { return els[id] = Object.assign({id, value: '', checked: false, style: {}, textContent: ''}, extra || {}); }
el('gemExclusiveToggle'); el('gemExclusiveLabel'); el('gemOtherPlatforms');
global.document = { getElementById: id => els[id] };
global.t = s => s;
const modal = eval('({' + METHODS + '})');
const out = {};
modal.initExclusiveToggle('');
out.blank_untouched = modal.getOtherPlatformsValue();
els.gemExclusiveToggle.checked = true; modal.updateExclusiveToggle();
out.blank_then_set = modal.getOtherPlatformsValue();
modal.initExclusiveToggle('Exclusive');
out.stored_exclusive = modal.getOtherPlatformsValue();
modal.initExclusiveToggle('PC, Mac');
out.multi = modal.getOtherPlatformsValue();
console.log(JSON.stringify(out));
"""


@needs_node
def test_blank_other_platforms_stays_blank_until_the_switch_is_flipped():
    source = read_source('static/js/game-modals.js')
    methods = _method_block(source, 'initExclusiveToggle', 'getOtherPlatformsValue')
    script = 'const METHODS = ' + json.dumps(methods) + ';\n' + _RUN
    out = subprocess.run([NODE, '-e', script], capture_output=True, text=True,
                         cwd=REPO_ROOT, timeout=30)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    assert got == {'blank_untouched': '', 'blank_then_set': 'Exclusive',
                   'stored_exclusive': 'Exclusive', 'multi': 'PC, Mac'}


def test_game_page_edit_leaves_a_blank_platform_list_blank():
    src = read_source('templates/game_detail.html')
    assert 'if (isExclusive && currentValue) input.value = \'Exclusive\';' in src


def test_a_region_outside_the_dropdown_gets_its_own_option():
    src = read_source('static/js/game-modals.js')
    assert re.search(r"regionSelect\.add\(option\)", src)


def test_game_page_edit_keeps_a_region_outside_the_list():
    src = read_source('templates/_modals/edit_modal.html')
    assert '{% if game.region and game.region not in region_list %}' in src


def test_shortcuts_stand_down_while_a_dialog_is_open():
    src = read_source('static/js/main.js')
    body = src[src.index('    handleKeydown(e) {'):src.index('    isTyping(e) {')]
    guard = body.index('ModalFocusTrap._stack.length')
    assert guard < body.index("if (key === 'g')")


def test_bulk_scrape_refresh_drops_the_edit_cache():
    src = read_source('static/js/all-games-controller.js')
    assert 'GameDetailModal.cache.delete(game.id)' in src


def test_saved_emulator_override_survives_a_failed_list():
    src = read_source('templates/game_detail.html')
    body = src[src.index('async function populateEmulatorOverrides()'):]
    body = body[:body.index('\n}\n')]
    assert 'placeholder = new Option(' in body
    assert body.index('placeholder.remove()') > body.index('if (!body.success) return;')


def test_delete_never_returns_to_the_deleted_game():
    src = read_source('templates/game_detail.html')
    assert "'^/game/' + gameId" in src


def test_filter_replies_are_numbered():
    src = read_source('templates/game_detail.html')
    assert src.count('if (seq !== filterRequestSeq) return;') == 2


def test_cancelled_batch_rename_writes_no_counts():
    # Both batch kinds stop writing counts once cancelled (PASS-59-650);
    # break, not return, so the table still shows the renames done.
    src = read_source('templates/reports.html')
    line = "document.getElementById('batchSuccessCount').textContent = success;"
    starts = [i for i in range(len(src)) if src.startswith(line, i)]
    assert len(starts) == 2
    for i in starts:
        assert 'if (runToken !== batchRunToken) break;' in src[i - 200:i]


def test_psn_hltb_save_sends_id_and_players():
    # The PSN page uses HLTBManager's own save, which sends both.
    assert 'bindPanel(' in read_source('templates/psn_trophy_detail.html')
    src = read_source('static/js/game-modals.js')
    body = src[src.index('    save(ctx) {'):src.index('updateSavedDisplay(ctx, data)')]
    assert 'hltb_id: pending.hltb_id' in body and 'players: pending.players' in body


def test_controller_defaults_are_not_saved_without_the_current_list():
    src = read_source('templates/controllers.html')
    for fn in ('async function addDefaultController', 'async function removeDefaultController'):
        body = src[src.index(fn):]
        body = body[:body.index('\n}\n')]
        assert 'if (!getResp.ok || !getData.success)' in body
        assert ': []' not in body
