"""PASS-59-545: one source for the rating boards, the retro list, the region
default and the system-type fallback (L14-F08..F26)."""
import pathlib
import sqlite3

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
BOARDS = ['esrb', 'pegi', 'cero', 'usk', 'acb', 'fpb', 'grac', 'classind', 'china']


def test_rating_lists_come_from_rating_systems():
    from services import game_utils
    assert game_utils.RATING_SYSTEM_KEYS == BOARDS
    assert game_utils.RATING_COLUMNS == tuple(f'{k}_rating' for k in BOARDS)
    assert not hasattr(game_utils, 'RATING_DB_COLUMNS')  # had no reader (L14-F09)


def test_every_copy_carries_every_board_column():
    from services.game_utils import RATING_COLUMNS
    from services import game_metadata_service as gms, game_cleanup
    from scraper import scrape_ai
    from routes import games_ai
    copies = {
        'edit keys': gms._GAME_EDIT_RATING_KEYS,
        'card columns': gms._CARD_COLUMNS,
        'cleanup': game_cleanup._SCRAPED_FIELDS,
        'ai reply': games_ai._REPLY_FIELDS,
        'ai fillable': scrape_ai.AI_FILLABLE_FIELDS,
        'ai validate': scrape_ai.VALIDATE_FIELDS,
    }
    for name, copy in copies.items():
        assert set(RATING_COLUMNS) <= set(copy), name
    assert list(gms._CARD_COLUMNS).index('esrb_rating') + 9 == list(gms._CARD_COLUMNS).index('china_rating') + 1


@pytest.mark.parametrize('folder', ['lynx', 'jaguar', 'sms', 'gg', 'sfc', 'coleco', 'bbcmicro'])
def test_retro_alias_folders_get_the_retro_rating_cap(folder):
    from services.game_utils import infer_rating_from_content
    base = {'genre': 'Horror'}  # tier 4 by genre alone, no strong content signal
    modern = infer_rating_from_content({**base, 'system_folder': 'ps5'})
    capped = infer_rating_from_content({**base, 'system_folder': 'atarilynx' if folder in ('lynx', 'jaguar') else 'nes'})
    assert modern != capped  # the cap changes the answer at all
    assert infer_rating_from_content({**base, 'system_folder': folder}) == capped


def test_system_type_fallback_takes_the_longest_name():
    from services.game_utils import detect_system_type
    assert detect_system_type('snes_eu') == 'Console'
    # 'neogeo' (console) sits inside 'neogeopocket' (handheld)
    assert detect_system_type('neogeopocket_eu') == 'Handheld'
    assert detect_system_type('nothing-known-here') is None


def test_game_value_reads_dict_and_row():
    from services.game_utils import _game_value
    assert _game_value({'a': 1}, 'a') == 1
    assert _game_value({'a': 1}, 'b') is None
    row = sqlite3.connect(':memory:').execute('SELECT 7 AS a').fetchone()
    conn = sqlite3.connect(':memory:')
    conn.row_factory = sqlite3.Row
    row = conn.execute('SELECT 7 AS a').fetchone()
    assert _game_value(row, 'a') == 7
    assert _game_value(row, 'b') is None


def test_region_default_is_typed_once():
    import settings_manager
    assert settings_manager.DEFAULT_SETTINGS['region_options'] == list(settings_manager.DEFAULT_REGION_OPTIONS)
    literal = "['USA', 'Europe', 'Japan', 'World']"
    for rel in ('services/version_groups.py', 'scraper/scrape_ai.py', 'scraper/hybrid_scraper.py', 'settings_manager.py'):
        assert literal not in (ROOT / rel).read_text(encoding='utf-8'), rel
