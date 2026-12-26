"""Sales figures from Wikipedia's best-selling games lists (PASS-59-344).

One page per console. Only the page's name is sent, never anything about the
library: a page is read whole, kept in data/wikipedia_sales.json, and games
are matched to it here. A figure fills only an empty `units_sold`.
"""

import json
import logging
import os
import threading
import time
from html.parser import HTMLParser

import config
from scraper import service_limits
from scraper.base_scraper import http_get
from scraper.scrape_ai import parse_units_sold
from services.achievement_linking import normalize_title_for_dedup
from services.atomic_io import atomic_write_json

logger = logging.getLogger(__name__)

API = 'https://en.wikipedia.org/w/api.php'
LABEL = 'Wikipedia'
# A page is read again after this long; the old copy serves while it cannot be.
MAX_AGE = 30 * 24 * 3600
_MAX_BYTES = 5 * 1024 * 1024

_PAGE_CONSOLES = {
    'Atari 2600 games': ('atari2600',),
    'Dreamcast games': ('dreamcast',),
    'Game Boy Advance video games': ('gba',),
    'Game Boy video games': ('gb', 'gbc'),
    'GameCube video games': ('gc', 'gamecube'),
    'Nintendo 3DS video games': ('n3ds', '3ds'),
    'Nintendo 64 video games': ('n64',),
    'Nintendo DS video games': ('nds',),
    'Nintendo Entertainment System video games': ('nes', 'famicom'),
    'Nintendo Switch 2 video games': ('switch2',),
    'Nintendo Switch video games': ('switch',),
    'PlayStation video games': ('psx',),
    'PlayStation 2 video games': ('ps2',),
    'PlayStation 3 video games': ('ps3',),
    'PlayStation 4 video games': ('ps4',),
    'PlayStation 5 video games': ('ps5',),
    'PlayStation Portable video games': ('psp',),
    'Sega Genesis games': ('megadrive', 'genesis', 'megadrivejp'),
    'Sega Saturn games': ('saturn', 'saturnjp'),
    'Super Nintendo Entertainment System video games': ('snes', 'sfc', 'snesna'),
    'Wii U video games': ('wiiu',),
    'Wii video games': ('wii',),
    'Xbox 360 video games': ('xbox360',),
    'Xbox One video games': ('xboxone',),
    'Xbox video games': ('xbox',),
}
PAGES = {folder: f'List of best-selling {page}'
         for page, folders in _PAGE_CONSOLES.items() for folder in folders}

_TITLE_HEADS = ('game', 'title')
_SALES_HEADS = ('copies sold', 'sales', 'copies', 'units sold')
_VOID = {'br', 'img', 'hr', 'input', 'link', 'meta', 'wbr', 'col'}

_lock = threading.Lock()


class _Tables(HTMLParser):
    """Every table of a page as rows of (text, row span, column span)."""

    def __init__(self):
        super().__init__()
        self.tables = []
        self._open = []      # the tables being read, innermost last
        self._cell = None
        self._hidden = []    # tags inside one whose text is not shown

    def handle_starttag(self, tag, attrs):
        attrs = {k: v or '' for k, v in attrs}
        if tag in _VOID:
            if tag == 'br' and self._cell:
                self._cell[0].append(' ')
            return
        if self._hidden or tag in ('style', 'script', 'sup') or 'display:none' in attrs.get(
                'style', '').replace(' ', ''):
            self._hidden.append(tag)
        elif tag == 'table':
            self._open.append([])
            self.tables.append(self._open[-1])
        elif tag == 'tr' and self._open:
            self._open[-1].append([])
        elif tag in ('td', 'th') and self._open and self._open[-1]:
            def span(name):
                return int(attrs[name]) if attrs.get(name, '').isdecimal() else 1
            self._cell = ([], span('rowspan'), span('colspan'))
            self._open[-1][-1].append(self._cell)

    def handle_endtag(self, tag):
        if self._hidden:
            if tag == self._hidden[-1]:
                self._hidden.pop()
        elif tag == 'table' and self._open:
            self._open.pop()
        elif tag in ('td', 'th'):
            self._cell = None

    def handle_data(self, data):
        if self._cell and not self._hidden:
            self._cell[0].append(data)


