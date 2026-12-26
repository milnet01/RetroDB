"""PASS-59-699: one source's box art, fanart and logo download together."""
import threading

import pytest

from scraper import metadata_merger as mm

FIELDS = ('boxart', 'boxart_back', 'fanart', 'game_logo')


def _record(**filled):
    record = mm.empty_metadata()
    record.update(filled)
    return record


def _together(count):
    """A download that only succeeds while `count` run at the same time."""
    barrier = threading.Barrier(count)

    def fetch():
        try:
            barrier.wait(timeout=5)
        except threading.BrokenBarrierError:
            return False
        return True
    return fetch


IGDB = {'cover': {'url': '//i/t_thumb/c.jpg'},
        'artworks': [{'url': '//i/t_thumb/f.jpg', 'artwork_type': 1},
                     {'url': '//i/t_thumb/l.jpg', 'artwork_type': 7}]}
TGDB = {'boxart_url': 'https://t/a.jpg', 'fanart_urls': ['https://t/f.jpg'],
        'logo_urls': ['https://t/l.png']}


@pytest.mark.parametrize('source', ['igdb', 'tgdb', 'steam'])
def test_three_pictures_download_at_the_same_time(source, monkeypatch):
    fetch = _together(3)
    monkeypatch.setattr(mm, '_download_and_finalize', lambda *a, **k: fetch())
    record, result = _record(), {'filled_fields': []}
    if source == 'igdb':
        mm.apply_igdb_to_metadata(record, IGDB, 1, result)
    elif source == 'steam':
        mm.apply_steam_to_metadata(record, {}, 10, 1, result)
    else:
        from scraper import scrape_thegamesdb
        monkeypatch.setattr(scrape_thegamesdb, '_download_tgdb_image',
                            lambda *a, **k: 'x.jpg' if fetch() else None)
        mm.apply_tgdb_to_metadata(record, TGDB, 1, result)
    assert record['boxart'] and record['fanart'] and record['game_logo']


def test_a_filled_field_is_not_downloaded_and_a_failed_one_stays_empty(monkeypatch):
    asked = []
    monkeypatch.setattr(mm, '_download_and_finalize',
                        lambda url, path, kind, **k: asked.append(kind) or kind != 'fanart')
    record, result = _record(boxart='mine.webp'), {'filled_fields': []}
    mm.apply_igdb_to_metadata(record, IGDB, 1, result)
    assert sorted(asked) == ['fanart', 'game_logo']
    assert record['boxart'] == 'mine.webp' and not record['fanart']
    assert [f for f in result['filled_fields'] if 'fanart' in f or 'boxart' in f] == []
