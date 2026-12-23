"""PASS-59-762: the browser tab names the open ROM tool."""
import pytest

from tests.test_pass59_rom_tools import pages  # noqa: F401 — the page-render fixture


@pytest.mark.parametrize('path, name', [
    ('/tools/duplicate-finder', 'Duplicate Finder'),
    ('/tools/screenshot-dedup', 'Screenshot Dedup'),
])
def test_tab_title_names_the_tool(pages, path, name):
    assert f'<title>{name} - RetroDB</title>' in pages(path, {})
