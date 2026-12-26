# =============================================================================
# RETRODB - HowLongToBeat (HLTB) API Routes
# =============================================================================
# Thin HTTP wrappers over services.hltb_service. Lookup / save / clear /
# generic search, plus the bulk-lookup review queue and job orchestration.
# =============================================================================

from scraper.service_limits import IGDB, RAWG
from services.service_stop_text import stop_sentences
from flask import Blueprint, render_template
from flask_babel import gettext as _

from services.auth import login_required, admin_required, editor_required, permission_required
from services.api_helpers import handle_api_errors, json_body, success, error, job_reply
from services.hltb_service import (
    lookup_service, pending_queue, bulk_orchestrator,
    HLTBError,
)

bp = Blueprint('games_hltb', __name__)


# `edit`, not `login_required`: lookup writes playtime_estimate whenever
# `preview` is falsy, and `preview` defaults to False -- so this is a write
# path, not a read one. save/clear likewise: clear() NULLs four curated
# columns. At @login_required the read-only `viewer` role reached all three.
@bp.route('/api/hltb-lookup/<int:game_id>', methods=['POST'])
@permission_required('edit')
@handle_api_errors
def api_hltb_lookup(game_id):
    """Look up playtime from HLTB for a game."""
    data = json_body()
    try:
        result = lookup_service.lookup(
            game_id,
            search_title=data.get('search_title'),
            preview=bool(data.get('preview', False)),
        )
    except HLTBError as e:
        return error(e.message, e.status_code)
    return success(**result)


@bp.route('/api/hltb-save/<int:game_id>', methods=['POST'])
@permission_required('edit')
@handle_api_errors
def api_hltb_save(game_id):
    """Save HLTB playtime data to the database."""
    try:
        lookup_service.save_result(game_id, json_body())
    except HLTBError as e:
        return error(e.message, e.status_code)
    return success()


@bp.route('/api/hltb-clear/<int:game_id>', methods=['POST'])
@permission_required('edit')
@handle_api_errors
def api_hltb_clear(game_id):
    """Clear HLTB playtime data from the database."""
    lookup_service.clear(game_id)
    return success()


@bp.route('/api/hltb/search', methods=['POST'])
@permission_required('scrape')
@handle_api_errors
def api_hltb_search():
    """Generic HLTB search by title (game detail, PSN trophies, achievements)."""
    data = json_body()
    try:
        result = lookup_service.search(
            data.get('query', ''),
            data.get('system_folder', ''),
            year=data.get('year'),
            alternate_titles=data.get('alternate_titles'),
            game_id=data.get('game_id'),
        )
    except HLTBError as e:
        return error(e.message, e.status_code)
    return success(result=result)


# =============================================================================
# BULK HLTB LOOKUP JOB + REVIEW QUEUE
# =============================================================================

@bp.route('/hltb/review')
@editor_required
def hltb_review_page():
    """Render the HLTB pending-matches review page."""
    return render_template('hltb_review.html')


@bp.route('/api/hltb/bulk/start', methods=['POST'])
@admin_required
@handle_api_errors
def api_hltb_bulk_start():
    """Kick off a bulk HLTB lookup across the library."""
    data = json_body()
    # The job class already returns a canonical {'success': ..., ...} dict;
    # job_reply passes it through and answers 409 on a refusal.
    try:
        threshold = int(data.get('confidence_threshold', 95))
    except (TypeError, ValueError, OverflowError):
        return error(_('Invalid value'), 422, field='confidence_threshold')
    return job_reply(bulk_orchestrator.start(
        only_missing=bool(data.get('only_missing', True)),
        confidence_threshold=threshold,
    ))


@bp.route('/api/hltb/bulk/status', methods=['GET'])
@login_required
@handle_api_errors
def api_hltb_bulk_status():
    """Poll bulk HLTB lookup job status."""
    return success(service_stops=stop_sentences([IGDB, RAWG]), **bulk_orchestrator.status())


@bp.route('/api/hltb/bulk/cancel', methods=['POST'])
@admin_required
@handle_api_errors
def api_hltb_bulk_cancel():
    """Cancel the running bulk HLTB lookup."""
    return job_reply(bulk_orchestrator.cancel())


@bp.route('/api/hltb/stored-check/preview', methods=['GET'])
@editor_required
@handle_api_errors
def api_hltb_stored_check_preview():
    """How many saved matches look wrong. Changes nothing."""
    return success(count=pending_queue.count_stored_suspects())


@bp.route('/api/hltb/stored-check/queue', methods=['POST'])
@editor_required
@handle_api_errors
def api_hltb_stored_check_queue():
    """Send saved matches that look wrong to the review queue."""
    return success(queued=pending_queue.queue_stored_suspects())


@bp.route('/api/hltb/pending', methods=['GET'])
@login_required
@handle_api_errors
def api_hltb_pending_list():
    """Return all queued HLTB matches awaiting review."""
    return success(items=pending_queue.list())


@bp.route('/api/hltb/pending/<int:pending_id>/approve', methods=['POST'])
@editor_required
@handle_api_errors
def api_hltb_pending_approve(pending_id):
    """Approve a single pending match — write it to the game row. A `choice`
    in the body (a lookup result the person picked) is saved instead."""
    data = json_body()
    choice = data.get('choice')
    try:
        pending_queue.approve(pending_id, choice if isinstance(choice, dict) else None)
    except HLTBError as e:
        return error(e.message, e.status_code)
    return success()


@bp.route('/api/hltb/pending/<int:pending_id>/reject', methods=['POST'])
@editor_required
@handle_api_errors
def api_hltb_pending_reject(pending_id):
    """Reject a single pending match — drop it from the queue."""
    pending_queue.reject(pending_id)
    return success()


@bp.route('/api/hltb/pending/approve-all', methods=['POST'])
@editor_required
@handle_api_errors
def api_hltb_pending_approve_all():
    """Approve every pending match matching the current filter."""
    data = json_body()
    try:
        applied = pending_queue.approve_all(data.get('filter'))
    except HLTBError as e:
        return error(e.message, e.status_code)
    return success(applied=applied)


@bp.route('/api/hltb/pending/reject-all', methods=['POST'])
@editor_required
@handle_api_errors
def api_hltb_pending_reject_all():
    """Drop every pending match matching the current filter."""
    data = json_body()
    try:
        rejected = pending_queue.reject_all(data.get('filter'))
    except HLTBError as e:
        return error(e.message, e.status_code)
    return success(rejected=rejected)
