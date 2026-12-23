# =============================================================================
# RETRODB - Systems Blueprint
# =============================================================================
# Handles system pages and system management APIs.
# =============================================================================

from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash, abort
from flask_babel import gettext as _
import os
import logging

import config
from services.database import get_db, query, execute, execute_many
from services.api_helpers import handle_api_errors, success, error
from services.auth import login_required, admin_required
from services.game_utils import (find_image_file, is_ra_supported, get_ra_supported_systems,
                                 detect_system_type)
from services.game_query import listed_sql
from services.system_catalog import SYSTEM_NAME_MAP, SYSTEM_SPECS

logger = logging.getLogger(__name__)

bp = Blueprint('systems', __name__)

# =============================================================================
# HELPER FUNCTIONS
# =============================================================================


def update_system_types(cursor, overwrite=False):
    """Auto-populate system types based on folder names.

    By default (``overwrite=False``) only fills systems with no type yet, so a
    hand-set type is never touched. With ``overwrite=True`` (the refresh path)
    every system whose folder *is* auto-detectable is re-detected, but a system
    whose folder has no detection rule keeps its existing (manually-set) type —
    we only UPDATE when a type was actually detected.
    """
    if overwrite:
        cursor.execute("SELECT id, folder FROM systems")
    else:
        cursor.execute("SELECT id, folder FROM systems WHERE system_type IS NULL OR system_type = ''")
    systems = cursor.fetchall()

    for system in systems:
        system_type = detect_system_type(system['folder'])

        if system_type:
            cursor.execute("UPDATE systems SET system_type = ? WHERE id = ?",
                          (system_type, system['id']))
    # Note: caller is responsible for commit/close


# =============================================================================
# SYSTEM PAGES
# =============================================================================

@bp.route('/systems')
@login_required
def systems():
    """Systems listing page"""
    try:
        systems_list = query("""
            SELECT s.*,
                   COUNT(g.id) AS rom_count,
                   -- Bonus discs are left out, as on the console page and in
                   -- its Unscraped filter, which never list them. That filter
                   -- shows one card per version group (PASS-59-106), so count
                   -- groups, not rows.
                   COUNT(DISTINCT CASE WHEN g.scraped = 0
                                        AND (g.is_bonus_disc = 0 OR g.is_bonus_disc IS NULL)
                                       THEN COALESCE(g.version_group_id, -g.id) END) AS missing_count
            FROM systems s
            LEFT JOIN games g ON s.id = g.system_id
            GROUP BY s.id
            HAVING rom_count > 0
            ORDER BY s.name COLLATE NOCASE
        """)

        # Build RA and trophy support info per system
        ra_systems = set(get_ra_supported_systems())
        local_trophy_folders = {'ps3'}  # Systems with local trophy support (RPCS3)

        system_features = {}
        for s in systems_list:
            folder = s['folder'].lower()
            system_features[s['id']] = {
                'ra_supported': folder in ra_systems,
                'local_trophies': folder in local_trophy_folders
            }

        return render_template('systems.html', systems=systems_list, system_specs=SYSTEM_SPECS,
                             system_features=system_features)
    except Exception as e:
        logger.error(f"Systems error: {e}", exc_info=True)
        abort(500)


@bp.route('/system/<int:system_id>')
@login_required
def system_games(system_id):
    """Games listing for a specific system — lightweight shell, data loaded via /api/games"""
    try:
        system = query("SELECT * FROM systems WHERE id = ?", (system_id,), one=True)
        if not system:
            flash(_("System not found"), "error")
            return redirect(url_for('systems.systems'))

        from routes.games import _LIST_COUNTS_SQL
        counts = query(_LIST_COUNTS_SQL + " AND system_id = ?", (system_id,), one=True)
        total_games = counts['total_games']
        total_roms = counts['total_roms']
        total_missing = counts['total_missing']
        bonus_count = counts['bonus_count']

        # Check if system supports RetroAchievements
        ra_supported = is_ra_supported(system['folder'])

        # Get system-scoped filter options
        from routes.games import _get_filter_options
        filter_options = _get_filter_options(system_id=system_id)

        # Get available first letters for alphabet nav
        letter_rows = query(f"""
            SELECT DISTINCT UPPER(SUBSTR(COALESCE(g.sort_title, g.title), 1, 1)) AS letter
            FROM games g
            WHERE g.system_id = ? AND {listed_sql('g')}
            ORDER BY letter
        """, (system_id,))
        available_letters = [r['letter'] for r in letter_rows if r['letter']]

        return render_template('system_games.html',
                             system=system,
                             total_games=total_games,
                             total_roms=total_roms,
                             total_missing=total_missing,
                             ra_supported=ra_supported,
                             bonus_count=bonus_count,
                             filter_options=filter_options,
                             available_letters=available_letters)
    except Exception as e:
        logger.error(f"System games error: {e}", exc_info=True)
        abort(500)


