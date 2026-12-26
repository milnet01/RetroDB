"""PASS-59-344: sales from Wikipedia's best-selling games lists, before the AI."""
import inspect
import json
import time

import pytest

from scraper import hybrid_scraper, scrape_ai, service_limits, wikipedia_sales
from services.ai_fill import fill_game
from services.database import execute, query
from services.field_sources import credits
from services.game_query import load_game
from tests.test_box_auto import images, make_game  # noqa: F401

_REAL_FIGURES = wikipedia_sales._figures

PAGE = """
<table class="wikitable"><tr><th>Key</th></tr><tr><td>Game was bundled</td></tr></table>
<table class="wikitable"><tr><th>Game</th><th>Developer</th><th>Copies sold<sup>[a]</sup></th></tr>
<tr><th scope="row"><i><a>Pok&eacute;mon Red</a></i> &dagger;</th><td rowspan="2">Game Freak</td>
<td><span data-sort-value="1">31.30</span>&nbsp;million<sup class="reference">[12]</sup></td></tr>
<tr><td><span style="display: none">Alpha</span><i>Dr. Mario</i></td><td>5,340,000</td></tr>
<tr><td>Tetris</td><td>Nintendo</td><td>35 million</td></tr>
<tr><td>Tetris</td><td>Other</td><td>2 million</td></tr>
<tr><td>No Figure</td><td>Other</td><td>Unknown</td></tr></table>
"""


class _Reply:
    def __init__(self, status=200):
        self.status_code = status

    def json(self):
        return {'parse': {'text': PAGE}}


@pytest.fixture
def online(monkeypatch, tmp_path):
    """The real cache in a scratch file, and a Wikipedia that answers PAGE."""
    asked = []
    monkeypatch.setattr(wikipedia_sales, '_figures', _REAL_FIGURES)
    monkeypatch.setattr(wikipedia_sales, '_cache_path', lambda: str(tmp_path / 'sales.json'))
    monkeypatch.setattr(service_limits, 'take_turn', lambda source: None)
    monkeypatch.setattr(wikipedia_sales, 'http_get',
                        lambda url, params, **k: asked.append(params['page']) or _Reply())
    return asked


def test_a_page_is_read_into_title_and_copies():
    assert wikipedia_sales.parse_page(PAGE) == {'pokemon red': 31_300_000, 'dr mario': 5_340_000}


def test_a_page_is_asked_for_once_and_nothing_about_the_game_is_sent(online):
    assert wikipedia_sales.units_sold('gb', 'Dr. Mario') == 5_340_000
    assert wikipedia_sales.units_sold('gbc', 'My Homebrew', 'Pokemon Red') == 31_300_000
    assert wikipedia_sales.units_sold('zxspectrum', 'Dr. Mario') is None
    assert online == ['List of best-selling Game Boy video games']


def test_an_old_copy_serves_while_wikipedia_does_not_answer(online, monkeypatch, tmp_path):
    wikipedia_sales.units_sold('gb', 'Dr. Mario')
    cache = json.loads((tmp_path / 'sales.json').read_text())
    for kept in cache.values():
        kept['read_at'] = time.time() - wikipedia_sales.MAX_AGE - 1
    (tmp_path / 'sales.json').write_text(json.dumps(cache))
    calls = []
    monkeypatch.setattr(wikipedia_sales, 'http_get',
                        lambda *a, **k: calls.append(1) or _Reply(503))
    assert wikipedia_sales.units_sold('gb', 'Dr. Mario') == 5_340_000
    assert wikipedia_sales.units_sold('gb', 'Dr. Mario') == 5_340_000
    assert calls == [1]  # not asked again for an hour


@pytest.fixture
def ai(monkeypatch):
    """'Box Probe' is on every list, and an AI that knows nothing."""
    asked = []
    monkeypatch.setattr(wikipedia_sales, '_figures', lambda page: {'box probe': 2_000_000})

    def ask(*args, existing_metadata=None, **kwargs):
        asked.append(existing_metadata)
        return scrape_ai.NoValues()
    monkeypatch.setattr(scrape_ai, 'get_game_details', ask)
    return asked


def test_ai_fill_takes_the_listed_figure_and_does_not_ask_for_it(ai, make_game):  # noqa: F811
    gid = make_game()
    assert fill_game(load_game(gid)) == ['units_sold']
    row = query("SELECT units_sold, scrape_history FROM games WHERE id = ?", (gid,), one=True)
    assert row['units_sold'] == 2_000_000
    assert credits(row['scrape_history'])['units_sold'] == 'Wikipedia'
    assert ai[0]['units_sold'] == '2000000'


def test_ai_fill_keeps_a_stored_figure_and_an_unticked_field(ai, make_game):  # noqa: F811
    gid = make_game()
    fill_game(load_game(gid), fields={'description'})
    assert load_game(gid)['units_sold'] is None
    execute("UPDATE games SET units_sold = 5 WHERE id = ?", (gid,))
    fill_game(load_game(gid))
    assert load_game(gid)['units_sold'] == 5


@pytest.mark.parametrize(('stored', 'wanted', 'credit'), [
    (None, 2_000_000, ['units_sold (Wikipedia)']), (7, 7, [])])
def test_a_scrape_fills_only_an_empty_figure(ai, stored, wanted, credit):
    metadata = {'title': 'Box Probe', 'units_sold': stored}
    result = {'filled_fields': [], 'sources_used': []}
    hybrid_scraper._fill_listed_sales(metadata, result, 'ps2', 'x')
    assert metadata['units_sold'] == wanted and result['filled_fields'] == credit


def test_the_scrape_asks_the_lists_before_the_ai():
    source = inspect.getsource(hybrid_scraper._run_fallbacks)
    assert source.index('_fill_listed_sales(') < source.index('_run_ai_fallback(')
