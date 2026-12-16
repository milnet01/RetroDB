"""PASS-59-646: game-modals.js and game-box-faces.js say what they do and carry
no dead state or dead window exports (L22-F14, F15, F17, F19, F20; F13 pinned as kept)."""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
MODALS = (ROOT / 'static/js/game-modals.js').read_text(encoding='utf-8')
FACES = (ROOT / 'static/js/game-box-faces.js').read_text(encoding='utf-8')
BASE = (ROOT / 'templates/base.html').read_text(encoding='utf-8')

DEAD_EXPORTS = [
    'gameDetailCache', 'currentGameDetailId', 'populateGameDetailModal',
    'showGameDetailError', 'currentEditGameData', 'updateHltbDisplay',
    'gemHltbCtx', 'formatHltbTime', 'loadModalGenreDropdown',
    'updateModalGenreDropdown', 'initModalGenreTags', 'removeModalGenre',
    'loadModalModesDropdown', 'updateModalModesDropdown', 'initModalModesTags',
    'removeModalMode', 'loadModalSaveTypeDropdown',
    'updateModalSaveTypeDropdown', 'initModalSaveTypeTags',
    'removeModalSaveType', 'loadModalControllerDropdown',
    'updateModalControllerDropdown', 'initModalControllerTags',
    'removeModalController', 'initModalCampaignToggle',
    'initModalExclusiveToggle', 'loadModalGameStructureDropdown',
    'removeModalGameStructure', 'loadModalPerspectiveDropdown',
    'removeModalPerspective', 'loadModalDimensionDropdown',
    'removeModalDimension',
]


def test_campaign_toggle_keeps_its_unknown_state():
    # L22-F13 was stale: PASS-59-454 made the unknown state real, so the
    # toggle stays three-state (indeterminate reads as "mixed" to a screen reader).
    start = MODALS.index('    initCampaignToggle(')
    block = MODALS[start:MODALS.index('\n    },\n', start)]
    assert 'toggle.indeterminate = true' in block
    assert "t('Unknown')" in block
    upd = MODALS[MODALS.index('    updateCampaignLabel('):]
    upd = upd[:upd.index('\n    },\n')]
    assert 'if (toggle.indeterminate)' in upd


def test_unused_pending_hltb_data_is_gone():
    assert 'pendingHltbData' not in MODALS


def test_hidden_other_platforms_field_is_gone():
    assert 'gemOtherPlatformsHidden' not in MODALS
    assert 'gemOtherPlatformsHidden' not in BASE


def test_box_faces_function_name_says_what_it_does():
    assert 'showNote' not in FACES
    assert 'function applyBoxRecord(' in FACES


def test_header_lists_what_the_file_holds():
    head = MODALS[:MODALS.index('window.RetroDB')]
    for word in ('HLTBManager', 'previous', 'date mask', 'AI Fill'):
        assert word in head
    assert 'Extracted from base.html' not in head


def test_dead_window_exports_are_gone():
    for name in DEAD_EXPORTS:
        assert not re.search(r'window\.' + name + r'\b', MODALS), name
        assert not re.search(r"defineProperty\(window, '" + name + "'", MODALS), name
