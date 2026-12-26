# =============================================================================
# RETRODB - Reports Blueprint
# =============================================================================
# ROM Reports and naming validation routes
# =============================================================================

from flask import Blueprint, render_template, request
from flask_babel import gettext as _
import os
import shutil
import re
import logging

# Import configuration
import config

# Import services layer
from services.database import query, execute
from services.disc_files import (SHEETS, disc_order, named_tracks, playlist_repair, playlists_naming,
                                 repair_playlist, sheet_tracks, sheets_naming, tracks_in, write_new_playlist)
from services.game_cleanup import VIRTUAL_ROM_PREFIXES
from services.game_utils import (ARCADE_SET_FOLDERS, DISC_SYSTEM_FOLDERS, REGION_WORDS, copy_marks, get_system_type, is_arcade_set, suggested_filename)
from services.api_helpers import handle_api_errors, success, error
from services.auth import login_required, editor_required
from services.rom_scanner import rom_type_problem
from services.rom_folder_check import broken_discs, skipped_files
from services.rom_storage import storage_report
from services.rom_rename import RenameRefused, rename_game_file
from services.security import safe_filename, safe_path
import settings_manager

# Configure logger
logger = logging.getLogger('rom_reports')

# Create blueprint
reports_bp = Blueprint('reports', __name__)


def _get_rom_path():
    """The ROM root from Settings, read at call time: config.ROM_PATH is only
    the empty default."""
    return settings_manager.get_effective_path('rom_path', config.ROM_PATH)


def _system_types():
    """get_system_type for one report's many games: one query per console,
    not one per game (PASS-59-406)."""
    seen = {}

    def type_of(system):
        if system not in seen:
            seen[system] = get_system_type(system)
        return seen[system]
    return type_of

# =============================================================================
# CONSTANTS - ROM Naming Standards
# =============================================================================

# Invalid filename characters to check
INVALID_CHARS = [':', '?', '*', '/', '\\', '"', '<', '>', '|']

# A region tag: one region, or several split by commas, "(USA, Europe)".
# docs/ROM_NAMING_STANDARD.md lists the regions.
_REGION_WORDS = REGION_WORDS + r'|En|Eu|JP|US'
REGION_TAG_RE = re.compile(
    rf'\(((?:{_REGION_WORDS})(?:,\s*(?:{_REGION_WORDS}))*)\)', re.IGNORECASE)

# Region alias map for comparison (filename value → canonical forms)
_REGION_ALIASES = {
    'usa': ['usa', 'us', 'north america'],
    'us': ['usa', 'us', 'north america'],
    'north america': ['usa', 'us', 'north america'],
    'europe': ['europe', 'eu', 'pal'],
    'eu': ['europe', 'eu', 'pal'],
    'pal': ['europe', 'eu', 'pal'],
    'japan': ['japan', 'jp'],
    'jp': ['japan', 'jp'],
    'world': ['world', 'worldwide'],
    'worldwide': ['world', 'worldwide'],
    'en': ['usa', 'us', 'north america', 'en'],
    # A country's release is often scraped as its wider region.
    'uk': ['europe', 'eu', 'pal'],
    'netherlands': ['europe', 'eu', 'pal'],
    'sweden': ['europe', 'eu', 'pal'],
    'canada': ['usa', 'us', 'north america'],
    'china': ['asia'],
    'taiwan': ['asia'],
}


def _regions_match(file_region, db_region):
    """Case-insensitive region comparison with alias support."""
    fr = file_region.lower().strip()
    dr = db_region.lower().strip()
    if fr == dr:
        return True
    return dr in _REGION_ALIASES.get(fr, ())


# A disc's own region tag, kept in the multi-disc game's name so two releases
# stay apart. Alone or comma-joined, and language codes count.
_DISC_REGION_WORD = r'(?:' + REGION_WORDS + r'|En|Ja|De|Fr|Es|It|Pt|Nl|Sv|No|Da|Fi|Ru|Pl|Zh|Ko)'
_DISC_REGION_TAG = rf'\({_DISC_REGION_WORD}(?:,\s*{_DISC_REGION_WORD})*\)'

# Year pattern
YEAR_PATTERN = r'\((?:19|20)\d{2}\)'

# Bracketed tags that are not a publisher: a year, a language list such as
# "En,Fr,De", and the No-Intro / TOSEC release tags.
_NOT_PUBLISHER = re.compile(
    r'(?:19|20)\d{2}|[A-Z][a-z](?:,\s*[A-Z][a-z])*'
    r'|(?i:(?:Rev|Disc|Disk|CD|Side|Beta|Proto|Demo|Sample|Track)\b.*|v\d.*)')

# Games with a real file: the four imports keep made-up paths under these.
_NOT_IMPORTED = ' AND '.join(["g.rom_path NOT LIKE ? ESCAPE '\\'"] * len(VIRTUAL_ROM_PREFIXES))
_IMPORT_LIKES = tuple(p.replace('_', '\\_') + '%' for p in VIRTUAL_ROM_PREFIXES)


def _is_virtual(rom_path):
    return rom_path.startswith(VIRTUAL_ROM_PREFIXES)


# =============================================================================
# PAGE ROUTES
# =============================================================================

@reports_bp.route('/reports')
@login_required
def reports():
    """ROM Reports page"""
    from routes.tools import load_rom_tools_config
    return render_template('reports.html', recycle_days=load_rom_tools_config()['recycle_days'])


