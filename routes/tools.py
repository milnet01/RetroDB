"""
ROM Tools Blueprint - Phase 4a Extraction
Handles ROM tools pages and API endpoints for archive scanning, CHD conversion,
CHD verification, and duplicate finding.
"""

from flask import Blueprint, render_template, request, jsonify, g
from flask_babel import gettext as _
from datetime import datetime
import os
import json
import logging
import threading
import time
import uuid
import subprocess
import shutil
import hashlib
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from PIL.Image import DecompressionBombError

import config
import settings_manager
from services.atomic_io import atomic_write_json
from services.database import execute, query
from services.disc_files import SHEETS, playlists_naming, sheet_tracks, sheets_naming, tracks_in
from services.api_helpers import handle_api_errors, success, error
from services.auth import login_required, admin_required, editor_required
from services.security import safe_path
from services import screenshot_fit
from services.rom_tools_validators import (
    validate_rom_tools_value,
    known_rom_tools_keys,
)

logger = logging.getLogger(__name__)


def _get_rom_path():
    """Get effective ROM path from settings (overrides config.py default)"""
    return settings_manager.get_effective_path('rom_path', config.ROM_PATH)


# Create blueprint
tools_bp = Blueprint('tools', __name__)

# Task storage for ROM tools operations
_rom_tool_tasks = {}
_TASK_RETENTION_SECONDS = 1800  # 30 minutes


def _cleanup_completed_tasks():
    """Remove completed/failed/cancelled tasks older than 30 minutes."""
    now = datetime.now()
    to_remove = []
    # Snapshot: request threads may add tasks while this iterates.
    for task_id, task in list(_rom_tool_tasks.items()):
        status = task.get('status')
        if status in ('completed', 'failed', 'cancelled'):
            end_time = task.get('end_time')
            if end_time and (now - end_time).total_seconds() > _TASK_RETENTION_SECONDS:
                to_remove.append(task_id)
            elif not end_time:
                # No end_time recorded — stamp it now so it gets cleaned up next cycle
                task['end_time'] = now
    for task_id in to_remove:
        _rom_tool_tasks.pop(task_id, None)


def _wait_if_paused(task):
    """PASS-59-119 — hold a routes-registry worker while its task is paused.
    Returns when it is resumed or cancelled."""
    while task['status'] == 'paused':
        time.sleep(0.2)


def _guarded_worker(task, body):
    """PASS-59-56 — wrap a dict-task worker so an uncaught error ends the
    task as ``failed`` instead of leaving it ``running`` for good (the
    reaper above only collects finished tasks)."""
    def run():
        try:
            body()
        except Exception as e:
            logger.exception("ROM tools worker %s failed", task.get('task_type'))
            task['status'] = 'failed'
            task['end_time'] = datetime.now()
            task['logs'].append(f"[{datetime.now().strftime('%H:%M:%S')}] ✗ Failed: {e}")
    return run


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def _game_follows(old_path, new_path):
    """PASS-59-370 — the game that was `old_path` is `new_path` now. When
    `new_path` is a game already, the old game merges into it (its status,
    play time and the fields it lacks) instead of clashing on rom_path.
    Raises MergeError when the two cannot merge (another system)."""
    from services.duplicate_entries import merge
    old = (old_path, os.path.realpath(old_path))
    new = (new_path, os.path.realpath(new_path))
    kept = query("SELECT id FROM games WHERE rom_path IN (?, ?)", new, one=True)
    gone = [r['id'] for r in query("SELECT id FROM games WHERE rom_path IN (?, ?)", old)
            if not kept or r['id'] != kept['id']]
    if not gone:
        return
    if kept is None:
        execute("UPDATE games SET rom_path = ? WHERE id = ?", (new_path, gone[0]))
        kept, gone = {'id': gone[0]}, gone[1:]
    if gone:
        merge(kept['id'], gone, copies=True)


def rom_tools_defaults():
    """The ROM Tools settings before any save: what the page's Reset restores
    (PASS-59-285: it kept its own copy, with a Linux-only ROM path)."""
    return {
        'roms_path': _get_rom_path(),
        'output_path': '',
        'temp_path': '',  # PASS-59-119 — empty: staging goes under data/
        'archive_types': ['.zip', '.7z', '.rar'],
        'recursive_scan': True,
        'verify_integrity': False,
        'generate_m3u': False,
        'remove_unwanted': False,
        'unwanted_patterns': ['.txt', '.nfo', '.diz', '.url', '.html', '.htm', '.sfv', '.png', '.jpg', '.jpeg', '.gif', '.scr'],
        'excluded_paths': [],
        'chdman_path': 'chdman',
        'chd_verify_after_convert': True,
        'chd_delete_originals': False,
        'chd_skip_existing': True,
        'duplicate_method': 'hash',
        'ignore_region_tags': True,
        'include_archives': False
    }


def _rom_tools_config_path():
    return os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'rom_tools_config.json')


def rom_tools_config_unreadable():
    """True when the saved file exists but is not a JSON object. Saving over
    it would replace every saved setting with the defaults (A10#17)."""
    path = _rom_tools_config_path()
    if not os.path.exists(path):
        return False
    try:
        with open(path, 'r') as f:
            return not isinstance(json.load(f), dict)
    except (OSError, ValueError):
        return True


def load_rom_tools_config():
    """Load ROM Tools configuration from JSON file"""
    config_path = _rom_tools_config_path()
    defaults = rom_tools_defaults()

    try:
        if os.path.exists(config_path):
            with open(config_path, 'r') as f:
                saved = json.load(f)
            # PASS-59-405 — a value saved before a check existed (a
            # chdman_path, say) is checked again; one that fails keeps the
            # default. A key no setting has is dropped.
            valid_keys = known_rom_tools_keys()
            for key, value in saved.items():
                if key not in valid_keys:
                    continue
                ok, reason, cleaned = validate_rom_tools_value(key, value)
                if ok:
                    defaults[key] = cleaned
                else:
                    logger.warning("ROM tools setting %s ignored: %s", key, reason)
    except Exception as e:
        logger.error(f"Error loading ROM tools config: {e}")

    # PASS-59-432 — always the live ROM folder (Settings → Paths); every scan
    # route checks against it, so a saved copy only went stale.
    defaults['roms_path'] = _get_rom_path()
    return defaults


def _run_option(data, key, settings, setting_key, default):
    """A tool run's on/off option: the value the page sent, else the saved
    setting (Pass 59.49 — saved settings are the tool pages' defaults). Only a
    real boolean from the request counts as a choice."""
    value = data.get(key)
    if isinstance(value, bool):
        return value
    return bool(settings.get(setting_key, default))


def _rom_tools_config():
    """The scanner config built from the saved settings, not the class
    defaults (Pass 59.49)."""
    from scraper.rom_tools import ROMToolsConfig
    return ROMToolsConfig.from_dict(load_rom_tools_config())


def save_rom_tools_config(settings):
    """Save ROM Tools configuration to JSON file"""
    config_path = _rom_tools_config_path()
    try:
        atomic_write_json(config_path, settings)
        return True
    except Exception as e:
        logger.error(f"Error saving ROM tools config: {e}")
        return False


def check_rom_tools_availability():
    """Check which external tools are available, with install instructions"""
    from platform_utils import get_tool_install_instructions, PLATFORM_NAME
    instructions = get_tool_install_instructions()
    tools = {
        'unzip': shutil.which('unzip') is not None,
        'zip': shutil.which('zip') is not None,
        '7z': shutil.which('7z') is not None,
        'unrar': shutil.which('unrar') is not None or shutil.which('rar') is not None,
        'chdman': shutil.which('chdman') is not None
    }
    return {
        'tools': tools,
        'install_instructions': instructions,
        'platform': PLATFORM_NAME
    }


# =============================================================================
# PAGE ROUTES
# =============================================================================

@tools_bp.route('/tools/')
@login_required
def rom_tools_hub():
    """ROM Tools hub page listing all available tools"""
    tool_status = check_rom_tools_availability()
    return render_template('rom_tools_hub.html', tool_status=tool_status)


@tools_bp.route('/tools/archive-scanner')
@login_required
def archive_scanner():
    """Archive Scanner tool page"""
    return render_template('archive_scanner.html', rom_path=_get_rom_path())


