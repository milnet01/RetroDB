"""PASS-59-806: the system cards' load error is translated on the Controllers page."""
from tests._util import read_source


def test_system_controllers_load_error_is_translated():
    src = read_source('templates/controllers.html')
    assert "systemsLoadFailed: {{ _('Error loading system controllers')|tojson }}," in src
    assert 'escapeHtml(CTRL_TEXT.systemsLoadFailed)' in src
    assert '>Error loading system controllers<' not in src
