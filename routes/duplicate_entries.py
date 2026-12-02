# =============================================================================
# RETRODB - Duplicate Entries Blueprint (PASS-59-354)
# =============================================================================
# ROM Tools > Duplicate Entries: games listed twice on one system, merged into
# one or marked "not duplicates". The rules live in services/duplicate_entries.py.
# =============================================================================

from flask import Blueprint, render_template, request
from flask_babel import gettext as _

from services.auth import editor_required
from services.database import query
from services.api_helpers import handle_api_errors, success, error
from services import duplicate_entries

bp = Blueprint('duplicate_entries', __name__)


def _merge_error(exc):
    messages = {
        'too_few': (_('Pick at least two games.'), 400),
        'not_found': (_('One of those games no longer exists.'), 404),
        'systems': (_('Duplicates must be on the same system.'), 400),
        'two_files': (_('Both games have their own ROM file. Use the Duplicate Finder for copies of a file.'), 400),
    }
    message, code = messages.get(exc.reason, (_('Those games cannot be merged.'), 400))
    return error(message, code)


@bp.route('/tools/duplicate-entries')
@editor_required
def duplicate_entries_page():
    """Review page: games listed twice, to merge or keep apart."""
    systems = query("""
        SELECT s.id, s.name FROM systems s
        WHERE EXISTS (SELECT 1 FROM games g WHERE g.system_id = s.id)
        ORDER BY s.name COLLATE NOCASE
    """)
    return render_template('duplicate_entries.html', systems=systems)


@bp.route('/api/duplicate-entries')
@editor_required
@handle_api_errors
def api_duplicate_entries():
    system_id = request.args.get('system_id', type=int)
    return success(groups=duplicate_entries.find_groups(system_id))


@bp.route('/api/duplicate-entries/merge', methods=['POST'])
@editor_required
@handle_api_errors
def api_duplicate_entries_merge():
    data = request.get_json(silent=True) or {}
    remove = data.get('remove_ids')
    if not isinstance(remove, list):
        remove = []
    try:
        merged = duplicate_entries.merge(data.get('keep_id'), remove)
    except duplicate_entries.MergeError as exc:
        return _merge_error(exc)
    return success(merged=merged)


@bp.route('/api/duplicate-entries/reject', methods=['POST'])
@editor_required
@handle_api_errors
def api_duplicate_entries_reject():
    data = request.get_json(silent=True) or {}
    ids = data.get('game_ids')
    try:
        duplicate_entries.reject(ids if isinstance(ids, list) else [])
    except duplicate_entries.MergeError as exc:
        return _merge_error(exc)
    return success()
