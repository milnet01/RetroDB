# =============================================================================
# RETRODB - Game Media & Deletion Routes
# =============================================================================
# Delete game record, rename ROM file on disk, remove a single screenshot;
# report the background image upscaling still to do.
# =============================================================================

import logging
import os

from flask import Blueprint, abort, request, send_file
from flask_babel import gettext as _

import config
from services.analytics import invalidate_analytics_cache
from services.api_helpers import handle_api_errors, success, error
from services import upscale_queue
from services.auth import editor_required, login_required
from services.database import query, execute, get_db_with_context
from services.game_cleanup import after_removal, delete_games_detached
from services.disc_files import sheets_naming
from services.game_utils import is_arcade_set
from services.rom_rename import RenameRefused, rename_game_file
from services.rom_scanner import rom_type_problem
from services.security import safe_filename, safe_path
import settings_manager
from scraper.image_dedup import remember_removed
from services.media_cleanup import delete_unshared_media

logger = logging.getLogger(__name__)

bp = Blueprint('games_media', __name__)


@bp.route('/api/delete-game/<int:game_id>', methods=['DELETE', 'POST'])
@editor_required
@handle_api_errors
def api_delete_game(game_id):
    """Delete a game from the database, and the media only it named."""
    game = query("SELECT * FROM games WHERE id = ?", (game_id,), one=True)
    if not game:
        return error(_('Game not found'), 404)

    with get_db_with_context() as conn:
        delete_games_detached(conn, [game_id])
    invalidate_analytics_cache()
    # Logs a file it cannot delete: the game is gone either way.
    after_removal([game])

    # Pass 34.7: structured so grep and external log shippers can parse
    # mutation history consistently. user_id may be None in legacy paths
    # but editor_required guarantees g.user for this route today.
    from flask import g as _flask_g
    user_id = getattr(_flask_g, 'user', None) and _flask_g.user.get('id')
    logger.info(
        "game_delete game_id=%s title=%r user_id=%s",
        game_id, game['title'], user_id,
    )

    return success(
        message=f"Game '{game['title']}' deleted from database",
        game_id=game_id,
    )


@bp.route('/api/rename-rom/<int:game_id>', methods=['POST'])
@editor_required
@handle_api_errors
def api_rename_rom(game_id):
    """Rename a ROM file on disk and update the database."""
    data = request.get_json(silent=True) or {}
    new_filename = data.get('new_filename', '').strip()

    if not new_filename:
        return error(_('No filename provided'), 400)

    # Pass 32.5: the previous guard only rejected invalid chars + `..` in
    # the user-supplied filename. safe_filename already covers both (plus
    # path separators), and safe_filename failure is the single canonical
    # reject path.
    if safe_filename(new_filename) is None:
        return error(_('Invalid filename'), 422, field='new_filename')

    game = query("""SELECT g.id, g.title, g.rom_path, s.folder AS system FROM games g
                     LEFT JOIN systems s ON g.system_id = s.id WHERE g.id = ?""",
                 (game_id,), one=True)
    if not game:
        return error(_('Game not found'), 404)
    if is_arcade_set(game['system']):
        return error(_('MAME finds a game by its file name, so this file cannot be renamed.'), 400)

    old_path = game['rom_path']

    if not os.path.exists(old_path):
        logger.warning("rename_rom: file missing on disk game_id=%s path=%s", game_id, old_path)
        return error(_('ROM file not found on disk'), 404)

    # PASS-59-237 — a sheet finds its tracks by name.
    if sheets_naming(old_path):
        return error(_('A .cue or .gdi file names this track, so renaming it would break that disc. Rename the .cue or .gdi file instead.'), 400)

    directory = os.path.dirname(old_path)
    new_path = os.path.join(directory, new_filename)

    # Pass 32.5: jail the derived destination inside the configured ROM
    # root. DB rom_path values are trusted by default, but a legacy import
    # (or a pre-Pass-32.1 admin setting) could leave a row whose rom_path
    # points outside ROM_PATH — without this check, rename-rom would then
    # become an arbitrary rename primitive anywhere on disk.
    # Pass 59.48: read the live setting. config.ROM_PATH is always "", so the
    # jail keyed on it never ran. No configured root means nothing to jail
    # against, so the rename is refused.
    rom_root = settings_manager.get_effective_path('rom_path', '')
    if safe_path(os.path.dirname(new_path), rom_root) is None:
        return error(_('Destination is outside the configured ROM root'), 400)
    # PASS-59-95 — the new name must keep a ROM type the system lists.
    problem = rom_type_problem(new_path, rom_root)
    if problem:
        return error(_('Cannot rename: %(reason)s') % {'reason': problem}, 400)

    # samefile, not !=: on a case-insensitive filesystem (Windows,
    # macOS) a case-only rename finds its own source "existing".
    if os.path.exists(new_path) and not os.path.samefile(new_path, old_path):
        return error(_('A file with that name already exists'), 400)

    if old_path.lower().endswith('.m3u') and not new_path.lower().endswith('.m3u'):
        return error(_('M3U files must keep the .m3u extension'), 400)

    try:
        rename_game_file(game_id, old_path, new_path)
    except RenameRefused as e:
        return error(e.message, e.status)

    return success(
        new_path=new_path,
        new_filename=new_filename,
        message='ROM file renamed successfully',
    )