@tools_bp.route('/tools/chd-converter')
@login_required
def chd_converter():
    """CHD Converter tool page"""
    return render_template('chd_converter.html', rom_path=_get_rom_path(),
                           settings=load_rom_tools_config())


@tools_bp.route('/tools/chd-verify')
@login_required
def chd_verify():
    """CHD Verify tool page"""
    return render_template('chd_verify.html', rom_path=_get_rom_path())


@tools_bp.route('/tools/duplicate-finder')
@login_required
def duplicate_finder():
    """Duplicate Finder tool page"""
    return render_template('duplicate_finder.html', rom_path=_get_rom_path(),
                           settings=load_rom_tools_config())


@tools_bp.route('/tools/multi-disc-organizer')
@login_required
def multi_disc_organizer():
    """Multi-Disc Organizer tool page"""
    disc_system_folders = [
        'psx', 'ps2', 'ps3', 'saturn', 'segacd', 'dreamcast', 
        '3do', 'pcenginecd', 'pcfx', 'neogeocd', 'gc', 'wii', 'wiiu'
    ]
    systems = query("""
        SELECT id, name, folder FROM systems 
        WHERE folder IN ({})
        ORDER BY name COLLATE NOCASE
    """.format(','.join(['?' for _ in disc_system_folders])), disc_system_folders)
    return render_template('multi_disc_organizer.html', systems=systems, rom_path=_get_rom_path())


@tools_bp.route('/tools/settings')
@login_required
def rom_tools_settings():
    """ROM Tools Settings page"""
    settings = load_rom_tools_config()
    tool_status = check_rom_tools_availability()
    return render_template('rom_tools_settings.html', settings=settings, tool_status=tool_status,
                           defaults=rom_tools_defaults())


# =============================================================================
# ROM TOOLS API - SETTINGS AND STATUS
# =============================================================================

@tools_bp.route('/api/rom-tools/settings', methods=['GET', 'POST'])
@login_required
@handle_api_errors
def api_rom_tools_settings():
    """Get or update ROM Tools settings.

    Pass 40.1 — POST is admin-only and runs every key/value through
    validate_rom_tools_value().  The chdman_path field flows directly into
    subprocess.run() argv[0], so writing it without a per-key allowlist is
    a CWE-78 RCE primitive for any logged-in user.

    GET stays accessible to every logged-in user because the archive
    scanner page reads roms_path / excluded_paths / unwanted_patterns to
    populate its scan UI.
    """
    if request.method == 'GET':
        return jsonify(load_rom_tools_config())

    if not g.user or g.user.get('role') != 'admin':
        return error(_('Administrator privileges required'), 403)

    incoming = request.get_json() or {}
    if not isinstance(incoming, dict):
        return error(_('Settings payload must be an object'), 400)

    if rom_tools_config_unreadable():
        return error(_('The saved ROM Tools settings could not be read, so nothing was '
                       'saved. Fix or remove data/rom_tools_config.json.'), 409)

    valid_keys = known_rom_tools_keys()
    current = load_rom_tools_config()
    for key, value in incoming.items():
        if key not in valid_keys:
            return error(_("Unknown setting key: %(key)s") % {'key': key}, 400)
        ok, reason, cleaned = validate_rom_tools_value(key, value)
        if not ok:
            return error(_("Invalid value for '%(key)s': %(reason)s") % {'key': key, 'reason': reason}, 400)
        current[key] = cleaned

    if save_rom_tools_config(current):
        return success()
    return error(_('Failed to save settings'), 500)


@tools_bp.route('/api/rom-tools/status')
@login_required
def api_rom_tools_status():
    """Check status of external tools"""
    return jsonify(check_rom_tools_availability())


@tools_bp.route('/api/rom-tools/browse-folders', methods=['POST'])
@login_required
@handle_api_errors
def api_rom_tools_browse_folders():
    """Browse folders within the ROMs directory"""
    data = request.get_json() or {}
    base_path = _get_rom_path()
    if not base_path:
        # An empty root would resolve to the server's own folder (PASS-59-364).
        return error(_('Set the ROM folder in Settings first'), 400)
    current_path = data.get('path') or base_path

    # Security: Ensure path is within base_path
    try:
        current_real = os.path.realpath(current_path)
        base_real = os.path.realpath(base_path)

        # Boundary-aware containment: a bare startswith() lets a sibling like
        # /roms_other slip past /roms. Require an exact match or a path
        # separator immediately after the base.
        if not (current_real == base_real or current_real.startswith(base_real + os.sep)):
            current_path = base_path
            current_real = base_real
    except (OSError, ValueError):
        current_path = base_path
        current_real = os.path.realpath(base_path)

    if not os.path.exists(current_path):
        return error(_('Path does not exist: %(path)s') % {'path': current_path}, 400)

    parent_path = None
    if current_real != base_real:
        parent = os.path.dirname(current_path)
        parent_real = os.path.realpath(parent)
        # PASS-59-119 — the same boundary check as above; a bare
        # startswith() let a sibling like /roms_other through.
        if parent_real == base_real or parent_real.startswith(base_real + os.sep):
            parent_path = parent

    folders = []
    try:
        for item in sorted(os.listdir(current_path)):
            item_path = os.path.join(current_path, item)
            if os.path.isdir(item_path) and not item.startswith('.'):
                # One scandir pass (d_type, no per-entry stat on most
                # filesystems) instead of two listdir + isfile/isdir walks.
                file_count = subfolder_count = 0
                try:
                    with os.scandir(item_path) as entries:
                        for entry in entries:
                            if entry.is_file():
                                file_count += 1
                            elif entry.is_dir():
                                subfolder_count += 1
                except PermissionError:
                    file_count = 0
                    subfolder_count = 0

                folders.append({
                    'name': item,
                    'path': item_path,
                    'file_count': file_count,
                    'subfolder_count': subfolder_count
                })
    except PermissionError:
        return error(_('Permission denied'), 403)

    return success(
        base_path=base_path,
        current_path=current_path,
        parent_path=parent_path,
        folders=folders,
        is_root=current_real == base_real,
    )


# =============================================================================
# ROM TOOLS API - TASK MANAGEMENT
# =============================================================================

@tools_bp.route('/api/rom-tools/task/<task_id>')
@login_required
def api_rom_tools_task_status(task_id):
    """Get status of a running task.

    PASS-59-380 — `?log_from=N` sends only the log lines from N on, with
    `log_total`; the poller asks for what it has not seen, so a long run
    does not send its whole log twice a second."""
    task = _rom_tool_tasks.get(task_id)
    if task:
        reply = dict(task)
        logs = task.get('logs', [])
    else:
        from scraper.rom_tools import get_task
        task_obj = get_task(task_id)
        if not task_obj:
            return jsonify({'error': _('Task not found')}), 404
        reply = task_obj.to_dict()
        logs = task_obj.logs
    log_from = request.args.get('log_from', type=int)
    if log_from is not None:
        logs = list(logs)
        reply['logs'] = logs[max(0, min(log_from, len(logs))):]
        reply['log_total'] = len(logs)
    return jsonify(reply)


def _may_control(task_id):
    """Whether the caller may pause, resume or cancel this task: an admin, or
    the editor who started it (PASS-59-249). False for an unknown task."""
    task = _rom_tool_tasks.get(task_id)
    if task is not None:
        owner = task.get('started_by')
    else:
        from scraper.rom_tools import get_task
        task_obj = get_task(task_id)
        if task_obj is None:
            return False
        owner = task_obj.started_by
    return g.user['role'] == 'admin' or (owner is not None and owner == g.user['id'])


@tools_bp.route('/api/rom-tools/task/<task_id>/cancel', methods=['POST'])
@editor_required
def api_rom_tools_task_cancel(task_id):
    """Cancel a running task: an admin's call, or the editor's who started it.

    Pass 41.10 made this admin-only: at @login_required any Player or Viewer
    could cancel an admin's task by guessing its id. An editor may start
    scans, so PASS-59-249 lets the starter stop their own; another editor's
    or an admin's task stays out of reach.
    """
    if not _may_control(task_id):
        return error(_('Only an admin or the person who started this task can change it'), 403)
    task = _rom_tool_tasks.get(task_id)
    if task and task.get('status') in ('running', 'paused'):
        task['status'] = 'cancelled'
        return success()

    from scraper.rom_tools import cancel_task
    if cancel_task(task_id):
        return success()

    return error(_('Task not found or not running'), 404)


