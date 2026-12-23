"""PASS-59-824: the cleanup help names unreadable folders as protected too."""
from tests._util import read_source


def test_the_help_names_every_protected_case():
    source = read_source('templates/_settings_tabs/system.html')
    assert 'looks missing or empty, or cannot be read' in source
