# =============================================================================
# RETRODB - CLZ Import Blueprint
# =============================================================================
# Handles importing game collections from CLZ Games PDF exports.
# =============================================================================

from flask import Blueprint, request, redirect, url_for
from flask_babel import gettext as _
import os
import re
import tempfile
import time
import logging
from datetime import datetime, timezone

import config
from services.analytics import invalidate_analytics_cache
from services.database import get_db, query, execute
from services.game_utils import new_game_title, system_defaults
from services.normalization import normalize_genre
from services.system_catalog import SYSTEM_NAME_MAP
from flask import g

from services.auth import editor_required, login_required
from services.api_helpers import handle_api_errors, success, error

from services.achievement_linking import normalize_title_for_dedup as normalize_title

logger = logging.getLogger(__name__)

bp = Blueprint('clz_import', __name__)


def clz_release_date(text):
    """A CLZ date as exactly as CLZ knows it: "Nov 09, 2018" is a day, "2018"
    a year, never 1 January (PASS-59-242)."""
    from services.release_dates import source_date
    if not text:
        return None
    try:
        return source_date(datetime.strptime(text, '%b %d, %Y').strftime('%Y-%m-%d'))
    except (ValueError, TypeError):
        year = re.search(r'\d{4}', str(text))
        return source_date(year.group()) if year else None


# =============================================================================
# CLZ PLATFORM MAPPING
# =============================================================================