@tools_bp.route('/api/rom-tools/task/<task_id>/pause', methods=['POST'])
@editor_required
def api_rom_tools_task_pause(task_id):
    """Pause a running task: an admin's call, or the starter's (see _cancel)."""
    if not _may_control(task_id):
        return error(_('Only an admin or the person who started this task can change it'), 403)
    from scraper.rom_tools import get_task, update_task
    
    task = _rom_tool_tasks.get(task_id)
    if task and task.get('status') == 'running':
        task['status'] = 'paused'
        return success()

    task_obj = get_task(task_id)
    if task_obj and task_obj.status == 'running':
        task_obj.status = 'paused'
        update_task(task_obj)
        return success()

    return error(_('Task not found or not running'), 404)


@tools_bp.route('/api/rom-tools/task/<task_id>/resume', methods=['POST'])
@editor_required
def api_rom_tools_task_resume(task_id):
    """Resume a paused task: an admin's call, or the starter's (see _cancel)."""
    if not _may_control(task_id):
        return error(_('Only an admin or the person who started this task can change it'), 403)
    from scraper.rom_tools import get_task, update_task
    
    task = _rom_tool_tasks.get(task_id)
    if task and task.get('status') == 'paused':
        task['status'] = 'running'
        return success()

    task_obj = get_task(task_id)
    if task_obj and task_obj.status == 'paused':
        task_obj.status = 'running'
        update_task(task_obj)
        return success()

    return error(_('Task not found or not paused'), 404)


# =============================================================================
# ROM TOOLS API - ARCHIVE SCANNER
# =============================================================================

@tools_bp.route('/api/rom-tools/archive-scanner/scan', methods=['POST'])
@editor_required  # Pass 41.10.D — heavy filesystem walk; rate-limited in app.py
@handle_api_errors
def api_archive_scanner_scan():
    """Start archive scanning for issues"""
    from scraper.rom_tools import ArchiveScanner, ROMToolsConfig, create_task, update_task
    
    data = request.get_json() or {}
    path = data.get('path', _get_rom_path())
    if safe_path(path, _get_rom_path()) is None:
        return error(_('Invalid scan path'), 400)
    excluded_paths = data.get('excluded_paths', [])
    types = data.get('types', ['.zip', '.7z', '.rar'])
    modes = data.get('modes', {'corrupted': True, 'multiFile': True, 'unwanted': True})

    settings = load_rom_tools_config()
    unwanted_patterns = settings.get('unwanted_patterns', [])
    logger.info(f"Archive scanner using unwanted patterns: {unwanted_patterns}")

    task = create_task('archive_scan', started_by=g.user['id'])
    task.logs.append(f"[{datetime.now().strftime('%H:%M:%S')}] Starting scan of {path}")
    task.logs.append(f"[{datetime.now().strftime('%H:%M:%S')}] Unwanted patterns: {unwanted_patterns}")
    update_task(task)
    
    def run_scan():
        rom_config = _rom_tools_config()
        scanner = ArchiveScanner(rom_config)
        scanner.scan_for_issues(path, task, excluded_paths, types, modes, unwanted_patterns)
    
    thread = threading.Thread(target=run_scan)
    thread.daemon = True
    thread.start()
    
    return success(task_id=task.task_id)
    


@tools_bp.route('/api/rom-tools/archive-scanner/contents', methods=['POST'])
@login_required
@handle_api_errors
def api_archive_scanner_contents():
    """Get contents of an archive file"""
    from scraper.rom_tools import ArchiveScanner, ROMToolsConfig
    
    data = request.get_json() or {}
    path = data.get('path')

    if not path:
        return error(_('No path provided'), 400)

    if safe_path(path, _get_rom_path()) is None:
        return error(_('Invalid path'), 400)

    if not os.path.exists(path):
        return error(_('File not found'), 404)

    settings = load_rom_tools_config()
    scanner = ArchiveScanner(ROMToolsConfig.from_dict(settings))
    result = scanner.get_archive_contents_detailed(path)
    # PASS-59-432 — the scan's own rule says which members are unwanted, so
    # a custom pattern like *sample* ticks the same files it flagged.
    if result.get('success'):
        names = [f['name'] for f in result.get('files', [])]
        unwanted = set(scanner._find_unwanted_files(names, settings.get('unwanted_patterns', [])))
        for f in result['files']:
            f['unwanted'] = f['name'] in unwanted

    return jsonify(result)
    


@tools_bp.route('/api/rom-tools/archive-scanner/remove-files', methods=['POST'])
@admin_required
@handle_api_errors
def api_archive_scanner_remove_files():
    """Remove specific files from an archive"""
    from scraper.rom_tools import ArchiveScanner, ROMToolsConfig
    
    data = request.get_json() or {}
    archive_path = data.get('archive_path')
    files = data.get('files', [])

    if not archive_path:
        return error(_('No archive path provided'), 400)

    if safe_path(archive_path, _get_rom_path()) is None:
        return error(_('Invalid archive path'), 400)

    if not files:
        return error(_('No files to remove'), 400)

    logger.info(f"Removing {len(files)} files from archive: {archive_path}")
    
    rom_config = _rom_tools_config()
    scanner = ArchiveScanner(rom_config)
    result = scanner.remove_files_from_archive(archive_path, files)
    
    return jsonify(result)
    


@tools_bp.route('/api/rom-tools/archive-scanner/clean', methods=['POST'])
@admin_required
@handle_api_errors
def api_archive_scanner_clean():
    """Remove unwanted files from an archive"""
    from scraper.rom_tools import ArchiveScanner, ROMToolsConfig
    
    data = request.get_json() or {}
    path = data.get('path')

    if not path:
        return error(_('No path provided'), 400)

    if safe_path(path, _get_rom_path()) is None:
        return error(_('Invalid path'), 400)

    settings = load_rom_tools_config()
    unwanted_patterns = settings.get('unwanted_patterns', [])

    rom_config = _rom_tools_config()
    scanner = ArchiveScanner(rom_config)
    result = scanner.clean_archive(path, unwanted_patterns)
    
    return jsonify(result)
    


def _repoint_to_m3u(archive_path, m3u_path):
    """PASS-59-137 — the game that was the archive is now the playlist, so
    its metadata and media stay with it whether or not the archive moved."""
    if not m3u_path:
        return
    from services.database import execute
    execute("UPDATE games SET rom_path = ?, file_size = ? WHERE rom_path = ?",
            (m3u_path, os.path.getsize(m3u_path), archive_path))


@tools_bp.route('/api/rom-tools/archive-scanner/create-m3u', methods=['POST'])
@admin_required
@handle_api_errors
def api_archive_scanner_create_m3u():
    """Create M3U playlist for multi-file archive.

    Pass 40.3 — admin-only.  Previously @login_required, which let any
    logged-in user run unzip/7z/unrar on archives anywhere the Flask UID
    could read and shutil.move() the contents into staging_folder
    (request-controlled).  staging_folder is no longer accepted from the
    request body — the scanner uses its own server-side default.
    """
    from scraper.rom_tools import ArchiveScanner, ROMToolsConfig

    data = request.get_json() or {}
    path = data.get('path')
    move_to_staging = data.get('move_to_staging', True)
    if not isinstance(move_to_staging, bool):
        return error(_('move_to_staging must be true or false'), 400)

    if not path:
        return error(_('No path provided'), 400)

    if safe_path(path, _get_rom_path()) is None:
        return error(_('Invalid path'), 400)

    rom_config = _rom_tools_config()
    scanner = ArchiveScanner(rom_config)
    # staging_folder intentionally omitted — the scanner falls back to its
    # own, under the saved temp_path (Pass 59.49).
    result = scanner.create_m3u_playlist(path, move_to_staging=move_to_staging)
    if result.get('success'):
        _repoint_to_m3u(path, result.get('m3u_path'))

    return jsonify(result)



