"""PASS-59-645: the game page's script keeps one copy of each fact.

The platform names come from the server's table, the Clear and Reset buttons
share one warning, a session-expired reply is recognised one way, and the
scrape search is built from small named parts. Review ids L27-F02, F08, F09,
F10, F15, F16, F17, F18."""
import json
import re
import shutil
import subprocess
from unittest.mock import patch

import pytest

from services.game_utils import PLATFORM_NAME_MAP
from tests._util import read_source

TEMPLATE = read_source('templates/game_detail.html')
PAGE = read_source('static/js/game-detail.js')
SCRAPE_MODAL = read_source('templates/_modals/scrape_modal.html')


def _body(name, src=PAGE):
    start = src.index(f'function {name}(')
    end = src.index('\n}\n', start)
    return src[start:end]


def test_the_page_holds_no_hand_copy_of_the_platform_names():
    assert 'platformNames: {{ platform_name_map|tojson }},' in TEMPLATE
    assert 'PLATFORM_NAME_MAP = GAME_PAGE.platformNames;' in PAGE
    assert "'playstation 2'" not in PAGE


def test_one_confirm_serves_the_clear_and_the_reset_button():
    assert 'confirmResetMetadata' not in PAGE + SCRAPE_MODAL
    assert 'resetMetadataForm' not in PAGE + SCRAPE_MODAL
    assert 'data-on-click="confirmClearMetadata"' in SCRAPE_MODAL
    assert 'Reset all metadata including boxart and screenshots?' not in PAGE


def test_one_permission_function_in_the_page():
    assert 'has_permission(' not in TEMPLATE


def test_session_expiry_is_one_helper():
    assert PAGE.count('function isSessionExpired(') == 1
    assert "includes('/login')" not in PAGE
    assert 'response.redirected ||' not in PAGE.replace('return response.redirected || response.status === 401;', '')


def test_the_scrape_search_is_built_from_named_parts():
    for name in ('normalizePlatformName', 'scrapeResultPlatformHtml', 'scrapeResultRegionHtml',
                 'scrapeResultHtml', 'scrapeColumnsHtml', 'showScrapeColumns', 'performSearch'):
        assert f'function {name}(' in PAGE, name
    assert len(_body('performSearch').splitlines()) < 60
    assert PAGE.count("'ScreenScraper'") == 1  # one list of scraper titles


def test_primary_source_test_has_no_redundant_name_pairs():
    assert "source == 'RAWG' and primary" not in TEMPLATE
    assert 'source_name_map' not in TEMPLATE


@pytest.fixture
def page_game():
    from services.database import execute
    sys_id = execute("INSERT INTO systems (name, folder) VALUES (?, ?)", ('P645 System', 'p645-system'))
    game_id = execute("INSERT INTO games (system_id, title, rom_path) VALUES (?, ?, ?)",
                      (sys_id, 'P645 Game', '/tmp/p645-game.bin'))
    yield game_id
    execute("DELETE FROM games WHERE id = ?", (game_id,))
    execute("DELETE FROM systems WHERE id = ?", (sys_id,))


def test_rendered_page_carries_the_servers_table(admin_test_client, page_game):
    client, _ = admin_test_client()
    with patch('scraper.retroachievements.check_retroachievements', return_value=None):
        html = client.get(f'/game/{page_game}').get_data(as_text=True)
    m = re.search(r'platformNames: (\{.*?\}),\n', html)
    assert m, 'the page has no platformNames line'
    assert json.loads(m.group(1)) == PLATFORM_NAME_MAP
    # The page's own picker for the same field now agrees with the server.
    assert PLATFORM_NAME_MAP['gbc'] == 'Game Boy Color'
    # Every inline script of the rendered page still parses.
    if shutil.which('node'):
        for block in re.findall(r'<script nonce="[^"]*">(.*?)</script>', html, re.S):
            res = subprocess.run(['node', '-e', "new (require('vm').Script)(require('fs').readFileSync(0, 'utf8'))"],
                                 input=block, capture_output=True, text=True)
            assert res.returncode == 0, res.stderr[-600:]


@pytest.mark.skipif(shutil.which('node') is None, reason='node not available')
def test_page_normaliser_uses_the_table():
    fn = _body('normalizePlatformName') + '\n}'
    script = ('const PLATFORM_NAME_MAP = ' + json.dumps(PLATFORM_NAME_MAP) + ';\n' + fn +
              "\nconsole.log(JSON.stringify([normalizePlatformName('GBC'), normalizePlatformName(' Odd Box '),"
              " normalizePlatformName('')]));")
    out = subprocess.run(['node', '-e', script], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == ['Game Boy Color', 'Odd Box', 'Unknown']
