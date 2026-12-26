# =============================================================================
# RETRODB - Emulators Blueprint
# =============================================================================
# CRUD on the `emulators` table and the `system_emulators` mapping.
# Mirrors routes/controllers.py.  Guards differ by route: the emulator and
# system-mapping mutations are admin-only, a game's own emulator settings need
# `edit`, and a system's emulator settings need `manage_settings`.
# =============================================================================

import logging
import os
from itertools import groupby

from flask import Blueprint, render_template, request
from flask_babel import gettext as _

from services.api_helpers import handle_api_errors, success, error
from services.auth import login_required, admin_required, permission_required, has_permission
from services.database import query, execute, get_request_db, get_db_with_context
from services.emulator_adapters import bios_status
from services.launch_resolver import _mapping_resolves, _resolve_binary
from services.launcher.base import LaunchResolutionError
from services.standalone_settings import settings_for
from settings_manager import default_scan_paths, get_setting

logger = logging.getLogger(__name__)

bp = Blueprint('emulators', __name__)


# -----------------------------------------------------------------------------
# Page route
# -----------------------------------------------------------------------------

@bp.route('/settings/emulators', methods=['GET'])
@admin_required
def page_emulators_settings():
    from services import player_cores, player_install
    player_row = player_cores.player_row()
    return render_template(
        'settings_emulators.html',
        # PASS-59-139: Get RetroArch, where libretro builds it.
        retroarch_install_supported=bool(player_row) and player_install.host() is not None,
        retroarch_installed_version=(player_install.installed_version()
                                     if player_install.program() else None),
        # PASS-59-81 §4.5: the player's core panel, once its program is found.
        player_found=bool(player_row) and _listed(player_row),
        player_platform_supported=player_cores.buildbot_dir() is not None,
        player_core_downloads=get_setting('player_core_downloads', True),
        retroarch_binary=get_setting('retroarch_binary', ''),
        retroarch_cores_dir=get_setting('retroarch_cores_dir', ''),
        emulator_scan_paths=get_setting('emulator_scan_paths',
                                        default_scan_paths()),
        path_list_separator=os.pathsep,
    )


# -----------------------------------------------------------------------------
# Read
# -----------------------------------------------------------------------------

@bp.route('/api/emulators', methods=['GET'])
@login_required
@handle_api_errors
def api_list_emulators():
    rows = query("SELECT * FROM emulators ORDER BY name")
    return success(emulators=_for_caller(r for r in rows if _listed(r)))


_SETTINGS_ONLY_FIELDS = ('binary_path_override', 'args_template', 'extra_args')


def _for_caller(rows) -> list:
    """Emulator rows as dicts. Server paths and command lines are for those who
    manage settings (PASS-59-363)."""
    emulators = [dict(r) for r in rows]
    if not has_permission('manage_settings'):
        for emu in emulators:
            for key in _SETTINGS_ONLY_FIELDS:
                emu.pop(key, None)
    return emulators


def _listed(emu) -> bool:
    """Every row but the bundled player's while its program is not found:
    an entry for software the user cannot have yet only confuses
    (user, 2026-10-22)."""
    if not emu.get('is_player'):
        return True
    try:
        _resolve_binary(emu, None)
    except LaunchResolutionError:
        return False
    return True


@bp.route('/api/emulators/for-system/<int:system_id>', methods=['GET'])
@login_required
@handle_api_errors
def api_emulators_for_system(system_id):
    """Return the system's mapped emulators with default flagged.  Used by
    the per-game override <select> in the edit modal."""
    rows = query("""
        SELECT e.id, e.name, se.is_default, se.retroarch_core, se.extra_args
        FROM system_emulators se
        JOIN emulators e ON e.id = se.emulator_id
        WHERE se.system_id = ? AND e.enabled = 1
        ORDER BY se.is_default DESC, e.name
    """, (system_id,))
    return success(emulators=_for_caller(rows))


# -----------------------------------------------------------------------------
# Create / Update / Delete (admin-only)
# -----------------------------------------------------------------------------

def _validate_emulator_payload(data, require_all=True):
    """The emulator fields `data` sets. A create (`require_all`) fills every
    field; an update holds only the keys sent, so one left out keeps its
    value. Name, program and arguments may not be blank."""
    def given(key):
        return require_all or key in data

    fields = {}
    for key in ('name', 'binary_name', 'args_template'):
        if given(key):
            value = data.get(key)
            if not isinstance(value, str) or not value.strip():
                return None, error(_('name, binary_name, args_template are required'), 400)
            fields[key] = value.strip() if key != 'args_template' else value
    if given('binary_path_override'):
        fields['binary_path_override'] = data.get('binary_path_override') or None
    if given('description'):
        fields['description'] = data.get('description')
    if given('is_retroarch'):
        fields['is_retroarch'] = int(bool(data.get('is_retroarch')))
    if given('enabled'):
        fields['enabled'] = int(bool(data.get('enabled', True)))
    return fields, None