@tools_bp.route('/api/rom-tools/archive-scanner/batch-create-m3u', methods=['POST'])
@admin_required
@handle_api_errors
def api_archive_scanner_batch_create_m3u():
    """Create M3U playlists for multiple multi-file archives.

    Pass 40.3 — admin-only; every entry in paths[] is safe_path-validated
    before the scanner touches it; staging_folder is server-side only.
    """
    from scraper.rom_tools import ArchiveScanner, ROMToolsConfig

    data = request.get_json() or {}
    paths = data.get('paths', [])
    delete_archives = data.get('delete_archives', False)
    if not isinstance(delete_archives, bool):
        return error(_('delete_archives must be true or false'), 400)

    if not paths or not isinstance(paths, list):
        return error(_('No paths provided'), 400)

    rom_root = _get_rom_path()

    # VD-L21 — a path outside the ROM folder counts as one failure and the
    # rest go on, as a failed archive does.
    valid_paths = []
    rejected = []
    for p in paths:
        if not isinstance(p, str) or safe_path(p, rom_root) is None:
            rejected.append({'path': str(p), 'success': False, 'error': 'Invalid path'})
        else:
            valid_paths.append(p)

    rom_config = _rom_tools_config()
    scanner = ArchiveScanner(rom_config)
    result = scanner.batch_create_m3u(valid_paths, delete_archives, scanner._staging_folder())
    if rejected and 'details' in result:
        result['details'].extend(rejected)
        result['processed'] += len(rejected)
        result['failed'] += len(rejected)
    for detail in result['details']:
        if detail.get('success'):
            _repoint_to_m3u(detail['path'], detail.get('m3u_path'))

    return jsonify(result)
    


# =============================================================================
# ROM TOOLS API - CHD CONVERTER
# =============================================================================

@tools_bp.route('/api/rom-tools/chd-converter/scan', methods=['POST'])
@editor_required  # Pass 41.10.D — heavy filesystem walk; rate-limited in app.py
@handle_api_errors
def api_chd_converter_scan():
    """Scan for convertible disc images"""
    data = request.get_json() or {}
    path = data.get('path', _get_rom_path())
    if safe_path(path, _get_rom_path()) is None:
        return error(_('Invalid scan path'), 400)
    settings = load_rom_tools_config()
    skip_existing = _run_option(data, 'skip_existing', settings, 'chd_skip_existing', True)

    from scraper.rom_tools import find_files_by_suffix
    # PASS-59-380/405 — one walk, and no glob pattern built from the path.
    files = [str(p) for p in find_files_by_suffix(path, ['.iso', '.cue', '.gdi', '.mds'])]

    result = []
    for f in files:
        chd_path = os.path.splitext(f)[0] + '.chd'
        chd_exists = os.path.exists(chd_path)
        
        if chd_exists and skip_existing:
            continue
        
        result.append({
            'path': f,
            'name': os.path.basename(f),
            'size': os.path.getsize(f),
            'type': os.path.splitext(f)[1].upper()[1:],
            'chd_exists': chd_exists
        })
    
    return success(files=result)



@tools_bp.route('/api/rom-tools/chd-converter/convert', methods=['POST'])
@admin_required
@handle_api_errors
def api_chd_converter_convert():
    """Start CHD conversion. Pass 41.10 — admin-only.

    Converts disc-image source files in-place (and optionally deletes the
    originals when chd_delete_originals=True). Pass 40.2 already gates the
    file paths via safe_path; admin-only closes the remaining gap where
    a logged-in non-admin could trigger a long-running conversion or
    source deletion across the ROM tree.
    """
    data = request.get_json() or {}
    files = data.get('files', [])
    settings = load_rom_tools_config()
    
    chdman_path = settings.get('chdman_path', 'chdman')
    if not shutil.which(chdman_path):
        return error(_('chdman not found. Please install MAME tools.'), 400)
    
    _cleanup_completed_tasks()
    # Pass 41.10 — full UUID (no [:8] slice). 32 bits gave attackers ~4.3B
    # values to brute-force, which is insufficient for a per-process task
    # registry that keeps state for the lifetime of long-running scans.
    task_id = str(uuid.uuid4())
    task = {
        'started_by': g.user['id'],
        'task_id': task_id,
        'task_type': 'chd_convert',
        'status': 'running',
        'progress': 0,
        'total': len(files),
        'current_file': '',
        'percent': 0,
        'results': {
            'converted': 0, 'failed': 0, 'skipped': 0,
            'original_size': 0, 'compressed_size': 0, 'files': []
        },
        'logs': [f"[{datetime.now().strftime('%H:%M:%S')}] Starting conversion of {len(files)} files"]
    }
    _rom_tool_tasks[task_id] = task
    
    rom_root = _get_rom_path()

    do_verify = _run_option(data, 'verify', settings, 'chd_verify_after_convert', True)
    delete_originals = _run_option(data, 'delete_originals', settings, 'chd_delete_originals', False)
    # PASS-59-119 — the request's file list can name a source whose .chd
    # already exists; replacing it is the user's choice, never the default.
    skip_existing = _run_option(data, 'skip_existing', settings, 'chd_skip_existing', True)

    def run_conversion():
        # Pass 42.5 — atomic per-file work delegates to the shared
        # ``convert_one_to_chd`` helper in scraper.rom_tools. This route
        # owns the dict-based task registry; the helper owns the .chd.part
        # → verify → os.replace contract from Pass 40.11.
        from scraper.rom_tools import convert_one_to_chd

        for i, file_path in enumerate(files):
            _wait_if_paused(task)
            if task['status'] == 'cancelled':
                task['logs'].append(f"[{datetime.now().strftime('%H:%M:%S')}] Conversion cancelled")
                break

            # Pass 40.2 — every file_path must resolve under rom_root.
            # api_chd_converter_scan validates the scan root, but the
            # client can hand back arbitrary paths in the convert POST,
            # which would otherwise feed straight into subprocess.run
            # (CHD work) and os.remove (when chd_delete_originals=True).
            if safe_path(file_path, rom_root) is None:
                task['results']['failed'] += 1
                task['results']['files'].append({'source': file_path, 'status': 'failed'})
                task['logs'].append(
                    f"[{datetime.now().strftime('%H:%M:%S')}] ✗ Rejected (path outside ROM library): "
                    f"{os.path.basename(file_path)}"
                )
                task['progress'] = i + 1
                continue

            task['progress'] = i + 1
            task['current_file'] = os.path.basename(file_path)
            task['percent'] = round((i + 1) / len(files) * 100, 1) if files else 0
            task['logs'].append(f"[{datetime.now().strftime('%H:%M:%S')}] Converting: {os.path.basename(file_path)}")

            file_result = convert_one_to_chd(
                file_path,
                chdman_path,
                do_verify=do_verify,
                delete_original=delete_originals,
                skip_existing=skip_existing,
            )
            status = file_result['status']

            if status == 'success':
                if not os.path.exists(file_path):
                    # PASS-59-237 — the game that was the source is the .chd now.
                    # PASS-59-370 — one file's record never stops the run.
                    try:
                        _game_follows(file_path, file_result['destination'])
                    except Exception as e:
                        logger.error(f"CHD conversion: game record not moved for {file_path}: {e}")
                        task['logs'].append(
                            f"[{datetime.now().strftime('%H:%M:%S')}] ✗ Converted, but the game "
                            f"record still names {os.path.basename(file_path)}")
                task['results']['converted'] += 1
                task['results']['original_size'] += file_result['original_size']
                task['results']['compressed_size'] += file_result['compressed_size']
                task['results']['files'].append(file_result)
                task['logs'].append(f"[{datetime.now().strftime('%H:%M:%S')}] ✓ Converted")
            elif status == 'skipped':
                task['results']['skipped'] += 1
                task['results']['files'].append(file_result)  # PASS-59-618: the page marks each row
                task['logs'].append(f"[{datetime.now().strftime('%H:%M:%S')}] ↷ Skipped: a CHD already exists")
            else:
                task['results']['failed'] += 1
                task['results']['files'].append(file_result)
                err = file_result.get('error', '')
                if file_result.get('verify_failed'):
                    task['logs'].append(f"[{datetime.now().strftime('%H:%M:%S')}] ✗ Verify failed")
                elif err == 'Conversion timed out':
                    task['logs'].append(f"[{datetime.now().strftime('%H:%M:%S')}] ✗ Timeout")
                elif err:
                    logger.error(f"CHD conversion error for {file_path}: {err}")
                    task['logs'].append(f"[{datetime.now().strftime('%H:%M:%S')}] ✗ Error processing file")
                else:
                    task['logs'].append(f"[{datetime.now().strftime('%H:%M:%S')}] ✗ Failed")

        task['status'] = 'completed' if task['status'] != 'cancelled' else 'cancelled'
        task['end_time'] = datetime.now()
        if task['results']['original_size'] > 0:
            saved = task['results']['original_size'] - task['results']['compressed_size']
            task['results']['space_saved'] = saved
            task['results']['percent_saved'] = round((saved / task['results']['original_size']) * 100, 1)
        task['logs'].append(f"[{datetime.now().strftime('%H:%M:%S')}] Conversion completed")
    
    thread = threading.Thread(target=_guarded_worker(task, run_conversion))
    thread.daemon = True
    thread.start()

    return success(task_id=task_id)
    


