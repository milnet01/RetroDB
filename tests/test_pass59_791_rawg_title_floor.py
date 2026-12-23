"""PASS-59-791: a title search never offers a game whose title is not ours."""
import pytest

from tests.test_pass59_786_playtime_sources import _igdb, _igdb_hit, _rawg, _rawg_hit


@pytest.mark.parametrize('ours, theirs', [
    ('NBA Live 10', 'NBA 2K13'),
    ("Cabela's North American Adventures", 'Zwei: The Arges Adventure'),
    ('Dragon Defender', 'Double Dragon'),
])
def test_another_game_is_never_offered(monkeypatch, ours, theirs):
    from scraper import playtime_sources
    _igdb(monkeypatch, times=[])
    _rawg(monkeypatch, [_rawg_hit(theirs)])
    assert playtime_sources.lookup_playtime(ours, 'psp') is None


def test_igdb_title_search_has_the_same_floor(monkeypatch):
    from scraper import playtime_sources
    _igdb(monkeypatch, times=[{'game_id': 1103, 'normally': 7200}],
          found=[_igdb_hit('Double Dragon')])
    _rawg(monkeypatch)
    assert playtime_sources.lookup_playtime('Dragon Defender', 'snes') is None


@pytest.mark.parametrize('ours, theirs', [
    ('Halo', 'Halo: Combat Evolved'),
    ('Turok: Dinosaur Hunter', 'Turok'),
    ('Castlevania - Symphony of the Night', 'Castlevania: Symphony of the Night'),
    ('Legend of Zelda, The - A Link to the Past', 'The Legend of Zelda: A Link to the Past'),
    ('Final Fantasy VII', 'Final Fantasy 7'),
    ('Resident Evil', "Resident Evil: Director's Cut"),
    ('Okami HD', 'Okami'),
])
def test_the_same_game_spelled_differently_is_still_offered(monkeypatch, ours, theirs):
    from scraper import playtime_sources
    _igdb(monkeypatch, times=[])
    _rawg(monkeypatch, [_rawg_hit(theirs)])
    found = playtime_sources.lookup_playtime(ours, 'snes')
    assert found and found['match_name'] == theirs
