"""PASS-59-623: a damaged colour table is logged, not silently grey."""

import logging

from services.box3d import spine


def test_a_damaged_colour_table_is_logged_as_a_warning(tmp_path, caplog):
    damaged = tmp_path / 'case_colors.json'
    damaged.write_text('{"PS1":', encoding='utf-8')
    with caplog.at_level(logging.WARNING, logger=spine.__name__):
        assert spine._load_case_colors(damaged) == {}
    assert [r.levelno for r in caplog.records] == [logging.WARNING]
    assert 'case_colors.json' in caplog.records[0].getMessage()