# CLZ platform to RetroDB system folder mapping
# Keys must be lowercase - lookup converts to lowercase
CLZ_PLATFORM_MAP = {
    # PlayStation - ALL variants
    'playstation': 'psx',
    'playstation 1': 'psx',
    'ps1': 'psx',
    'psx': 'psx',
    'sony playstation': 'psx',
    'playstation 2': 'ps2',
    'ps2': 'ps2',
    'sony playstation 2': 'ps2',
    'playstation 3': 'ps3',
    'ps3': 'ps3',
    'sony playstation 3': 'ps3',
    'playstation 4': 'ps4',
    'ps4': 'ps4',
    'sony playstation 4': 'ps4',
    'playstation 5': 'ps5',
    'ps5': 'ps5',
    'sony playstation 5': 'ps5',
    'psp': 'psp',
    'playstation portable': 'psp',
    'sony psp': 'psp',
    'playstation vita': 'psvita',
    'ps vita': 'psvita',
    'psvita': 'psvita',
    'vita': 'psvita',
    'playstation 4 vr': 'ps4',
    'playstation vr': 'ps4',
    'psvr': 'ps4',
    'ps vr': 'ps4',
    'playstation vr2': 'ps5',
    'psvr2': 'ps5',
    # Xbox - ALL variants
    'xbox': 'xbox',
    'microsoft xbox': 'xbox',
    'xbox 360': 'xbox360',
    'microsoft xbox 360': 'xbox360',
    'xbox one': 'xboxone',
    'microsoft xbox one': 'xboxone',
    'xbox series x': 'xboxseriesx',
    'xbox series s': 'xboxseriesx',
    'xbox series x/s': 'xboxseriesx',
    'xbox series': 'xboxseriesx',
    # Nintendo - ALL variants
    'nes': 'nes',
    'nintendo entertainment system': 'nes',
    'nintendo': 'nes',
    'famicom': 'nes',
    'snes': 'snes',
    'super nintendo': 'snes',
    'super nintendo entertainment system': 'snes',
    'super famicom': 'snes',
    'nintendo 64': 'n64',
    'n64': 'n64',
    'gamecube': 'gc',
    'nintendo gamecube': 'gc',
    'gc': 'gc',
    'ngc': 'gc',
    'wii': 'wii',
    'nintendo wii': 'wii',
    'wii u': 'wiiu',
    'nintendo wii u': 'wiiu',
    'wiiu': 'wiiu',
    'nintendo switch': 'switch',
    'switch': 'switch',
    'game boy': 'gb',
    'gameboy': 'gb',
    'nintendo game boy': 'gb',
    'gb': 'gb',
    'game boy color': 'gbc',
    'gameboy color': 'gbc',
    'gbc': 'gbc',
    'game boy advance': 'gba',
    'gameboy advance': 'gba',
    'gba': 'gba',
    'nintendo ds': 'nds',
    'ds': 'nds',
    'nds': 'nds',
    '3ds': 'n3ds',
    'nintendo 3ds': 'n3ds',
    'n3ds': 'n3ds',
    'new 3ds': 'n3ds',
    'new nintendo 3ds': 'n3ds',
    'virtual boy': 'virtualboy',
    'virtualboy': 'virtualboy',
    # Sega - ALL variants
    'genesis': 'megadrive',
    'sega genesis': 'megadrive',
    'mega drive': 'megadrive',
    'sega mega drive': 'megadrive',
    'genesis / mega drive': 'megadrive',
    'megadrive': 'megadrive',
    'sega cd': 'segacd',
    'mega cd': 'segacd',
    'segacd': 'segacd',
    'saturn': 'saturn',
    'sega saturn': 'saturn',
    'dreamcast': 'dreamcast',
    'sega dreamcast': 'dreamcast',
    'dc': 'dreamcast',
    'game gear': 'gamegear',
    'sega game gear': 'gamegear',
    'gamegear': 'gamegear',
    'gg': 'gamegear',
    'master system': 'mastersystem',
    'sega master system': 'mastersystem',
    'sms': 'mastersystem',
    '32x': 'sega32x',
    'sega 32x': 'sega32x',
    'sega32x': 'sega32x',
    'sg-1000': 'sg1000',
    'sega sg-1000': 'sg1000',
    # Computers - ALL variants
    'pc': 'windows9x',
    'dos': 'dos',
    'ms-dos': 'dos',
    'msdos': 'dos',
    'ibm pc': 'dos',
    'pc dos': 'dos',
    'windows': 'windows9x',
    'pc (windows)': 'windows9x',
    'commodore 64': 'c64',
    'c64': 'c64',
    'c-64': 'c64',
    'cbm 64': 'c64',
    'cbm64': 'c64',
    'commodore64': 'c64',
    'amiga': 'amiga',
    'commodore amiga': 'amiga',
    'zx spectrum': 'zxspectrum',
    'spectrum': 'zxspectrum',
    'sinclair zx spectrum': 'zxspectrum',
    'amstrad cpc': 'amstradcpc',
    'cpc': 'amstradcpc',
    'atari st': 'atarist',
    'atari ste': 'atarist',
    'st': 'atarist',
    'msx': 'msx',
    'msx2': 'msx',
    'apple ii': 'apple2',
    'apple 2': 'apple2',
    'apple iigs': 'apple2gs',
    # Atari consoles
    'atari 2600': 'atari2600',
    'atari vcs': 'atari2600',
    'vcs': 'atari2600',
    'atari 5200': 'atari5200',
    'atari 7800': 'atari7800',
    'atari jaguar': 'atarijaguar',
    'jaguar': 'atarijaguar',
    'atari lynx': 'atarilynx',
    'lynx': 'atarilynx',
    # Other consoles
    '3do': '3do',
    '3do interactive multiplayer': '3do',
    'panasonic 3do': '3do',
    'neo geo': 'neogeo',
    'neogeo': 'neogeo',
    'neo-geo': 'neogeo',
    'snk neo geo': 'neogeo',
    'neo geo aes': 'neogeo',
    'neo geo cd': 'neogeocd',
    'neogeo cd': 'neogeocd',
    'neo geo pocket': 'ngp',
    'neo geo pocket color': 'ngpc',
    'ngpc': 'ngpc',
    'turbografx-16': 'pcengine',
    'turbografx 16': 'pcengine',
    'pc engine': 'pcengine',
    'tg16': 'pcengine',
    'pc engine cd': 'pcenginecd',
    'turbografx-cd': 'pcenginecd',
    'colecovision': 'colecovision',
    'coleco': 'colecovision',
    'intellivision': 'intellivision',
    'mattel intellivision': 'intellivision',
    'vectrex': 'vectrex',
    'wonderswan': 'wonderswan',
    'wonderswan color': 'wonderswancolor',
    'arcade': 'arcade',
    'mame': 'arcade',
}

# =============================================================================
# CLZ IMPORT ROUTES
# =============================================================================

