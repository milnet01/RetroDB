"""PASS-59-654: the log level rule, the Matrix sizes and the CSRF header each
have one home."""
from pathlib import Path

JS = Path(__file__).resolve().parent.parent / 'static' / 'js'


def _js(name):
    return (JS / name).read_text(encoding='utf-8')


def test_log_viewer_decides_error_levels_in_one_place():
    src = _js('log-viewer.js')
    assert src.count("level === 'CRITICAL'") == 2  # isErrorLevel and the filter toggle
    assert src.count('this.isErrorLevel(') == 3  # session errors, outcome, stats


def test_matrix_rain_sets_its_size_and_columns_once():
    src = _js('theme.js')
    assert 'fontSize = 14' not in src
    assert src.count('MATRIX_FONT_SIZE: 14') == 1
    assert src.count('this._columns = [];') == 2  # the idle reset and _resetMatrixColumns
    assert src.count('this._resetMatrixColumns()') == 2


def test_scripts_leave_the_csrf_header_to_the_base_fetch_wrapper():
    for name in ('apply-progress.js', 'game-box-faces.js', 'game-cheats.js',
                 'game-launch.js', 'launch-indicator.js'):
        assert 'csrfToken' not in _js(name), name
