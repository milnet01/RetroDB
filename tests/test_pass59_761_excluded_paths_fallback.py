"""PASS-59-761: Archive Scanner's excluded folders, before the saved settings
load or when they cannot be read, are the server's default.
"""
import json
import re

from routes.tools import rom_tools_defaults
from tests._util import read_source


def test_page_fallback_matches_the_server_default():
    found = re.search(r'let excludedPaths = (.*?);', read_source('templates/archive_scanner.html'))
    assert json.loads(found.group(1).replace("'", '"')) == rom_tools_defaults()['excluded_paths']