@bp.route('/clz-import')
@login_required
def clz_import():
    """CLZ Games Import — redirect to unified Game Imports page."""
    return redirect(url_for('game_imports.game_imports_page', tab='clz'))


class _PdfRefused(Exception):
    """The PDF cannot be read; carries the reply to give the user."""

    def __init__(self, message, code, **extra):
        super().__init__(message)
        self.message = message
        self.code = code
        self.extra = extra


def _clz_columns(table, previous_map):
    """(column map, index of the first data row) for `table`, or None to skip it.

    Only the first page of a CLZ export has a header row (the one with a
    platform and a title heading); later tables reuse `previous_map`.
    """
    header_row = None
    for i, row in enumerate(table):
        cells = [str(cell) for cell in row or () if cell]
        # Whole words: a "Platformer" genre is not the platform heading.
        if all(any(re.search(rf'\b{word}\b', cell, re.IGNORECASE) for cell in cells)
               for word in ('platform', 'title')):
            header_row = i
            break

    if header_row is None:
        # No header row: the mapping from the previous page, data from row 0.
        return (previous_map, 0) if previous_map is not None else None

    headers = [str(h).strip().lower() if h else '' for h in table[header_row]]
    col_map = {}
    for i, h in enumerate(headers):
        for name in ('platform', 'title', 'release', 'publisher', 'developer', 'genre'):
            if name in h:
                col_map[name] = i
                break
    if 'title' not in col_map:
        return None
    return col_map, header_row + 1


def _clz_cell(row, col_map, name, max_len):
    """One cell as clean text: cut to `max_len` first (Pass 32.8: a 100 MB cell
    would otherwise be a 100 MB regex input), then line breaks become spaces."""
    idx = col_map.get(name)
    text = str(row[idx]).strip() if idx is not None and row[idx] else ''
    return re.sub(r'[\n\r\t]+', ' ', text[:max_len]).strip()


def _clz_game(row, col_map, max_len):
    """The game a table row describes, or None when it has no usable title.

    A row with a platform and an empty title cell is kept: it may be the
    second half of a row a page break cut, and _merge_split_rows drops it
    when it is not."""
    if not row or len(row) <= max(col_map.values()):
        return None
    title = str(row[col_map['title']]).strip() if row[col_map['title']] else ''
    if title.lower() == 'none':
        title = ''
    if title.lower() == 'title':
        return None

    def cell(name):
        return _clz_cell(row, col_map, name, max_len)

    def optional(name):
        # pdfplumber writes an empty cell as None; the text can say so too.
        text = cell(name)
        return '' if text == 'None' else text

    if not title and not optional('platform'):
        return None
    return {
        'title': re.sub(r'\s+', ' ', cell('title')) if title else '',
        'clz_platform': re.sub(r'\s+', ' ', cell('platform')),
        'release_date': optional('release'),
        'publisher': optional('publisher'),
        'developer': optional('developer'),
        'genre': optional('genre'),
    }


def _read_clz_pdf(tmp_path, max_games, max_len):
    """The games listed in the PDF at `tmp_path`, in page order.

    Raises _PdfRefused for a PDF over the page cap or the time budget.
    """
    # Pass 25.5 — page-count ceiling: a pathological 10 000-page PDF would
    # block a worker for minutes.
    max_pages = getattr(config, 'CLZ_PDF_MAX_PAGES', 500)
    # PASS-59-451: page and size caps still let one crafted page keep the
    # worker busy, so the whole read also has a time budget. It is checked
    # between pages, so one slow page can still run past it.
    deadline = time.monotonic() + getattr(config, 'CLZ_PDF_MAX_SECONDS', 120)
    import pdfplumber
    games = []
    with pdfplumber.open(tmp_path) as pdf:
        if len(pdf.pages) > max_pages:
            raise _PdfRefused(
                _('PDF has %(pages)s pages; maximum is %(max)s.') % {'pages': len(pdf.pages), 'max': max_pages},
                400)
        # The column mapping of the last header seen (later pages have none).
        col_map = None
        for page_number, page in enumerate(pdf.pages):
            page_top = page_number > 0
            if time.monotonic() > deadline:
                raise _PdfRefused(_('This PDF takes too long to read. Export a smaller one from CLZ.'),
                                  422, field='file')
            for table in page.extract_tables():
                if not table:
                    continue
                columns = _clz_columns(table, col_map)
                if columns is None:
                    continue
                col_map, first_row = columns
                for row in table[first_row:]:
                    game = _clz_game(row, col_map, max_len)
                    if game is None:
                        continue
                    if page_top:
                        game['page_top'] = True
                        page_top = False
                    games.append(game)
                    if len(games) >= max_games:
                        logger.warning(
                            f"CLZ PDF truncated at MAX_GAMES={max_games}; further rows skipped"
                        )
                        return games
    return games


