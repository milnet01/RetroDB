"""PASS-59-660: names in the logs, import and HLTB review pages
say what they hold."""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
LOGS = (ROOT / 'templates/logs.html').read_text(encoding='utf-8')
VIEWER = (ROOT / 'static/js/log-viewer.js').read_text(encoding='utf-8')
IMPORTS = (ROOT / 'templates/game_imports.html').read_text(encoding='utf-8')
HLTB = (ROOT / 'templates/hltb_review.html').read_text(encoding='utf-8')


def test_log_message_wrapper_is_not_called_icon():
    assert 'log-empty-icon' not in LOGS + VIEWER
    assert VIEWER.count('class="log-empty-message"') == 5
    assert '.log-empty-message {' in LOGS


def test_outcome_filter_does_not_borrow_the_module_class():
    assert 'id="logOutcomeFilter" class="log-module-select"' not in LOGS
    assert 'id="logOutcomeFilter" class="log-filter-select"' in LOGS
    assert 'id="logModuleFilter" class="log-filter-select"' in LOGS
    assert 'log-module-select' not in LOGS


def test_shared_table_comment_names_all_three_sources():
    assert 'SHARED TABLE RENDERING (Steam/Xbox)' not in IMPORTS
    assert 'SHARED TABLE RENDERING (Steam/Xbox/PSN)' in IMPORTS


def test_hltb_chip_reasons_are_an_explicit_list():
    assert 'const REVIEW_CHIP_REASONS = [' in HLTB
    assert 'const reasonChip = REVIEW_TEXT[item.reason]' not in HLTB
    assert 'REVIEW_CHIP_REASONS.includes(item.reason)' in HLTB