@bp.route('/api/emulators', methods=['POST'])
@admin_required
@handle_api_errors
def api_create_emulator():
    fields, err = _validate_emulator_payload(request.get_json() or {}, require_all=True)
    if err:
        return err
    new_id = execute("""
        INSERT INTO emulators
        (name, binary_name, binary_path_override, args_template, is_retroarch,
         description, enabled, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now'), datetime('now'))
    """, (fields['name'], fields['binary_name'], fields['binary_path_override'],
          fields['args_template'], fields['is_retroarch'],
          fields['description'], fields['enabled']))
    return success(id=new_id), 201


@bp.route('/api/emulators/<int:emulator_id>', methods=['PUT'])
@admin_required
@handle_api_errors
def api_update_emulator(emulator_id):
    fields, err = _validate_emulator_payload(request.get_json() or {}, require_all=False)
    if err:
        return err
    if not fields:
        return error(_('nothing to update'), 400)
    sets = [f"{k} = ?" for k in fields] + ["updated_at = datetime('now')"]
    args = list(fields.values()) + [emulator_id]
    if not query("SELECT 1 FROM emulators WHERE id = ?", (emulator_id,), one=True):
        return error(_('Emulator not found'), 404)
    execute(f"UPDATE emulators SET {', '.join(sets)} WHERE id = ?", tuple(args))
    return success()


@bp.route('/api/emulators/<int:emulator_id>', methods=['DELETE'])
@admin_required
@handle_api_errors
def api_delete_emulator(emulator_id):
    # FK CASCADE handles the system mappings. A game that chose this emulator
    # goes back to its system's choice; its override refers here with no
    # delete action, so it is cleared first, in the same transaction.
    with get_db_with_context() as conn:
        conn.execute("UPDATE games SET emulator_override_id = NULL "
                     "WHERE emulator_override_id = ?", (emulator_id,))
        conn.execute("DELETE FROM emulators WHERE id = ?", (emulator_id,))
    return success()


# -----------------------------------------------------------------------------
# system_emulators mapping (admin-only)
# -----------------------------------------------------------------------------

def _with_player_offers(mappings):
    """Add the player, as a row with no id, to each listed system it can run
    and nothing has linked it to: scans and core installs link only systems
    with games. Choosing it in the dropdown saves the link."""
    from services import player_cores
    player_row = player_cores.player_row()
    if not player_row or not _listed(player_row):
        return mappings
    out = []
    for system_id, group in groupby(mappings, key=lambda m: m['system_id']):
        group = list(group)
        out += group
        first = group[0]
        if (not any(m['emulator_id'] == player_row['id'] for m in group)
                and player_cores.entry(first['system_folder'])):
            offer = {'system_id': system_id, 'emulator_id': player_row['id']}
            out.append(dict(
                offer,
                id=None,
                is_default=0,
                retroarch_core=None,
                extra_args=None,
                system_name=first['system_name'],
                system_folder=first['system_folder'],
                emulator_name=player_row['name'],
                resolves=_mapping_resolves(player_row, offer),
                bios=bios_status(player_row, offer),
                has_settings=False,
            ))
    return out


@bp.route('/api/system_emulators', methods=['GET'])
@admin_required
@handle_api_errors
def api_list_system_emulators():
    """Every mapping with its system and emulator names, whether it resolves
    and its BIOS status (PASS-59-91 §4.3, §4.4)."""
    emulators = {e['id']: e for e in query("SELECT * FROM emulators")}
    rows = query("""
        SELECT se.*, s.name AS system_name, s.folder AS system_folder
        FROM system_emulators se
        JOIN systems s ON s.id = se.system_id
        ORDER BY s.name, se.is_default DESC, se.id
    """)
    mappings = []
    for r in rows:
        emu = emulators.get(r['emulator_id'])
        mappings.append(dict(
            r,
            emulator_name=emu['name'] if emu else None,
            resolves=_mapping_resolves(emu, r),
            bios=bios_status(emu, r),
            has_settings=bool(settings_for(emu['binary_name'] if emu else '')),
        ))
    return success(mappings=_with_player_offers(mappings))