# =============================================================================
# ROM TOOLS API - CHD VERIFY
# =============================================================================

@tools_bp.route('/api/rom-tools/chd-verify/scan', methods=['POST'])
@editor_required  # Pass 41.10.D — heavy filesystem walk; rate-limited in app.py
@handle_api_errors
def api_chd_verify_scan():
    """Scan for CHD files"""
    data = request.get_json() or {}
    path = data.get('path', _get_rom_path())
    if safe_path(path, _get_rom_path()) is None:
        return error(_('Invalid scan path'), 400)
    settings = load_rom_tools_config()

    recursive = settings.get('recursive_scan', True)
    from scraper.rom_tools import find_files_by_suffix
    # PASS-59-405 — no glob pattern built from the path: "[Redump]" is literal.
    files = [str(p) for p in find_files_by_suffix(path, ['.chd'], recursive=recursive)]

    result = [{'path': f, 'name': os.path.basename(f), 'size': os.path.getsize(f)} for f in files]
    return success(files=result)
    


@tools_bp.route('/api/rom-tools/chd-verify/verify', methods=['POST'])
@admin_required
@handle_api_errors
def api_chd_verify_verify():
    """Start CHD verification"""
    data = request.get_json() or {}
    files = data.get('files', [])
    settings = load_rom_tools_config()
    
    chdman_path = settings.get('chdman_path', 'chdman')
    if not shutil.which(chdman_path):
        return error(_('chdman not found'), 400)
    
    _cleanup_completed_tasks()
    # Pass 41.10 — full UUID (no [:8] slice). 32 bits gave attackers ~4.3B
    # values to brute-force, which is insufficient for a per-process task
    # registry that keeps state for the lifetime of long-running scans.
    task_id = str(uuid.uuid4())
    task = {
        'started_by': g.user['id'],
        'task_id': task_id,
        'task_type': 'chd_verify',
        'status': 'running',
        'progress': 0,
        'total': len(files),
        'current_file': '',
        'percent': 0,
        'results': {'total': len(files), 'valid': 0, 'invalid': 0, 'total_size': 0, 'files': []},
        'logs': [f"[{datetime.now().strftime('%H:%M:%S')}] Starting verification"]
    }
    _rom_tool_tasks[task_id] = task
    
    rom_root = _get_rom_path()

    def run_verification():
        for i, file_path in enumerate(files):
            _wait_if_paused(task)
            if task['status'] == 'cancelled':
                break

            # Pass 40.2 — reject paths outside rom_root before running
            # chdman verify on them.  Mirrors the convert endpoint guard.
            if safe_path(file_path, rom_root) is None:
                task['results']['invalid'] += 1
                task['logs'].append(
                    f"[{datetime.now().strftime('%H:%M:%S')}] ✗ Rejected (path outside ROM library): "
                    f"{os.path.basename(file_path)}"
                )
                task['progress'] = i + 1
                continue

            task['progress'] = i + 1
            task['current_file'] = os.path.basename(file_path)
            task['percent'] = round((i + 1) / len(files) * 100, 1) if files else 0

            task['logs'].append(f"[{datetime.now().strftime('%H:%M:%S')}] Verifying: {os.path.basename(file_path)}")

            try:
                # PASS-59-56: inside the try — the file may be gone by now.
                file_size = os.path.getsize(file_path)
                task['results']['total_size'] += file_size
                result = subprocess.run([chdman_path, 'verify', '-i', file_path],
                                      capture_output=True, text=True, timeout=600)
                
                if result.returncode == 0:
                    task['results']['valid'] += 1
                    task['results']['files'].append({
                        'path': file_path, 'name': os.path.basename(file_path),
                        'size': file_size, 'status': 'valid'
                    })
                    task['logs'].append(f"[{datetime.now().strftime('%H:%M:%S')}] ✓ Valid")
                else:
                    task['results']['invalid'] += 1
                    task['results']['files'].append({
                        'path': file_path, 'name': os.path.basename(file_path),
                        'size': file_size, 'status': 'invalid'
                    })
                    task['logs'].append(f"[{datetime.now().strftime('%H:%M:%S')}] ✗ Invalid")
            except Exception as e:
                task['results']['invalid'] += 1
                task['logs'].append(f"[{datetime.now().strftime('%H:%M:%S')}] ✗ Error: {e}")

        task['status'] = 'completed' if task['status'] != 'cancelled' else 'cancelled'
        task['end_time'] = datetime.now()

    thread = threading.Thread(target=_guarded_worker(task, run_verification))
    thread.daemon = True
    thread.start()

    return success(task_id=task_id)
    


# =============================================================================
# ROM TOOLS API - DUPLICATE FINDER
# =============================================================================

