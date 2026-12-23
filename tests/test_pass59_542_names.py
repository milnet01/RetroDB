"""PASS-59-542: what each filename tag means to each path that reads it.

The region, disc and import-prefix lists are shared; these rows pin what every
pattern built from them still accepts, which differs on purpose.
"""
import os

import pytest

import routes.reports as reports
from services import game_utils
from services.game_metadata_service import import_source_for_rom_path

# tag, the reports' region, not-a-publisher, title after stripping,
# revision, languages, disc
NAMES = [
    ("", None, False, "Game - Sub",
     None, [], None),
    ("(USA)", "USA", True, "Game - Sub",
     None, [], None),
    ("(usa)", "usa", True, "Game - Sub",
     None, [], None),
    ("(USA, Europe)", "USA, Europe", True, "Game - Sub",
     None, [], None),
    ("(Netherlands)", "Netherlands", True, "Game - Sub",
     None, [], None),
    ("(UK)", "UK", True, "Game - Sub",
     None, [], None),
    ("(Sweden)", "Sweden", True, "Game - Sub",
     None, [], None),
    ("(Canada)", "Canada", True, "Game - Sub",
     None, [], None),
    ("(China)", "China", True, "Game - Sub",
     None, [], None),
    ("(Taiwan)", "Taiwan", True, "Game - Sub",
     None, [], None),
    ("(Asia)", "Asia", True, "Game - Sub",
     None, [], None),
    ("(Eu)", "Eu", False, "Game - Sub (Eu)",
     None, ["Eu"], None),
    ("(E)", None, True, "Game - Sub",
     None, [], None),
    ("(Ja)", None, True, "Game - Sub",
     None, ["Ja"], None),
    ("(Ko)", None, False, "Game - Sub (Ko)",
     None, ["Ko"], None),
    ("(PAL)", None, False, "Game - Sub (PAL)",
     None, [], None),
    ("(En,Fr,De)", None, True, "Game - Sub",
     None, ["En", "Fr", "De"], None),
    ("(Rev 1)", None, True, "Game - Sub",
     "Rev 1", [], None),
    ("(v1.0.1)", None, True, "Game - Sub",
     "v1.0.1", [], None),
    ("(Disc 1 of 2)", None, True, "Game - Sub",
     None, [], "Disc 1 of 2"),
    ("(Disk 1)", None, False, "Game - Sub",
     None, [], "Disk 1"),
    ("(Ocean)", None, False, "Game - Sub (Ocean)",
     None, [], None),
    ("[!]", None, False, "Game - Sub",
     None, [], None),
    ("(Europe) (En,Fr,De) (Rev 1) (Disc 1 of 2)", "Europe", False, "Game - Sub",
     "Rev 1", ["En", "Fr", "De"], "Disc 1 of 2"),
]


@pytest.mark.parametrize('tag, region, not_publisher, stripped, revision, languages, disc', NAMES)
def test_what_each_path_reads_in_a_tag(tag, region, not_publisher, stripped,
                                       revision, languages, disc):
    name = f'Game - Sub {tag}'.strip()
    found = reports.REGION_TAG_RE.search(name)
    assert (found and found.group(1)) == region
    assert bool(game_utils._KNOWN_NON_PUBLISHER_TAGS.match(tag[1:-1])) == not_publisher
    assert game_utils.strip_rom_tags(name) == stripped
    assert game_utils.parse_dump_tags(name + '.zip') == {
        'revision': revision, 'languages': languages, 'disc': disc}


@pytest.mark.parametrize('name, expected', [
    ('Bare Disc 1 (Japan)', 'Bare (Japan)'),
    ('Game (USA) (Disc 1)', 'Game (USA)'),
    ('Game Disc 1 (ko)', 'Game (ko)'),
    ('Game Disc 1 (USA, Europe)', 'Game (USA, Europe)'),
    ('(Disc 1) Front', 'Front'),
    ('CD1 Lead', 'Lead'),
])
def test_loose_disc_name(name, expected):
    match = reports._disc_number_match(name)
    assert reports._loose_disc_name(name, match) == expected


def test_disc_scan_finds_folders_then_loose_files(tmp_path):
    (tmp_path / 'Foldered').mkdir()
    for disc in (1, 2):
        (tmp_path / 'Foldered' / f'F (Disc {disc}).bin').write_bytes(b'x')
        (tmp_path / f'Loose (Disc {disc}).bin').write_bytes(b'x')
    folders = reports._folders_without_playlist('psx', str(tmp_path))
    loose = reports._loose_disc_games('psx', str(tmp_path))
    assert [(g['name'], g['disc_count'], g.get('needs_m3u')) for g in folders + loose] == [
        ('Foldered', 2, True), ('Loose', 2, None)]


def test_suggested_filename():
    game = {'region': None, 'release_date': '1991-05-01', 'publisher': 'Ocean',
            'developer': None, 'genre': None, 'system_name': None}
    tags = ['region', 'year', 'publisher']
    assert game_utils.suggested_filename(game, 'A: B? (Ocean)', '.Zip', tags, 'console') == (
        'A - B (USA) (1991) (Ocean).Zip')
    assert game_utils.suggested_filename(game, '??', '.zip', tags, 'console') == ''


@pytest.mark.parametrize('rom_path, source', [
    ('clz_import/a', 'clz'), ('steam_import/1', 'steam'), ('xbox_import/1', 'xbox'),
    ('psn_import/1', 'psn'), (os.sep + 'roms/a.bin', None), ('', None), (None, None),
])
def test_import_source(rom_path, source):
    assert import_source_for_rom_path(rom_path) == source


@pytest.mark.parametrize('tag, stored', [('UK', 'Europe'), ('Netherlands', 'Europe'),
                                         ('Sweden', 'Europe'), ('Canada', 'USA'),
                                         ('China', 'Asia'), ('Taiwan', 'Asia')])
def test_a_country_tag_agrees_with_the_wider_region_stored(tag, stored):
    """PASS-59-815: accepting the tag must not turn it into a mismatch."""
    assert reports._regions_match(tag, stored)
    assert not reports._regions_match(tag, 'Japan')