def _merge_split_rows(games):
    """Join rows that a page break cut in two.

    pdfplumber extracts each page independently, so a table row that spans a
    page break becomes two partial rows:
      Page N  : "PlayStation"  | "Assassin's Creed: Rogue" | "Mar 20,"
      Page N+1: "4"           | "Remastered"              | "2018"
    A row is a continuation when its platform is unrecognized but, appended
    to the previous row's platform, forms a known CLZ platform (or is a pure
    number like "2", "4", "360"). The first row of a later page is one too
    when the two platforms together are one ("Nintendo" / "Switch").
    """
    merged_games = []
    merge_count = 0
    for game in games:
        plat = game['clz_platform'].lower().strip()
        if plat and merged_games:
            prev = merged_games[-1]
            prev_plat = prev['clz_platform'].lower().strip()
            combined = f"{prev_plat} {plat}"
            unknown = plat not in CLZ_PLATFORM_MAP
            # "Nintendo" and "Switch" are each a platform too, so that pair
            # is joined only where a page break can have cut it.
            if ((unknown and (combined in CLZ_PLATFORM_MAP or plat.isdigit()))
                    or (game.get('page_top') and combined in CLZ_PLATFORM_MAP)):
                prev['clz_platform'] = f"{prev['clz_platform']} {game['clz_platform']}".strip()
                for field in ('title', 'release_date', 'publisher', 'developer', 'genre'):
                    cont_val = game.get(field, '').strip()
                    if cont_val and cont_val != 'None':
                        prev_val = prev.get(field, '').strip()
                        prev[field] = f"{prev_val} {cont_val}".strip() if prev_val else cont_val
                merge_count += 1
                continue

        game.pop('page_top', None)
        if game['title']:
            merged_games.append(game)

    if merge_count:
        logger.info(f"CLZ Import: Merged {merge_count} page-boundary split rows")
    return merged_games


def _attach_systems(games, systems_dict, may_create):
    """Set each game's system_* fields and whether the library already has it."""
    # Get existing games for duplicate detection (normalized for fuzzy matching).
    # Pass 25.5 — scope the SELECT to only the systems this import actually
    # references. On a 5 000+ game library importing a 50-game CLZ export of
    # just PSX + PS2, this reads ~1 000 rows instead of the whole table.
    target_system_ids = set()
    for game in games:
        matched_folder = CLZ_PLATFORM_MAP.get(game['clz_platform'].lower().strip())
        if matched_folder and matched_folder in systems_dict:
            target_system_ids.add(systems_dict[matched_folder]['id'])

    existing_games = {}
    if target_system_ids:
        id_list = sorted(target_system_ids)
        placeholders = ','.join('?' * len(id_list))
        rows = query(
            f"SELECT id, title, clz_title, system_id FROM games "
            f"WHERE system_id IN ({placeholders})",
            tuple(id_list),
        )
        for game in rows:
            # The title CLZ gave is kept too: a renamed game is still known.
            for title in (game['title'], game['clz_title']):
                if title:
                    existing_games[(normalize_title(title), game['system_id'])] = game['id']

    unmatched_platforms = set()
    for game in games:
        platform_lower = game['clz_platform'].lower().strip()
        matched_folder = CLZ_PLATFORM_MAP.get(platform_lower)
        if matched_folder and matched_folder in systems_dict:
            system_info = systems_dict[matched_folder]
            game['system_id'] = system_info['id']
            game['system_name'] = system_info['name']
            game['system_folder'] = matched_folder
            key = (normalize_title(game['title']), system_info['id'])
            game['existing'] = key in existing_games
        elif matched_folder and may_create:
            game['system_id'] = None
            game['system_name'] = SYSTEM_NAME_MAP.get(matched_folder, matched_folder.upper())
            game['system_folder'] = matched_folder
            game['new_system'] = True
            game['existing'] = False
        else:
            game['system_id'] = None
            game['system_name'] = None
            game['system_folder'] = None
            game['existing'] = False
            if platform_lower:
                if matched_folder:
                    unmatched_platforms.add(f"{platform_lower} -> {matched_folder} (system not in DB)")
                else:
                    unmatched_platforms.add(f"{platform_lower} (no mapping)")

        game['selected'] = False

    if unmatched_platforms:
        logger.info(f"CLZ Import: Unmatched platforms: {sorted(unmatched_platforms)}")