# =============================================================================
# API ROUTES - Naming Check
# =============================================================================

@reports_bp.route('/api/reports/naming-check')
@login_required
@handle_api_errors
def api_reports_naming_check():
    """Check ROM filenames against naming standard"""
    issues = []
    systems = set()
    
    # Get all games from database (join with systems to get system folder)
    games = query("""
        SELECT g.id, g.title, s.folder AS system, s.name AS system_name,
               g.rom_path, g.region, g.release_date, g.publisher,
               g.developer, g.genre
        FROM games g
        LEFT JOIN systems s ON g.system_id = s.id
        WHERE g.rom_path IS NOT NULL AND g.rom_path != ''
          AND {}
          AND LOWER(COALESCE(s.folder, '')) NOT IN ({})
    """.format(_NOT_IMPORTED, ','.join('?' * len(ARCADE_SET_FOLDERS))),
        _IMPORT_LIKES + ARCADE_SET_FOLDERS)
    
    # Read once, not once per game.
    article_placement = settings_manager.get_setting('article_placement', 'beginning')
    naming_settings = settings_manager.get_setting('naming_convention', {})
    system_type_of = _system_types()

    for game in games:
        game_id = game['id']
        title = game['title'] or ''
        system = game['system'] or 'unknown'
        rom_path = game['rom_path'] or ''
        
        systems.add(system)
        
        if not rom_path:
            continue
        
        filename = os.path.basename(rom_path)
        name_without_ext = os.path.splitext(filename)[0]
        
        found_issues = []
        suggested = None
        
        # Check for invalid characters
        for char in INVALID_CHARS:
            if char in filename:
                found_issues.append('invalid-chars')
                break
        
        # Check for underscores
        if '_' in name_without_ext:
            found_issues.append('underscore')
        
        # Check for square brackets (should be parentheses)
        if '[' in filename or ']' in filename:
            found_issues.append('bracket')
        
        # Check for moved article based on article_placement setting
        if article_placement == 'beginning':
            # Articles at end are wrong when placement is 'beginning'
            # The article may sit before the tags: "Name, The (USA)".
            if re.search(r',\s*(The|A|An)(?=\s*[(\[]|$)', name_without_ext, re.IGNORECASE):
                found_issues.append('moved-article')
        else:
            # Articles at beginning are wrong when placement is 'end'
            if re.search(r'^(The|An|A)\s+(?![.\-])', name_without_ext, re.IGNORECASE):
                found_issues.append('moved-article')
        
        system_type = system_type_of(system)

        # Load user's naming convention for this system type
        tags = naming_settings.get(system_type, ['region'])

        # Check which tags are expected but missing in the filename
        if 'region' in tags:
            if not REGION_TAG_RE.search(filename):
                found_issues.append('missing-region')

        if 'year' in tags:
            has_year = bool(re.search(YEAR_PATTERN, filename))
            if not has_year:
                found_issues.append('missing-year')

        if 'publisher' in tags:
            # Any bracketed tag that is not a region or a known other tag.
            has_publisher = any(
                not _NOT_PUBLISHER.fullmatch(content.strip())
                and not REGION_TAG_RE.fullmatch(f'({content})')
                for content in re.findall(r'\(([^)]+)\)', filename))
            if not has_publisher:
                found_issues.append('missing-publisher')

        if found_issues and title:
            ext = os.path.splitext(filename)[1]
            suggested = suggested_filename(game, title, ext, tags, system_type) or None
            if suggested == filename:
                suggested = None  # nothing to rename
        
        if found_issues:
            issues.append({
                'game_id': game_id,
                'system': system,
                'filename': filename,
                'issues': found_issues,
                'suggested': suggested
            })
    
    return success(
        issues=issues,
        systems=list(systems),
        total_checked=len(games),
    )
    


# =============================================================================
# API ROUTES - Name Mismatch Check
# =============================================================================

