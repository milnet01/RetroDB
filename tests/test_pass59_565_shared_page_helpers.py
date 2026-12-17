"""PASS-59-565: one copy each of the section-bar scroll and the core-job poll."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _read(rel):
    return (ROOT / rel).read_text(encoding='utf-8')


def test_scroll_to_section_has_one_home():
    utils = _read('static/js/utils.js')
    assert 'function scrollToSection(' in utils
    assert 'window.scrollToSection = scrollToSection' in utils
    for rel in ('templates/settings.html', 'templates/controllers.html',
                'static/js/emulators-settings.js'):
        text = _read(rel)
        assert not re.search(r'function scrollToSection|scrollToSection\s*=', text), rel


def test_emulators_page_polls_core_jobs_in_one_place():
    text = _read('static/js/emulators-settings.js')
    assert text.count("'/api/player/cores/status'") == 2  # waitForCoreItem + watchPlayerCores
    assert 'waitForCoreItem(' in text
    assert 'X-CSRF-Token' not in text


def test_rom_tools_has_no_unused_progress_tracker():
    assert 'ProgressTracker' not in _read('static/js/rom-tools.js')


def test_sync_button_reset_is_one_helper():
    text = _read('static/js/achievements.js')
    assert text.count("t('Sync Progress')") == 1