def _grid(rows):
    """A table's rows as lists of cell texts, each spanning cell repeated."""
    held, out = {}, []
    for row in rows:
        line, cells = [], iter(row)
        while True:
            column = len(line)
            if held.get(column, (0, ''))[0]:
                left, text = held[column]
                held[column] = (left - 1, text)
                line.append(text)
                continue
            cell = next(cells, None)
            if cell is None:
                break
            text = ' '.join(''.join(cell[0]).split())
            for offset in range(min(cell[2], 50)):
                held[column + offset] = (cell[1] - 1, text)
                line.append(text)
        out.append(line)
    return out


def parse_page(html):
    """{title key: copies sold} from a list page. A title listed with two
    different figures is left out: nothing says which is the game's."""
    parser = _Tables()
    parser.feed(html)
    found, unclear = {}, set()
    for rows in parser.tables:
        grid = _grid(rows)
        heads = [h.lower() for h in grid[0]] if grid else []
        title_at = next((i for i, h in enumerate(heads) if h.startswith(_TITLE_HEADS)), None)
        sales_at = next((i for i, h in enumerate(heads) if h.startswith(_SALES_HEADS)), None)
        if title_at is None or sales_at is None:
            continue
        for line in grid[1:]:
            if len(line) <= max(title_at, sales_at):
                continue
            key = normalize_title_for_dedup(line[title_at])
            units = parse_units_sold(line[sales_at])
            if not key or units is None:
                continue
            if found.setdefault(key, units) != units:
                unclear.add(key)
    return {key: units for key, units in found.items() if key not in unclear}


def _cache_path():
    return os.path.join(config.BASE_DIR, 'data', 'wikipedia_sales.json')


def _read_cache():
    try:
        with open(_cache_path(), encoding='utf-8') as f:
            cache = json.load(f)
    except (OSError, ValueError):
        return {}
    return cache if isinstance(cache, dict) else {}


def _download(page):
    """The page's figures, or None when it could not be read."""
    if not service_limits.wait_for_turn(service_limits.WIKIPEDIA):
        return None
    reply = http_get(API, params={'action': 'parse', 'page': page, 'prop': 'text',
                                  'redirects': 1, 'format': 'json', 'formatversion': 2},
                     headers={'User-Agent': f'RetroDB/{config.APP_VERSION}'},
                     max_bytes=_MAX_BYTES)
    try:
        if reply is None or reply.status_code != 200:
            raise ValueError(f'status {reply.status_code if reply is not None else None}')
        figures = parse_page(reply.json()['parse']['text'])
        if not figures:
            raise ValueError('no sales table found')
    except (ValueError, KeyError, TypeError) as e:
        logger.warning(f'Wikipedia page {page!r} not read: {e}')
        service_limits.stop(service_limits.WIKIPEDIA, 3600, service_limits.UNAVAILABLE)
        return None
    return figures


def _figures(page):
    """The page's figures: the kept copy, or a new one when that is old."""
    with _lock:
        cache = _read_cache()
        kept = cache.get(page)
        if not isinstance(kept, dict) or not isinstance(kept.get('figures'), dict):
            kept = None
        if kept and 0 <= time.time() - kept.get('read_at', 0) < MAX_AGE:
            return kept['figures']
        figures = _download(page)
        if figures is None:
            return kept['figures'] if kept else {}
        cache[page] = {'read_at': int(time.time()), 'figures': figures}
        try:
            atomic_write_json(_cache_path(), cache)
        except OSError as e:
            logger.warning(f'Wikipedia sales not kept: {e}')
        return figures


def units_sold(system_folder, *titles):
    """Copies sold of the first of `titles` the console's list has, or None."""
    page = PAGES.get((system_folder or '').lower())
    keys = [key for key in map(normalize_title_for_dedup, titles) if key]
    if not page or not keys:
        return None
    figures = _figures(page)
    return next((figures[key] for key in keys if key in figures), None)
