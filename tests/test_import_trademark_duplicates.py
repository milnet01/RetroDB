"""A store name with a trademark sign matches the library game without one.

Unicode turns ™ into the letters "TM" and ℠ into "SM", so "HEAVY RAIN™" keyed
as "heavy raintm" and never met "Heavy Rain": the Steam, Xbox and PSN imports
then added the game again, stored with the sign stripped.
"""
import pytest

from services.achievement_linking import normalize_title_for_dedup


@pytest.mark.parametrize('store_name, library_title', [
    ('HEAVY RAIN™', 'Heavy Rain'),
    ('Blast Factor™', 'Blast Factor'),
    ('Tetris® Effect', 'Tetris Effect'),
    ('LEGO® Horizon Adventures™', 'LEGO Horizon Adventures'),
    ('Halo© 3', 'Halo 3'),
    ('Fuse℠', 'Fuse'),
    ('PaRappa the Rapper™ 2', 'PaRappa the Rapper 2'),
])
def test_trademark_signs_do_not_change_the_key(store_name, library_title):
    assert normalize_title_for_dedup(store_name) == normalize_title_for_dedup(library_title)


def test_a_title_that_is_only_a_sign_keys_empty():
    assert normalize_title_for_dedup('™') == ''


def test_duplicate_index_finds_the_game_without_the_sign(monkeypatch):
    import routes.platform_import as pi
    rows = [{'id': 7, 'title': 'Heavy Rain', 'system_id': 10, 'pid': None}]
    monkeypatch.setattr(pi, 'query', lambda sql, args=(), one=False: rows)
    idx = pi._DuplicateIndex('psn_npwr_id', {10})
    assert idx.find('HEAVY RAIN™', 10, 'NPWR00324_00') == 7
