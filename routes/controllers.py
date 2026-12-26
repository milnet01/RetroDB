# =============================================================================
# RETRODB - Controllers Blueprint
# =============================================================================
# Handles controller management - CRUD operations and system assignments.
# =============================================================================

from flask import Blueprint, request, render_template
from flask_babel import gettext as _
import logging

from services.database import query, execute, get_db, get_db_with_context
from services.auth import login_required, editor_required, permission_required
from services.api_helpers import handle_api_errors, success, error


def _parse_release_year(value):
    """(ok, year): `value` as a whole-number year, or None when absent.

    Anything else (text, a fraction, a list, true) is refused, because the
    year is later drawn into the page (PASS-59-364).
    """
    if value is None or value == '':
        return True, None
    if isinstance(value, bool):
        return False, None
    if isinstance(value, int):
        return True, value
    if isinstance(value, str) and value.strip().isdigit():
        return True, int(value.strip())
    return False, None

def _parse_system_ids(values):
    """The listed system ids as a set, blanks skipped; None when `values` is
    not a list or an entry is not the id of a system."""
    if not isinstance(values, list):
        return None
    ids = set()
    for value in values:
        if value is None or value == '':
            continue
        if isinstance(value, bool) or not str(value).isdecimal():
            return None
        ids.add(int(value))
    known = {row['id'] for row in query("SELECT id FROM systems")}
    return ids if ids <= known else None


logger = logging.getLogger(__name__)

bp = Blueprint('controllers', __name__)

# =============================================================================
# CONTROLLERS PAGE
# =============================================================================

@bp.route('/controllers')
@permission_required('edit')
def controllers_page():
    """Controller library and per-system defaults; linked from Settings > Customization."""
    return render_template('controllers.html')


# =============================================================================
# CONTROLLERS API
# =============================================================================

@bp.route('/api/controllers')
@login_required
@handle_api_errors
def api_get_all_controllers():
    """Get all controllers from the global library, sorted alphabetically"""
    # Get all controllers
    controllers = query("""
        SELECT c.id, c.name, c.manufacturer, c.release_year, c.description,
               c.button_layout, c.image, c.sort_order, c.kind,
               c.catalog_id IS NOT NULL AND c.edited = 1 AS edited
        FROM controllers c
        ORDER BY c.manufacturer COLLATE NOCASE, c.name COLLATE NOCASE
    """)

    # Every controller's systems in one query, not one query per controller.
    systems_by_controller = {}
    for row in query("""
        SELECT sc.controller_id, s.id, s.name
        FROM systems s
        JOIN system_controllers sc ON s.id = sc.system_id
        ORDER BY s.name COLLATE NOCASE
    """):
        systems_by_controller.setdefault(row['controller_id'], []).append(row)

    result = []
    for c in controllers:
        ctrl = dict(c)
        systems = systems_by_controller.get(ctrl['id'], [])

        ctrl['system_ids'] = [s['id'] for s in systems]
        ctrl['system_names'] = [s['name'] for s in systems]
        ctrl['system_name'] = ', '.join(ctrl['system_names']) if ctrl['system_names'] else None

        result.append(ctrl)

    return success(controllers=result)


@bp.route('/api/controllers/by-system/<int:system_id>')
@login_required
@handle_api_errors
def api_get_controllers_for_system(system_id):
    """Get controllers compatible with a specific system"""
    # First check if there are system-specific controller mappings
    controllers = query("""
        SELECT c.id, c.name, c.manufacturer, c.release_year, c.description,
               c.button_layout, c.image, c.sort_order
        FROM controllers c
        JOIN system_controllers sc ON c.id = sc.controller_id
        WHERE sc.system_id = ?
        ORDER BY c.manufacturer COLLATE NOCASE, c.name COLLATE NOCASE
    """, (system_id,))

    # If no specific mappings, return all controllers
    if not controllers:
        controllers = query("""
            SELECT id, name, manufacturer, release_year, description,
                   button_layout, image, sort_order
            FROM controllers
            ORDER BY manufacturer COLLATE NOCASE, name COLLATE NOCASE
        """)

    return success(controllers=[dict(c) for c in controllers])