@reports_bp.route('/api/reports/name-mismatch')
@login_required
@handle_api_errors
def api_reports_name_mismatch():
    """Check if ROM filenames match scraped titles"""
    mismatches = []
    
    # Get all games with scraped titles (join with systems to get system folder)
    games = query("""
        SELECT g.id, g.title, s.folder AS system, s.name AS system_name,
               g.rom_path, g.region, g.release_date,
               g.publisher, g.developer, g.genre
        FROM games g
        LEFT JOIN systems s ON g.system_id = s.id
        WHERE g.rom_path IS NOT NULL AND g.rom_path != ''
          AND g.title IS NOT NULL AND g.title != ''
          AND {}
          AND LOWER(COALESCE(s.folder, '')) NOT IN ({})
    """.format(_NOT_IMPORTED, ','.join('?' * len(ARCADE_SET_FOLDERS))),
        _IMPORT_LIKES + ARCADE_SET_FOLDERS)
    
    # Helper: normalise a string for title comparison
    def normalize(s):
        from services.game_utils import normalize_article_for_comparison
        s = normalize_article_for_comparison(s)
        s = s.lower()
        s = re.sub(r"[''`]", "'", s)
        s = re.sub(r'[:\-–—/\\]', ' ', s)
        s = re.sub(r'\s+', ' ', s)
        return s.strip()

    year_re = re.compile(r'\(((?:19|20)\d{2})\)')

    # Read once, not once per game.
    naming_settings = settings_manager.get_setting('naming_convention', {})
    system_type_of = _system_types()

    for game in games:
        game_id = game['id']
        scraped_title = game['title']
        system = game['system'] or 'unknown'
        rom_path = game['rom_path']

        filename = os.path.basename(rom_path)
        name_without_ext = os.path.splitext(filename)[0]

        # Extract game name from filename (remove parenthetical tags)
        filename_name = re.sub(r'\s*\([^)]+\)\s*', ' ', name_without_ext).strip()

        norm_filename = normalize(filename_name)
        norm_scraped = normalize(scraped_title)

        # --- Detect mismatch types ---
        mismatch_types = []

        # Title mismatch
        if norm_filename != norm_scraped:
            common = len(set(norm_filename.split()) & set(norm_scraped.split()))
            total = max(len(norm_filename.split()), len(norm_scraped.split()))
            similarity = common / total if total > 0 else 0
            if similarity < 0.7:
                mismatch_types.append('title')

        # Region mismatch: compare filename region tag with DB region
        db_region = game['region'] or ''
        file_region_m = REGION_TAG_RE.search(name_without_ext)
        if file_region_m and db_region:
            # "(USA, Europe)" agrees with a game whose region is either.
            if not any(_regions_match(r, db_region) for r in file_region_m.group(1).split(',')):
                mismatch_types.append('region')

        # Year mismatch: compare filename year tag with DB release year
        db_release = game['release_date'] or ''
        db_year_m = re.search(r'(19|20)\d{2}', db_release)
        db_year = db_year_m.group(0) if db_year_m else ''
        file_year_m = year_re.search(name_without_ext)
        if file_year_m and db_year:
            if file_year_m.group(1) != db_year:
                mismatch_types.append('year')

        if not mismatch_types:
            continue

        region = db_region or 'USA'
        release_date = game['release_date'] or ''
        system_name = game['system_name'] or ''
        system_type = system_type_of(system)

        # Load user's naming convention for this system type
        tags = naming_settings.get(system_type, ['region'])

        # Build the suggested filename so the UI can show it
        ext = os.path.splitext(filename)[1].lower()
        suggested = suggested_filename(game, scraped_title, ext, tags, system_type)

        # Skip if the suggested name matches the current filename
        # (rename would be a no-op)
        if suggested and suggested == filename:
            continue

        mismatches.append({
            'game_id': game_id,
            'system': system,
            'system_name': system_name,
            'filename': filename,
            'scraped_title': scraped_title,
            'mismatch_types': mismatch_types,
            'system_type': system_type,
            'convention_tags': tags,
            'region': region,
            'release_date': release_date,
            'suggested_name': suggested
        })
    
    return success(
        mismatches=mismatches,
        total_checked=len(games),
    )
    


# =============================================================================
# API ROUTES - Marked Copies
# =============================================================================

@reports_bp.route('/api/reports/marked-copies')
@login_required
@handle_api_errors
def api_reports_marked_copies():
    """Files whose names mark them as a bad dump, hack, beta, prototype and
    the like (PASS-59-770)."""
    rows = query("""
        SELECT g.id, s.folder AS system, g.rom_path
        FROM games g LEFT JOIN systems s ON g.system_id = s.id
        WHERE g.rom_path IS NOT NULL AND g.rom_path != '' AND {}
    """.format(_NOT_IMPORTED), _IMPORT_LIKES)
    copies = []
    for row in rows:
        marks = copy_marks(row['rom_path'])
        if marks:
            copies.append({'game_id': row['id'], 'system': row['system'] or 'unknown',
                           'filename': os.path.basename(row['rom_path']), 'kinds': marks})
    return success(rows=copies, total_checked=len(rows))


# =============================================================================
# API ROUTES - Skipped Files and Broken Discs
# =============================================================================

_NAMES_SHOWN = 3  # names in one Details cell; the rest are counted
_SYSTEMS_SHOWN = 6  # a type more systems than this use names none of them


def _some_names(names):
    """The first few names, and how many more there are."""
    shown = ', '.join(names[:_NAMES_SHOWN])
    more = len(names) - _NAMES_SHOWN
    return shown if more <= 0 else _('%(names)s and %(more)d more', names=shown, more=more)


def _problem_details(problem):
    """The Details text for one problem from services/rom_folder_check.py."""
    kind, items = problem['kind'], problem['items']
    if kind == 'wrong-type':
        details = _('This system reads: %(types)s', types=' '.join(problem['accepted']))
        if 0 < len(items) <= _SYSTEMS_SHOWN:
            details += '. ' + _('Read by: %(systems)s', systems=', '.join(items))
        return details
    if kind == 'subfolder':
        return _('Not in a playlist, and scans do not open folders: %(names)s', names=_some_names(items))
    if kind == 'no-list':
        return _('systeminfo.txt is missing or lists no file types')
    if kind in ('missing-track', 'missing-disc'):
        return _('Not found: %(names)s', names=_some_names(items))
    if kind == 'no-sheet':
        return _('No .cue or .gdi file names this file')
    return _('This folder has nothing in it')


def _rom_folder_missing():
    """A refusal when the ROM folder is not there, else None: an unplugged
    drive is not a clean, empty library."""
    rom_path = _get_rom_path()
    if rom_path and os.path.isdir(rom_path):
        return None
    return error(_('ROM folder not found. Check the drive is connected, or set it in Settings → Paths.'), 400)


