# =============================================================================
# RETRODB - Achievements Routes Blueprint
# =============================================================================
# Handles RetroAchievements integration and synchronization.
# =============================================================================

from flask import Blueprint, render_template, redirect, url_for, jsonify, flash, g, request
from flask_babel import gettext as _
import json
import logging

from services.analytics import invalidate_analytics_cache
from services.database import query, execute
from services.auth import login_required, editor_required, get_user_ra_credentials
from services.api_helpers import handle_api_errors, success, error, job_reply
from services.jobs import ra_sync_job, ra_refresh_job, ra_queue
from services import ra_sign_in
from routes.ra_sync import queued_reply

logger = logging.getLogger('scraper')

bp = Blueprint('achievements', __name__)


def system_log(level, message):
    """Convenience function for system category logging"""
    if level == 'info':
        logger.info(message)
    elif level == 'warning':
        logger.warning(message)
    elif level == 'error':
        logger.error(message)


@bp.route('/achievements')
@login_required
def achievements():
    """RetroAchievements - redirects to last visited or first system with achievement games"""
    # Every system with RA games; the first is the fallback. The remembered
    # system is used only while it is still one of them, or a system that
    # lost its games would send the link to the dashboard every time.
    ra_systems = query("""
        SELECT s.id
        FROM systems s
        JOIN games g ON g.system_id = s.id
        WHERE g.ra_game_id IS NOT NULL AND g.ra_game_id != ''
        GROUP BY s.id
        ORDER BY s.name COLLATE NOCASE
    """) or []
    first_system = ra_systems[0] if ra_systems else None
    known_ids = json.dumps([int(row['id']) for row in ra_systems])

    if not first_system:
        # An admin gets the button that links games, or a new library
        # could never reach it (PASS-59-232).
        if g.user and g.user.get('role') == 'admin':
            return render_template('achievements_ra_empty.html')
        # Stay inside Achievements: the next tab along (Pass 53.3).
        flash(_('No games with RetroAchievements found in your library'), 'info')
        return redirect(url_for('trophies.trophies'))

    # Return a minimal page that checks localStorage for last system
    return f'''<!DOCTYPE html>
<html>
<head><title>Redirecting...</title></head>
<body>
<script nonce="{g.get('csp_nonce', '')}">
    const known = {known_ids};
    const lastSystem = Number(localStorage.getItem('retrodb_last_achievement_system'));
    if (known.includes(lastSystem)) {{
        window.location.replace('/achievements/system/' + lastSystem);
    }} else {{
        localStorage.removeItem('retrodb_last_achievement_system');
        window.location.replace('/achievements/system/{first_system["id"]}');
    }}
</script>
<noscript>
    <meta http-equiv="refresh" content="0;url=/achievements/system/{first_system["id"]}">
</noscript>
</body>
</html>'''


