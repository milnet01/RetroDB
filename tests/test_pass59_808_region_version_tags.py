"""PASS-59-808 - country and dotted-version tags stay out of file-name titles."""

import pytest

from routes.reports import _loose_disc_games
from services.game_utils import extract_filename_hints, strip_rom_tags


@pytest.mark.parametrize('tag', ['Netherlands', 'Sweden', 'Canada', 'Europe, Canada',
                                 'v1.0.1', 'v1.02.3a'])
def test_tag_is_cut_from_the_title(tag):
    assert strip_rom_tags(f'Game ({tag})') == 'Game'


def test_parentheses_of_a_real_title_stay():
    assert strip_rom_tags('Game (Part II)') == 'Game (Part II)'


def test_dotted_version_is_not_a_publisher():
    assert extract_filename_hints('/roms/amiga/Game (v1.0.1) (Ocean).adf')['publisher'] == 'Ocean'


@pytest.mark.parametrize('first, second', [('USA, Europe', 'Japan, Korea'),
                                           ('Netherlands', 'Sweden')])
def test_two_releases_are_two_multi_disc_games(tmp_path, first, second):
    for region in (first, second):
        for disc in (1, 2):
            (tmp_path / f'Game (Disc {disc}) ({region}).chd').write_bytes(b'x')
    games = _loose_disc_games('psx', str(tmp_path))
    assert sorted((g['name'], g['disc_count']) for g in games) == sorted(
        (f'Game ({region})', 2) for region in (first, second))


@pytest.mark.parametrize('suffix', ['bin', 'chd'])
def test_a_playlist_under_the_untagged_name_counts_as_organised(tmp_path, suffix):
    discs = [f'Game (Disc {disc}) (USA, Europe).{suffix}' for disc in (1, 2)]
    for name in discs:
        (tmp_path / name).write_bytes(b'x')
    (tmp_path / 'Game.m3u').write_text(''.join(f'{d}\n' for d in discs), encoding='utf-8')
    assert _loose_disc_games('psx', str(tmp_path)) == []


def test_an_untagged_playlist_of_another_release_does_not_hide_this_one(tmp_path):
    for disc in (1, 2):
        (tmp_path / f'Game (Disc {disc}) (USA, Europe).chd').write_bytes(b'x')
    (tmp_path / 'Game.m3u').write_text('Game (Disc 1) (Japan).chd\n', encoding='utf-8')
    assert [g['name'] for g in _loose_disc_games('psx', str(tmp_path))] == ['Game (USA, Europe)']