@bp.route('/api/clz-import/parse', methods=['POST'])
@editor_required
@handle_api_errors
def api_clz_parse():
    """Parse CLZ PDF export and return game list"""
    try:
        import pdfplumber  # noqa: F401  (checked here; _read_clz_pdf imports it)
    except ImportError:
        return error(
            _('pdfplumber module not installed. Please run: pip install pdfplumber --break-system-packages'),
            400,
        )

    if 'file' not in request.files:
        return error(_('No file uploaded'), code=400)

    file = request.files['file']
    if not file.filename.lower().endswith('.pdf'):
        return error(_('File must be a PDF'), code=415)

    # Read file content for size and magic byte validation
    MAX_PDF_SIZE = 50 * 1024 * 1024  # 50MB
    content = file.read()

    if len(content) > MAX_PDF_SIZE:
        return error(_('File too large (%(size)sMB). Maximum size is 50MB') % {'size': len(content) // (1024*1024)}, 400)

    if not content.startswith(b'%PDF'):
        return error(_('Invalid PDF file (bad magic bytes)'), 400)

    # Save to temp file
    with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp:
        tmp.write(content)
        tmp_path = tmp.name

    # Pass 32.8: per-cell and per-list caps. Page count alone doesn't stop
    # a crafted PDF with a 100 MB text run in a single cell, or a "legal"
    # 500-page PDF with 500k rows — both land massive strings in re.sub
    # and subsequently in SQLite inserts.
    max_cell_len = getattr(config, 'CLZ_PDF_MAX_CELL_BYTES', 4096)
    max_games = getattr(config, 'CLZ_PDF_MAX_GAMES', 50_000)
    try:
        games = _read_clz_pdf(tmp_path, max_games, max_cell_len)
    except _PdfRefused as refused:
        return error(refused.message, refused.code, **refused.extra)
    finally:
        # Pass 25.5 — always clean up the temp file, even if pdfplumber raised.
        try:
            os.unlink(tmp_path)
        except OSError:
            pass

    games = _merge_split_rows(games)

    systems = query("SELECT id, name, folder FROM systems ORDER BY name")
    systems_dict = {s['folder']: {'id': s['id'], 'name': s['name']} for s in systems}
    systems_map = {str(s['id']): s['name'] for s in systems}
    logger.info(f"CLZ Import: Available system folders: {sorted(systems_dict.keys())}")

    # A system CLZ needs that the library lacks is created by the import, for
    # an admin only (Pass 31.7), never by this preview: the user has not
    # confirmed anything yet (PASS-59-249).
    may_create = bool(g.user and g.user.get('role') == 'admin')
    _attach_systems(games, systems_dict, may_create)

    logger.info(f"CLZ Import: Parsed {len(games)} games from PDF")

    return success(games=games, systems_map=systems_map)


def _create_system(folder):
    """The id of the system for `folder`, created if the library lacks it.

    For an admin only: the folder can be any platform CLZ_PLATFORM_MAP knows.
    The Steam, Xbox and PSN imports create their few fixed systems for anyone
    with edit permission (platform_import._ensure_system_exists).
    """
    system_name, logo, system_type = system_defaults(folder)
    execute("INSERT OR IGNORE INTO systems (name, folder, logo, system_type) VALUES (?, ?, ?, ?)",
            (system_name, folder, logo, system_type))
    row = query("SELECT id FROM systems WHERE folder = ?", (folder,), one=True)
    if row:
        logger.info(f"CLZ Import: Created system '{system_name}' (folder: {folder})")
        return row['id']
    return None


@bp.route('/api/clz-import/import', methods=['POST'])
@editor_required
@handle_api_errors
def api_clz_import():
    """Import selected games from CLZ"""
    data = request.get_json(silent=True)
    games = data.get('games') if isinstance(data, dict) else None
    games = games if isinstance(games, list) else []

    if not games:
        return error(_('No games to import'), code=400)

    imported = 0
    skipped = 0
    # A malformed entry fails alone.
    failed = sum(1 for game in games if not isinstance(game, dict))
    games = [game for game in games if isinstance(game, dict)]
    for game in games:
        system_id = game.get('system_id')
        if isinstance(system_id, str) and system_id.isdecimal():
            game['system_id'] = int(system_id)
    # Any other kind of id would fail the whole import further down.
    usable = [game for game in games
              if game.get('system_id') is None or type(game['system_id']) is int]
    failed += len(games) - len(usable)
    games = usable

    # A system the preview named as new is created now, for an admin only.
    is_admin = bool(g.user and g.user.get('role') == 'admin')
    known_folders = set(CLZ_PLATFORM_MAP.values())
    created = {}
    for game in games:
        folder = game.get('system_folder')
        if game.get('system_id') is None and game.get('new_system') and is_admin \
                and folder in known_folders:
            if folder not in created:
                created[folder] = _create_system(folder)
            game['system_id'] = created[folder]

    conn = None
    try:
        conn = get_db()
        c = conn.cursor()

        # Build normalized lookup for duplicate detection (handles diacritics/punctuation).
        # Pass 48.3 — scope to the target systems (like the parse path at
        # api_clz_parse) instead of scanning the whole games table; an import
        # only ever collides with games in the systems it targets.
        target_system_ids = sorted({
            game.get('system_id') for game in games if game.get('system_id') is not None
        })
        existing_norm = set()
        if target_system_ids:
            placeholders = ','.join('?' * len(target_system_ids))
            for row in c.execute(
                f"SELECT title, clz_title, system_id FROM games "
                f"WHERE system_id IN ({placeholders})",
                target_system_ids,
            ).fetchall():
                for title in (row['title'], row['clz_title']):
                    if title:
                        existing_norm.add((normalize_title(title), row['system_id']))

        for game in games:
            try:
                # The same title and sort title the Steam, Xbox and PSN imports give.
                title, sort_title = new_game_title(game['title'])
                if not title:
                    skipped += 1
                    continue
                # Check if game already exists (normalized matching)
                if any((normalize_title(name), game['system_id']) in existing_norm
                       for name in (title, game['title'])):
                    skipped += 1
                    continue

                # Generate a placeholder ROM path (CLZ games don't have ROMs)
                system_folder = game.get('system_folder', 'unknown')
                safe_title = re.sub(r'[<>:"/\\|?*]', '', title)
                rom_path = f"clz_import/{system_folder}/{safe_title}"

                release_date = clz_release_date(game.get('release_date'))

                # Insert the game
                c.execute("""
                    INSERT INTO games (
                        title, sort_title, system_id, rom_path, scraped,
                        publisher, developer, genre, release_date,
                        clz_title, created_at
                    ) VALUES (?, ?, ?, ?, 0, ?, ?, ?, ?, ?, ?)
                """, (
                    title,
                    sort_title,
                    game['system_id'],
                    rom_path,
                    game.get('publisher', ''),
                    game.get('developer', ''),
                    normalize_genre(game.get('genre', '')),
                    release_date,
                    game['title'],
                    datetime.now(timezone.utc).isoformat()
                ))

                imported += 1
                # Track newly imported game to prevent batch duplicates
                existing_norm.add((normalize_title(title), game['system_id']))

            except Exception as e:
                logger.error(f"CLZ Import: Failed to import '{game.get('title')}': {e}")
                failed += 1

        conn.commit()

        logger.info(f"CLZ Import complete: {imported} imported, {skipped} skipped, {failed} failed")

        if imported:
            invalidate_analytics_cache()
        return success(imported=imported, skipped=skipped, failed=failed)
    finally:
        if conn:
            conn.close()