@bp.route('/achievements/system/<int:system_id>')
@login_required
def achievements_system(system_id):
    """RetroAchievements page for a specific system - shows games with achievements"""
    system_log('info', f'Loading achievements page for system {system_id}')
    
    # Check if user has RA configured
    ra_username, ra_api_key = get_user_ra_credentials()
    
    # Pass 31.2 — every JOIN on game_achievement_progress carries an ON-clause
    # filter on gap.user_id so each user sees their own earned counts. Without
    # the filter, the LEFT JOIN would aggregate across every user's rows.
    # Pass 41.8 — `gap.user_id = ?` is a hard filter: rows with NULL user_id
    # silently miss the join. Migration 009 (`009_achievement_tables_user_id.py`)
    # back-fills every pre-migration row to the admin user_id and the column
    # is `NOT NULL`, so the only way to land here with a NULL row is a manual
    # SQL bypass. If a future operator hits an aggregation that looks "too
    # empty" (e.g. someone restored a backup that pre-dates migration 009),
    # check `SELECT COUNT(*) FROM game_achievement_progress WHERE user_id IS NULL`
    # to confirm the cause.
    user_id = g.user['id']
    system = query("""
        SELECT s.id, s.name, s.folder, COUNT(g.id) as game_count,
               SUM(g.ra_achievement_count) as total_achievements,
               SUM(g.ra_points) as total_points,
               SUM(COALESCE(gap.earned_achievements, 0)) as earned_achievements,
               SUM(COALESCE(gap.earned_points, 0)) as earned_points,
               MAX(gap.last_synced) as last_synced
        FROM systems s
        JOIN games g ON g.system_id = s.id
        LEFT JOIN game_achievement_progress gap ON g.id = gap.game_id AND gap.user_id = ?
        WHERE s.id = ? AND g.ra_game_id IS NOT NULL AND g.ra_game_id != ''
        GROUP BY s.id
    """, (user_id, system_id), one=True)

    if not system:
        flash(_('System not found or has no achievement games'), 'warning')
        return redirect(url_for('dashboard'))

    # Get games for this system with the caller's stored progress
    games = query("""
        SELECT g.id, g.title, g.boxart, g.system_id, s.name as system_name, s.folder as system_folder,
               g.ra_game_id, g.ra_achievement_count, g.ra_points,
               gap.earned_achievements, gap.earned_points, gap.completion_percentage, gap.last_synced
        FROM games g
        JOIN systems s ON g.system_id = s.id
        LEFT JOIN game_achievement_progress gap ON g.id = gap.game_id AND gap.user_id = ?
        WHERE g.system_id = ? AND g.ra_game_id IS NOT NULL AND g.ra_game_id != ''
        ORDER BY g.title COLLATE NOCASE
    """, (user_id, system_id))

    # Get all systems for the navigation tabs with per-user stats
    all_systems = query("""
        SELECT s.id, s.name, COUNT(g.id) as game_count,
               SUM(COALESCE(gap.earned_achievements, 0)) as earned_achievements,
               SUM(g.ra_achievement_count) as total_achievements,
               SUM(g.ra_points) as total_points,
               SUM(COALESCE(gap.earned_points, 0)) as earned_points
        FROM systems s
        JOIN games g ON g.system_id = s.id
        LEFT JOIN game_achievement_progress gap ON g.id = gap.game_id AND gap.user_id = ?
        WHERE g.ra_game_id IS NOT NULL AND g.ra_game_id != ''
        GROUP BY s.id
        ORDER BY s.name COLLATE NOCASE
    """, (user_id,))

    # Overall totals are the per-system rows summed: a fourth query rescanned
    # every linked game (PASS-59-392).
    overall_stats = {
        'total_games': sum(r['game_count'] for r in all_systems),
        **{k: sum(r[k] or 0 for r in all_systems)
           for k in ('total_achievements', 'total_points',
                     'earned_achievements', 'earned_points')},
    }
    
    return render_template('achievements_system.html',
                         system=system,
                         games=games,
                         all_systems=all_systems,
                         ra_configured=bool(ra_api_key),
                         ra_username=ra_username,
                         overall_stats=overall_stats)

@bp.route('/achievements/<int:game_id>')
@login_required
def achievement_game(game_id):
    """Individual game achievements page"""
    from scraper.retroachievements import get_user_game_progress_custom
    
    # Get game info from database
    game = query("""
        SELECT g.*, s.name as system_name, s.folder as system_folder
        FROM games g
        JOIN systems s ON g.system_id = s.id
        WHERE g.id = ?
    """, (game_id,), one=True)
    
    if not game:
        flash(_('Game not found'), 'error')
        return redirect(url_for('.achievements'))

    if not game['ra_game_id']:
        flash(_('This game does not have RetroAchievements data'), 'error')
        return redirect(url_for('games.game_detail', game_id=game_id))
    
    username, api_key = get_user_ra_credentials()
    
    # Get user's achievement progress using their personal credentials
    progress = None
    if api_key and username:
        # A page view waits at most a few seconds, with no retry: a slow
        # server made it wait over a minute (PASS-59-392).
        progress = get_user_game_progress_custom(game['ra_game_id'], username, api_key,
                                                 timeout=8, retries=0)

    # Compute first/last achievement dates
    first_achievement_date = None
    last_achievement_date = None
    if progress and progress.get('achievements'):
        for ach in progress['achievements']:
            date_str = ach.get('date_earned')
            if date_str:
                if first_achievement_date is None or date_str < first_achievement_date:
                    first_achievement_date = date_str
                if last_achievement_date is None or date_str > last_achievement_date:
                    last_achievement_date = date_str

    return render_template('achievement_game.html',
                         game=game,
                         progress=progress,
                         ra_configured=bool(api_key),
                         ra_username=username,
                         first_achievement_date=first_achievement_date,
                         last_achievement_date=last_achievement_date)

@bp.route('/api/retroachievements/sign-in', methods=['GET'])
@login_required
@handle_api_errors
def api_ra_sign_in_status():
    return success(**ra_sign_in.status(g.user['id']))


@bp.route('/api/retroachievements/sign-in', methods=['POST'])
@login_required
@handle_api_errors
def api_ra_sign_in():
    """Swap a password for a token. The password is not stored or logged."""
    data = request.get_json(silent=True) or {}
    try:
        return success(**ra_sign_in.sign_in(g.user['id'], data.get('username'),
                                            data.get('password')))
    except ra_sign_in.SignInError as e:
        return error(str(e), 400)


@bp.route('/api/retroachievements/sign-in', methods=['DELETE'])
@login_required
@handle_api_errors
def api_ra_sign_out():
    return success(**ra_sign_in.sign_out(g.user['id']))


