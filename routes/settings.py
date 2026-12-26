# =============================================================================
# RETRODB - Settings Blueprint
# =============================================================================
# Handles settings page, logging configuration, backups, and dropdown options.
# =============================================================================

from flask import Blueprint, render_template, request, g, current_app, abort
from flask_babel import gettext as _
import sqlite3
import os
import logging
import sys
from datetime import datetime, timezone

import config
import settings_manager
import log_manager
from services.api_helpers import handle_api_errors, json_body, success, error
from services.formatters import format_size
from services.database import query, execute, get_db, backup_database, backups_dir
from services.auth import login_required, admin_required, editor_required
from services.security import safe_filename, validate_settings_path
from services.template_filters import tz_filter
from services.settings_validators import validate_settings_value, known_keys
from services.normalization import (
    COMPANY_FIELDS, NAME_FIELDS, apply_normalization, apply_spellings, case_twin_groups,
    company_lookalike_groups, get_unique_values, invalidate_normalization_cache,
    merge_companies,
)

logger = logging.getLogger(__name__)

bp = Blueprint('settings', __name__)

# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def get_rom_path():
    """Get effective ROM path from settings or config"""
    return settings_manager.get_effective_path('rom_path', config.ROM_PATH)


def get_esde_gamelists_path():
    """Get effective ES-DE gamelists path"""
    return settings_manager.get_effective_path('esde_gamelists_path', getattr(config, 'ESDE_GAMELISTS_PATH', ''))


def get_esde_media_path():
    """Get effective ES-DE media path"""
    return settings_manager.get_effective_path('esde_downloaded_media_path', getattr(config, 'ESDE_DOWNLOADED_MEDIA_PATH', ''))


def get_rpcs3_trophy_path():
    """Get effective RPCS3 trophy path"""
    return settings_manager.get_effective_path('rpcs3_trophy_path', getattr(config, 'RPCS3_TROPHY_PATH', ''))


def _entry_attr(name):
    """Look `name` up on the already-loaded app.py, whatever it is called.

    Pass 59.14 — `importlib.import_module('app')` only finds app.py when it was
    imported under that name. Run directly (`python app.py`) it is `__main__`,
    and a PyInstaller bundle compiles it into the PYZ as the entry script, so
    there is no importable `app` module at all and the import raises
    ModuleNotFoundError. Re-importing would also execute app.py a second time,
    building a duplicate Flask app. Reading it out of sys.modules avoids both.
    """
    for mod_name in ('app', '__main__'):
        module = sys.modules.get(mod_name)
        if module is not None and hasattr(module, name):
            return getattr(module, name)
    raise RuntimeError(f'{name}() not found on the running entry module')


def get_api_status():
    """Get API status - delegates to app.py's canonical version."""
    return _entry_attr('get_api_status')()


# =============================================================================
# SETTINGS PAGE
# =============================================================================