@bp.route('/api/system_emulators', methods=['POST'])
@admin_required
@handle_api_errors
def api_map_system_emulator():
    """Body: {system_id, emulator_id, is_default?, retroarch_core?, extra_args?}"""
    data = request.get_json() or {}
    try:
        system_id = int(data.get('system_id'))
        emulator_id = int(data.get('emulator_id'))
    except (TypeError, ValueError):
        return error(_('system_id and emulator_id required'), 400)
    if not (query("SELECT 1 FROM systems WHERE id = ?", (system_id,), one=True)
            and query("SELECT 1 FROM emulators WHERE id = ?", (emulator_id,), one=True)):
        return error(_('No such system or emulator.'), 404)

    is_default = int(bool(data.get('is_default')))
    # A re-save changes only the fields sent; one left out keeps its value.
    sent = [int(key in data) for key in ('is_default', 'retroarch_core', 'extra_args')]
    # One transaction: a save that fails keeps the old default (PASS-59-280).
    conn = get_request_db()
    with conn:
        if is_default:
            conn.execute("UPDATE system_emulators SET is_default = 0 WHERE system_id = ?",
                         (system_id,))
        new_id = conn.execute("""
        INSERT INTO system_emulators
        (system_id, emulator_id, is_default, retroarch_core, extra_args)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(system_id, emulator_id) DO UPDATE SET
          is_default = CASE WHEN ? THEN excluded.is_default ELSE is_default END,
          retroarch_core = CASE WHEN ? THEN excluded.retroarch_core ELSE retroarch_core END,
          extra_args = CASE WHEN ? THEN excluded.extra_args ELSE extra_args END
        RETURNING id
    """, (system_id, emulator_id, is_default,
          data.get('retroarch_core'), data.get('extra_args'), *sent)).fetchone()[0]
    # RETURNING, not lastrowid: when the mapping already exists the row is
    # updated, and lastrowid still holds some earlier insert's id.
    return success(id=new_id), 201


@bp.route('/api/system_emulators/<int:mapping_id>', methods=['DELETE'])
@admin_required
@handle_api_errors
def api_delete_system_emulator(mapping_id):
    execute("DELETE FROM system_emulators WHERE id = ?", (mapping_id,))
    return success()


# -----------------------------------------------------------------------------
# Per-game settings for DuckStation, PCSX2 and RPCS3 (PASS-59-91 §4.6)
# -----------------------------------------------------------------------------

def _put_choices(emulator_id, scope, scope_id, *, allow_flags):
    """Apply a body of {setting: value | null}; an error response or None."""
    from services import standalone_settings
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not data:
        return error(_('Send at least one setting.'), 400)
    table = standalone_settings.table_for(emulator_id, scope, scope_id)
    for setting, value in data.items():
        spec = table.get(setting)
        if not spec:
            return error(_('RetroDB does not manage that setting for this emulator.'), 400)
        if 'flag' in spec and not allow_flags:
            return error(_('Fullscreen is set per system, in Settings > Emulators.'), 400)
        if value is not None and value not in standalone_settings.choice_keys(spec):
            return error(_('That value is not one of the choices.'), 400)
    for setting, value in data.items():
        standalone_settings.set_choice(emulator_id, scope, scope_id, setting, value)
    return None


@bp.route('/api/games/<int:game_id>/emulator-settings', methods=['GET'])
@permission_required('view')
@handle_api_errors
def api_game_emulator_settings(game_id):
    from services import standalone_settings
    view = standalone_settings.game_view(game_id)
    if view is None:
        return error(_('Game not found'), 404)
    return success(view)


@bp.route('/api/games/<int:game_id>/emulator-settings', methods=['PUT'])
@permission_required('edit')
@handle_api_errors
def api_put_game_emulator_settings(game_id):
    """Body {setting: value | null}; null removes the game's choice. A flag
    setting is an argv input, admin-only per system (PASS-59-64 §3.14)."""
    from services import standalone_settings
    view = standalone_settings.game_view(game_id)
    if view is None:
        return error(_('Game not found'), 404)
    if not view['emulator'] or not view['settings']:
        return error(_('RetroDB manages per-game settings for DuckStation, PCSX2 and RPCS3 only.'), 400)
    problem = _put_choices(view['emulator']['id'], 'game', game_id, allow_flags=False)
    return problem or success(standalone_settings.game_view(game_id))


@bp.route('/api/systems/<int:system_id>/emulator-settings/<int:emulator_id>', methods=['GET'])
@permission_required('manage_settings')
@handle_api_errors
def api_system_emulator_settings(system_id, emulator_id):
    from services import standalone_settings
    view = standalone_settings.system_view(system_id, emulator_id)
    if view is None:
        return error(_('Emulator not found'), 404)
    return success(view)


@bp.route('/api/systems/<int:system_id>/emulator-settings/<int:emulator_id>', methods=['PUT'])
@permission_required('manage_settings')
@handle_api_errors
def api_put_system_emulator_settings(system_id, emulator_id):
    from services import standalone_settings
    if standalone_settings.system_view(system_id, emulator_id) is None:
        return error(_('Emulator not found'), 404)
    problem = _put_choices(emulator_id, 'system', system_id, allow_flags=True)
    return problem or success(standalone_settings.system_view(system_id, emulator_id))