@tools_bp.route('/api/rom-tools/duplicate-finder/scan', methods=['POST'])
@editor_required  # Pass 41.10.D — heavy filesystem walk; rate-limited in app.py
@handle_api_errors
def api_duplicate_finder_scan():
    """Start duplicate file scanning"""
    data = request.get_json() or {}
    path = data.get('path', _get_rom_path())
    if safe_path(path, _get_rom_path()) is None:
        return error(_('Invalid scan path'), 400)
    settings = load_rom_tools_config()
    method = data.get('method', settings.get('duplicate_method', 'hash'))
    # PASS-59-119 — the same allowlist the saved setting passes.
    if not validate_rom_tools_value('duplicate_method', method)[0]:
        return error(_('Unknown duplicate method: %(method)s') % {'method': method}, 400)
    recursive = data.get('recursive', True)
    ignore_region = _run_option(data, 'ignore_region', settings, 'ignore_region_tags', True)
    include_archives = _run_option(data, 'include_archives', settings, 'include_archives', False)

    if not os.path.exists(path):
        return error(_('Path does not exist: %(path)s') % {'path': path}, 400)

    # PASS-59-106 §4.6 — in name mode, two files of one version group are
    # regional versions, not duplicates. Read here: the scan thread has no
    # app context. Identical bytes stay duplicates in the hash modes.
    version_of = {}
    if method == 'name':
        for row in query("SELECT rom_path, version_group_id FROM games "
                         "WHERE version_group_id IS NOT NULL AND rom_path IS NOT NULL"):
            version_of[os.path.realpath(row['rom_path'])] = row['version_group_id']

    _cleanup_completed_tasks()
    # Pass 41.10 — full UUID (no [:8] slice). 32 bits gave attackers ~4.3B
    # values to brute-force, which is insufficient for a per-process task
    # registry that keeps state for the lifetime of long-running scans.
    task_id = str(uuid.uuid4())
    task = {
        'started_by': g.user['id'],
        'task_id': task_id,
        'task_type': 'duplicate_scan',
        'status': 'running',
        'progress': 0,
        'total': 0,
        'current_file': '',
        'current_action': 'Initializing...',
        'percent': 0,
        'results': {'files_scanned': 0, 'duplicate_groups': 0, 'duplicate_files': 0, 'wasted_space': 0, 'groups': []},
        'logs': [f"[{datetime.now().strftime('%H:%M:%S')}] Starting duplicate scan on {path}"],
        'method': method
    }
    _rom_tool_tasks[task_id] = task
    
    rom_logger = logging.getLogger('rom_tools')
    rom_logger.info(f"Duplicate scan started on {path} using method: {method}")
    
    def run_scan():
        rom_extensions = [
            '.iso', '.cue', '.bin', '.chd', '.gdi', '.cso', '.pbp', '.mdf', '.nrg',
            '.nes', '.fds', '.unf', '.sfc', '.smc', '.fig', '.swc', '.n64', '.z64', '.v64',
            '.nds', '.3ds', '.cia', '.gcm', '.gcz', '.wbfs', '.wad', '.wia', '.rvz',
            '.gb', '.gbc', '.gba', '.sgb', '.vb',
            '.md', '.smd', '.gen', '.32x', '.sms', '.gg', '.sg', '.sc',
            '.pbp', '.pkg',
            '.a26', '.a52', '.a78', '.lnx', '.jag', '.j64',
            '.pce', '.sgx', '.cdi', '.ngp', '.ngc', '.ws', '.wsc', '.vec',
            '.adf', '.adz', '.dms', '.ipf', '.d64', '.t64', '.tap', '.crt', '.prg',
            '.tzx', '.z80', '.sna', '.dsk', '.st', '.stx', '.msa',
            '.zip',
        ]
        
        if include_archives:
            rom_extensions.extend(['.7z', '.rar'])
        
        task['logs'].append(f"[{datetime.now().strftime('%H:%M:%S')}] Scanning for files...")
        task['current_action'] = 'Scanning directory for files...'
        
        files = []
        extensions_lower = [ext.lower() for ext in rom_extensions]
        # PASS-59-119 — a symlinked file can point outside the ROM root;
        # never hash or offer it for deletion.
        from pathlib import Path
        from scraper.rom_tools import _safe_under_root
        rom_root = Path(_get_rom_path()).resolve()

        def wanted(filepath, tracks):
            # PASS-59-237 — a track a .cue or .gdi names is part of that
            # disc, never a copy: two releases can share one audio track.
            return (filepath.lower().endswith(tuple(extensions_lower))
                    and os.path.realpath(filepath) not in tracks
                    and _safe_under_root(Path(filepath), rom_root))

        if recursive:
            for root, dirs, filenames in os.walk(path):
                tracks = tracks_in(root)
                files.extend(fp for fp in (os.path.join(root, n) for n in filenames)
                             if wanted(fp, tracks))
                task['current_action'] = f'Scanning: {os.path.basename(root)}'
        else:
            tracks = tracks_in(path)
            files.extend(fp for fp in (os.path.join(path, n) for n in os.listdir(path))
                         if os.path.isfile(fp) and wanted(fp, tracks))
        
        task['total'] = len(files)
        task['logs'].append(f"[{datetime.now().strftime('%H:%M:%S')}] Found {len(files)} ROM files")
        
        if len(files) == 0:
            task['logs'].append(f"[{datetime.now().strftime('%H:%M:%S')}] No files found")
            task['status'] = 'completed'
            task['end_time'] = datetime.now()
            return
        
        region_tags = [r'\(USA\)', r'\(Europe\)', r'\(Japan\)', r'\(World\)', r'\(U\)', r'\(E\)', r'\(J\)', 
                      r'\(En\)', r'\(Fr\)', r'\(De\)', r'\(Es\)', r'\(It\)', r'\(Nl\)', r'\(Pt\)', r'\(Sv\)',
                      r'\(Ko\)', r'\(Zh\)', r'\(Tw\)', r'\[!\]', r'\[a\]', r'\[b\]', r'\[h\]', r'\[o\]', r'\[p\]', r'\[t\]']
        
        def normalize_name(name):
            n = name
            if ignore_region:
                for p in region_tags:
                    n = re.sub(p, '', n, flags=re.IGNORECASE)
            n = re.sub(r'\(Rev\s*\d+\)', '', n, flags=re.IGNORECASE)
            n = re.sub(r'\(v\d+\.?\d*\)', '', n, flags=re.IGNORECASE)
            return re.sub(r'\s+', ' ', n).strip().lower()
        
        def hash_file(fp):
            h = hashlib.sha256()
            try:
                with open(fp, 'rb') as f:
                    for chunk in iter(lambda: f.read(65536), b''):
                        h.update(chunk)
                return h.hexdigest()
            except OSError:
                return None
        
        def disc_tracks(fp):
            """A sheet's track files on disk; None for a file that is not a
            sheet. PASS-59-405 — a .cue or .gdi stands for its whole disc."""
            if os.path.splitext(fp)[1].lower() not in SHEETS:
                return None
            return [t for t in sheet_tracks(fp) if os.path.isfile(t)]

        def content_hash(fp, tracks):
            """A file's hash; a sheet's covers each of its tracks in sheet
            order, so two discs whose sheets read alike are not copies."""
            if tracks is None:
                return hash_file(fp)
            if not tracks:
                return None  # a sheet with no tracks has nothing to compare
            disc = hashlib.sha256()
            for track in tracks:
                track_hash = hash_file(track)
                if track_hash is None:
                    return None
                disc.update(track_hash.encode())
            return 'disc:' + disc.hexdigest()

        # One stat pass first: in the hash modes only files whose content
        # size another file shares can be copies, so only those are read
        # (PASS-59-380: every byte of every ROM was hashed).
        task['current_action'] = 'Reading file sizes...'
        items = []
        for f in files:
            try:
                stat_info = os.stat(f)
                tracks = disc_tracks(f)
                content_size = (stat_info.st_size if tracks is None
                                else sum(os.path.getsize(t) for t in tracks))
            except OSError as e:
                task['logs'].append(f"[{datetime.now().strftime('%H:%M:%S')}] Error: {os.path.basename(f)}: {e}")
                continue
            stem, ext = os.path.splitext(os.path.basename(f))
            info = {
                'path': f,
                'name': os.path.basename(f),
                # What deleting it frees: a sheet goes with its tracks.
                'size': stat_info.st_size + (content_size if tracks is not None else 0),
                'modified': datetime.fromtimestamp(stat_info.st_mtime).isoformat()
            }
            items.append((info, tracks, content_size, normalize_name(stem), ext.lower()))

        if method == 'hash':
            candidates = Counter(size for _i, _t, size, _n, _e in items)
        elif method == 'both':
            candidates = Counter((name, size) for _i, _t, size, name, _e in items)

        groups = {}
        for i, (info, tracks, content_size, name_key, ext) in enumerate(items):
            _wait_if_paused(task)
            if task['status'] == 'cancelled':
                break

            task['progress'] = i + 1
            task['current_file'] = info['name']
            task['percent'] = round((i + 1) / len(items) * 100, 1)
            task['results']['files_scanned'] = i + 1

            try:
                if method == 'name':
                    task['current_action'] = f"Comparing: {info['name']}"
                    # PASS-59-237 — the type too: Game.cue and Game.bin are
                    # one disc, not two copies.
                    key = f"{name_key}{ext}"
                else:
                    pre = content_size if method == 'hash' else (name_key, content_size)
                    if candidates[pre] < 2:
                        continue  # nothing else this size: no copy to find
                    task['current_action'] = f"Hashing: {info['name']}"
                    hash_key = content_hash(info['path'], tracks)
                    if hash_key is None:
                        continue
                    key = hash_key if method == 'hash' else f"{name_key}|{hash_key}"
                groups.setdefault(key, []).append(info)
            except Exception as e:
                task['logs'].append(f"[{datetime.now().strftime('%H:%M:%S')}] Error: {info['name']}: {e}")
        
        task['current_action'] = 'Analyzing duplicate groups...'
        
        dup_groups = []
        for key, gfiles in groups.items():
            # One version group counts once: versions of a game are kept.
            identities = {version_of.get(os.path.realpath(f['path']), f['path']) for f in gfiles}
            if len(gfiles) > 1 and len(identities) > 1:
                gfiles.sort(key=lambda x: x['modified'], reverse=True)
                wasted = sum(f['size'] for f in gfiles[1:])
                dup_groups.append({
                    'key': key[:16] if len(key) > 16 else key, 
                    'name': min([f['name'] for f in gfiles], key=len), 
                    'count': len(gfiles), 
                    'wasted': wasted, 
                    'files': gfiles
                })
                task['results']['duplicate_files'] += len(gfiles) - 1
                task['results']['wasted_space'] += wasted
        
        task['results']['groups'] = dup_groups
        task['results']['duplicate_groups'] = len(dup_groups)
        task['status'] = 'completed' if task['status'] != 'cancelled' else 'cancelled'
        task['end_time'] = datetime.now()
        task['current_action'] = 'Scan complete'
        task['logs'].append(f"[{datetime.now().strftime('%H:%M:%S')}] Scan complete: {len(dup_groups)} groups found")
    
    thread = threading.Thread(target=_guarded_worker(task, run_scan))
    thread.daemon = True
    thread.start()

    return success(task_id=task_id)