@bp.route('/settings')
@login_required
def settings():
    """Settings page"""
    try:
        # Imported here, not at the top, so the settings page's own module
        # load does not pull in the scraper package.
        from scraper.scraper_manager import (
            DEFAULT_MATCH_CRITERIA, DEFAULT_SCRAPER_PRIORITY, MATCH_PRESET_SCORES,
            MIN_MATCH_SCORE, load_scraper_settings)

        api_status = get_api_status()

        # Get systems for the clear scraped data dropdown
        systems = query("SELECT id, name, folder FROM systems ORDER BY name")

        # Get all users for user management (admin only sees this)
        users = []
        if g.user and g.user['role'] == 'admin':
            users = query("""
                SELECT u.id, u.username, u.display_name, u.role, u.created_at, u.last_login, u.is_active,
                       us.rpcs3_trophy_path, us.ra_username
                FROM users u
                LEFT JOIN user_settings us ON u.id = us.user_id
                ORDER BY u.role, u.username
            """)

        # Load saved scraper settings
        from routes.scraper import get_saved_api_keys, mask_api_keys_for_response
        scraper_settings = {
            'priority': list(DEFAULT_SCRAPER_PRIORITY),
            'enabled': {
                'esde': config.SCRAPER_ESDE_ENABLED,
                'tgdb': config.SCRAPER_TGDB_ENABLED,
                'igdb': config.SCRAPER_IGDB_ENABLED,
                'rawg': config.SCRAPER_RAWG_ENABLED,
                'mobygames': True,
                # Same default as scraper_manager, which scrapes with it on.
                'screenscraper': getattr(config, 'SCRAPER_SCREENSCRAPER_ENABLED', True),
                'ai': False
            },
            'api_keys': get_saved_api_keys(),
        }

        # Override with saved settings if available.
        # Pass 57.5 — via the manager helper, not a fresh open().
        try:
            saved = load_scraper_settings()
            if 'priority' in saved:
                scraper_settings['priority'] = saved['priority']
            if 'enabled' in saved:
                scraper_settings['enabled'].update(saved['enabled'])
            # Load match filtering settings from saved file
            if 'minimum_match_score' in saved:
                scraper_settings['minimum_match_score'] = saved['minimum_match_score']
            if 'match_mode' in saved:
                scraper_settings['match_mode'] = saved['match_mode']
            if 'match_criteria' in saved:
                scraper_settings['match_criteria'] = saved['match_criteria']
        except Exception as e:
            logger.warning(f"Could not load saved scraper settings: {e}")

        # Ensure match filtering settings have defaults
        scraper_settings.setdefault('minimum_match_score', MIN_MATCH_SCORE)
        scraper_settings.setdefault('match_mode', 'score')
        scraper_settings.setdefault('match_criteria', dict(DEFAULT_MATCH_CRITERIA))

        # Pass 26.5 — mask secret API keys before the template receives them,
        # so the HTML page never renders the raw key to the DOM.
        scraper_settings['api_keys'] = mask_api_keys_for_response(scraper_settings.get('api_keys', {}))

        # Load user settings (including logging settings)
        user_settings = settings_manager.load_settings()

        # PASS-59-295 — My Profile's keys, masked like the ones above.
        from routes.auth import mask_user_keys
        user_key_masks = mask_user_keys(g.get('user_settings'))

        # PASS-59-311 — a port the start command sets wins over the saved
        # one (server_port.py's order), so the page shows it instead of a box.
        port_from_env = next(({'name': name, 'value': os.environ[name]}
                              for name in ('PORT', 'RETRODB_PORT') if os.environ.get(name)), None)

        return render_template('settings.html',
                             port_from_env=port_from_env,
                             user_key_masks=user_key_masks,
                             api_status=api_status,
                             scraper_settings=scraper_settings,
                             default_min_match_score=MIN_MATCH_SCORE,
                             # What the page's Reset button and match choices
                             # use; the page repeats none of these.
                             scraper_defaults={
                                 # 'ai' is not in the scrape order a fresh install uses.
                                 'priority': [*DEFAULT_SCRAPER_PRIORITY, 'ai'],
                                 'match_presets': MATCH_PRESET_SCORES,
                                 'match_mode': 'score',
                                 'match_criteria': DEFAULT_MATCH_CRITERIA,
                             },
                             settings_defaults={
                                 key: settings_manager.DEFAULT_SETTINGS[key]
                                 for key in ('naming_convention', 'article_placement', 'default_region')},
                             log_categories=tuple(settings_manager.DEFAULT_SETTINGS['logging']),
                             log_levels=settings_manager.LOG_LEVELS,
                             systems=systems,
                             users=users,
                             settings=user_settings)
    except Exception as e:
        logger.error(f"Settings error: {e}", exc_info=True)
        abort(500)


# =============================================================================
# DROPDOWN OPTIONS API
# =============================================================================

@bp.route('/api/dropdown-options/<category>')
@login_required
@handle_api_errors
def api_get_dropdown_options(category):
    """Get dropdown options for a category"""
    options = query("""
        SELECT id, value, sort_order
        FROM dropdown_options
        WHERE category = ?
        ORDER BY value COLLATE NOCASE
    """, (category,))
    return success(options=[dict(o) for o in options])


@bp.route('/api/dropdown-options/<category>', methods=['POST'])
@editor_required
@handle_api_errors
def api_add_dropdown_option(category):
    """Add a new dropdown option"""
    try:
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return error(_('Request body must be a JSON object'), 400)
        value = str(data.get('value') or '').strip()

        if not value:
            return error(_('Value is required'), 400)
        # Editors may add options too (PASS-59-669); a line's cap, as on tags.
        if len(value) > 200:
            return error(_('This text is too long (at most %(max)s characters)') % {'max': 200},
                         422, field='value')

        # Use a single connection for the read+write to avoid "database is locked"
        # when a background job holds a write lock between two separate connections
        conn = get_db()
        try:
            result = conn.execute(
                "SELECT MAX(sort_order) as max_order FROM dropdown_options WHERE category = ?",
                (category,)
            ).fetchone()
            sort_order = (result['max_order'] or 0) + 1

            conn.execute(
                "INSERT INTO dropdown_options (category, value, sort_order) VALUES (?, ?, ?)",
                (category, value, sort_order)
            )
            conn.commit()
        finally:
            conn.close()
        # Normalization checks new values against the options (_canonical_values).
        invalidate_normalization_cache()

        return success(message=f'Added "{value}" to {category}')
    except sqlite3.IntegrityError:
        return error(_('Option already exists'), 400)


