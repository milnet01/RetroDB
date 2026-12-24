# =============================================================================
# RETRODB - Bulk Scrape Blueprint
# =============================================================================
# Handles bulk scraping operations and background job management.
# =============================================================================

from flask import Blueprint
from flask_babel import gettext as _
from scraper.service_limits import AI_SOURCES, SCRAPE_SOURCES
from services.service_stop_text import stop_sentences
import logging

from services.jobs import bulk_scrape_job
from services.jobs.bulk_scrape import VALID_SCRAPE_MODES
from services.auth import login_required, editor_required
from services.api_helpers import handle_api_errors, success, error, job_reply, json_body

logger = logging.getLogger(__name__)

bp = Blueprint('bulk_scrape', __name__)

# =============================================================================
# BULK SCRAPE JOB API (Backend-driven)
# =============================================================================

@bp.route('/api/bulk-scrape-job/start', methods=['POST'])
@editor_required
@handle_api_errors
def api_bulk_scrape_job_start():
    """Start a new bulk scrape job that runs in the background"""
    data = json_body()
    game_ids = data.get('game_ids', [])
    system_id = data.get('system_id')
    return_url = data.get('return_url')
    scrape_mode = data.get('scrape_mode', 'fill_missing')

    # A list of numbers only: anything else would fail inside the job after it
    # had marked itself running (PASS-59-845).
    if (not game_ids or not isinstance(game_ids, list)
            or not all(type(game_id) is int for game_id in game_ids)):
        return error(_('No game IDs provided'), code=400)
    if scrape_mode not in VALID_SCRAPE_MODES:
        return error(_('Unknown scrape mode'), code=400)

    result = bulk_scrape_job.start(game_ids, system_id, return_url, scrape_mode)
    return job_reply(result)


@bp.route('/api/bulk-scrape-job/status', methods=['GET'])
@login_required
@handle_api_errors
def api_bulk_scrape_job_status():
    """Get the status of the current bulk scrape job"""
    status = bulk_scrape_job.get_status()
    return success(service_stops=stop_sentences(SCRAPE_SOURCES + AI_SOURCES), **status)


@bp.route('/api/bulk-scrape-job/outcomes', methods=['GET'])
@login_required
@handle_api_errors
def api_bulk_scrape_job_outcomes():
    """The games the latest bulk scrape failed or skipped, with the reason (PASS-59-338)."""
    from services.jobs.bulk_scrape import list_outcomes
    return success(games=list_outcomes())


@bp.route('/api/bulk-scrape-job/pause', methods=['POST'])
@editor_required
@handle_api_errors
def api_bulk_scrape_job_pause():
    """Pause the current bulk scrape job"""
    result = bulk_scrape_job.pause()
    return job_reply(result)


@bp.route('/api/bulk-scrape-job/resume', methods=['POST'])
@editor_required
@handle_api_errors
def api_bulk_scrape_job_resume():
    """Resume the current bulk scrape job"""
    result = bulk_scrape_job.resume()
    return job_reply(result)


@bp.route('/api/bulk-scrape-job/cancel', methods=['POST'])
@editor_required
@handle_api_errors
def api_bulk_scrape_job_cancel():
    """Cancel the current bulk scrape job"""
    result = bulk_scrape_job.cancel()
    return job_reply(result)


@bp.route('/api/bulk-scrape-job/cancel-queued/<job_id>', methods=['POST'])
@editor_required
@handle_api_errors
def api_bulk_scrape_job_cancel_queued(job_id):
    """Cancel a specific queued bulk scrape job"""
    result = bulk_scrape_job.cancel_queued(job_id)
    return job_reply(result)


@bp.route('/api/bulk-scrape-job/cancel-all-queued', methods=['POST'])
@editor_required
@handle_api_errors
def api_bulk_scrape_job_cancel_all_queued():
    """Cancel all queued bulk scrape jobs"""
    result = bulk_scrape_job.cancel_all_queued()
    return job_reply(result)


@bp.route('/api/bulk-scrape-job/promote-queued/<job_id>', methods=['POST'])
@editor_required
@handle_api_errors
def api_bulk_scrape_job_promote_queued(job_id):
    """Move a queued job up in the queue (run sooner)"""
    result = bulk_scrape_job.promote_queued(job_id)
    return job_reply(result)


@bp.route('/api/bulk-scrape-job/demote-queued/<job_id>', methods=['POST'])
@editor_required
@handle_api_errors
def api_bulk_scrape_job_demote_queued(job_id):
    """Move a queued job down in the queue (run later)"""
    result = bulk_scrape_job.demote_queued(job_id)
    return job_reply(result)


@bp.route('/api/bulk-scrape-job/swap-running/<job_id>', methods=['POST'])
@editor_required
@handle_api_errors
def api_bulk_scrape_job_swap_running(job_id):
    """Swap a queued job with the currently running job"""
    result = bulk_scrape_job.swap_with_running(job_id)
    return job_reply(result)


@bp.route('/api/bulk-scrape-job/demote-running', methods=['POST'])
@editor_required
@handle_api_errors
def api_bulk_scrape_job_demote_running():
    """Demote the running job to queue position 1 and start the next queued job"""
    result = bulk_scrape_job.demote_running()
    return job_reply(result)