@bp.route('/api/retroachievements/hardcore', methods=['PUT'])
@login_required
@handle_api_errors
def api_ra_hardcore():
    data = request.get_json(silent=True) or {}
    try:
        return success(**ra_sign_in.set_hardcore(g.user['id'], data.get('on')))
    except ra_sign_in.SignInError as e:
        return error(str(e), 400)


@bp.route('/api/achievements/<int:game_id>')
@login_required
def api_get_achievements(game_id):
    """API endpoint to get achievements for a game - loads from local database"""
    # First try to get from local storage (Pass 31.2 — per user).
    progress = query("""
        SELECT earned_achievements, total_achievements, earned_points,
               total_points, completion_percentage, last_synced
        FROM game_achievement_progress WHERE game_id = ? AND user_id = ?
    """, (game_id, g.user['id']), one=True)
    
    if progress:
        return success(
            data={
                'unlocked_count': progress['earned_achievements'],
                'total_count': progress['total_achievements'],
                'earned_points': progress['earned_points'],
                'total_points': progress['total_points'],
                'completion_percentage': progress['completion_percentage'],
                'last_synced': progress['last_synced'],
            },
            source='local',
        )
    else:
        return error(_('No progress data - click Refresh to sync'), code=404)


@bp.route('/api/achievements/sync/<int:game_id>', methods=['POST'])
@editor_required
@handle_api_errors
def api_sync_game_achievements(game_id):
    """Sync achievements for a single game from RetroAchievements API and store locally"""
    from scraper.retroachievements import get_user_game_progress_custom
    from datetime import datetime, timezone

    game = query("SELECT ra_game_id FROM games WHERE id = ?", (game_id,), one=True)

    if not game or not game['ra_game_id']:
        return error(_('Game not linked to RetroAchievements'), code=400)

    username, api_key = get_user_ra_credentials()
    if not api_key or not username:
        return error(_('RetroAchievements not configured'), code=400)

    progress = get_user_game_progress_custom(game['ra_game_id'], username, api_key)

    if progress:
        # Store in local database (Pass 31.2 — per user).
        now = datetime.now(timezone.utc).isoformat()
        execute("""
            INSERT INTO game_achievement_progress
            (game_id, user_id, ra_game_id, earned_achievements, total_achievements,
             earned_points, total_points, completion_percentage, last_synced, source)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'ra')
            ON CONFLICT(game_id, user_id) DO UPDATE SET
                ra_game_id = excluded.ra_game_id,
                source = 'ra',
                earned_achievements = excluded.earned_achievements,
                total_achievements = excluded.total_achievements,
                earned_points = excluded.earned_points,
                total_points = excluded.total_points,
                completion_percentage = excluded.completion_percentage,
                last_synced = excluded.last_synced
        """, (
            game_id,
            g.user['id'],
            game['ra_game_id'],
            progress.get('unlocked_count', 0),
            # PASS-59-118 — the scraper's key; `total_count` stored 0.
            progress.get('achievement_count', 0),
            progress.get('earned_points', 0),
            progress.get('total_points', 0),
            progress.get('completion_percentage', 0),
            now
        ))

        return success(data=progress)
    else:
        return error(_('Could not fetch achievement data'), code=502)


@bp.route('/api/achievements/sync-system/<int:system_id>', methods=['POST'])
@editor_required
def api_sync_system_achievements(system_id):
    """Start background sync for all achievements in a system"""
    system_log('info', f'Starting achievements sync for system ID {system_id}')
    
    # Get system info first (needed for queue and sync)
    system = query("SELECT id, name FROM systems WHERE id = ?", (system_id,), one=True)
    if not system:
        system_log('error', f'System not found: {system_id}')
        return error(_('System not found'), code=404)
    
    # Get all games with RA data in this system
    games = query("""
        SELECT id FROM games 
        WHERE system_id = ? AND ra_game_id IS NOT NULL AND ra_game_id != ''
        AND (is_bonus_disc = 0 OR is_bonus_disc IS NULL)
    """, (system_id,))
    
    if not games:
        system_log('warning', f'No games with RetroAchievements in system: {system["name"]}')
        return error(_('No games with RetroAchievements in this system'), code=404)
    
    game_count = len(games)
    
    # Check if RA Sync is already running for THIS SAME system
    sync_status = ra_sync_job.get_status()
    if sync_status.get('running', False) and not sync_status.get('completed', False):
        if sync_status.get('system_id') == system_id:
            system_log('info', f'RA Sync already running for this system: {system["name"]}')
            return error(
                _('Sync already in progress for %(name)s') % {'name': system["name"]},
                code=409,
                already_running=True,
            )
    
    # RA Sync and RA Refresh share one account: while either runs, wait in
    # the server's queue (PASS-59-268).
    # One queue step checks and starts, so two clicks cannot both start it.
    game_ids = [g['id'] for g in games]
    outcome = ra_queue.submit('sync', system_id, system['name'], user_id=g.user['id'],
                              game_ids=game_ids)
    if 'queued' in outcome:
        return queued_reply('sync', system_id, system['name'], user_id=g.user['id'],
                            item=outcome['queued'], game_count=game_count)

    # Started now (Pass 31.2 — per-user progress rows).
    system_log('info', f'Syncing {len(game_ids)} games for {system["name"]}')
    return job_reply(outcome['result'])