@bp.route('/api/dropdown-options/<int:option_id>', methods=['DELETE'])
@editor_required
@handle_api_errors
def api_delete_dropdown_option(option_id):
    """Delete a dropdown option"""
    execute("DELETE FROM dropdown_options WHERE id = ?", (option_id,))
    invalidate_normalization_cache()
    return success()


# =============================================================================
# BACKUP / RESTORE API
# =============================================================================

def _prune_old_backups(backup_dir, keep):
    """Delete oldest `roms_backup_*.db` files past `keep`. `pre_restore_*`
    backups are intentionally never pruned — they are safety nets a user
    explicitly relies on to recover a bad restore."""
    if keep <= 0:
        return
    candidates = []
    for filename in os.listdir(backup_dir):
        if filename.startswith('roms_backup_') and filename.endswith('.db'):
            path = os.path.join(backup_dir, filename)
            try:
                candidates.append((os.path.getmtime(path), path))
            except OSError:
                continue
    candidates.sort()
    for _, path in candidates[:-keep]:
        try:
            os.remove(path)
            logger.info(f"Pruned old backup: {os.path.basename(path)}")
        except OSError as e:
            logger.warning(f"Could not prune backup {path}: {e}")


@bp.route('/api/backup', methods=['POST'])
@admin_required
def api_backup():
    """Create a database backup"""
    try:
        # Create backups directory
        backup_dir = backups_dir()
        os.makedirs(backup_dir, exist_ok=True)

        # Generate backup filename with timestamp
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        backup_filename = f"roms_backup_{timestamp}.db"
        backup_path = os.path.join(backup_dir, backup_filename)

        # SQLite online backup API — safe under WAL with concurrent writers,
        # post-write integrity check raises if the snapshot is corrupt.
        backup_database(config.DB_PATH, backup_path)

        # Get backup size
        backup_size = format_size(os.path.getsize(backup_path))

        _prune_old_backups(backup_dir, getattr(config, 'MAX_BACKUPS', 30))

        logger.info(f"Created backup: {backup_filename}")
        return success(
            message=f'Backup created: {backup_filename}',
            filename=backup_filename,
            size=backup_size,
        )
    except Exception as e:
        logger.error(f"Backup error: {e}", exc_info=True)
        return error(_('An internal error occurred'), 500)


@bp.route('/api/backups', methods=['GET'])
@admin_required
def api_list_backups():
    """List available backups"""
    try:
        backup_dir = backups_dir()
        if not os.path.exists(backup_dir):
            return success(backups=[])

        backups = []
        for filename in sorted(os.listdir(backup_dir), reverse=True):
            if filename.endswith('.db'):
                path = os.path.join(backup_dir, filename)
                backups.append({
                    'filename': filename,
                    'size': format_size(os.path.getsize(path)),
                    # In the viewer's own time zone, as the file name's time is
                    # local, not unlabelled UTC (PASS-59-453).
                    'date': tz_filter(os.path.getmtime(path), 'datetime'),
                })

        return success(backups=backups)
    except Exception:
        logger.exception("Backup list error")
        return error(_('An internal error occurred'), 500)


