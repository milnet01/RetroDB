"""PASS-59-845, imports and disc reading: medium findings of the December review."""
import stat
import sys

from tests._versions_util import vdb  # noqa: F401  (a fixture)
from tests.test_disc_serial import SECTOR, _iso


def _rows(*rows):
    from routes.clz_import import _clz_game, _merge_split_rows
    col_map = {'platform': 0, 'title': 1}
    games = [_clz_game(list(row), col_map, 200) for row in rows]
    return _merge_split_rows([game for game in games if game])


def test_a_split_row_with_no_second_title_cell_keeps_its_platform():
    games = _rows(('PlayStation', 'Ridge Racer'), ('4', None), (None, None))
    assert [(g['clz_platform'], g['title']) for g in games] == [('PlayStation 4', 'Ridge Racer')]