def _new_discs(pairs):
    """The file names a playlist repair would put in, as the page shows them."""
    return [os.path.basename(new) for new in pairs.values()]


def _folder_report(check):
    """One disk check's problems as rows for the page. A playlist whose
    renamed files were found has `repair`, their names (PASS-59-848); a
    skipped archive has `archive` (PASS-59-849)."""
    refused = _rom_folder_missing()
    if refused is not None:
        return refused
    rows = []
    for p in check(_get_rom_path()):
        row = {'system': p['system'], 'filename': p['filename'] or 'systeminfo.txt',
               'kinds': [p['kind']], 'details': _problem_details(p)}
        if p['kind'] == 'wrong-type' and p['filename'].lower().endswith(('.zip', '.7z', '.rar')):
            row['archive'] = True
        elif p['kind'] == 'missing-disc':
            repair = _new_discs(playlist_repair(
                os.path.join(_get_rom_path(), p['system'], p['filename'])))
            if repair:
                row['repair'] = repair
        rows.append(row)
    return success(rows=rows)


@reports_bp.route('/api/reports/skipped-files')
@login_required
@handle_api_errors
def api_reports_skipped_files():
    """Files in the ROM folders that the library scan passes over (PASS-59-767)."""
    return _folder_report(skipped_files)


@reports_bp.route('/api/reports/broken-discs')
@login_required
@handle_api_errors
def api_reports_broken_discs():
    """Disc files that would stop a game starting (PASS-59-768)."""
    return _folder_report(broken_discs)


@reports_bp.route('/api/reports/repair-playlist', methods=['POST'])
@editor_required
@handle_api_errors
def api_reports_repair_playlist():
    """Point a playlist at its renamed files (PASS-59-848). Body {system,
    filename, repair}: `repair` is the names the user agreed to, so files that
    changed since the scan are refused rather than written."""
    data = request.get_json(silent=True) or {}
    system, filename = data.get('system'), data.get('filename')
    if not (isinstance(system, str) and isinstance(filename, str)
            and filename.lower().endswith('.m3u')):
        return error(_('Invalid filename'), 400)
    refused = _rom_folder_missing()
    if refused is not None:
        return refused
    m3u = safe_path(os.path.join(_get_rom_path(), system, filename), _get_rom_path())
    if m3u is None or not os.path.isfile(m3u):
        return error(_('ROM file not found'), 404)
    pairs = playlist_repair(str(m3u))
    if not pairs or _new_discs(pairs) != data.get('repair'):
        return error(_('The files changed after the last scan. Scan again.'), 409)
    repair_playlist(str(m3u), pairs)
    return success()


@reports_bp.route('/api/reports/storage')
@login_required
@handle_api_errors
def api_reports_storage():
    """Disk space per system, and what CHD could save (PASS-59-769)."""
    refused = _rom_folder_missing()
    if refused is not None:
        return refused
    return success(**storage_report(_get_rom_path()))


# =============================================================================
# API ROUTES - Multi-Disc Scan
# =============================================================================

def _disc_files_in(folder, extensions):
    """Top-level files in `folder` whose extension is one of `extensions`,
    matched case-insensitively.

    Each is listed once even where the filesystem ignores case, or one
    "Game (Disc 1).bin" would look like a two-disc set.
    """
    wanted = {e.lower() for e in extensions}
    with os.scandir(folder) as entries:
        return [e.path for e in entries
                if not e.name.startswith('.') and e.is_file()
                and os.path.splitext(e.name)[1].lower() in wanted]


_DISC_FILE_EXTENSIONS = ('.bin', '.iso', '.cue', '.gdi', '.img', '.mdf', '.chd',
                         '.cso', '.pbp', '.rvz', '.wbfs', '.gcz')

# How a file name numbers its disc; the first pattern that matches wins.
_DISC_NUMBER_PATTERNS = (
    r'\(Disc\s*(\d+)\s*(?:of\s*(\d+))?\)',  # (Disc 1 of 3) or (Disc 1)
    r'\(CD\s*(\d+)\)',  # (CD 1)
    r'\(Disk\s*(\d+)\)',  # (Disk 1)
    r'Disc\s*(\d+)',  # Disc 1
    r'CD\s*(\d+)',  # CD 1
    r'd(\d+)(?!\d)',  # d1, d2 (but not d10 matched as d1)
)


def _disc_number_match(name):
    """The match of the first disc-number pattern found in `name`, or None."""
    for pattern in _DISC_NUMBER_PATTERNS:
        match = re.search(pattern, name, re.IGNORECASE)
        if match:
            return match
    return None


def _folders_without_playlist(system, system_path):
    """Game folders under a console folder that hold two or more disc files,
    at least one numbered as a disc, and have no .m3u beside them."""
    found = []
    subfolders = [d for d in os.listdir(system_path)
                  if os.path.isdir(os.path.join(system_path, d))
                  and not d.startswith('.')]

    for subfolder in subfolders:
        folder = os.path.join(system_path, subfolder)
        files = _disc_files_in(folder, _DISC_FILE_EXTENSIONS)
        # A track a .cue or .gdi names is part of that disc, not a disc of its own.
        tracks = tracks_in(folder)
        discs = [f for f in files if os.path.realpath(f) not in tracks]
        has_m3u = os.path.exists(os.path.join(system_path, f"{subfolder}.m3u"))
        has_disc_indicator = any(_disc_number_match(os.path.basename(f)) for f in files)

        if len(discs) >= 2 and has_disc_indicator and not has_m3u:
            found.append({
                'system': system,
                'name': subfolder,
                'disc_count': len(discs),
                'files': sorted([os.path.basename(f) for f in discs]),
                'path': system_path,
                'in_folder': True,
                'needs_m3u': True
            })
            logger.info(f"Multi-disc scan: Found folder '{subfolder}' with {len(discs)} discs but no M3U")
    return found


