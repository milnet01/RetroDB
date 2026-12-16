"""PASS-59-605: ScreenScraper code nothing in the app called is gone."""
import inspect

import pytest

from scraper import metadata_merger, scrape_esde, scrape_screenscraper
from services import wishlist_scraper


@pytest.mark.parametrize('name', ['scrape', 'get_game_info', 'parse_game_data', 'parse_media',
                                  'select_best_media', 'get_localized_text',
                                  'calculate_checksums', 'LANGUAGE_PRIORITY'])
def test_unused_screenscraper_code_is_gone(name):
    assert not hasattr(scrape_screenscraper, name)


def test_screenscraper_keeps_what_the_app_and_the_command_line_use():
    for name in ('check_credentials', 'search_game', 'get_game_by_id', 'identify_by_file',
                 'get_system_id', 'auth_params'):
        assert callable(getattr(scrape_screenscraper, name))
    assert "__main__" in inspect.getsource(scrape_screenscraper)


def test_no_comment_names_the_removed_parser():
    assert 'parse_game_data' not in inspect.getsource(metadata_merger)


def test_no_function_repeats_a_module_level_import():
    assert 'import shutil' not in inspect.getsource(scrape_esde.import_system_logos)
    assert 'import get_db' not in inspect.getsource(wishlist_scraper.free_stuck_scrapes)
