"""PASS-59-604: the platform and region tables each have one copy."""
import json
from pathlib import Path

from scraper import filename_regions, scrape_esde, scrape_thegamesdb, platform_names
from services import game_utils

BEFORE = json.loads((Path(__file__).parent / 'fixtures' / 'platform_names_before_pass59_604.json')
                    .read_text(encoding='utf-8'))


def test_es_de_platform_names_are_what_they_were():
    """The merge changed no stored name: every folder and external name maps as before."""
    assert platform_names.FOLDER_PLATFORM_NAMES == BEFORE['folder']
    assert platform_names.EXTERNAL_PLATFORM_NAME_MAP == BEFORE['external']


def test_es_de_folder_fallback_is_capitals_and_external_fallback_is_title_case():
    assert platform_names.esde_platform_name('zzzsys') == 'ZZZSYS'
    assert platform_names.esde_platform_name('') == 'Unknown'
    assert platform_names.normalize_external_platform_name('zzz sys') == 'Zzz Sys'
    assert platform_names.normalize_external_platform_name(None) is None


def test_the_importer_holds_no_second_platform_table():
    assert not hasattr(scrape_esde, 'PLATFORM_NAME_MAP')
    assert not hasattr(game_utils, 'normalize_platform_name')


def test_a_name_both_tables_have_is_written_once_unless_the_importer_differs():
    own = platform_names._ESDE_ONLY_NAMES
    for key, name in own.items():
        if key in game_utils.PLATFORM_NAME_MAP:
            assert game_utils.PLATFORM_NAME_MAP[key] != name, f'{key} is written twice'
    for key in platform_names._SHARED_FOLDERS:
        assert key not in own


def test_there_is_no_unread_tgdb_map_in_the_config_example():
    root = Path(__file__).resolve().parent.parent
    assert 'TGDB_SYSTEM_MAP' not in (root / 'config.example.py').read_text(encoding='utf-8')


def test_thegamesdb_reads_regions_with_the_shared_reader():
    assert not hasattr(scrape_thegamesdb, 'extract_region_from_title')
    assert 'def extract_region_from_filename' not in Path(scrape_esde.__file__).read_text(encoding='utf-8')
    assert scrape_thegamesdb.extract_region_from_filename is filename_regions.extract_region_from_filename
    assert "'USA/Europe'" not in Path(scrape_thegamesdb.__file__).read_text(encoding='utf-8')


def test_the_shared_reader_knows_the_short_and_country_tags():
    read = filename_regions.extract_region_from_filename
    assert read('Sonic (E)') == 'Europe'
    assert read('Sonic (Korea)') == 'Korea'
    assert read('Sonic (Japan, USA)') == 'Japan/USA'
    assert read('Sonic the Hedgehog') is None
    assert read(None) is None
