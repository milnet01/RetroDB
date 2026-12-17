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
    files = list((ROOT / 'templates').rglob('*.html')) + [
        p for p in (ROOT / 'static/js').glob('*.js')
        if not p.name.endswith('.bundle.js') and p.name != 'utils.js']
    for path in files:
        text = path.read_text(encoding='utf-8')
        assert not re.search(r'function scrollToSection|scrollToSection\s*=', text), path


def test_emulators_page_polls_one_item_through_one_helper():
    text = _read('static/js/emulators-settings.js')
    assert text.count("'/api/player/cores/status'") == 2  # waitForCoreItem + watchPlayerCores
    assert 'waitForCoreItem(' in text


def test_scripts_leave_csrf_header_to_base_fetch_wrapper():
    for rel in ('static/js/emulators-settings.js', 'static/js/ra-sign-in.js',
                'static/js/apply-progress.js', 'static/js/game-box-faces.js',
                'static/js/game-cheats.js', 'static/js/game-launch.js',
                'static/js/launch-indicator.js'):
        assert 'X-CSRF-Token' not in _read(rel), rel
        assert 'csrf-token' not in _read(rel), rel


def test_rom_tools_has_no_unused_progress_tracker():
    assert 'ProgressTracker' not in _read('static/js/rom-tools.js')


def test_sync_button_idle_label_written_once():
    text = _read('static/js/achievements.js')
    assert text.count("t('Sync Progress')") == 1