def _loose_disc_name(name, disc_match):
    """The game name of a loose disc file: what comes before the disc number,
    with the file's region tag."""
    base_name = name[:disc_match.start()].strip()

    # The number leads the name: keep the rest of the name instead.
    if not base_name:
        base_name = re.sub(r'\s*\(Disc\s*\d+(?:\s*of\s*\d+)?\)\s*', ' ', name, flags=re.IGNORECASE)
        base_name = re.sub(r'\s*\(CD\s*\d+\)\s*', ' ', base_name, flags=re.IGNORECASE)
        base_name = re.sub(r'\s*\(Disk\s*\d+\)\s*', ' ', base_name, flags=re.IGNORECASE)
        base_name = re.sub(r'\s*Disc\s*\d+\s*', ' ', base_name, flags=re.IGNORECASE)
        base_name = re.sub(r'\s*CD\s*\d+\s*', ' ', base_name, flags=re.IGNORECASE)
        base_name = re.sub(r'\s*d\d+\s*', ' ', base_name, flags=re.IGNORECASE)
        base_name = re.sub(r'\s+', ' ', base_name).strip()

    region_match = re.search(_DISC_REGION_TAG, name, re.IGNORECASE)
    if region_match:
        region = region_match.group(0)  # e.g., "(USA)"
        if region.lower() not in base_name.lower():
            base_name = f"{base_name} {region}"
    return base_name


def _listed_untagged(system_path, name, files):
    """Whether a playlist named as the game without its region tag lists these
    discs. A set organised before the tag became part of the name has one."""
    untagged = re.sub(rf'\s*{_DISC_REGION_TAG}$', '', name, flags=re.IGNORECASE)
    m3u_path = os.path.join(system_path, f"{untagged}.m3u")
    if untagged == name or not os.path.exists(m3u_path):
        return False
    # A track a .cue or .gdi names is part of that disc, not listed itself.
    tracks = tracks_in(system_path)
    discs = [path for path in (os.path.join(system_path, f) for f in files)
             if os.path.realpath(path) not in tracks]
    cache = {}
    return bool(discs) and all(m3u_path in playlists_naming(path, cache) for path in discs)


def _loose_disc_games(system, system_path):
    """Multi-disc games whose files still lie loose in a console folder."""
    # A track goes where its sheet goes, so only the sheet is offered.
    tracks = tracks_in(system_path)
    disc_files = [f for f in _disc_files_in(system_path, _DISC_FILE_EXTENSIONS)
                  if os.path.realpath(f) not in tracks]
    logger.info(f"Multi-disc scan: Found {len(disc_files)} top-level disc files in {system}")

    game_groups = {}
    for filepath in disc_files:
        filename = os.path.basename(filepath)
        name_without_ext = os.path.splitext(filename)[0]
        disc_match = _disc_number_match(name_without_ext)
        if disc_match:
            base_name = _loose_disc_name(name_without_ext, disc_match)
            game_groups.setdefault(base_name, []).append(filename)
            logger.info(f"Multi-disc scan: Matched '{filename}' -> base name '{base_name}'")

    found = []
    for name, files in game_groups.items():
        if len(files) < 2:
            continue
        # A playlist or folder of that name means it is organised already.
        has_m3u = (os.path.exists(os.path.join(system_path, f"{name}.m3u"))
                   or _listed_untagged(system_path, name, files))
        has_folder = os.path.isdir(os.path.join(system_path, name))

        if not has_m3u and not has_folder:
            found.append({
                'system': system,
                'name': name,
                'disc_count': len(files),
                'files': sorted(files),
                'path': system_path
            })
            logger.info(f"Multi-disc scan: Found loose game '{name}' with {len(files)} discs")
        else:
            logger.info(f"Multi-disc scan: Skipping '{name}' - already organized (M3U: {has_m3u}, Folder: {has_folder})")
    return found


@reports_bp.route('/api/reports/multidisc-scan', methods=['POST'])
@login_required
@handle_api_errors
def api_reports_multidisc_scan():
    """Scan for multi-disc games that still need a folder or a playlist"""
    data = request.get_json() or {}
    system_filter = data.get('system', '')

    disc_systems = DISC_SYSTEM_FOLDERS

    if system_filter:
        # A system not in the table is refused: the folder name is joined onto
        # the ROM root below, so a value like '../../etc' must not get through.
        system_info = query("SELECT folder FROM systems WHERE id = ? OR folder = ?",
                          (system_filter, system_filter), one=True)
        if not system_info:
            return error(_('Unknown system'), 400)
        disc_systems = [system_info['folder']]

    multi_disc_games = []
    scanned_systems = []

    rom_path = _get_rom_path()
    if not rom_path:
        return error(_('ROM path not configured. Go to Settings → Paths to set it.'), 400)

    for system in disc_systems:
        system_path = os.path.join(rom_path, system)
        if not os.path.exists(system_path):
            continue

        scanned_systems.append(system)
        multi_disc_games += _folders_without_playlist(system, system_path)
        multi_disc_games += _loose_disc_games(system, system_path)

    logger.info(f"Multi-disc scan complete: {len(multi_disc_games)} loose games found, scanned systems: {scanned_systems}")

    return success(
        games=multi_disc_games,
        scanned_systems=scanned_systems,
        debug_info={
            'systems_checked': scanned_systems,
            'total_loose_games': len(multi_disc_games),
        },
    )