@bp.route('/api/controllers', methods=['POST'])
@editor_required
@handle_api_errors
def api_add_controller():
    """Add a new controller to the global library"""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error(_('Request body must be a JSON object'), 400)
    name = str(data.get('name') or '').strip()
    # Support both single system_id and multiple system_ids
    system_ids = data.get('system_ids', [])
    if not system_ids and data.get('system_id'):
        system_ids = [data.get('system_id')]
    manufacturer = str(data.get('manufacturer') or '').strip() or 'Other'
    year_ok, release_year = _parse_release_year(data.get('release_year'))
    description = str(data.get('description') or '').strip()
    button_layout = str(data.get('button_layout') or '').strip()

    if not name:
        return error(_('Controller name is required'), 400)
    if not year_ok:
        return error(_('Release year must be a whole number'), 400)

    # Check for duplicates
    existing = query("SELECT id FROM controllers WHERE name = ?", (name,), one=True)
    if existing:
        return error(_('Controller "%(name)s" already exists') % {'name': name}, 400)

    # Get max sort order
    result = query("SELECT MAX(sort_order) as max_order FROM controllers", one=True)
    sort_order = (result['max_order'] or 0) + 1

    # Insert controller (without system_id - we use junction table now)
    controller_id = execute("""
        INSERT INTO controllers (name, manufacturer, release_year, description, button_layout, sort_order)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (name, manufacturer, release_year, description, button_layout, sort_order))

    # Add system associations to junction table
    for sys_id in system_ids:
        if sys_id:
            try:
                execute("""
                    INSERT OR IGNORE INTO system_controllers (system_id, controller_id)
                    VALUES (?, ?)
                """, (int(sys_id), controller_id))
            except Exception as e:
                logger.warning(f"Could not add system {sys_id} to controller {controller_id}: {e}")

    return success(message=f'Added controller "{name}"', id=controller_id)


@bp.route('/api/controllers/<int:controller_id>', methods=['DELETE'])
@editor_required
@handle_api_errors
def api_delete_controller(controller_id):
    """Delete a controller"""
    with get_db_with_context() as conn:
        # Clear any default_controller_id references first
        conn.execute("UPDATE systems SET default_controller_id = NULL "
                     "WHERE default_controller_id = ?", (controller_id,))
        # Remove from junction table
        conn.execute("DELETE FROM system_controllers WHERE controller_id = ?", (controller_id,))
        # A shipped one stays deleted: the startup fill skips its key (PASS-59-350)
        conn.execute("""INSERT OR IGNORE INTO controllers_removed (catalog_id)
                        SELECT catalog_id FROM controllers
                        WHERE id = ? AND catalog_id IS NOT NULL""",
                     (controller_id,))
        # Delete the controller
        conn.execute("DELETE FROM controllers WHERE id = ?", (controller_id,))
    return success()


@bp.route('/api/controllers/<int:controller_id>', methods=['PUT'])
@editor_required
@handle_api_errors
def api_update_controller(controller_id):
    """Update an existing controller"""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error(_('Request body must be a JSON object'), 400)
    name = str(data.get('name') or '').strip()
    # Support both single system_id and multiple system_ids
    system_ids = data.get('system_ids', [])
    if not system_ids and data.get('system_id'):
        system_ids = [data.get('system_id')]
    manufacturer = str(data.get('manufacturer') or '').strip() or 'Other'
    year_ok, release_year = _parse_release_year(data.get('release_year'))
    description = str(data.get('description') or '').strip()
    button_layout = str(data.get('button_layout') or '').strip()

    if not name:
        return error(_('Controller name is required'), 400)
    if not year_ok:
        return error(_('Release year must be a whole number'), 400)

    # Check controller exists
    existing = query("SELECT id FROM controllers WHERE id = ?", (controller_id,), one=True)
    if not existing:
        return error(_('Controller not found'), 404)

    # Check for name conflicts with other controllers
    duplicate = query("SELECT id FROM controllers WHERE name = ? AND id != ?", (name, controller_id), one=True)
    if duplicate:
        return error(_('Another controller named "%(name)s" already exists') % {'name': name}, 400)

    system_ids = _parse_system_ids(system_ids)
    if system_ids is None:
        return error(_('System not found'), 404)

    # One transaction. A link that stays is left alone, so it keeps is_default.
    conn = get_db()
    try:
        with conn:
            # Without system_id - the junction table holds the systems
            conn.execute("""
                UPDATE controllers
                SET name = ?, manufacturer = ?, release_year = ?, description = ?, button_layout = ?,
                    edited = 1
                WHERE id = ?
            """, (name, manufacturer, release_year, description, button_layout, controller_id))
            linked = {row[0] for row in conn.execute(
                "SELECT system_id FROM system_controllers WHERE controller_id = ?",
                (controller_id,))}
            conn.executemany(
                "DELETE FROM system_controllers WHERE controller_id = ? AND system_id = ?",
                [(controller_id, sys_id) for sys_id in linked - system_ids])
            conn.executemany(
                "INSERT OR IGNORE INTO system_controllers (system_id, controller_id) VALUES (?, ?)",
                [(sys_id, controller_id) for sys_id in system_ids - linked])
    finally:
        conn.close()

    return success(message=f'Updated controller "{name}"')


@bp.route('/api/controllers/<int:controller_id>', methods=['GET'])
@login_required
@handle_api_errors
def api_get_controller(controller_id):
    """Get a single controller by ID"""
    controller = query("""
        SELECT c.id, c.name, c.manufacturer, c.release_year, c.description,
               c.button_layout, c.image, c.sort_order
        FROM controllers c
        WHERE c.id = ?
    """, (controller_id,), one=True)

    if not controller:
        return error(_('Controller not found'), 404)

    ctrl = dict(controller)

    # Get systems from junction table
    systems = query("""
        SELECT s.id, s.name
        FROM systems s
        JOIN system_controllers sc ON s.id = sc.system_id
        WHERE sc.controller_id = ?
        ORDER BY s.name COLLATE NOCASE
    """, (controller_id,))

    ctrl['system_ids'] = [s['id'] for s in systems]
    ctrl['system_names'] = [s['name'] for s in systems]
    ctrl['system_name'] = ', '.join(ctrl['system_names']) if ctrl['system_names'] else None

    return success(controller=ctrl)


@bp.route('/api/systems/<int:system_id>/controllers')
@login_required
@handle_api_errors
def api_get_system_controllers(system_id):
    """Get controllers available for a system (associated + universal) and its default controllers"""
    # Get controllers that are either:
    # 1. Associated with this specific system via junction table
    # 2. Universal (not associated with any system)
    controllers = query("""
        SELECT DISTINCT c.id, c.name, c.manufacturer, c.release_year,
               CASE WHEN sc.controller_id IS NOT NULL THEN 1 ELSE 0 END as is_system_specific
        FROM controllers c
        LEFT JOIN system_controllers sc ON c.id = sc.controller_id AND sc.system_id = ?
        WHERE sc.controller_id IS NOT NULL
           OR c.id NOT IN (SELECT DISTINCT controller_id FROM system_controllers)
        ORDER BY c.manufacturer COLLATE NOCASE, c.name COLLATE NOCASE
    """, (system_id,))

    # Get the system's default controllers (can be multiple)
    default_controllers = query("""
        SELECT c.id, c.name, c.manufacturer
        FROM controllers c
        JOIN system_controllers sc ON c.id = sc.controller_id
        WHERE sc.system_id = ? AND sc.is_default = 1
        ORDER BY c.name COLLATE NOCASE
    """, (system_id,))

    # Auto-assign stores its choice only in systems.default_controller_id, so
    # that is the default when no link is marked is_default.
    legacy_default = query("SELECT default_controller_id FROM systems WHERE id = ?", (system_id,), one=True)

    default_list = [{'id': c['id'], 'name': c['name'], 'manufacturer': c['manufacturer']} for c in default_controllers]

    if not default_list and legacy_default and legacy_default['default_controller_id']:
        ctrl = query("SELECT id, name, manufacturer FROM controllers WHERE id = ?",
                    (legacy_default['default_controller_id'],), one=True)
        if ctrl:
            default_list = [{'id': ctrl['id'], 'name': ctrl['name'], 'manufacturer': ctrl['manufacturer']}]

    return success(
        controllers=[dict(c) for c in controllers],
        default_controllers=default_list,
        # For backwards compatibility
        default_controller=default_list[0] if default_list else None,
    )


def _set_default_controllers(system_id, controller_ids):
    """Replace a system's default controllers with `controller_ids`.

    Blank ids are skipped, so none at all clears the defaults. Returns an
    error response when the system or a controller is unknown, having
    changed nothing, else None.
    """
    if not query("SELECT id FROM systems WHERE id = ?", (system_id,), one=True):
        return error(_('System not found'), 404)

    controller_ids = [cid for cid in controller_ids if cid]
    for controller_id in controller_ids:
        if not query("SELECT id FROM controllers WHERE id = ?", (controller_id,), one=True):
            return error(_('Controller not found'), 404)

    # One transaction: a failure never leaves the system with no default.
    with get_db_with_context() as conn:
        conn.execute("UPDATE system_controllers SET is_default = 0 WHERE system_id = ?",
                     (system_id,))
        # Auto-assign writes this column, so clear it too.
        conn.execute("UPDATE systems SET default_controller_id = NULL WHERE id = ?", (system_id,))

        for controller_id in controller_ids:
            existing = conn.execute("""
                SELECT id FROM system_controllers
                WHERE system_id = ? AND controller_id = ?
            """, (system_id, controller_id)).fetchone()

            if existing:
                conn.execute("""
                    UPDATE system_controllers SET is_default = 1
                    WHERE system_id = ? AND controller_id = ?
                """, (system_id, controller_id))
            else:
                conn.execute("""
                    INSERT INTO system_controllers (system_id, controller_id, is_default)
                    VALUES (?, ?, 1)
                """, (system_id, controller_id))
    return None


@bp.route('/api/systems/<int:system_id>/default-controllers', methods=['POST'])
@editor_required
@handle_api_errors
def api_set_system_default_controllers(system_id):
    """Set multiple default controllers for a system"""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error(_('Request body must be a JSON object'), 400)
    controller_ids = data.get('controller_ids') or []

    refused = _set_default_controllers(system_id, controller_ids)
    if refused:
        return refused

    return success(message=f'Set {len(controller_ids)} default controller(s)')


@bp.route('/api/systems/assign-default-controllers', methods=['POST'])
@editor_required
@handle_api_errors
def api_assign_default_controllers():
    """Give each system with no default controller one, matched by name.

    The whole folder name picks the controller names; the result is stored in
    systems.default_controller_id.
    """
    assigned = 0

    # Systems with no default controller in either place: one set by hand
    # lives in system_controllers.is_default.
    systems = query("""
        SELECT id, name, folder FROM systems s
        WHERE default_controller_id IS NULL
          AND NOT EXISTS (SELECT 1 FROM system_controllers sc
                          WHERE sc.system_id = s.id AND sc.is_default = 1)
    """)

    # Each known folder (lower case, no separators) and how the name of its
    # console's own pad begins, best first. A folder not listed gets none.
    controller_mappings = {
        # Nintendo
        'nes': ['NES Controller', 'Nintendo NES'],
        'snes': ['SNES Control Pad', 'SNES / Super Famicom Control Pad', 'SNES Controller', 'Nintendo SNES'],
        'snesna': ['SNES Control Pad', 'SNES / Super Famicom Control Pad', 'SNES Controller'],
        'n64': ['Nintendo 64 Controller', 'N64 Controller'],
        'n64dd': ['Nintendo 64 Controller', 'N64 Controller'],
        'gc': ['GameCube Controller'],
        'gamecube': ['GameCube Controller'],
        'wii': ['Wii Remote (', 'Wiimote'],
        'wiiu': ['Wii U GamePad'],
        'switch': ['Nintendo Switch Pro Controller', 'Joy-Con ('],
        'gb': ['Game Boy Built-In'],
        'gba': ['Game Boy Advance'],
        'gbc': ['Game Boy Color'],
        'nds': ['Nintendo DS Built-In'],
        '3ds': ['Nintendo 3DS'],
        'virtualboy': ['Virtual Boy Controller'],
        # Sega
        'genesis': ['3-Button Control Pad', 'Sega Genesis Controller'],
        'megadrive': ['3-Button Control Pad', 'Mega Drive Controller'],
        'megadrivejp': ['3-Button Control Pad', 'Mega Drive Controller'],
        'mastersystem': ['Sega Control Pad (3020', 'Sega Master System'],
        'sms': ['Sega Control Pad (3020', 'Sega Master System'],
        'saturn': ['Control Pad (HSS-0101', 'Sega Saturn Control'],
        'saturnjp': ['Control Pad (HSS-0101', 'Sega Saturn Control'],
        'dreamcast': ['Dreamcast Controller'],
        'dc': ['Dreamcast Controller'],
        'gamegear': ['Game Gear'],
        'segacd': ['3-Button Control Pad'],
        'sega32x': ['3-Button Control Pad'],
        'sega32xjp': ['3-Button Control Pad'],
        'sega32xna': ['3-Button Control Pad'],
        '32x': ['3-Button Control Pad'],
        # Sony
        'psx': ['DualShock (', 'PlayStation Controller'],
        'ps1': ['DualShock (', 'PlayStation Controller'],
        'ps2': ['DualShock 2'],
        'ps3': ['DualShock 3', 'Sixaxis'],
        'ps4': ['DualShock 4'],
        'ps5': ['DualSense Wireless Controller'],
        'psp': ['PlayStation Portable Built-In', 'PSP Built-In'],
        'psvita': ['PlayStation Vita Built-In', 'PS Vita Built-In'],
        # Atari
        'atari2600': ['Joystick (CX10', 'Atari Joystick'],
        'atari5200': ['Joystick (CX52', 'Atari 5200'],
        'atari7800': ['ProLine Joystick', 'Atari 7800'],
        'atarijaguar': ['Jaguar Controller', 'Atari Jaguar'],
        'atarijaguarcd': ['Jaguar Controller', 'Atari Jaguar'],
        'atarilynx': ['Atari Lynx Built-In'],
        # Other
        'turbografx16': ['PC Engine Pad', 'TurboGrafx-16'],
        'tg16': ['PC Engine Pad', 'TurboGrafx-16'],
        'tgcd': ['PC Engine Pad', 'TurboGrafx-16'],
        'pcengine': ['PC Engine Pad', 'TurboGrafx-16'],
        'pcenginecd': ['PC Engine Pad', 'TurboGrafx-16'],
        'neogeo': ['Neo Geo AES'],
        'neogeocd': ['Neo Geo CD Control Pad'],
        'neogeocdjp': ['Neo Geo CD Control Pad'],
        'neogeopocket': ['Neo Geo Pocket'],
        '3do': ['Panasonic 3DO Controller', '3DO Controller'],
        'colecovision': ['ColecoVision Hand Controller', 'Hand Controller (2400'],
        'intellivision': ['Intellivision Hand Controller'],
        'vectrex': ['Vectrex Controller'],
        'wonderswan': ['WonderSwan Built-In'],
        'msx': ['MSX Joystick'],
        'xbox': ['The Duke', 'Xbox Controller'],
        'xbox360': ['Xbox 360 Controller'],
        'xboxone': ['Xbox One Wireless Controller'],
    }

    for system in systems:
        folder_key = system['folder'].lower().replace('-', '').replace('_', '').replace(' ', '')

        matched_controller = None
        for name_start in controller_mappings.get(folder_key, []):
            ctrl = query("""
                SELECT id FROM controllers
                WHERE name LIKE ? AND kind = 'controller'
                ORDER BY id LIMIT 1
            """, (f'{name_start}%',), one=True)
            if ctrl:
                matched_controller = ctrl['id']
                break

        if matched_controller:
            execute("UPDATE systems SET default_controller_id = ? WHERE id = ?",
                   (matched_controller, system['id']))
            assigned += 1

    return success(assigned=assigned)
