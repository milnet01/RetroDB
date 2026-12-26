# =============================================================================
# RETRODB - Steam Achievements Blueprint
# =============================================================================
# Pages for viewing Steam achievement progress: landing + per-game detail.
#
# Routes:
#   GET  /steam-achievements              - Landing page (all Steam games)
#   GET  /steam-achievements/game/<id>    - Per-game achievement detail
#   POST /api/steam-achievements/sync/<id>- Single game sync
#   GET  /api/steam-achievements/sync-status - Bulk sync status
#   POST /api/steam-achievements/sync-all - Start bulk sync
# =============================================================================

import logging

from flask import Blueprint, render_template, jsonify, g
from flask_babel import gettext as _

from services.database import query, get_db
from services.api_helpers import success, error, job_reply
from services.auth import login_required, editor_required
from routes.achievements import game_with_system

logger = logging.getLogger(__name__)

bp = Blueprint('steam_achievements', __name__)


@bp.route('/steam-achievements')
@login_required
def steam_achievements_landing():
    """Landing page: all games with Steam achievement progress (Pass 40.4 — per user)."""
    user_id = g.user['id']
    games = query("""
        SELECT g.id, g.title, g.boxart, g.system_id, s.name as system_name,
               gap.earned_achievements, gap.total_achievements,
               gap.completion_percentage, gap.last_synced
        FROM games g
        JOIN systems s ON g.system_id = s.id
        JOIN game_achievement_progress gap ON g.id = gap.game_id
        WHERE gap.source = 'steam' AND g.steam_app_id IS NOT NULL
          AND gap.user_id = ?
        ORDER BY g.title COLLATE NOCASE
    """, (user_id,))

    # Calculate overall stats
    total_games = len(games)
    total_achievements = sum(g['total_achievements'] or 0 for g in games)
    total_earned = sum(g['earned_achievements'] or 0 for g in games)
    avg_completion = round(sum(g['completion_percentage'] or 0 for g in games) / total_games, 1) if total_games > 0 else 0

    stats = {
        'total_games': total_games,
        'total_achievements': total_achievements,
        'total_earned': total_earned,
        'avg_completion': avg_completion,
    }

    return render_template('steam_achievements.html', games=games, stats=stats)


@bp.route('/steam-achievements/game/<int:game_id>')
@login_required
def steam_achievement_game(game_id):
    """Per-game detail: show individual Steam achievements."""
    game = game_with_system(game_id)

    if not game:
        return "Game not found", 404

    # Get achievement progress summary (Pass 40.4 — per user).
    user_id = g.user['id']
    progress = query("""
        SELECT earned_achievements, total_achievements, completion_percentage, last_synced
        FROM game_achievement_progress
        WHERE game_id = ? AND source = 'steam' AND user_id = ?
    """, (game_id, user_id), one=True)

    # Get individual achievements (Pass 40.4 — per user).
    achievements = query("""
        SELECT * FROM steam_achievements
        WHERE game_id = ? AND user_id = ?
        ORDER BY achieved DESC, unlock_time DESC, name ASC
    """, (game_id, user_id))

    unlocked = [a for a in achievements if a['achieved']]
    locked = [a for a in achievements if not a['achieved']]

    return render_template('steam_achievement_game.html',
                           game=game, progress=progress,
                           unlocked=unlocked, locked=locked,
                           achievements=achievements)


@bp.route('/api/steam-achievements/sync/<int:game_id>', methods=['POST'])
@editor_required
def api_steam_sync_single(game_id):
    """Sync achievements for a single Steam game (Pass 31.4 — per user)."""
    from scraper.scrape_steam import get_player_achievements
    from services.jobs.platform_sync import (
        _upsert_steam_achievements,
        _upsert_steam_progress,
        _get_steam_credentials,
        steam_account_problem,
        steam_language,
        N_,
    )

    steam_api_key, steam_id = _get_steam_credentials(user_id=g.user['id'])
    if not steam_api_key or not steam_id:
        return error(_(steam_account_problem(
            g.user['id'], N_('Steam credentials not configured'))), 400)

    game = query("SELECT id, title, steam_app_id FROM games WHERE id = ?", (game_id,), one=True)
    if not game or not game['steam_app_id']:
        return error(_('Game not found or not a Steam game'), 404)

    language = steam_language(g.user['id'])
    result = get_player_achievements(steam_api_key, steam_id, game['steam_app_id'],
                                     lang=language)
    # None is a failed request or a private profile; a game with none comes
    # back marked no_stats (PASS-59-381).
    if result is None:
        return error(_('Could not get achievements from Steam. Try again later, '
                       'and check that your game details are public.'), 502)
    if result.get('no_stats'):
        return success(message=_('Game has no achievements'), earned=0, total=0)

    conn = None
    try:
        conn = get_db()
        c = conn.cursor()

        # Achievements first: they may ask Steam for the schema, which must
        # happen before the first write locks the database (PASS-59-389).
        _upsert_steam_achievements(c, game_id, game['steam_app_id'], steam_api_key, result,
                                   g.user['id'], lang=language)
        _upsert_steam_progress(c, game_id, g.user['id'], game['steam_app_id'], result)

        conn.commit()

        return success(
            earned=result['earned'],
            total=result['total'],
        )
    except Exception as e:
        logger.error(f"Steam achievement sync error for game {game_id}: {e}")
        return error(_('An internal error occurred'), 500)
    finally:
        if conn:
            conn.close()


@bp.route('/api/steam-achievements/sync-status')
@login_required
def api_steam_sync_status():
    """Get bulk Steam achievement sync status."""
    from services.jobs import steam_sync_job
    from services.jobs.base import status_for_viewer
    return jsonify(status_for_viewer(steam_sync_job, g.user['id']))


@bp.route('/api/steam-achievements/sync-all', methods=['POST'])
@editor_required
def api_steam_sync_all():
    """Start bulk Steam achievement sync (Pass 31.4 — per-user credentials)."""
    from services.jobs import steam_sync_job
    result = steam_sync_job.start(user_id=g.user['id'])
    return job_reply(result)
