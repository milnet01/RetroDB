"""PASS-59-603: comments in the wishlist and source scrapers say what the code does."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _src(rel):
    return (ROOT / rel).read_text(encoding='utf-8')


def test_wishlist_columns_comment_names_the_real_home():
    body = _src('services/wishlist_scraper.py')
    assert 'services/migrations/scripts/001_baseline.py' in body
    assert 'services/database_init.py' not in body


def test_gap_fill_comment_says_best_scoring_result():
    body = _src('services/wishlist_scraper.py')
    assert 'apply the first result' not in body
    assert 'highest-scoring result' in body


def test_tgdb_title_screen_comment_states_position_rule():
    body = _src('scraper/scrape_thegamesdb.py')
    assert 'after the first four\n                    # screenshots' in body


def test_rawg_search_esrb_comment_says_slug_not_code():
    body = _src('scraper/scrape_rawg.py')
    assert re.search(r"'esrb_rating': game\.get.*\n", body)
    assert 'search results carry the ESRB slug' in body