@bp.route('/api/restore/<filename>', methods=['POST'])
@admin_required
def api_restore(filename):
    """Restore database from backup"""
    try:
        if not safe_filename(filename):
            return error(_('Invalid filename'), 400)

        backup_dir = backups_dir()
        backup_path = os.path.join(backup_dir, filename)

        if not os.path.exists(backup_path):
            return error(_('Backup file not found'), 404)

        # Pass 48.5 — refuse to restore while a background job is running. A
        # job thread holds an open handle to the live DB and would keep writing
        # to the swapped-out inode mid-restore (lost writes / split-brain).
        # job_queue.status = 'running' is the cross-process source of truth.
        try:
            jobs_conn = get_db()
            try:
                active_jobs = jobs_conn.execute(
                    "SELECT COUNT(*) FROM job_queue WHERE status = 'running'"
                ).fetchone()[0]
            finally:
                jobs_conn.close()
        except sqlite3.OperationalError as e:
            # Only a missing table (a fresh DB) means nothing is running; any
            # other error refuses the restore.
            if 'no such table' not in str(e):
                raise
            active_jobs = 0
        from routes.trophies import psn_sync_running
        if active_jobs or psn_sync_running():
            return error(
                _('A background job is running. Wait for it to finish before restoring.'),
                409,
            )

        # Pass 48.5 — integrity-gate the backup BEFORE it overwrites the live
        # database. A truncated or corrupt backup copied in is unrecoverable
        # short of the pre_restore_* copy. Open read-only so we don't spawn
        # -wal/-shm side files next to the backup.
        # as_uri() percent-encodes the path: a raw '#' or '?' in it would end
        # the URI early, drop mode=ro and open a new, empty database (A14#1).
        from pathlib import Path as _Path
        backup_uri = _Path(backup_path).resolve().as_uri() + '?mode=ro'
        try:
            import sqlite3 as _sqlite3
            chk = _sqlite3.connect(backup_uri, uri=True)
            try:
                integrity = chk.execute('PRAGMA integrity_check').fetchone()
                has_games = chk.execute(
                    "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'games'"
                ).fetchone()
                backup_version = chk.execute('PRAGMA user_version').fetchone()[0]
            finally:
                chk.close()
        except Exception as e:
            logger.warning(f"Restore aborted — backup unreadable: {e}")
            integrity = None
        if not integrity or integrity[0] != 'ok' or not has_games:
            return error(
                _('Backup failed its integrity check; restore aborted.'),
                400,
            )
        # An older backup is upgraded by the migrations at the restart this
        # asks for; one from a newer RetroDB has tables this version cannot
        # use, so it is refused (PASS-59-418, user 2026-12-09).
        from services.migrations import latest_version
        if backup_version > latest_version():
            return error(
                _('This backup comes from a newer version of RetroDB. Update RetroDB first, then restore it.'),
                400,
            )

        # Create a backup of current db before restoring (online backup API
        # → consistent snapshot of the live, possibly-being-written DB).
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        pre_restore_backup = os.path.join(backup_dir, f"pre_restore_{timestamp}.db")
        backup_database(config.DB_PATH, pre_restore_backup)

        # Copy the backup INTO the live database with SQLite's backup API
        # (PASS-59-249). SQLite takes its own locks, so a connection another
        # thread or job holds open sees the restored data, and the -wal / -shm
        # files stay SQLite's to manage. Deleting them or swapping the file
        # under open connections, as this did before, could corrupt it. The
        # copy is one transaction: if it fails, the live database is unchanged.
        import sqlite3 as _sqlite3
        src = _sqlite3.connect(backup_uri, uri=True)
        dst = _sqlite3.connect(config.DB_PATH, timeout=30)
        try:
            src.backup(dst)
        except _sqlite3.Error as e:
            logger.error(f"Restore from {filename} failed; database unchanged: {e}")
            return error(_('The backup could not be copied in; nothing was changed.'), 500)
        finally:
            src.close()
            dst.close()

        logger.info(f"Restored database from: {filename}")
        return success(
            message=f'Database restored from {filename}',
            restart_required=True,
        )
    except Exception as e:
        logger.error(f"Restore error: {e}")
        return error(_('An internal error occurred'), 500)


# =============================================================================
# SETTINGS API
# =============================================================================

@bp.route('/api/settings/paths', methods=['GET'])
@admin_required
def api_get_paths():
    """Get current path settings"""
    user_settings = settings_manager.load_settings()
    return success(
        paths={
            'rom_path': get_rom_path(),
            'esde_gamelists': get_esde_gamelists_path(),
            'esde_media': get_esde_media_path(),
            'rpcs3_trophy': get_rpcs3_trophy_path(),
            'bios': user_settings.get('bios_path', ''),
        },
        user_overrides={
            'rom_path': user_settings.get('rom_path', ''),
            'esde_gamelists_path': user_settings.get('esde_gamelists_path', ''),
            'esde_downloaded_media_path': user_settings.get('esde_downloaded_media_path', ''),
            'rpcs3_trophy_path': user_settings.get('rpcs3_trophy_path', ''),
            'bios_path': user_settings.get('bios_path', ''),
        },
    )


