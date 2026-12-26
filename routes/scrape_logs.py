# =============================================================================
# RETRODB - Log Viewer Blueprint
# =============================================================================
# Universal log viewer for all log categories: scraping, rom_tools,
# rom_reports, image_resize, and system.
# =============================================================================

from flask import Blueprint, render_template, request, jsonify, redirect, url_for, send_file
from flask_babel import gettext as _
import io
import os
import logging

import log_manager
from services.api_helpers import handle_api_errors, success, error
from services.auth import permission_required
from services.security import safe_filename

logger = logging.getLogger(__name__)

# The first four match log_manager.LOGGER_CATEGORIES. 'system_' is kept on
# purpose: that category no longer writes files, but old system_*.log files
# may still sit in logs/ and must stay viewable and deletable.
VALID_PREFIXES = ('scraping_', 'rom_tools_', 'rom_reports_', 'image_resize_', 'system_')

# The viewer shows at most this much of a log, its end; Download gives the
# whole file (PASS-59-453).
VIEW_MAX_BYTES = 5 * 1024 * 1024

logs_bp = Blueprint('logs', __name__)


def _bad_log_name(filename):
    """The error reply for a log name the viewer must not open, else None.

    One guard for every log route: a path-like name is 400, a name outside
    VALID_PREFIXES is 403. A tightened rule is changed here once.
    """
    if not safe_filename(filename):
        return error(_('Invalid filename'), 400)
    if not filename.startswith(VALID_PREFIXES):
        return error(_('Invalid log file'), 403)
    return None


# =============================================================================
# PAGE ROUTES
# =============================================================================

@logs_bp.route('/logs')
@permission_required('system_functions')
def log_viewer():
    """Universal log viewer page"""
    return render_template('logs.html')


@logs_bp.route('/scrape-logs')
@permission_required('system_functions')
def scrape_logs_redirect():
    """Backward-compat redirect from old URL"""
    return redirect(url_for('logs.log_viewer'), code=301)


# =============================================================================
# LOG VIEWER API
# =============================================================================

@logs_bp.route('/api/logs/files')
@permission_required('system_functions')
def api_log_files():
    """List available log files with optional category filter.

    Query params:
        category (str, optional): Filter by category (scraping, rom_tools, etc.)

    Returns category counts and the list of matching files.
    """
    try:
        # Only files the content route will open: logs/ also holds worker
        # and dev-server logs, and listing them showed "Invalid log file"
        # on a fresh page (PASS-59-294).
        all_files = [f for f in log_manager.get_log_files()
                     if f['filename'].startswith(VALID_PREFIXES)]
        category_filter = request.args.get('category', '').strip()

        # Build category counts from all files
        category_counts = {}
        for f in all_files:
            cat = f['category']
            category_counts[cat] = category_counts.get(cat, 0) + 1

        # Filter if requested
        if category_filter:
            files = [f for f in all_files if f['category'] == category_filter]
        else:
            files = all_files

        return success(
            files=files,
            categories=sorted(category_counts.keys()),
            category_counts=category_counts,
            total=len(all_files),
        )
    except Exception as e:
        logger.error(f"Error listing log files: {e}")
        return error(_('An internal error occurred'), 500)


@logs_bp.route('/api/logs/content/<filename>')
@permission_required('system_functions')
def api_log_content(filename):
    """Get full content of a log file.

    Accepts any valid category prefix, not just scraping_.
    Returns category field so JS knows the log type.
    """
    bad = _bad_log_name(filename)
    if bad:
        return bad

    try:
        content = log_manager.get_full_log_content(filename, max_bytes=VIEW_MAX_BYTES)
    except OSError as e:
        logger.warning(f"Could not read log {filename}: {e}")
        return error(_('The log file could not be read'), 500)
    if content is None:
        return error(_('File not found'), 404)
    # A log too big to show whole shows its end (PASS-59-453).
    try:
        file_size = os.path.getsize(os.path.join(log_manager.LOGS_DIR, filename))
    except OSError:
        file_size = 0
    if file_size > VIEW_MAX_BYTES:
        content = _('[Only the end of this %(size)s MB log is shown. Download it for the whole file.]',
                    size=round(file_size / (1024 * 1024))) + '\n' + content

    line_count = content.count('\n') + (1 if content and not content.endswith('\n') else 0)
    size = len(content.encode('utf-8'))

    # Extract category from filename
    parts = filename.rsplit('_', 1)
    category = parts[0] if len(parts) > 1 else 'unknown'

    return success(
        content=content,
        size=size,
        line_count=line_count,
        category=category,
    )