@bp.route('/api/delete-screenshot/<int:game_id>', methods=['POST'])
@editor_required
@handle_api_errors
def api_delete_screenshot(game_id):
    """Delete a screenshot from a game."""
    data = request.get_json(silent=True) or {}
    screenshot_to_delete = data.get('screenshot')

    if not screenshot_to_delete:
        return error(_('No screenshot specified'), code=400)

    if not safe_filename(screenshot_to_delete):
        return error(_('Invalid screenshot filename'), 400)

    # Written only over the list that was read, so a scrape or another delete
    # in between is not undone; then the list is read again.
    while True:
        game = query("SELECT screenshots FROM games WHERE id = ?", (game_id,), one=True)
        if not game:
            return error(_('Game not found'), 404)

        current = game['screenshots'] or ''
        screenshots = [s.strip() for s in current.split(',') if s.strip()]

        if screenshot_to_delete not in screenshots:
            return error(_('Screenshot not found'), code=404)

        screenshots.remove(screenshot_to_delete)
        with get_db_with_context() as conn:
            written = conn.execute(
                "UPDATE games SET screenshots = NULLIF(?, '') WHERE id = ? AND screenshots IS ?",
                (','.join(screenshots), game_id, game['screenshots'])).rowcount
        if written:
            break
    upscale_queue.forget_cleared()

    screenshot_path = os.path.join(config.IMAGE_PATH, 'screenshots', screenshot_to_delete)
    if os.path.exists(screenshot_path):
        # PASS-59-222 — no later scrape brings this picture back.
        remember_removed(game_id, screenshot_path)
        # PASS-59-370 — a file another game or a wishlist item names stays.
        if delete_unshared_media({'screenshots': screenshot_to_delete}, box_faces=False):
            logger.info(f"Deleted screenshot file: {screenshot_to_delete}")

    return success(
        remaining=len(screenshots),
        screenshots=screenshots,
    )


@bp.route('/api/box-scans/<name>/thumb')
@login_required
def api_box_scan_thumb(name):
    """A small copy of one stored box scan, for the open box's strip
    (PASS-59-399); made on the first ask."""
    from services import box_scans
    path = box_scans.thumb_of(name)
    if path is None:
        abort(404)
    # Short: a scan cut out again gets a new copy under the same address.
    return send_file(path, mimetype='image/webp', max_age=300)


@bp.route('/api/games/<int:game_id>/box-scans/<kind>', methods=['POST', 'DELETE'])
@editor_required
@handle_api_errors
def api_own_box_scan(game_id, kind):
    """Add, replace or remove the editor's own picture of what is inside the
    game's box (PASS-59-341)."""
    from services import box_scans
    from services.game_media_service import MAX_IMAGE_SIZE
    raw = None
    if request.method == 'POST':
        upload = request.files.get('file')
        raw = upload.read(MAX_IMAGE_SIZE + 1) if upload else b''
        if len(raw) > MAX_IMAGE_SIZE:
            return error(_('A picture is larger than 10 MB.'), 400)
    try:
        value = box_scans.set_own(game_id, kind, raw)
    except box_scans.OwnScanError as e:
        if e.code == 'bad_image':
            return error(_('A picture is not a readable image.'), 400)
        return error(_('Game not found'), 404)
    return success({'box_scans': box_scans.scans_for({'box_scans': value}),
                    'own_kinds': box_scans.own_kinds_of(value)})


@bp.route('/api/upscale-queue/status', methods=['GET'])
@login_required
@handle_api_errors
def api_upscale_queue_status():
    """PASS-59-153 — games still waiting for background upscaling, and
    whether `game_id` is one of them."""
    pending, game_pending = upscale_queue.pending_status(request.args.get('game_id', type=int))
    return success(pending=pending, game_pending=game_pending)


# PASS-59-142 — a Slipcase box file's faces for one game.
def _box_import_message(code, detail):
    """The editor-facing message for a BoxImportError code."""
    messages = {
        'no_box_file': _('Pick the .box.json file Slipcase saved, together with its pictures.'),
        'two_box_files': _('Pick only one .box.json file at a time.'),
        'bad_json': _('The .box.json file could not be read.'),
        'bad_box_file': _('This is not a Slipcase box file RetroDB can read.'),
        'bad_face_name': _('The box file names a picture RetroDB will not open.'),
        'missing_face': _('Some pictures the box file needs were not picked: %(names)s',
                          names=detail),
        'face_too_large': _('A picture is larger than 10 MB.'),
        'bad_image': _('A picture is not a readable image.'),
        'not_found': _('Game not found'),
        'exists': _('This game already has 3D box faces.'),
        'write_failed': _('The faces could not be saved. Check the disk has space.'),
    }
    return messages.get(code, _('The box file could not be imported.'))


@bp.route('/api/games/<int:game_id>/box-faces', methods=['POST'])
@editor_required
@handle_api_errors
def api_import_box_faces(game_id):
    """Import a Slipcase box file and its pictures onto the game."""
    from services.box_faces import BoxImportError, import_box_file
    uploads = {os.path.basename(f.filename): f
               for f in request.files.getlist('files') if f and f.filename}
    replace = request.form.get('replace') == '1'
    try:
        record = import_box_file(game_id, uploads, replace=replace)
    except BoxImportError as e:
        code = {'exists': 409, 'not_found': 404}.get(e.code, 400)
        return error(_box_import_message(e.code, e.detail), code=code, reason=e.code)
    return success({'box_faces': record})


@bp.route('/api/games/<int:game_id>/box-faces', methods=['DELETE'])
@editor_required
@handle_api_errors
def api_remove_box_faces(game_id):
    """Remove the game's 3D box faces."""
    from services.box_faces import BoxImportError, remove_box_faces
    try:
        removed = remove_box_faces(game_id)
    except BoxImportError:
        return error(_('Game not found'), code=404, reason='not_found')
    return success({'removed': removed})