# =============================================================================
# API ROUTES - Organize Multi-Disc
# =============================================================================

def _write_playlist(m3u_path, name, folder_path, files):
    """Write the .m3u for a game folder. A track a .cue or .gdi in the
    folder names is part of that disc, so only the sheet is listed."""
    tracks = tracks_in(folder_path)
    text = ''.join(f"{name}/{filename}\n" for filename in files
                   if os.path.realpath(os.path.join(folder_path, filename)) not in tracks)
    write_new_playlist(m3u_path, text)


def _point_game(old, new):
    """The game that was the file `old` follows it to `new`."""
    execute("UPDATE games SET rom_path = ? WHERE rom_path = ?", (new, old))


def _on_disk(path):
    """Like os.path.lexists, but a drive that does not answer raises: that is
    not the same as "no such file"."""
    try:
        os.lstat(path)
    except FileNotFoundError:
        return False
    return True


def _put_back(moved, half_done, system_path, folder_path):
    """Undo an organize that failed (PASS-59-830). `moved`: the names whose
    file and game are in the folder; `half_done`: the name whose move failed,
    or None. Returns the names that could not go back."""
    def paths(filename):
        return os.path.join(system_path, filename), os.path.join(folder_path, filename)

    stuck = []
    if half_done:
        src, dst = paths(half_done)
        try:
            if _on_disk(src):
                if _on_disk(dst):
                    os.remove(dst)  # a copy to another disk that did not finish
            else:
                shutil.move(dst, src)
        except Exception as e:
            logger.error(f"Multi-disc undo: {dst} could not go back: {e}")
            stuck.append(half_done)
    for filename in reversed(moved):
        src, dst = paths(filename)
        try:
            if _on_disk(src):
                raise FileExistsError(f'{src} exists again')
            # The game first: if that fails, game and file both stay.
            _point_game(dst, src)
            try:
                shutil.move(dst, src)
            except Exception:
                _point_game(src, dst)
                raise
        except Exception as e:
            logger.error(f"Multi-disc undo: {dst} could not go back: {e}")
            stuck.append(filename)
    return sorted(stuck)


def _moving_with(system_path, files):
    """The names to move for the loose discs `files`: each file, plus every
    track of a .cue or .gdi among them. Returns (names, None), or (None, the
    refusal) when moving them would break a disc."""
    files = [f for f in files if os.path.exists(os.path.join(system_path, f))]
    names = dict.fromkeys(files)
    for filename in files:
        if os.path.splitext(filename)[1].lower() not in SHEETS:
            continue
        sheet = os.path.join(system_path, filename)
        named = named_tracks(sheet)
        if not named:
            return None, _('%(sheet)s names no track file, so this game was not organized.') % {'sheet': filename}
        for track in named:
            # A track in another folder would not follow its sheet, and a link
            # with a relative target would point nowhere once moved.
            path = os.path.join(system_path, track)
            if (os.path.dirname(os.path.normpath(track)) or not os.path.isfile(path)
                    or (os.path.islink(path) and not os.path.isabs(os.readlink(path)))):
                return None, _('%(sheet)s names the track %(track)s, which is not beside it, so this game was not organized.') % {
                    'sheet': filename, 'track': track}
        names.update(dict.fromkeys(os.path.normpath(t) for t in named))

    moving = {os.path.realpath(os.path.join(system_path, n)) for n in names}
    staying = [n for n in os.listdir(system_path)
               if os.path.splitext(n)[1].lower() in SHEETS and n not in files]
    for sheet in staying:
        for track in sheet_tracks(os.path.join(system_path, sheet)):
            if os.path.realpath(track) in moving:
                return None, _('%(sheet)s also uses %(track)s, so moving it would break that disc. This game was not organized.') % {
                    'sheet': sheet, 'track': os.path.basename(track)}
    return list(names), None