@tools_bp.route('/api/rom-tools/duplicate-finder/delete', methods=['POST'])
@admin_required
@handle_api_errors
def api_duplicate_finder_delete():
    """Delete specified duplicate files"""
    data = request.get_json() or {}
    files = data.get('files', [])

    # PASS-59-119 — delete only files the scan grouped, and never every copy
    # in a group: the page's keep-one choice is checked here too.
    task = _rom_tool_tasks.get(str(data.get('task_id') or ''))
    if not task or task.get('task_type') != 'duplicate_scan':
        return error(_('These scan results have expired. Scan again, then delete.'), 400)
    groups = [{f['path'] for f in g.get('files', [])}
              for g in task.get('results', {}).get('groups', [])]
    requested = set(files)
    if any(group <= requested for group in groups):
        return error(_('Keep at least one copy of each game. Nothing was deleted.'), 400)
    grouped = set().union(*groups) if groups else set()

    results = {'deleted': 0, 'failed': 0, 'freed_space': 0, 'errors': []}
    playlist_cache = {}  # PASS-59-380 — each folder's playlists read once

    for fp in files:
        if fp not in grouped:
            results['failed'] += 1
            results['errors'].append(_('Not in the scan results: %(path)s', path=fp))
            continue
        if safe_path(fp, _get_rom_path()) is None:
            results['failed'] += 1
            results['errors'].append(_('Invalid path: %(path)s', path=fp))
            continue
        # PASS-59-237 — a disc a playlist lists is the game's own copy.
        if playlists_naming(fp, playlist_cache):
            results['failed'] += 1
            results['errors'].append(_('A playlist lists this disc: %(path)s', path=fp))
            continue
        kept = next(f for g in groups if fp in g for f in sorted(g - requested))
        # PASS-59-370 — a file its folder will not let go keeps its game.
        if not os.access(os.path.dirname(fp) or '.', os.W_OK | os.X_OK):
            results['failed'] += 1
            results['errors'].append(_('Cannot delete (folder is read-only): %(path)s', path=fp))
            continue
        try:
            if os.path.exists(fp):
                size = os.path.getsize(fp)
                # PASS-59-405 — a sheet is its whole disc: its tracks go too,
                # except one another sheet in the folder still names.
                from scraper.rom_tools import _NOT_TRACKS
                tracks = [t for t in sheet_tracks(fp)
                          if os.path.splitext(t)[1].lower() not in _NOT_TRACKS]
                # The game that was this file is now the copy kept. The record
                # moves first: a file whose game cannot follow stays.
                _game_follows(fp, kept)
                os.remove(fp)
                for track in tracks:
                    if os.path.isfile(track) and not sheets_naming(track):
                        size += os.path.getsize(track)
                        os.remove(track)
                results['deleted'] += 1
                results['freed_space'] += size
            else:
                results['failed'] += 1
                results['errors'].append(_('File not found: %(path)s', path=fp))
        except Exception as e:
            results['failed'] += 1
            logger.error(f"Error deleting duplicate file: {e}")
            results['errors'].append(_('An error occurred during processing'))

    return success(results=results)



# =============================================================================
# ROM TOOLS API - SCREENSHOT DEDUPLICATION
# =============================================================================

def _dhash(filepath, hash_size=8):
    """Compute difference hash (dHash) of an image — same algorithm as scraper dedup."""
    try:
        from PIL import Image
        img = Image.open(filepath).convert('L').resize(
            (hash_size + 1, hash_size), Image.LANCZOS
        )
        try:
            pixels = list(img.getdata())
            diff = 0
            for row in range(hash_size):
                for col in range(hash_size):
                    offset = row * (hash_size + 1) + col
                    if pixels[offset] > pixels[offset + 1]:
                        diff |= 1 << (row * hash_size + col)
            return diff
        finally:
            img.close()
    except Exception:
        return None


def _visual_group(file_data, threshold):
    """Group files by visual similarity using average hash Hamming distance"""
    groups = []
    assigned = set()

    for i, fd_i in enumerate(file_data):
        if i in assigned:
            continue
        group = [fd_i]
        assigned.add(i)

        for j in range(i + 1, len(file_data)):
            if j in assigned:
                continue
            dist = bin(fd_i['hash'] ^ file_data[j]['hash']).count('1')
            if dist <= threshold:
                group.append(file_data[j])
                assigned.add(j)

        if len(group) > 1:
            groups.append(group)

    return groups


def _run_screenshot_dedup_scan(task, method, threshold):
    """Background task: scan games for duplicate screenshots"""
    # Scraped media lives under IMAGE_PATH (the writable data root), not the
    # read-only bundle STATIC_PATH — they differ in a frozen build.
    screenshots_dir = os.path.join(config.IMAGE_PATH, 'screenshots')

    games = query("""
        SELECT g.id, g.title, g.screenshots, s.name as system_name
        FROM games g
        LEFT JOIN systems s ON g.system_id = s.id
        WHERE g.screenshots IS NOT NULL AND g.screenshots != ''
        ORDER BY g.title COLLATE NOCASE
    """)

    task['total'] = len(games)
    task['logs'].append(f"[{datetime.now().strftime('%H:%M:%S')}] Found {len(games)} games with screenshots")

    task['results'] = {
        'games_scanned': 0,
        'games_with_dupes': 0,
        'total_duplicates': 0,
        'space_reclaimable': 0,
        'groups': []
    }
    results = task['results']

    for i, game in enumerate(games):
        _wait_if_paused(task)
        if task['status'] == 'cancelled':
            break

        task['progress'] = i + 1
        task['current_file'] = game['title']
        task['percent'] = round((i + 1) / len(games) * 100, 1)
        results['games_scanned'] = i + 1

        screenshots = [s.strip() for s in game['screenshots'].split(',') if s.strip()]
        if len(screenshots) < 2:
            continue

        # Compute hashes for each screenshot file
        sizes = {}
        for ss in screenshots:
            try:
                sizes[ss] = os.path.getsize(os.path.join(screenshots_dir, ss))
            except OSError:
                continue
        # PASS-59-380 — exact copies share a size, so in exact mode a shot
        # whose size no other shot of the game has is never read.
        same_size = Counter(sizes.values())
        file_data = []
        for ss, size in sizes.items():
            if method == 'hash' and same_size[size] < 2:
                continue
            filepath = os.path.join(screenshots_dir, ss)
            try:
                if method == 'hash':
                    h = hashlib.md5(usedforsecurity=False)
                    with open(filepath, 'rb') as f:
                        for chunk in iter(lambda f=f: f.read(65536), b''):
                            h.update(chunk)
                    file_hash = h.hexdigest()
                else:
                    file_hash = _dhash(filepath)

                if file_hash is not None:
                    file_data.append({
                        'filename': ss,
                        'size': size,
                        'hash': file_hash
                    })
            except Exception:
                continue

        if len(file_data) < 2:
            continue

        # Group duplicates
        if method == 'hash':
            hash_groups = {}
            for fd in file_data:
                h = fd['hash']
                if h not in hash_groups:
                    hash_groups[h] = []
                hash_groups[h].append(fd)
            dup_sets = [g for g in hash_groups.values() if len(g) > 1]
        else:
            dup_sets = _visual_group(file_data, threshold)

        if dup_sets:
            total_dupes = sum(len(s) - 1 for s in dup_sets)
            space = sum(
                sum(f['size'] for f in s[1:])
                for s in dup_sets
            )
            results['games_with_dupes'] += 1
            results['total_duplicates'] += total_dupes
            results['space_reclaimable'] += space
            results['groups'].append({
                'game_id': game['id'],
                'game_title': game['title'],
                'system_name': game['system_name'] or 'Unknown',
                'duplicate_sets': [{'files': s} for s in dup_sets]
            })
            task['logs'].append(
                f"[{datetime.now().strftime('%H:%M:%S')}] "
                f"{game['title']}: {total_dupes} duplicate(s) in {len(dup_sets)} set(s)"
            )

    task['status'] = 'completed' if task['status'] != 'cancelled' else 'cancelled'
    task['end_time'] = datetime.now()
    task['current_file'] = ''
    task['logs'].append(
        f"[{datetime.now().strftime('%H:%M:%S')}] Scan complete: "
        f"{results['games_with_dupes']} games with duplicates, "
        f"{results['total_duplicates']} total duplicates"
    )