@bp.route('/api/achievements/sync-status')
@login_required
def api_achievements_sync_status():
    """Get current RA sync job status, with the RA jobs waiting behind it"""
    return jsonify({**ra_sync_job.get_status(), 'ra_queue': ra_queue.items()})


@bp.route('/api/achievements/sync-cancel', methods=['POST'])
@editor_required
def api_achievements_sync_cancel():
    """Cancel the current RA sync job"""
    from services.jobs.base import may_control
    if not may_control(ra_sync_job._user_id, g.user):
        return jsonify({'success': False, 'error': _('That job belongs to another user')}), 403
    result = ra_sync_job.cancel()
    return job_reply(result)


@bp.route('/api/achievements/sync-results/<int:system_id>')
@login_required
def api_achievements_sync_results(system_id):
    """Get sync results for a system (loads from database after sync completes)"""
    progress_data = query("""
        SELECT g.id as game_id, gap.earned_achievements, gap.total_achievements,
               gap.earned_points, gap.total_points, gap.completion_percentage, gap.last_synced
        FROM games g
        LEFT JOIN game_achievement_progress gap ON g.id = gap.game_id AND gap.user_id = ?
        WHERE g.system_id = ? AND g.ra_game_id IS NOT NULL
    """, (g.user['id'], system_id))
    
    result = {}
    for row in progress_data:
        if row['earned_achievements'] is not None:
            result[str(row['game_id'])] = {
                'unlocked_count': row['earned_achievements'],
                'total_count': row['total_achievements'],
                'earned_points': row['earned_points'],
                'total_points': row['total_points'],
                'completion_percentage': row['completion_percentage'],
                'last_synced': row['last_synced']
            }
    
    return success(progress=result)


@bp.route('/api/achievements/stored/<int:system_id>')
@login_required
def api_get_stored_achievements(system_id):
    """Get all stored achievement progress for a system"""
    progress_data = query("""
        SELECT g.id as game_id, gap.earned_achievements, gap.total_achievements,
               gap.earned_points, gap.total_points, gap.completion_percentage, gap.last_synced
        FROM games g
        LEFT JOIN game_achievement_progress gap ON g.id = gap.game_id AND gap.user_id = ?
        WHERE g.system_id = ? AND g.ra_game_id IS NOT NULL
    """, (g.user['id'], system_id))
    
    result = {}
    for row in progress_data:
        if row['earned_achievements'] is not None:  # Has synced data
            result[str(row['game_id'])] = {
                'unlocked_count': row['earned_achievements'],
                'total_count': row['total_achievements'],
                'earned_points': row['earned_points'],
                'total_points': row['total_points'],
                'completion_percentage': row['completion_percentage'],
                'last_synced': row['last_synced']
            }
    
    return success(progress=result)


@bp.route('/api/achievements/refresh/<int:game_id>', methods=['POST'])
@editor_required
def api_refresh_achievements(game_id):
    """Refresh achievements from RetroAchievements API"""
    from scraper.retroachievements import check_retroachievements
    from services.achievement_linking import save_ra_link
    from services.database import get_db
    from services.hltb_service import extract_alt_titles

    game = query("""
        SELECT g.title, g.rom_path, g.alternate_titles, s.folder as system_folder
        FROM games g
        JOIN systems s ON g.system_id = s.id
        WHERE g.id = ?
    """, (game_id,), one=True)

    if not game:
        return error(_('Game not found'), code=404)

    result = check_retroachievements(game['title'], game['system_folder'],
                                     game['rom_path'],
                                     extract_alt_titles(game['alternate_titles']))
    if result is None:
        return error(_('Could not get an answer from RetroAchievements'), code=503)

    db = get_db()
    try:
        linked = save_ra_link(db, game_id, result)
        db.commit()
    finally:
        db.close()
    invalidate_analytics_cache()
    if linked:
        return success(
            message=f"Found {result['achievement_count']} achievements",
            data=result,
        )
    return error(_('No RetroAchievements found for this game'), code=404)

# =============================================================================
# RETROACHIEVEMENTS API ROUTES
# =============================================================================
# NOTE: RA refresh, cancel, status, and clear-data endpoints are defined in
# routes/ra_sync.py. They were previously duplicated here but have been removed
# to avoid Flask route conflicts (last-registered blueprint wins silently).
# =============================================================================