# =============================================================================
# SYSTEM API ROUTES
# =============================================================================

@bp.route('/api/systems')
@login_required
def api_get_systems():
    """Get all systems for dropdowns"""
    try:
        systems = query("""
            SELECT id, name, folder, system_type
            FROM systems
            ORDER BY name COLLATE NOCASE
        """)
        return success(
            systems=[dict(s) for s in systems],
        )
    except Exception as e:
        logger.error(f"Get systems error: {e}")
        return error(_('An internal error occurred'), 500)


# DEPRECATED: This endpoint duplicates /api/systems (api_get_systems).
# Callers should migrate to /api/systems. Kept for backward compatibility.
@bp.route('/api/systems-list')
@login_required
@handle_api_errors
def api_systems_list():
    """Get list of all systems for dropdown (deprecated — use /api/systems)"""
    systems = query("SELECT id, name, folder, system_type FROM systems ORDER BY name COLLATE NOCASE")
    return success(systems=[dict(s) for s in systems])


@bp.route('/api/update-system-type', methods=['POST'])
@admin_required
@handle_api_errors
def api_update_system_type():
    """Update system type for a system"""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error(_('Request body must be a JSON object'), 400)
    system_id = data.get('system_id')
    system_type = str(data.get('system_type') or '').strip()

    if not system_id:
        return error(_('System ID required'), 400)

    if not query("SELECT 1 FROM systems WHERE id = ?", (system_id,), one=True):
        return error(_('System not found'), 404)
    execute("UPDATE systems SET system_type = ? WHERE id = ?", (system_type, system_id))
    return success(message=_('System type updated to %(type)s', type=system_type))


@bp.route('/api/refresh-system-types', methods=['POST'])
@admin_required
@handle_api_errors
def api_refresh_system_types():
    """Re-run system type auto-detection"""
    conn = None
    try:
        conn = get_db()
        cursor = conn.cursor()

        # Re-run auto-detection, overwriting auto-detectable folders in place.
        # Previously this wiped ALL types to NULL first, which permanently lost
        # the manually-set type of any system whose folder has no detection
        # rule (those never got re-populated). update_system_types(overwrite=True)
        # re-detects detectable folders and leaves undetectable manual types intact.
        update_system_types(cursor, overwrite=True)

        conn.commit()
        return success(message='System types refreshed')
    finally:
        if conn:
            conn.close()


@bp.route('/api/refresh-system-names', methods=['POST'])
@admin_required
@handle_api_errors
def api_refresh_system_names():
    """Update system names from SYSTEM_NAME_MAP"""
    updated = 0
    systems = query("SELECT id, folder, name FROM systems")

    updates_list = []
    for system in systems:
        folder = system['folder']
        mapped_name = SYSTEM_NAME_MAP.get(folder)

        if mapped_name and system['name'] != mapped_name:
            updates_list.append((mapped_name, system['id']))
            updated += 1
            logger.info(f"Updated name for {folder}: {system['name']} -> {mapped_name}")

    if updates_list:
        execute_many("UPDATE systems SET name = ? WHERE id = ?", updates_list)

    return success(
        message=f'Updated {updated} system names',
        updated=updated,
    )


