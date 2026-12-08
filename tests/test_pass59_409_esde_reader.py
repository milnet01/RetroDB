# Batch 11: ES-DE gamelist reader fixes (A09a#1, #4, #9, #10, L12-C03, PF02#4).
from tests._util import REPO_ROOT  # noqa: F401


def test_alternative_emulator_block_does_not_lose_the_gamelist(tmp_path, monkeypatch):
    from scraper import scrape_esde
    monkeypatch.setattr(scrape_esde, '_gamelist_cache', {}, raising=False)
    xml = tmp_path / 'gamelist.xml'
    xml.write_text(
        '<?xml version="1.0"?>\n<alternativeEmulator>\n\t<label>Beetle PSX</label>\n'
        '</alternativeEmulator>\n<gameList>\n<game><path>./A.chd</path><name>A</name></game>\n'
        '</gameList>\n', encoding='utf-8')
    assert [g['name'] for g in scrape_esde.parse_gamelist_xml(str(xml))] == ['A']


def test_shared_filename_matches_no_row_but_unique_one_does(monkeypatch):
    from scraper import scrape_esde
    games = [{'path': './Game A/disc1.chd', 'name': 'Game A'},
             {'path': './Game B/disc1.chd', 'name': 'Game B'},
             {'path': './Solo.chd', 'name': 'Solo'}]
    monkeypatch.setattr(scrape_esde, 'find_gamelist_xml', lambda f: '/x/gamelist.xml')
    monkeypatch.setattr(scrape_esde, 'parse_gamelist_xml', lambda p: list(games))
    assert scrape_esde.fetch_esde_game_details('./disc1.chd', 'psx') is None
    assert scrape_esde.fetch_esde_game_details('./Solo.chd', 'psx')['name'] == 'Solo'


def test_percent_text_in_a_rom_name_is_not_decoded(monkeypatch):
    from scraper import scrape_esde
    games = [{'path': './Game%20One.chd', 'name': 'Literal'},
             {'path': './Game One.chd', 'name': 'Spaced'}]
    monkeypatch.setattr(scrape_esde, 'find_gamelist_xml', lambda f: '/x/gamelist.xml')
    monkeypatch.setattr(scrape_esde, 'parse_gamelist_xml', lambda p: list(games))
    assert scrape_esde.fetch_esde_game_details('./Game%20One.chd', 'psx')['name'] == 'Literal'


def test_media_reference_expands_home_and_keeps_hidden_dot(monkeypatch):
    from scraper.scrape_esde import _media_ref_relative
    monkeypatch.setenv('HOME', '/home/someone')
    assert _media_ref_relative('~/art/a.png') == '/home/someone/art/a.png'
    assert _media_ref_relative('./.hidden/a.png') == '.hidden/a.png'
    assert _media_ref_relative('./a.png') == 'a.png'
    assert _media_ref_relative('../a.png') == '../a.png'


def test_search_normalises_the_search_title_once(monkeypatch):
    from scraper import scrape_esde, match_scorer
    games = [{'path': f'./g{i}.zip', 'name': f'Other Thing {i}'} for i in range(30)]
    games.append({'path': './m.zip', 'name': 'Mario Kart Game'})
    monkeypatch.setattr(scrape_esde, 'find_gamelist_xml', lambda f: '/x/gamelist.xml')
    monkeypatch.setattr(scrape_esde, 'parse_gamelist_xml', lambda p: list(games))
    seen = []
    real = match_scorer._comparable
    monkeypatch.setattr(match_scorer, '_comparable', lambda t: (seen.append(t), real(t))[1])
    out = scrape_esde.search_esde_games('Mario Kart', 'snes')
    assert out and out[0]['name'] == 'Mario Kart Game'
    assert seen.count('Mario Kart') == 1