@reports_bp.route('/api/reports/organize-multidisc', methods=['POST'])
@editor_required
@handle_api_errors
def api_reports_organize_multidisc():
    """Organize loose multi-disc files into a folder with M3U"""
    data = request.get_json() or {}
    system = data.get('system')
    name = data.get('name')
    files = data.get('files', [])
    in_folder = data.get('in_folder', False)  # True if files are already in a folder
    
    if not system or not name or not files:
        return error(_('Missing required parameters'), 400)
    # PASS-49-4 — each is one folder name; a path could leave the system folder.
    if not safe_filename(system) or not safe_filename(name):
        return error(_('Invalid path'), 400)

    rom_path = _get_rom_path()
    if not rom_path:
        return error(_('ROM path not configured. Go to Settings → Paths to set it.'), 400)

    system_path = os.path.join(rom_path, system)
    folder_path = os.path.join(system_path, name)

    if safe_path(folder_path, rom_path) is None:
        return error(_('Invalid path'), 400)
    m3u_path = os.path.join(system_path, f"{name}.m3u")
    files = sorted((f for f in files if safe_filename(f)), key=disc_order)

    # PASS-59-237 — never write over a playlist or a file: either may be
    # the only copy, or carry hand edits.
    if os.path.exists(m3u_path):
        return error(_('%(name)s already exists. Move or rename it first.')
                     % {'name': os.path.basename(m3u_path)}, 400)

    # PASS-59-845 — the page's scan may be old. A playlist short of a disc
    # would report success and then block the next try.
    home = folder_path if in_folder else system_path
    missing = [f for f in files if not os.path.isfile(os.path.join(home, f))]
    if missing:
        return error(_('File not found: %(path)s', path=', '.join(missing)), 400)

    if in_folder:
        # Files are already in folder, just create M3U
        if not os.path.isdir(folder_path):
            return error(_('Folder does not exist: %(folder_path)s') % {'folder_path': name}, 400)

        # Create noload.txt if it doesn't exist
        noload_path = os.path.join(folder_path, 'noload.txt')
        if not os.path.exists(noload_path):
            with open(noload_path, 'w', encoding='utf-8'):
                pass  # Empty file

        _write_playlist(m3u_path, name, folder_path, files)
        logger.info(f"Created M3U for existing folder: {name} ({len(files)} discs)")

        return success(
            m3u_path=m3u_path,
            folder_path=folder_path,
            files_moved=0,
            created_m3u_only=True,
        )

    # Standard case: move loose files into folder
    moving, refusal = _moving_with(system_path, files)
    if refusal:
        return error(refusal, 400)
    for filename in moving:
        if os.path.lexists(os.path.join(folder_path, filename)):
            return error(_('%(name)s already exists. Move or rename it first.')
                         % {'name': f"{name}/{filename}"}, 400)

    new_folder = not os.path.isdir(folder_path)
    os.makedirs(folder_path, exist_ok=True)
    noload_path = os.path.join(folder_path, 'noload.txt')
    new_noload = not os.path.lexists(noload_path)

    moved_files = []
    half_done = None
    try:
        for filename in moving:
            src = os.path.join(system_path, filename)
            dst = os.path.join(folder_path, filename)
            if os.path.exists(src):
                half_done = filename
                shutil.move(src, dst)
                _point_game(src, dst)
                moved_files.append(filename)
                half_done = None

        if new_noload:
            with open(noload_path, 'w', encoding='utf-8'):
                pass  # Empty file

        _write_playlist(m3u_path, name, folder_path, moved_files)
    except Exception as e:
        logger.exception(f"Organizing {name} failed, undoing its moves")
        stuck = _put_back(moved_files, half_done, system_path, folder_path)
        try:
            if new_noload and not stuck and os.path.lexists(noload_path):
                os.remove(noload_path)
            if new_folder and not stuck:
                os.rmdir(folder_path)
        except OSError as leftover:
            logger.warning(f"Multi-disc undo: {folder_path} was not tidied: {leftover}")
        reason = getattr(e, 'strerror', None) or str(e)
        if stuck:
            return error(_('Organizing failed (%(reason)s), and these files could not be put back. They are still in the folder %(folder)s: %(files)s')
                         % {'reason': reason, 'folder': name, 'files': ', '.join(stuck)}, 500)
        return error(_('Organizing failed (%(reason)s). Every file was put back where it was.')
                     % {'reason': reason}, 500)
    logger.info(f"Organized multi-disc game: {name} ({len(moved_files)} files)")

    return success(
        m3u_path=m3u_path,
        folder_path=folder_path,
        files_moved=len(moved_files),
    )
    


# =============================================================================
# API ROUTES - Rename ROM
# =============================================================================

@reports_bp.route('/api/reports/rename-rom', methods=['POST'])
@editor_required
@handle_api_errors
def api_reports_rename_rom():
    """Rename a ROM file (handles M3U files with associated folders)"""
    data = request.get_json() or {}
    game_id = data.get('game_id')
    new_name = data.get('new_name')
    
    if not game_id or not new_name:
        return error(_('Missing game_id or new_name'), 400)

    if not safe_filename(new_name):
        return error(_('Invalid filename'), 400)

    # Get game info
    game = query("""SELECT g.rom_path, s.folder AS system FROM games g
                     LEFT JOIN systems s ON g.system_id = s.id WHERE g.id = ?""",
                 (game_id,), one=True)
    if not game:
        return error(_('Game not found'), 404)
    if is_arcade_set(game['system']):
        return error(_('MAME finds a game by its file name, so this file cannot be renamed.'), 400)

    old_path = game['rom_path']
    if not old_path:
        return error(_('No ROM path set'), 404)

    # The Reports page sends the name its scan saw. A file
    # renamed since then must not get that scan's old suggestion.
    old_name = data.get('old_name')
    if old_name is not None and old_name != os.path.basename(old_path):
        return error(_('This file was renamed after the last scan. Scan again, then rename.'), 409)
    if new_name == os.path.basename(old_path):
        return error(_('The file already has this name; nothing to rename.'), 400)

    # CLZ imports have virtual paths — just update the database
    is_virtual = _is_virtual(old_path)
    if is_virtual:
        new_path = os.path.join(os.path.dirname(old_path), new_name)
        execute("UPDATE games SET rom_path = ? WHERE id = ?", (new_path, game_id))
        return success(
            old_name=os.path.basename(old_path),
            new_name=new_name,
            new_path=new_path,
            is_m3u=False,
        )

    if not os.path.exists(old_path):
        return error(_('ROM file not found'), 404)

    # PASS-59-237 — a sheet finds its tracks by name.
    if sheets_naming(old_path):
        return error(_('A .cue or .gdi file names this track, so renaming it would break that disc. Rename the .cue or .gdi file instead.'), 400)

    # Build new path
    dir_path = os.path.dirname(old_path)
    new_path = os.path.join(dir_path, new_name)

    # A stored rom_path outside the ROM root must not make this a
    # rename-anywhere primitive.
    if safe_path(dir_path, _get_rom_path()) is None:
        return error(_('Destination is outside the configured ROM root'), 400)
    # PASS-59-95 — the new name must keep a ROM type the system lists.
    problem = rom_type_problem(new_path, _get_rom_path())
    if problem:
        return error(_('Cannot rename: %(reason)s') % {'reason': problem}, 400)

    # Check if new name already exists
    # samefile, not !=: on a case-insensitive filesystem (Windows,
    # macOS) a case-only rename finds its own source "existing".
    if os.path.exists(new_path) and not os.path.samefile(new_path, old_path):
        return error(_('A file with that name already exists'), 400)

    # Check if this is an M3U file
    old_ext = os.path.splitext(old_path)[1].lower()
    new_ext = os.path.splitext(new_name)[1].lower()
    is_m3u = old_ext == '.m3u'

    # Validate extension match for M3U
    if is_m3u and new_ext != '.m3u':
        return error(_('M3U files must keep the .m3u extension'), 400)

    try:
        rename_game_file(game_id, old_path, new_path)
    except RenameRefused as e:
        return error(e.message, e.status)

    return success(
        old_name=os.path.basename(old_path),
        new_name=new_name,
        new_path=new_path,
        is_m3u=is_m3u,
    )
    