def _run_screenshot_review_scan(task, folder):
    """Background task: rank one system's stored screenshots, worst fit first."""
    screenshots_dir = os.path.join(config.IMAGE_PATH, 'screenshots')
    colours = screenshot_fit.FIT_COLOURS[folder]
    games = query("""
        SELECT g.id, g.title, g.screenshots
        FROM games g JOIN systems s ON g.system_id = s.id
        WHERE s.folder = ? AND g.screenshots IS NOT NULL AND g.screenshots != ''
        ORDER BY g.title COLLATE NOCASE
    """, (folder,))
    task['total'] = len(games)

    def score(item):
        game, filename = item
        try:
            return game, filename, screenshot_fit.fit_error(
                os.path.join(screenshots_dir, filename), colours)
        except (OSError, ValueError, DecompressionBombError):
            return game, filename, None

    shots = []
    unreadable = 0
    # PASS-59-380 — scoring is processor-bound: three threads scored 120
    # cached shots 2.6 times faster than one (measured 2026-12-10). Games go
    # in small batches, so Pause and Cancel take effect between them.
    batch_size = 8
    with ThreadPoolExecutor(max_workers=3) as pool:
        for start in range(0, len(games), batch_size):
            _wait_if_paused(task)
            if task['status'] == 'cancelled':
                break
            batch = games[start:start + batch_size]
            done = start + len(batch)
            task['progress'] = done
            task['current_file'] = batch[-1]['title']
            task['percent'] = round(done / len(games) * 100, 1)
            items = [(game, filename.strip()) for game in batch
                     for filename in game['screenshots'].split(',') if filename.strip()]
            for game, filename, error_score in pool.map(score, items):
                if error_score is None:
                    unreadable += 1
                    continue
                shots.append({'game_id': game['id'], 'title': game['title'],
                              'filename': filename, 'score': round(error_score, 1)})

    shots.sort(key=lambda shot: -shot['score'])
    # Filled only at the end: a poll carries this whole list.
    task['results'] = {'shots': shots, 'unreadable': unreadable}
    task['status'] = 'completed' if task['status'] != 'cancelled' else 'cancelled'
    task['end_time'] = datetime.now()
    task['current_file'] = ''


@tools_bp.route('/tools/screenshot-review')
@editor_required
def screenshot_review():
    """Screenshot Review page: shots most likely from the wrong system (PASS-59-161)."""
    folders = sorted(screenshot_fit.FIT_COLOURS)
    systems = query(
        f"SELECT name, folder FROM systems WHERE folder IN ({','.join('?' * len(folders))}) ORDER BY name",
        folders)
    return render_template('screenshot_review.html', systems=systems)


@tools_bp.route('/api/rom-tools/screenshot-review/scan', methods=['POST'])
@editor_required  # heavy image reads; rate-limited in app.py
@handle_api_errors
def api_screenshot_review_scan():
    """Start ranking one system's stored screenshots."""
    folder = (request.get_json(silent=True) or {}).get('system')
    if folder not in screenshot_fit.FIT_COLOURS:
        return error(_('This system has no screenshot check'), 400)

    _cleanup_completed_tasks()
    task_id = str(uuid.uuid4())
    task = {
        'started_by': g.user['id'],
        'task_id': task_id,
        'task_type': 'screenshot_review',
        'status': 'running',
        'progress': 0,
        'total': 0,
        'current_file': '',
        'percent': 0,
        'results': {},
        'logs': [],
    }
    _rom_tool_tasks[task_id] = task

    thread = threading.Thread(target=_guarded_worker(
        task, lambda: _run_screenshot_review_scan(task, folder)))
    thread.daemon = True
    thread.start()

    return success(task_id=task_id)


@tools_bp.route('/tools/screenshot-dedup')
@login_required
def screenshot_dedup():
    """Screenshot Deduplication tool page"""
    return render_template('screenshot_dedup.html')


@tools_bp.route('/api/rom-tools/screenshot-dedup/scan', methods=['POST'])
@editor_required  # Pass 41.10.D — heavy filesystem walk; rate-limited in app.py
@handle_api_errors
def api_screenshot_dedup_scan():
    """Start screenshot deduplication scan"""
    data = request.get_json() or {}
    method = data.get('method', 'hash')
    threshold = int(data.get('threshold', 10))

    _cleanup_completed_tasks()
    # Pass 41.10 — full UUID (no [:8] slice). 32 bits gave attackers ~4.3B
    # values to brute-force, which is insufficient for a per-process task
    # registry that keeps state for the lifetime of long-running scans.
    task_id = str(uuid.uuid4())
    task = {
        'started_by': g.user['id'],
        'task_id': task_id,
        'task_type': 'screenshot_dedup',
        'status': 'running',
        'progress': 0,
        'total': 0,
        'current_file': '',
        'percent': 0,
        'results': {
            'games_scanned': 0, 'games_with_dupes': 0,
            'total_duplicates': 0, 'space_reclaimable': 0, 'groups': []
        },
        'logs': [f"[{datetime.now().strftime('%H:%M:%S')}] Starting screenshot dedup scan (method={method})"]
    }
    _rom_tool_tasks[task_id] = task

    # PASS-59-119 — guarded like the other workers, so a crash ends the task.
    thread = threading.Thread(target=_guarded_worker(
        task, lambda: _run_screenshot_dedup_scan(task, method, threshold)))
    thread.daemon = True
    thread.start()

    return success(task_id=task_id)



@tools_bp.route('/api/rom-tools/screenshot-dedup/delete', methods=['POST'])
@admin_required
@handle_api_errors
def api_screenshot_dedup_delete():
    """Delete duplicate screenshots and update database"""
    data = request.get_json() or {}
    deletions = data.get('deletions', [])  # [{game_id, filename}, ...]

    # Scraped media lives under IMAGE_PATH (the writable data root), not the
    # read-only bundle STATIC_PATH — they differ in a frozen build.
    screenshots_dir = os.path.join(config.IMAGE_PATH, 'screenshots')
    results = {'deleted': 0, 'failed': 0, 'freed_space': 0, 'db_updated': 0}

    # PASS-59-237 — delete only files the scan put in one of that game's
    # duplicate sets, and never every file of a set.
    task = _rom_tool_tasks.get(str(data.get('task_id') or ''))
    if not task or task.get('task_type') != 'screenshot_dedup':
        return error(_('These scan results have expired. Scan again, then delete.'), 400)
    sets = {}
    for group in task.get('results', {}).get('groups', []):
        sets[group['game_id']] = [{f['filename'] for f in s['files']}
                                  for s in group['duplicate_sets']]
    requested = {}
    for d in deletions:
        requested.setdefault(d.get('game_id'), set()).add(d.get('filename', ''))
    if any(s <= requested.get(gid, set()) for gid, game_sets in sets.items()
           for s in game_sets):
        return error(_('Keep at least one copy of each screenshot. Nothing was deleted.'), 400)

    # Group by game_id
    by_game = {}
    for d in deletions:
        gid = d.get('game_id')
        fn = d.get('filename', '')
        # Validate filename (no path traversal)
        if (not fn or os.sep in fn or '/' in fn or '..' in fn
                or not any(fn in s for s in sets.get(gid, []))):
            results['failed'] += 1
            continue
        if gid not in by_game:
            by_game[gid] = []
        by_game[gid].append(fn)

    from services.database import get_request_db
    db = get_request_db()

    for game_id, filenames in by_game.items():
        game = db.execute(
            "SELECT screenshots FROM games WHERE id = ?", [game_id]
        ).fetchone()
        if not game:
            results['failed'] += len(filenames)
            continue

        current = [s.strip() for s in (game['screenshots'] or '').split(',') if s.strip()]
        new_list = [s for s in current if s not in filenames]

        # Delete files from disk
        for fn in filenames:
            if fn not in current:
                results['failed'] += 1
                continue
            filepath = os.path.join(screenshots_dir, fn)
            try:
                if os.path.exists(filepath):
                    size = os.path.getsize(filepath)
                    os.remove(filepath)
                    results['deleted'] += 1
                    results['freed_space'] += size
                else:
                    results['deleted'] += 1  # File already gone
            except Exception as e:
                results['failed'] += 1
                logger.error(f"Error deleting screenshot {fn}: {e}")

        # Update DB
        db.execute(
            "UPDATE games SET screenshots = ? WHERE id = ?",
            [', '.join(new_list) if new_list else None, game_id]
        )
        results['db_updated'] += 1

    db.commit()
    return success(results=results)

