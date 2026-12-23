"""PASS-59-836: a job deletes an old file only once the new one is safe."""
import os
import sqlite3

import pytest

import config
from scraper import hybrid_scraper
from tests.test_pass59_205_esde_merge import (  # noqa: F401
    FATAL_RUN, _file, _scrape, later_source, library)

OLD = ('1_old.png', '1_old-sm.png', '1_old-md.png')


@pytest.fixture
def replaced_art(library, later_source, monkeypatch):  # noqa: F811
    """A game with box art and its small copies, and an ES-DE cover to replace it."""
    monkeypatch.setattr(config, 'IMAGE_PATH', library.images)
    library.gamelist(FATAL_RUN)
    for name in OLD:
        _file(library.image('boxart', name))
    _file(os.path.join(library.esde, 'downloaded_media', 'atari2600', 'covers',
                       'Fatal Run (USA).png'))
    library.add_game(boxart=OLD[0])
    return library


def _old_left(lib):
    return [n for n in OLD if os.path.exists(lib.image('boxart', n))]


def test_full_rescrape_removes_replaced_art_and_its_small_copies(replaced_art):
    _scrape('esde', './Fatal Run (USA).zip', force=True)

    assert replaced_art.row()['boxart'] == '1_esde_covers.png'
    assert _old_left(replaced_art) == []


def test_full_rescrape_keeps_the_old_art_when_the_save_fails(replaced_art, monkeypatch):
    def fail(*a, **k):
        raise sqlite3.OperationalError('database is locked')
    monkeypatch.setattr(hybrid_scraper, '_save_game_row', fail)

    result = hybrid_scraper.apply_hybrid_metadata(
        1, 'esde', './Fatal Run (USA).zip', 'atari2600', fill_gaps=True, force_overwrite=True)

    assert result['success'] is False
    assert replaced_art.row()['boxart'] == OLD[0]
    assert _old_left(replaced_art) == list(OLD)


def test_full_rescrape_keeps_art_another_game_names(replaced_art):
    replaced_art.add_game(rom='Other.zip', id=2, boxart=OLD[0])

    _scrape('esde', './Fatal Run (USA).zip', force=True)

    assert replaced_art.row()['boxart'] == '1_esde_covers.png'
    assert _old_left(replaced_art) == list(OLD)