def _apply_live(changed_keys):
    """Put saved settings into the running app, whichever route saved them."""
    current_app.config['ROM_PATH'] = get_rom_path()
    current_app.config['RPCS3_TROPHY_PATH'] = get_rpcs3_trophy_path()
    if 'logging' in changed_keys:
        log_manager.setup_all_logging()


@bp.route('/api/settings/paths', methods=['POST'])
@admin_required
def api_update_paths():
    """Update path settings using settings_manager"""
    try:
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return error(_('Request body must be a JSON object'), 400)
        changes = {}

        # Pass 32.1: validate every incoming path before persisting. Without
        # this, an admin (or XSRF'd admin session) can set rom_path='/' and
        # downstream code that does os.path.join(rom_path, ...) happily walks
        # the whole filesystem.
        path_inputs = [
            ('rom_path', 'rom_path'),
            ('esde_gamelists', 'esde_gamelists_path'),
            ('esde_media', 'esde_downloaded_media_path'),
            ('rpcs3_trophy', 'rpcs3_trophy_path'),
            ('bios', 'bios_path'),          # PASS-59-352, the player's BIOS files
        ]
        for incoming_key, stored_key in path_inputs:
            if incoming_key not in data:
                continue
            raw = data[incoming_key]
            ok, result = validate_settings_path(raw, allow_empty=True)
            if not ok:
                return error(
                    _('Invalid %(field)s: %(result)s') % {'field': incoming_key, 'result': result},
                    400,
                )
            changes[stored_key] = result

        if settings_manager.update_settings(changes) is not None:
            _apply_live(changes)

            restart_needed = settings_manager.requires_restart(list(changes))

            return success(
                message='Settings saved to settings.json',
                restart_required=restart_needed,
            )
        else:
            return error(_('Failed to save settings'), 500)

    except Exception as e:
        logger.error(f"Settings update error: {e}")
        return error(_('An internal error occurred'), 500)


@bp.route('/api/settings/browse-paths', methods=['POST'])
@admin_required
@handle_api_errors
def api_browse_paths():
    """List a folder for a path field's Browse button. Any folder on the
    computer, which is why this is admin-only."""
    from services import path_browser
    data = json_body()
    folder = path_browser.start_folder(data.get('path'))
    try:
        return success(**path_browser.list_path(folder, include_files=bool(data.get('files'))))
    except PermissionError:
        return error(_('Permission denied'), 403)


@bp.route('/api/settings', methods=['GET'])
@admin_required
def api_get_all_settings():
    """Get all user settings"""
    try:
        # VD-L18 — only keys the save accepts, so a leftover key in an old
        # settings.json (e.g. "theme") is not sent out to be refused on the way back.
        valid = known_keys()
        user_settings = {k: v for k, v in settings_manager.load_settings().items() if k in valid}
        return success(
            settings=user_settings,
            defaults=settings_manager.DEFAULT_SETTINGS,
        )
    except Exception:
        logger.exception("Settings read error")
        return error(_('An internal error occurred'), 500)


@bp.route('/api/settings', methods=['POST'])
@admin_required
def api_update_all_settings():
    """Update multiple settings at once"""
    try:
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return error(_('Request body must be a JSON object'), 400)
        changes = {}

        # Pass 32.2: validate every (key, value) against the per-key
        # validator map. Reject unknown keys and malformed values with 400.
        valid_keys = known_keys()
        for key, value in data.items():
            if key not in valid_keys:
                return error(
                    _("Unknown setting key: %(key)s") % {'key': key},
                    400,
                )
            ok, reason, cleaned = validate_settings_value(key, value)
            if not ok:
                return error(
                    _("Invalid value for '%(key)s': %(reason)s") % {'key': key, 'reason': reason},
                    400,
                )
            changes[key] = cleaned

        changed_keys = settings_manager.update_settings(changes)
        if changed_keys is not None:
            _apply_live(changed_keys)
            restart_needed = settings_manager.requires_restart(changed_keys)
            return success(
                message='Settings saved',
                restart_required=restart_needed,
                changed=changed_keys,
            )
        else:
            return error(_('Failed to save settings'), 500)
    except Exception as e:
        logger.error(f"Settings update error: {e}")
        return error(_('An internal error occurred'), 500)


