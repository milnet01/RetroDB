"""PASS-59-738: main.js no longer carries the unused confirmReset."""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
MAIN = (ROOT / 'static/js/main.js').read_text(encoding='utf-8')


def test_unused_confirm_reset_is_gone():
    assert 'confirmReset' not in MAIN