# =============================================================================
# API ROUTES - Rename to Scraped Title
# =============================================================================

@reports_bp.route('/api/reports/rename-to-scraped', methods=['POST'])
@editor_required
@handle_api_errors
def api_reports_rename_to_scraped():
    """Rename a ROM file to match its scraped title"""
    data = request.get_json() or {}
    game_id = data.get('game_id')
    
    if not game_id:
        return error(_('Missing game_id'), 400)

    # Get game info (join with systems to get system folder)
    game = query("""
        SELECT g.rom_path, s.folder AS system, s.name AS system_name,
               g.title, g.region, g.release_date,
               g.publisher, g.developer, g.genre
        FROM games g
        LEFT JOIN systems s ON g.system_id = s.id
        WHERE g.id = ?
    """, (game_id,), one=True)
    if not game:
        return error(_('Game not found'), 404)
    if is_arcade_set(game['system']):
        return error(_('MAME finds a game by its file name, so this file cannot be renamed.'), 400)

    old_path = game['rom_path']
    if not old_path:
        return error(_('No ROM path set'), 404)

    is_virtual = _is_virtual(old_path)

    if not is_virtual and not os.path.exists(old_path):
        return error(_('ROM file not found'), 404)

    # PASS-59-237 — a sheet finds its tracks by name.
    if not is_virtual and sheets_naming(old_path):
        return error(_('A .cue or .gdi file names this track, so renaming it would break that disc. Rename the .cue or .gdi file instead.'), 400)

    title = game['title']
    if not title:
        return error(_('No scraped title available'), 400)

    system_type = get_system_type(game['system'] or '')
    ext = os.path.splitext(old_path)[1].lower()
    is_m3u = ext == '.m3u'

    # Load user's naming convention for this system type
    naming_settings = settings_manager.get_setting('naming_convention', {})
    tags = naming_settings.get(system_type, ['region'])

    new_name = suggested_filename(game, title, ext, tags, system_type)
    if not new_name:
        return error(_('Title is empty after sanitization'), 400)

    if not safe_filename(new_name):
        return error(_('Generated filename contains invalid characters'), 400)

    # The page sends the name it showed; a game edited since the scan would
    # get another, so refuse rather than rename to a name nobody confirmed.
    expected = data.get('expected_name')
    if expected is not None and expected != new_name:
        return error(_('This game changed since the scan, so its new name would be %(name)s. Scan again, then rename.', name=new_name), 409)

    # CLZ imports have virtual paths — just update the database
    if is_virtual:
        new_path = os.path.join(os.path.dirname(old_path), new_name)
        execute("UPDATE games SET rom_path = ? WHERE id = ?", (new_path, game_id))
        return success(
            old_name=os.path.basename(old_path),
            new_name=new_name,
            new_path=new_path,
            is_m3u=False,
        )

    # Build new path
    dir_path = os.path.dirname(old_path)
    new_path = os.path.join(dir_path, new_name)

    # A stored rom_path outside the ROM root must not make this a
    # rename-anywhere primitive.
    if safe_path(dir_path, _get_rom_path()) is None:
        return error(_('Destination is outside the configured ROM root'), 400)

    # Check if new name already exists
    # samefile, not !=: on a case-insensitive filesystem (Windows,
    # macOS) a case-only rename finds its own source "existing".
    if os.path.exists(new_path) and not os.path.samefile(new_path, old_path):
        return error(_('A file with that name already exists'), 400)

    try:
        rename_game_file(game_id, old_path, new_path)
    except RenameRefused as e:
        return error(e.message, e.status)
    
    return success(
        old_name=os.path.basename(old_path),
        new_name=new_name,
        new_path=new_path,
        is_m3u=is_m3u,
    )
    