@bp.route('/api/settings/reset', methods=['POST'])
@admin_required
def api_reset_settings():
    """Reset all settings to defaults"""
    try:
        before = settings_manager.load_settings()
        if settings_manager.reset_to_defaults():
            after = settings_manager.load_settings()
            changed = [k for k in {*before, *after} if before.get(k) != after.get(k)]
            _apply_live(changed)
            return success(message='Settings reset to defaults',
                           restart_required=settings_manager.requires_restart(changed))
        else:
            return error(_('Failed to reset settings'), 500)
    except Exception:
        logger.exception("Settings reset error")
        return error(_('An internal error occurred'), 500)


# =============================================================================
# LOGGING API
# =============================================================================

@bp.route('/api/settings/logging', methods=['POST'])
@admin_required
def api_save_logging_settings():
    """Save logging settings"""
    try:
        data = request.get_json(silent=True)

        # Pass 45.11 — route through validate_settings_value so a malformed
        # logging block can't crash log_manager.setup_all_logging() on next
        # start. The validator is the same one POST /api/settings uses.
        ok, reason, cleaned = validate_settings_value('logging', data)
        if not ok:
            return error(_('invalid logging settings: %(reason)s') % {'reason': reason}, 400)

        if settings_manager.update_settings({'logging': cleaned}) is not None:
            # Reinitialize logging with new settings
            log_manager.setup_all_logging()
            return success(message='Logging settings saved')
        else:
            return error(_('Failed to save settings'), 500)
    except Exception as e:
        logger.error(f"Error saving logging settings: {e}")
        return error(_('An internal error occurred'), 500)


# =============================================================================
# NORMALIZATION API
# =============================================================================

@bp.route('/api/normalize/preview/<field>')
@admin_required
@handle_api_errors
def api_normalize_preview(field):
    """Preview normalization suggestions for a field (genre or modes)"""
    if field not in ('genre', 'modes'):
        return error(_('Invalid field. Must be "genre" or "modes"'), 400)

    values = get_unique_values(field)

    # Get canonical options from dropdown_options table
    category = 'genre' if field == 'genre' else 'game_modes'
    canonical = query(
        "SELECT value FROM dropdown_options WHERE category = ? ORDER BY value COLLATE NOCASE",
        (category,)
    )
    canonical_options = [row['value'] for row in canonical]

    return success(
        values=values,
        canonical_options=canonical_options,
    )


@bp.route('/api/normalize/apply', methods=['POST'])
@admin_required
@handle_api_errors
def api_normalize_apply():
    """Apply normalization mappings to game data and save custom rules"""
    data = json_body()
    field = data.get('field')
    mappings = data.get('mappings', [])

    if field not in ('genre', 'modes'):
        return error(_('Invalid field. Must be "genre" or "modes"'), 400)

    if not mappings:
        return error(_('No mappings provided'), 400)

    result = apply_normalization(field, mappings)

    return success(
        games_updated=result['games_updated'],
        rules_saved=result['rules_saved'],
        skipped=result['skipped'],
    )


@bp.route('/api/normalize/spellings/<field>')
@admin_required
@handle_api_errors
def api_normalize_spellings(field):
    """Names spelled more than one way apart from capitals (PASS-59-298)."""
    if field not in NAME_FIELDS:
        return error(_('Invalid field'), 400)
    return success(groups=case_twin_groups(field))


@bp.route('/api/normalize/spellings', methods=['POST'])
@admin_required
@handle_api_errors
def api_normalize_spellings_apply():
    """Write the chosen spelling of each name over its other spellings."""
    data = json_body()
    field = data.get('field')
    spellings = data.get('spellings')
    if field not in NAME_FIELDS:
        return error(_('Invalid field'), 400)
    if not isinstance(spellings, list) or not spellings:
        return error(_('No spellings chosen'), 400)
    return success(games_updated=apply_spellings(field, spellings))


@bp.route('/api/normalize/companies/<field>')
@admin_required
@handle_api_errors
def api_normalize_companies(field):
    """Names that may be one company, for the user to judge (PASS-59-300)."""
    if field not in COMPANY_FIELDS:
        return error(_('Invalid field'), 400)
    return success(groups=company_lookalike_groups(field))


@bp.route('/api/normalize/companies', methods=['POST'])
@admin_required
@handle_api_errors
def api_normalize_companies_merge():
    """Write the kept company name over the names the user ticked."""
    data = json_body()
    keep = data.get('keep')
    merge = data.get('merge')
    if not isinstance(keep, str) or not keep.strip():
        return error(_('No name to keep'), 400)
    if not isinstance(merge, list) or not merge:
        return error(_('No names ticked to merge'), 400)
    return success(games_updated=merge_companies(keep, merge))