@bp.route('/api/refresh-system-logos', methods=['POST'])
@admin_required
@handle_api_errors
def api_refresh_system_logos():
    """Copy in ES-DE's system logos, then record every logo on disk.
    One button does both (PASS-59-311); without an ES-DE path the copy
    finds nothing."""
    from scraper import scrape_esde
    imported = scrape_esde.import_system_logos()
    updated = 0

    systems = query("SELECT id, folder, logo FROM systems")
    # User-imported logos (ES-DE import) live under IMAGE_PATH and win over
    # the bundled set; /static/images/<path> serves both roots in that order.
    logo_dirs = (os.path.join(config.IMAGE_PATH, 'systems'),
                 os.path.join(config.STATIC_PATH, 'images', 'systems'))

    updates_list = []
    for system in systems:
        logo_filename = None
        for logo_dir in logo_dirs:
            logo_filename, _path = find_image_file(logo_dir, system['folder'])
            if logo_filename:
                break

        if logo_filename:
            # Logo file exists - update database if not already set
            if system['logo'] != logo_filename:
                updates_list.append((logo_filename, system['id']))
                updated += 1
                logger.info(f"Updated logo for {system['folder']}: {logo_filename}")

    if updates_list:
        execute_many("UPDATE systems SET logo = ? WHERE id = ?", updates_list)

    return success(
        message=f'Updated {updated} system logos',
        updated=updated,
        imported=imported,
    )


@bp.route('/api/systems/logo-files', methods=['GET'])
@admin_required
@handle_api_errors
def api_system_logo_files():
    """Which logo and hardware picture each system has, for Settings' Logos
    table: one call instead of a file check per extension per system
    (PASS-59-709). Both roots /static/images/<path> serves are read, the
    user's IMAGE_PATH first, as that route does."""
    roots = (config.IMAGE_PATH, os.path.join(config.STATIC_PATH, 'images'))

    def names_in(subdir):
        names = set()
        for root in roots:
            try:
                names.update(os.listdir(os.path.join(root, subdir)))
            except OSError:
                pass
        return names

    logos, hardware = names_in('systems'), names_in('hardware')

    def first(names, base, extensions):
        return next((base + ext for ext in extensions if base + ext in names), None)

    files = {}
    for row in query("SELECT DISTINCT folder FROM systems WHERE folder IS NOT NULL"):
        folder = row['folder']
        # Hardware pictures are named in lower case (static/images/hardware);
        # logos keep the folder's own case. Do not make the two match.
        files[folder] = {
            'logo': first(logos, folder, ('.png', '.webp', '.jpg', '.jpeg', '.svg')),
            'hardware': first(hardware, folder.lower(), ('.png', '.webp', '.jpg', '.jpeg')),
        }
    return success(files=files)


def _rom_size(path):
    """A ROM's size on disk; for a folder game (a .PS3 folder), its files'."""
    if not os.path.isdir(path):
        return os.path.getsize(path)
    total = 0
    for root, _dirs, files in os.walk(path):     # does not follow folder links
        for name in files:
            file_path = os.path.join(root, name)
            if not os.path.islink(file_path):
                total += os.path.getsize(file_path)
    return total


@bp.route('/api/calculate-storage', methods=['POST'])
@admin_required
def api_calculate_storage():
    """Fill in file sizes for games that have none (size NULL or 0); a size
    already stored is not refreshed. Imported games have no file, so they are
    counted apart rather than looked for."""
    from services.game_cleanup import VIRTUAL_ROM_PREFIXES
    try:
        games = query("SELECT id, rom_path FROM games WHERE file_size IS NULL OR file_size = 0")
        # One batched write (one commit) instead of a commit per game.
        sizes = []
        missing = imported = 0
        for game in games:
            path = game['rom_path'] or ''
            if path.startswith(VIRTUAL_ROM_PREFIXES):
                imported += 1
            elif path and os.path.exists(path):
                try:
                    sizes.append((_rom_size(path), game['id']))
                except Exception as e:
                    missing += 1
                    logger.warning(f"Could not get size for {path}: {e}")
            else:
                missing += 1
        if sizes:
            execute_many("UPDATE games SET file_size = ? WHERE id = ?", sizes)

        return success(updated=len(sizes), missing=missing, imported=imported)
    except Exception as e:
        logger.error(f"Storage calculation error: {e}")
        return error(_('An internal error occurred'), 500)