# =============================================================================
# LOG FILE MANAGEMENT (moved from settings.py)
# =============================================================================

@logs_bp.route('/api/logs/download/<filename>')
@permission_required('system_functions')
@handle_api_errors
def api_download_log(filename):
    """Download a log file"""
    bad = _bad_log_name(filename)
    if bad:
        return bad

    # The text, not the file: redacted again for logs written before a
    # pattern existed (PASS-59-267).
    try:
        content = log_manager.get_full_log_content(filename)
    except OSError as e:
        logger.warning(f"Could not read log {filename}: {e}")
        return error(_('The log file could not be read'), 500)
    if content is None:
        return error(_('Log file not found'), 404)

    return send_file(
        io.BytesIO(content.encode('utf-8')),
        mimetype='text/plain',
        as_attachment=True,
        download_name=filename
    )


@logs_bp.route('/api/logs/delete/<filename>', methods=['DELETE'])
@permission_required('system_functions')
def api_delete_log(filename):
    """Delete a log file"""
    try:
        bad = _bad_log_name(filename)
        if bad:
            return bad

        filepath = os.path.join(log_manager.LOGS_DIR, filename)

        if not os.path.exists(filepath):
            return error(_('Log file not found'), 404)

        # Today's file is open for writing: emptied, not unlinked, so the
        # lines logged after it still land in it (PASS-59-373).
        # The file opened is the logger's own path, not one built from the
        # request.
        target = os.path.abspath(filepath)
        for category in log_manager.LOGGER_CATEGORIES:
            today = os.path.abspath(log_manager.get_log_filename(category))
            if today == target:
                open(today, 'w', encoding='utf-8').close()
                return success(message=f'Cleared {filename}', cleared=True)
        os.remove(filepath)
        return success(message=f'Deleted {filename}')
    except Exception as e:
        logger.error(f"Error deleting log file: {e}")
        return error(_('An internal error occurred'), 500)


@logs_bp.route('/api/logs/clear-old', methods=['POST'])
@permission_required('system_functions')
def api_clear_old_logs():
    """Clear log files older than 5 days"""
    try:
        removed = log_manager.clear_old_logs(days=5)
        return success(removed=removed)
    except Exception as e:
        logger.error(f"Error clearing old logs: {e}")
        return error(_('An internal error occurred'), 500)


# =============================================================================
# BACKWARD-COMPAT ALIASES (used by settings page)
# =============================================================================

@logs_bp.route('/api/logs/list')
@permission_required('system_functions')
def api_list_logs_compat():
    """Backward-compat alias for settings page — same as /api/logs/files"""
    return api_log_files()


@logs_bp.route('/api/logs/view/<filename>')
@permission_required('system_functions')
def api_view_log_compat(filename):
    """Backward-compat alias for settings page — returns content as array of lines"""
    try:
        bad = _bad_log_name(filename)
        if bad:
            return bad

        lines = request.args.get('lines', 100, type=int)
        content = log_manager.get_log_content(filename, lines=lines)

        if content is None:
            return error(_('Log file not found'), 404)

        return success(content=content)
    except Exception as e:
        logger.error(f"Error viewing log file: {e}")
        return error(_('An internal error occurred'), 500)


# =============================================================================
# LEGACY API ALIASES (answered directly, no redirect)
# =============================================================================

@logs_bp.route('/api/scrape-logs/files')
@permission_required('system_functions')
def api_scrape_log_files_legacy():
    """Old URL, same answer as the new one. Not an HTTP redirect: the new handler is called directly."""
    return api_log_files()


@logs_bp.route('/api/scrape-logs/content/<filename>')
@permission_required('system_functions')
def api_scrape_log_content_legacy(filename):
    """Old URL, same answer as the new one. Not an HTTP redirect: the new handler is called directly."""
    return api_log_content(filename)
