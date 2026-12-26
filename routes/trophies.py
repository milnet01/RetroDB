# =============================================================================
# RETRODB - Trophies Routes Blueprint
# =============================================================================
# Handles RPCS3 local trophies and PSN trophy integration.
# =============================================================================

from flask import Blueprint, render_template, request, redirect, url_for, jsonify, flash, g
from flask_babel import gettext as _
import os
import logging
import requests
import threading

import config
from services.database import query, execute, get_db
from services.game_query import escape_like
from services.api_helpers import success, error, job_reply, json_body
from services.auth import login_required, editor_required
from services.jobs.base import _download_psn_trophy_image as download_psn_trophy_image
from routes.achievements import game_with_system
from services.psn_client import (
    PSNAWP_AVAILABLE, PSNAWPNotFoundError, create_psn_client, extract_psn_platform,
    get_psn_client, load_psn_tokens, psn_setting,
)
from services.psn_titles import (
    PSNNoPlatformError, PSNTrophyListError, calculate_rarity_class,
    psn_trophy_counts, save_psn_game_trophies, upsert_psn_title,
)
from services.jobs.base import is_valid_npwr_id

logger = logging.getLogger('scraper')

bp = Blueprint('trophies', __name__)


from services.achievement_linking import (
    _ra_same_but_subtitle,
    clean_title_for_matching as _clean_title_for_matching,
)


def _title_plus_subtitle(title, rows):
    """The key of the one row whose title is `title` plus a subtitle, or None.

    `rows` holds (key, raw title). The rule is the RetroAchievements
    matcher's: only a numbered title ("Uncharted 2" is "Uncharted 2: Among
    Thieves"), so "Doom" never takes "Doom Eternal" (PASS-59-241).
    """
    hit = _ra_same_but_subtitle(title or '', [({'ID': key}, raw) for key, raw in rows])
    return hit['ID'] if hit else None


def _first_title_match(search_title, exact_hits, pair_lists):
    """The first exact hit, else the first numbered-title-plus-subtitle hit
    over each list of (key, raw title) pairs in turn; None when nothing
    matches. The passes the local trophy matcher and the full sync share."""
    for hit in exact_hits:
        if hit is not None:
            return hit
    for pairs in pair_lists:
        hit = _title_plus_subtitle(search_title, pairs)
        if hit is not None:
            return hit
    return None


class _PsnLinkIndex:
    """(id, folder, raw title) rows as the full sync matches them, looked up
    by cleaned title and by system. Built once per sync, so a trophy title
    does not rescan every PlayStation game (PASS-59-390)."""

    def __init__(self, games):
        self.own_exact = {}    # (folder, clean title) -> first game id
        self.any_exact = {}    # clean title -> first game id
        self.own_pairs = {}    # folder -> [(id, raw title)]
        self.all_pairs = []
        for game_id, folder, title in games:
            clean = _clean_title_for_matching(title)
            self.own_exact.setdefault((folder, clean), game_id)
            self.any_exact.setdefault(clean, game_id)
            self.own_pairs.setdefault(folder, []).append((game_id, title))
            self.all_pairs.append((game_id, title))


def _psn_link_candidates(games):
    """The lookup index the full sync matches PSN titles against."""
    return _PsnLinkIndex(games)


def _psn_link_for(trophy_title, folder, index):
    """The game a PSN title links to: the same title on its own system,
    then anywhere, then a numbered title plus a subtitle; else None."""
    clean = _clean_title_for_matching(trophy_title)
    if not clean:
        return None
    return _first_title_match(
        trophy_title,
        (index.own_exact.get((folder, clean)), index.any_exact.get(clean)),
        (index.own_pairs.get(folder, []), index.all_pairs))


# Global trophy cache - keyed by trophy_path to support multiple users
_trophy_cache = {}


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def get_user_trophy_path():
    """Get trophy path for current user, or global if not logged in"""
    if g.user and g.user_settings and g.user_settings['rpcs3_trophy_path']:
        return g.user_settings['rpcs3_trophy_path']
    # Fall back to global setting (app.config includes settings.json override)
    from flask import current_app
    return current_app.config.get('RPCS3_TROPHY_PATH') or getattr(config, 'RPCS3_TROPHY_PATH', None)


def get_trophy_data(trophy_path=None):
    """Get trophy data from RPCS3 - uses per-user path if available"""
    global _trophy_cache
    
    if trophy_path is None:
        trophy_path = get_user_trophy_path()
    
    if not trophy_path or not os.path.exists(trophy_path):
        return {}, {'P': (0, 0), 'G': (0, 0), 'S': (0, 0), 'B': (0, 0)}
    
    # Return cached data if available for this path
    cache_key = trophy_path
    if cache_key in _trophy_cache:
        return _trophy_cache[cache_key].get('sets', {}), _trophy_cache[cache_key].get('totals', {'P': (0, 0), 'G': (0, 0), 'S': (0, 0), 'B': (0, 0)})
    
    try:
        from scraper.trophy_parser import TrophyManager
        manager = TrophyManager(trophy_path)
        trophy_sets = manager.load_all_trophy_sets()
        totals = manager.get_total_trophy_counts()
        
        _trophy_cache[cache_key] = {
            'sets': trophy_sets,
            'totals': totals
        }
        
        return trophy_sets, totals
    except Exception as e:
        logger.error(f"Error loading trophy data: {e}")
        return {}, {'P': (0, 0), 'G': (0, 0), 'S': (0, 0), 'B': (0, 0)}


_PS_FOLDERS_SQL = "('ps3', 'ps4', 'ps5', 'psvita', 'psx', 'ps2')"


class _PsCandidates:
    """The PlayStation-family games with their cleaned titles, read once,
    and the exact-title lookups built once (PASS-59-392)."""

    def __init__(self, rows):
        self.rows = [(row, _clean_title_for_matching(row['title'])) for row in rows]
        self.ps3_exact, self.any_exact = {}, {}
        for i, (game, clean) in enumerate(self.rows):
            # The first row with a title wins, as the old linear scans did.
            # The lookups hold a row's position in `rows`.
            self.any_exact.setdefault(clean, i)
            if game['folder'] == 'ps3':
                self.ps3_exact.setdefault(clean, i)
        self.titles = [(i, game['title']) for i, (game, _c) in enumerate(self.rows)]


def _ps_match_candidates(full=False):
    """Every PlayStation-family game, read once for many matches.

    The list page needs only the card's columns; one game's page (`full`)
    reads the whole row.
    """
    columns = 'g.*' if full else 'g.id, g.title, g.boxart'
    rows = query(f"""
        SELECT {columns}, s.name AS system_name, s.folder
        FROM games g
        JOIN systems s ON g.system_id = s.id
        WHERE s.folder IN {_PS_FOLDERS_SQL}
    """)
    return _PsCandidates(rows)


def find_matching_game(trophy_title, candidates=None):
    """Find a matching game in RetroDB by title (local RPCS3 trophies = PS3).

    `candidates` is `_ps_match_candidates()`; pass it when matching many
    titles so the games are read once.
    """
    # Title aliases for common abbreviated names in trophy data
    title_aliases = {
        'MGSV:TPP': 'Metal Gear Solid V: The Phantom Pain',
        'MGSV:GZ': 'Metal Gear Solid V: Ground Zeroes',
        'MGS4': 'Metal Gear Solid 4: Guns of the Patriots',
        'GTAV': 'Grand Theft Auto V',
        'GTA V': 'Grand Theft Auto V',
        'RDR': 'Red Dead Redemption',
    }

    # Check if title is an alias
    search_title = title_aliases.get(trophy_title, trophy_title)
    clean_title = _clean_title_for_matching(search_title)
    if not clean_title:
        return None

    if candidates is None:
        candidates = _ps_match_candidates(full=True)

    # Exact cleaned match on PS3, then on any PlayStation system, then a
    # numbered title plus a subtitle; never a loose substring, which took
    # "Doom" for "Doom Eternal" (PASS-59-241).
    hit = _first_title_match(
        search_title,
        (candidates.ps3_exact.get(clean_title), candidates.any_exact.get(clean_title)),
        (candidates.titles,))
    return dict(candidates.rows[hit][0]) if hit is not None else None


@bp.route('/trophies')
@login_required
def trophies():
    """Trophy collection page - per-user trophy data"""
    trophy_path = get_user_trophy_path()
    
    if not trophy_path:
        flash(_('Please configure your RPCS3 Trophy Path in your profile settings to view trophies'), 'info')
        return render_template('local_trophies.html',
                             trophy_sets={},
                             totals={'P': (0, 0), 'G': (0, 0), 'S': (0, 0), 'B': (0, 0)},
                             games_data={},
                             trophy_path_configured=False)
    
    trophy_sets, totals = get_trophy_data(trophy_path)
    
    # Match trophy sets with RetroDB games
    games_data = {}
    candidates = _ps_match_candidates() if trophy_sets else None
    for npwr_id, ts in trophy_sets.items():
        game = find_matching_game(ts.title, candidates)
        games_data[npwr_id] = game
    
    # Sort trophy sets alphabetically by title
    sorted_trophy_sets = dict(sorted(trophy_sets.items(), key=lambda x: x[1].title.lower()))
    
    return render_template('local_trophies.html',
                         trophy_sets=sorted_trophy_sets,
                         totals=totals,
                         games_data=games_data,
                         trophy_path_configured=True)

@bp.route('/trophies/<npwr_id>')
@login_required
def trophy_game(npwr_id):
    """Individual game trophy page"""
    trophy_sets, _totals = get_trophy_data()
    
    if npwr_id not in trophy_sets:
        flash(_('Trophy set not found'), 'error')
        return redirect(url_for('.trophies'))
    
    trophy_set = trophy_sets[npwr_id]
    
    # Find matching RetroDB game
    game = find_matching_game(trophy_set.title)
    
    # Sort trophies
    from datetime import datetime
    unlocked = sorted([t for t in trophy_set.trophies if t.unlocked],
                     key=lambda t: t.unlock_timestamp or datetime.min, reverse=True)
    locked = sorted([t for t in trophy_set.trophies if not t.unlocked],
                   key=lambda t: (t.trophy_type != 'P', t.trophy_type != 'G', t.trophy_type != 'S', t.trophy_id))
    
    # Compute first/last trophy dates from unlocked list
    first_trophy_date = None
    last_trophy_date = None
    for t in unlocked:
        ts = t.unlock_timestamp
        if ts:
            if first_trophy_date is None or ts < first_trophy_date:
                first_trophy_date = ts
            if last_trophy_date is None or ts > last_trophy_date:
                last_trophy_date = ts

    return render_template('local_trophy_detail.html',
                         trophy_set=trophy_set,
                         npwr_id=npwr_id,
                         unlocked=unlocked,
                         locked=locked,
                         game=game,
                         first_trophy_date=first_trophy_date,
                         last_trophy_date=last_trophy_date)

@bp.route('/api/scan-trophies', methods=['POST'])
@login_required
def api_scan_trophies():
    """Re-read the caller's own RPCS3 trophy folder into the cache.

    Any signed-in user: it reads their own folder, or the household's when
    they have set none, and writes nothing but the cache, which otherwise
    stays stale until a restart (PASS-59-241).
    """
    global _trophy_cache

    trophy_path = get_user_trophy_path()

    if not trophy_path:
        return error(_('RPCS3_TROPHY_PATH not configured'), 400)

    if not os.path.exists(trophy_path):
        return error(_('Trophy path not found: %(path)s') % {'path': trophy_path}, 404)

    try:
        # Clear cache to force fresh scan
        cache_key = trophy_path
        _trophy_cache.pop(cache_key, None)

        # Load all trophy sets
        from scraper.trophy_parser import TrophyManager
        manager = TrophyManager(trophy_path)
        trophy_sets = manager.load_all_trophy_sets()
        totals = manager.get_total_trophy_counts()

        # Cache the results
        _trophy_cache[cache_key] = {
            'sets': trophy_sets,
            'totals': totals
        }

        # Calculate stats for response
        total_games = len(trophy_sets)
        total_trophies = sum(totals[t][1] for t in totals)
        unlocked_trophies = sum(totals[t][0] for t in totals)

        return success(
            games_found=total_games,
            total_trophies=total_trophies,
            unlocked_trophies=unlocked_trophies,
            message=f'Scanned {total_games} games with {unlocked_trophies}/{total_trophies} trophies unlocked',
        )
    except Exception as e:
        logger.error(f"Trophy scan error: {e}")
        return error(_('An internal error occurred'), 500)


# -----------------------------------------------------------------------------
# PSN TROPHY ROUTES
# -----------------------------------------------------------------------------

@bp.route('/psn-trophies')
@login_required
def psn_trophies():
    """PSN Trophy collection page — lightweight metadata only (games loaded via API)"""
    psn_username = psn_setting('psn_username')
    psn_npsso = psn_setting('psn_npsso')

    # Check if PSN is configured
    if not psn_username or not psn_npsso:
        return render_template('psn_trophies.html',
                             psn_configured=False,
                             psn_username='',
                             psn_profile=None,
                             stats={},
                             platform_counts={},
                             total_games=0,
                             available_letters=[])

    # Aggregate stats via SQL, scoped to the caller (Pass 31.1).
    stats_row = query("""
        SELECT
            COUNT(*) as total_games,
            COALESCE(SUM(earned_platinum), 0) as platinum_earned,
            COALESCE(SUM(total_platinum), 0) as platinum_total,
            COALESCE(SUM(earned_gold), 0) as gold_earned,
            COALESCE(SUM(total_gold), 0) as gold_total,
            COALESCE(SUM(earned_silver), 0) as silver_earned,
            COALESCE(SUM(total_silver), 0) as silver_total,
            COALESCE(SUM(earned_bronze), 0) as bronze_earned,
            COALESCE(SUM(total_bronze), 0) as bronze_total,
            COALESCE(SUM(earned_trophies), 0) as total_earned,
            COALESCE(SUM(total_trophies), 0) as total_trophies
        FROM psn_games
        WHERE user_id = ?
    """, (g.user['id'],), one=True)

    stats = dict(stats_row) if stats_row else {
        'total_games': 0, 'platinum_earned': 0, 'platinum_total': 0,
        'gold_earned': 0, 'gold_total': 0, 'silver_earned': 0, 'silver_total': 0,
        'bronze_earned': 0, 'bronze_total': 0, 'total_earned': 0, 'total_trophies': 0
    }
    total_games = stats['total_games']

    # Platform counts via SQL (Pass 31.1 — per user).
    platform_rows = query("""
        SELECT platform, COUNT(*) as cnt FROM psn_games
        WHERE user_id = ?
        GROUP BY platform
    """, (g.user['id'],))
    platforms = {r['platform']: r['cnt'] for r in platform_rows} if platform_rows else {}
    platform_counts = {
        'ps5': platforms.get('PS5', 0),
        'ps4': platforms.get('PS4', 0),
        'ps3': platforms.get('PS3', 0),
        # No code writes 'Vita' (extract_psn_platform gives 'PSVITA'); it is
        # counted only for a stored row spelled that way.
        'vita': platforms.get('PSVITA', 0) + platforms.get('Vita', 0)
    }

    # Available first-letters for alphabet nav (Pass 31.1 — per user).
    letter_rows = query(
        "SELECT DISTINCT UPPER(SUBSTR(title, 1, 1)) AS letter FROM psn_games "
        "WHERE user_id = ?",
        (g.user['id'],),
    )
    available_letters = [r['letter'] for r in letter_rows] if letter_rows else []

    # Get sync status — Pass 27.2 scopes to current user.
    sync_status = query(
        "SELECT * FROM psn_sync_status WHERE user_id = ?",
        (g.user['id'],), one=True,
    )

    # Build profile info from sync status
    sync_status_dict = dict(sync_status) if sync_status else {}
    psn_profile = {
        'online_id': psn_username,
        'avatar_url': sync_status_dict.get('avatar_url') or None,
        'trophy_level': sync_status_dict.get('trophy_level') or 0,
        'last_sync': sync_status_dict.get('last_full_sync') if sync_status_dict else None
    }

    return render_template('psn_trophies.html',
                         psn_configured=True,
                         psn_username=psn_username,
                         psn_profile=psn_profile,
                         stats=stats,
                         platform_counts=platform_counts,
                         total_games=total_games,
                         available_letters=available_letters)


def _psn_game_filters(search, platform, letter):
    """The WHERE clauses and parameters the PSN game list and "select all"
    share, so the two cannot disagree. Caller-scoped as the first clause so
    every later filter narrows within the user's own library only (Pass 31.1)."""
    where_clauses = ["pg.user_id = ?"]
    params = [g.user['id']]
    if search:
        where_clauses.append("pg.title LIKE ? ESCAPE '\\'")
        params.append(f'%{escape_like(search)}%')
    if platform:
        where_clauses.append("LOWER(pg.platform) = ?")
        params.append(platform.lower())
    if letter:
        if letter == '#':
            where_clauses.append("UPPER(SUBSTR(pg.title, 1, 1)) NOT BETWEEN 'A' AND 'Z'")
        else:
            where_clauses.append("UPPER(SUBSTR(pg.title, 1, 1)) = ?")
            params.append(letter.upper())
    return where_clauses, params


@bp.route('/api/psn/games')
@login_required
def api_psn_games():
    """Paginated PSN games API for the PSN trophies page"""
    try:
        # Clamped: per_page=0 divided by zero below (500), and a page < 1
        # produced a negative OFFSET.
        page = max(request.args.get('page', 1, type=int), 1)
        per_page = max(min(request.args.get('per_page', 60, type=int), 200), 1)
        search = request.args.get('search', '').strip()
        letter = request.args.get('letter', '').strip()
        sort = request.args.get('sort', 'name-asc').strip()
        platform = request.args.get('platform', '').strip()

        where_clauses, params = _psn_game_filters(search, platform, letter)
        where_sql = ' WHERE ' + ' AND '.join(where_clauses)

        # Sort
        sort_map = {
            'name-asc': 'pg.title COLLATE NOCASE ASC',
            'name-desc': 'pg.title COLLATE NOCASE DESC',
            'progress-desc': 'pg.progress DESC, pg.title COLLATE NOCASE ASC',
            'progress-asc': 'pg.progress ASC, pg.title COLLATE NOCASE ASC',
            'recent': 'pg.last_trophy_earned DESC, pg.title COLLATE NOCASE ASC',
            'platform': 'pg.platform ASC, pg.title COLLATE NOCASE ASC',
        }
        order_sql = sort_map.get(sort, sort_map['name-asc'])

        # Count
        count_sql = f"SELECT COUNT(*) as total FROM psn_games pg{where_sql}"
        total = query(count_sql, tuple(params), one=True)['total']

        # Data query with pagination
        offset = (page - 1) * per_page
        data_sql = f"SELECT pg.* FROM psn_games pg{where_sql} ORDER BY {order_sql} LIMIT ? OFFSET ?"
        data_params = params + [per_page, offset]
        rows = query(data_sql, tuple(data_params))

        total_pages = (total + per_page - 1) // per_page if total > 0 else 1

        games = []
        for r in (rows or []):
            games.append({
                'npwr_id': r['npwr_id'],
                'title': r['title'],
                'platform': r['platform'],
                'icon_url': r['icon_url'],
                'progress': r['progress'] or 0,
                'platinum_earned': r['earned_platinum'] or 0,
                'platinum_total': r['total_platinum'] or 0,
                'gold_earned': r['earned_gold'] or 0,
                'gold_total': r['total_gold'] or 0,
                'silver_earned': r['earned_silver'] or 0,
                'silver_total': r['total_silver'] or 0,
                'bronze_earned': r['earned_bronze'] or 0,
                'bronze_total': r['total_bronze'] or 0,
                'trophies_synced': r['trophies_synced'] or 0,
                'last_trophy_earned': r['last_trophy_earned'],
            })

        return jsonify({
            'games': games,
            'total': total,
            'page': page,
            'per_page': per_page,
            'total_pages': total_pages,
            'has_more': page < total_pages,
        })

    except Exception as e:
        logger.error(f"API PSN games error: {e}")
        return jsonify({'error': _('An internal error occurred')}), 500


@bp.route('/api/psn/games/ids')
@login_required
def api_psn_games_ids():
    """Lightweight endpoint returning only npwr_id list for bulk selection"""
    try:
        search = request.args.get('search', '').strip()
        letter = request.args.get('letter', '').strip()
        platform = request.args.get('platform', '').strip()
        filter_type = request.args.get('filter_type', '').strip()

        where_clauses, params = _psn_game_filters(search, platform, letter)

        if filter_type == 'not_synced':
            where_clauses.append("(pg.trophies_synced IS NULL OR pg.trophies_synced = 0)")
        elif filter_type == 'incomplete':
            where_clauses.append("(pg.progress IS NULL OR pg.progress < 100)")

        where_sql = ' WHERE ' + ' AND '.join(where_clauses)
        sql = f"SELECT pg.npwr_id FROM psn_games pg{where_sql} ORDER BY pg.title COLLATE NOCASE ASC"
        rows = query(sql, tuple(params))

        ids = [r['npwr_id'] for r in rows] if rows else []

        return jsonify({'ids': ids, 'count': len(ids)})

    except Exception as e:
        logger.error(f"API PSN games IDs error: {e}")
        return jsonify({'error': _('An internal error occurred')}), 500


def _psn_group_label(gid, stored_name):
    """The heading of a trophy group on the PSN detail page, the same for
    earned and locked trophies: the main set is Base Game; a DLC pack ('001',
    '002', ...) keeps its stored name, else is "DLC Trophy Pack N"."""
    if gid == 'default':
        return 'Base Game'
    if gid.isdigit() and len(gid) == 3:
        if stored_name and stored_name != 'Base Game':
            return stored_name
        return f'DLC Trophy Pack {int(gid)}'
    return stored_name or 'Unknown'


@bp.route('/psn-trophies/<npwr_id>')
@login_required
def psn_trophy_detail(npwr_id):
    """PSN Trophy detail page for a specific game (Pass 31.1 — per user)."""
    psn_game = query(
        "SELECT * FROM psn_games WHERE npwr_id = ? AND user_id = ?",
        (npwr_id, g.user['id']), one=True,
    )
    
    if not psn_game:
        flash(_('PSN game not found'), 'error')
        return redirect(url_for('.psn_trophies'))
    
    psn_game = dict(psn_game)
    
    # Get linked RetroDB game if exists
    game = None
    if psn_game.get('linked_game_id'):
        game_row = game_with_system(psn_game['linked_game_id'])
        if game_row:
            game = dict(game_row)
    
    # Get all trophies for this game
    trophies = query("""
        SELECT * FROM psn_trophies
        WHERE psn_game_id = ?
        ORDER BY group_id, trophy_id
    """, (psn_game['id'],))
    
    trophies_list = [dict(t) for t in trophies] if trophies else []
    
    # Add rarity class to each trophy first
    for t in trophies_list:
        rarity_class, rarity_label = calculate_rarity_class(t.get('rarity'))
        t['rarity_class'] = rarity_class
        t['rarity_label'] = rarity_label
    
    # Get trophy groups ordered
    trophy_groups = query("""
        SELECT DISTINCT group_id, group_name
        FROM psn_trophies
        WHERE psn_game_id = ?
        ORDER BY group_id
    """, (psn_game['id'],))
    # Pass 41.8 — `tg` instead of `g` to avoid shadowing flask.g.
    groups_list = [dict(tg) for tg in trophy_groups] if trophy_groups else []
    
    # Build group order map (default/base game first, then DLC in order)
    # 'default' gets order 0, DLC groups like '001', '002' get 1, 2, etc.
    group_order = {'default': 0}
    dlc_order = 1
    for grp in groups_list:
        gid = grp.get('group_id') or 'default'
        if gid != 'default':
            group_order[gid] = dlc_order
            dlc_order += 1
    
    # Helper to sort by trophy type priority
    def trophy_sort_key(t):
        return (
            t.get('trophy_type') != 'P',
            t.get('trophy_type') != 'G', 
            t.get('trophy_type') != 'S',
            t.get('trophy_id', 0)
        )
    
    # Organize unlocked trophies by group
    unlocked_by_group = {}
    for t in trophies_list:
        if t.get('earned'):
            gid = t.get('group_id') or 'default'
            gname = _psn_group_label(gid, t.get('group_name'))
            if gid not in unlocked_by_group:
                unlocked_by_group[gid] = {'name': gname, 'trophies': [], 'order': group_order.get(gid, 99)}
            unlocked_by_group[gid]['trophies'].append(t)
    
    # Sort trophies within each unlocked group by earned date (newest first)
    for gid in unlocked_by_group:
        unlocked_by_group[gid]['trophies'].sort(key=lambda t: t.get('earned_date') or '', reverse=True)
    
    # Organize locked trophies by group
    locked_by_group = {}
    
    # A game whose platinum is earned but still has locked trophies must have
    # DLC (they cannot be base-game trophies). has_dlc and a debug log use
    # this; both groupings use the stored group_id.
    platinum_earned = any(
        t.get('trophy_type') == 'P' and bool(t.get('earned')) 
        for t in trophies_list
    )
    locked_count = sum(1 for t in trophies_list if not bool(t.get('earned')))
    logger.debug(f"PSN Trophy Detail - platinum_earned: {platinum_earned}, total: {len(trophies_list)}, locked: {locked_count}")
    
    # Debug: log first few trophies to understand data format
    for i, t in enumerate(trophies_list[:5]):
        logger.debug(f"  Trophy {i}: type={t.get('trophy_type')!r}, earned={t.get('earned')!r}, group_id={t.get('group_id')!r}, group_name={t.get('group_name')!r}")
    
    for t in trophies_list:
        if not bool(t.get('earned')):
            raw_gid = t.get('group_id')
            raw_gname = t.get('group_name')
            gid = raw_gid or 'default'
            gname = _psn_group_label(gid, raw_gname)
            
            if gid not in locked_by_group:
                locked_by_group[gid] = {'name': gname, 'trophies': [], 'order': group_order.get(gid, 99)}
            locked_by_group[gid]['trophies'].append(t)
    
    # Sort trophies within each locked group by type priority
    for gid in locked_by_group:
        locked_by_group[gid]['trophies'].sort(key=trophy_sort_key)
    
    # Convert to sorted lists for template
    unlocked_groups = sorted(unlocked_by_group.items(), key=lambda x: x[1]['order'])
    locked_groups = sorted(locked_by_group.items(), key=lambda x: x[1]['order'])
    
    # Also keep flat lists for stats/backwards compatibility
    unlocked_trophies = [t for t in trophies_list if t.get('earned')]
    locked_trophies = [t for t in trophies_list if not t.get('earned')]
    
    # Calculate stats
    stats = {
        'earned': psn_game.get('earned_trophies', 0),
        'total': psn_game.get('total_trophies', 0),
        'platinum_earned': psn_game.get('earned_platinum', 0),
        'platinum_total': psn_game.get('total_platinum', 0),
        'gold_earned': psn_game.get('earned_gold', 0),
        'gold_total': psn_game.get('total_gold', 0),
        'silver_earned': psn_game.get('earned_silver', 0),
        'silver_total': psn_game.get('total_silver', 0),
        'bronze_earned': psn_game.get('earned_bronze', 0),
        'bronze_total': psn_game.get('total_bronze', 0)
    }
    
    # The game has DLC when its trophies sit in more than one stored group, or
    # when its platinum is earned and trophies are still locked.
    has_dlc = (
        len(groups_list) > 1 or
        (platinum_earned and len(locked_trophies) > 0)
    )

    logger.debug(f"PSN Trophy Detail - has_dlc: {has_dlc}, groups_list: {len(groups_list)}")
    logger.debug(f"  locked_by_group keys: {list(locked_by_group.keys())}")
    for gid, gdata in locked_by_group.items():
        logger.debug(f"  Group '{gid}': name='{gdata['name']}', count={len(gdata['trophies'])}")
    
    # Get HLTB data from linked game (shared data source)
    hltb_data = None
    if game and game.get('playtime_estimate'):
        # Parse playtime_estimate string: "Main: Xh | Main+Extras: Yh | 100%: Zh",
        # or RAWG's "Average: Xh"
        playtime_str = game['playtime_estimate']
        times = {'main_story': '--', 'main_extra': '--', 'completionist': '--', 'average': None}
        for part in playtime_str.split(' | '):
            if part.startswith('Main:'):
                times['main_story'] = part.replace('Main:', '').strip()
            elif part.startswith('Main+Extras:'):
                times['main_extra'] = part.replace('Main+Extras:', '').strip()
            elif part.startswith('100%:'):
                times['completionist'] = part.replace('100%:', '').strip()
            elif part.startswith('Average:'):
                times['average'] = part.replace('Average:', '').strip()

        hltb_data = {
            'title': game.get('hltb_match_name'),
            'platform': game.get('hltb_match_platform'),
            'confidence': game.get('hltb_match_confidence'),
            'main_story': times['main_story'],
            'main_extra': times['main_extra'],
            'completionist': times['completionist'],
            'average': times['average'],
            'source': game.get('playtime_source'),
            'reports': game.get('playtime_reports'),
        }

    return render_template('psn_trophy_detail.html',
                         psn_game=psn_game,
                         game=game,
                         unlocked_trophies=unlocked_trophies,
                         locked_trophies=locked_trophies,
                         unlocked_groups=unlocked_groups,
                         locked_groups=locked_groups,
                         has_dlc=has_dlc,
                         stats=stats,
                         trophy_groups=groups_list,
                         hltb_data=hltb_data)


# -----------------------------------------------------------------------------
# PSN API ROUTES
# -----------------------------------------------------------------------------

# Pass 48.4 — per-user sync state. A single module-global dict blocked a second
# user from syncing while another's sync ran, and leaked the other user's
# current-game title through the status endpoint. Keyed by user_id; the lock
# guards both the registry and individual state reads.
_psn_sync_states = {}  # user_id -> per-user sync state dict
_psn_sync_lock = threading.Lock()


def _new_psn_sync_state():
    return {
        'running': False,
        'phase': 'idle',
        'total': 0,
        'current': 0,
        'current_game': '',
        'games_synced': 0,
        'images_downloaded': 0,
        'error': None,
    }


def _psn_state_for(user_id):
    """Return the per-user sync state, creating it on first access.
    Caller must hold _psn_sync_lock."""
    return _psn_sync_states.setdefault(user_id, _new_psn_sync_state())


@bp.route('/api/psn/sync', methods=['POST'])
@editor_required
def api_psn_sync_all():
    """Start PSN trophy sync as a background job"""
    uid = g.user['id']

    with _psn_sync_lock:
        state = _psn_state_for(uid)
        if state['running']:
            return error(_('Sync already in progress'), 409)
        state.update({
            'running': True, 'phase': 'connecting', 'total': 0, 'current': 0,
            'current_game': 'Connecting to PSN...', 'games_synced': 0,
            'images_downloaded': 0, 'error': None
        })

    # Sign in outside the lock: every status poll waits on it (PASS-59-243).
    # `running` is already set, so a second click is refused meanwhile.
    psnawp, psn_error = get_psn_client()
    if psn_error:
        with _psn_sync_lock:
            state.update({'running': False, 'phase': 'idle', 'current_game': ''})
        return error(psn_error, 400)

    # Pass 27.2 — capture the dispatching user's id; the worker thread has
    # no Flask request context to read g.user from.
    t = threading.Thread(
        target=_run_psn_full_sync, args=(psnawp, uid), daemon=True,
    )
    t.start()

    return success(started=True)


def psn_sync_running():
    """Whether any user's full PSN sync is running: a plain thread, so it is
    not in job_queue."""
    with _psn_sync_lock:
        return any(state['running'] for state in _psn_sync_states.values())


@bp.route('/api/psn/sync/status')
@login_required
def api_psn_sync_status():
    """Get current PSN full sync progress"""
    with _psn_sync_lock:
        state = dict(_psn_state_for(g.user['id']))
    return jsonify({'success': True, **state})


def _run_psn_full_sync(psnawp, user_id):
    """Background worker for full PSN sync with image downloads.

    Pass 27.2 — `user_id` is required: the sync writer needs to scope
    psn_sync_status by `WHERE user_id = ?` so two PSN-connected accounts
    don't overwrite each other's `last_full_sync` / avatar / trophy_level.
    """
    with _psn_sync_lock:
        state = _psn_state_for(user_id)

    try:
        client = psnawp.me()
        username = client.online_id

        with _psn_sync_lock:
            state['phase'] = 'fetching'
            state['current_game'] = 'Fetching game list from PSN...'

        # Fetch trophy level and avatar URL from PSN profile
        # None while unknown, so a failed call keeps the stored value.
        trophy_level = None
        avatar_url = None
        try:
            summary = client.trophy_summary()
            trophy_level = summary.trophy_level or None
        except Exception as e:
            logger.warning(f"Could not fetch PSN trophy summary: {e}")
        try:
            profile = client.get_profile_legacy()
            avatars = profile.get('avatarUrls', [])
            if avatars:
                # Use the largest avatar available
                remote_avatar = avatars[-1].get('avatarUrl') or avatars[0].get('avatarUrl')
                if remote_avatar:
                    from services.jobs.base import _download_psn_avatar
                    # Mirror to /static so the browser can render it without
                    # hitting PSN's UA-restricted CDN. Fall back to the remote
                    # URL if the download fails — broken images are no worse
                    # than what we had before.
                    avatar_url = _download_psn_avatar(username, remote_avatar) or remote_avatar
        except Exception as e:
            logger.warning(f"Could not fetch PSN avatar: {e}")

        trophy_titles = list(client.trophy_titles())
        total = len(trophy_titles)
        with _psn_sync_lock:
            state['total'] = total
            state['phase'] = 'syncing'

        # Use shared connection factory for consistent PRAGMAs (WAL, 30s busy_timeout, etc.)
        from services.jobs.base import _get_conn, _commit_with_retry
        conn = _get_conn()

        try:
            # Pass 27.2 — user_id is the conflict key (UNIQUE index from
            # migration 006). The id column stays for legacy compat but is
            # no longer the singleton handle.
            conn.execute("""
                INSERT INTO psn_sync_status
                    (user_id, username, sync_in_progress, last_full_sync, trophy_level, avatar_url)
                VALUES (?, ?, 1, datetime('now'), ?, ?)
                ON CONFLICT(user_id) WHERE user_id IS NOT NULL DO UPDATE SET
                    username = excluded.username,
                    sync_in_progress = excluded.sync_in_progress,
                    last_full_sync = excluded.last_full_sync,
                    trophy_level = COALESCE(excluded.trophy_level, trophy_level),
                    avatar_url = COALESCE(excluded.avatar_url, avatar_url)
            """, (user_id, username, trophy_level, avatar_url))
            _commit_with_retry(conn)

            # Pre-fetch all PS games for linking
            all_ps_games = conn.execute(f"""
                SELECT g.id, g.title, s.folder FROM games g
                JOIN systems s ON g.system_id = s.id
                WHERE s.folder IN {_PS_FOLDERS_SQL}
            """).fetchall()

            # Each title is cleaned and indexed once, not once per trophy title.
            all_ps_games = _psn_link_candidates(
                [(row['id'], row['folder'], row['title']) for row in all_ps_games])

            platform_map = {'PS3': 'ps3', 'PS4': 'ps4', 'PS5': 'ps5', 'PSVITA': 'psvita', 'PS Vita': 'psvita'}

            for i, title in enumerate(trophy_titles):
                with _psn_sync_lock:
                    state['current'] = i + 1

                try:
                    npwr_id = title.np_communication_id
                    with _psn_sync_lock:
                        state['current_game'] = title.title_name

                    platform = extract_psn_platform(title)
                    icon_url = title.title_icon_url if hasattr(title, 'title_icon_url') else None

                    # Find linked game (background-safe, uses pre-fetched data)
                    linked_game_id = _psn_link_for(
                        title.title_name, platform_map.get(platform, ''), all_ps_games)

                    upsert_psn_title(conn, user_id, title, platform, icon_url, linked_game_id)

                    # Commit before the icon download: holding the write lock
                    # across downloads made other saves fail with "database
                    # is locked" during a first sync (PASS-59-381).
                    _commit_with_retry(conn)

                    # Download game icon
                    if icon_url:
                        result = download_psn_trophy_image(npwr_id, icon_url)
                        if result:
                            with _psn_sync_lock:
                                state['images_downloaded'] += 1

                    with _psn_sync_lock:
                        state['games_synced'] += 1

                except Exception as game_error:
                    logger.warning(f"Error syncing PSN game {title.title_name}: {game_error}")
                    continue

            # Final commit for remaining games + sync status update
            with _psn_sync_lock:
                games_synced = state['games_synced']
            conn.execute("""
                UPDATE psn_sync_status SET sync_in_progress = 0, total_games = ?
                WHERE user_id = ?
            """, (games_synced, user_id))
            _commit_with_retry(conn)
        finally:
            conn.close()

        with _psn_sync_lock:
            state['phase'] = 'complete'
            state['running'] = False

    except Exception as e:
        logger.error(f"PSN sync error: {e}")
        with _psn_sync_lock:
            state['phase'] = 'error'
            state['error'] = 'PSN sync failed. Check logs for details.'
            state['running'] = False
        try:
            from services.jobs.base import _get_conn as _get_err_conn
            err_conn = _get_err_conn()
            err_conn.execute(
                "UPDATE psn_sync_status SET sync_in_progress = 0 WHERE user_id = ?",
                (user_id,),
            )
            err_conn.commit()
            err_conn.close()
        except Exception:
            pass  # Best-effort cleanup during error recovery


@bp.route('/api/psn/sync/<npwr_id>', methods=['POST'])
@editor_required
def api_psn_sync_game(npwr_id):
    """Sync trophies for a specific PSN game"""
    if not is_valid_npwr_id(npwr_id):
        return error(_('Invalid npwr_id'), 400)
    psnawp, psn_error = get_psn_client()
    
    if psn_error:
        return error(psn_error, 400)
    
    # Get PSN game from database (Pass 31.1 — scope to caller).
    user_id = g.user['id']
    psn_game = query(
        "SELECT * FROM psn_games WHERE npwr_id = ? AND user_id = ?",
        (npwr_id, user_id), one=True,
    )

    if not psn_game:
        return error(_('Game not found'), 404)
    
    psn_game = dict(psn_game)
    
    try:
        client = psnawp.me()
        
        # Sony sends the list a page at a time: stop at the game.
        target_title = next((title for title in client.trophy_titles()
                             if title.np_communication_id == npwr_id), None)

        if not target_title:
            return error(_('Game not found in your PSN trophy list'), 404)
        
        counts = psn_trophy_counts(target_title)
        # The reply reports what is stored after the write: an unknown count
        # keeps the old value.
        progress, total_earned, total_trophies = (
            psn_game[c] if counts[c] is None else counts[c]
            for c in ('progress', 'earned_trophies', 'total_trophies'))

        try:
            conn = get_db()
            try:
                trophies_synced = save_psn_game_trophies(
                    client, npwr_id, psn_game, target_title, conn, user_id)
            finally:
                conn.close()
        except PSNNoPlatformError:
            logger.info(f"No trophy list for {npwr_id}: PSN lists no console for it")
            return error(_('Trophy counts were updated. PlayStation lists no console '
                           'for this game, so it has no trophy list to fetch.'), 422)
        except PSNTrophyListError as te:
            logger.warning(f"Could not sync individual trophies for {npwr_id}: {te}")
            # The counts are saved, but the trophies are not: say so, and
            # leave the game unmarked so it is synced again (PASS-59-381).
            return error(_('Trophy counts were updated, but the trophy list '
                           'could not be fetched from PlayStation. Try again later.'), 502)

        return success(
            progress=progress,
            earned=total_earned,
            total=total_trophies,
            trophies_synced=trophies_synced,
            message=f'Synced {target_title.title_name}: {total_earned}/{total_trophies} trophies ({progress}%)',
        )
        
    except PSNAWPNotFoundError:
        return error(_('Game not found on PSN'), 404)
    except Exception as e:
        logger.error(f"PSN game sync error for {npwr_id}: {e}")
        return error(_('An internal error occurred'), 500)


@bp.route('/api/psn/link-game', methods=['POST'])
@editor_required
def api_psn_link_game():
    """Link a PSN game to a RetroDB game (Pass 31.6 — owner-scoped)."""
    data = json_body()
    npwr_id = data.get('npwr_id')
    game_id = data.get('game_id')

    if not npwr_id:
        return error(_('Missing npwr_id'), 400)

    # Only the caller's own row: another person's title changes nothing,
    # so say so instead of answering success.
    if not query("SELECT 1 FROM psn_games WHERE npwr_id = ? AND user_id = ?",
                 (npwr_id, g.user['id']), one=True):
        return error(_('PSN game not found'), 404)

    try:
        execute("""
            UPDATE psn_games
            SET linked_game_id = ?, link_set_by_hand = 1
            WHERE npwr_id = ? AND user_id = ?
        """, (game_id if game_id else None, npwr_id, g.user['id']))

        return success()

    except Exception:
        return error(_('An internal error occurred'), 500)


@bp.route('/api/psn/search-games')
@login_required
def api_psn_search_games():
    """Search RetroDB games for manual linking from PSN trophy pages"""
    search_query = request.args.get('q', '').strip()

    if not search_query or len(search_query) < 2:
        return jsonify({'results': []})

    try:
        # Search across all PlayStation systems by default
        search_term = f"%{escape_like(search_query)}%"
        games = query(f"""
            SELECT g.id, g.title, g.boxart, s.name as system_name, s.folder as system_folder
            FROM games g
            JOIN systems s ON g.system_id = s.id
            WHERE g.title LIKE ? ESCAPE '\\'
            ORDER BY
                CASE WHEN s.folder IN {_PS_FOLDERS_SQL} THEN 0 ELSE 1 END,
                g.title COLLATE NOCASE
            LIMIT 20
        """, (search_term,))

        results = []
        if games:
            # Pass 41.8 — `game` instead of `g` to avoid shadowing flask.g
            # (this loop runs inside a request handler that does access
            # flask.g via @login_required's get_current_user).
            for game in games:
                results.append({
                    'id': game['id'],
                    'title': game['title'],
                    'system': game['system_name'],
                    'folder': game['system_folder'],
                    'boxart': game['boxart']
                })

        return jsonify({'results': results})

    except Exception as e:
        logger.error(f"PSN game search error: {e}")
        return jsonify({'results': [], 'error': _('An internal error occurred')})


@bp.route('/api/psn/edit-group-name', methods=['POST'])
@editor_required
def api_psn_edit_group_name():
    """Edit a trophy group name (Pass 31.6 — owner-scoped)."""
    data = json_body()
    npwr_id = data.get('npwr_id')
    group_id = data.get('group_id')
    new_name = data.get('name', '').strip()

    if not npwr_id or not group_id:
        return error(_('Missing npwr_id or group_id'), 400)

    if not new_name:
        return error(_('Name cannot be empty'), 400)

    try:
        user_id = g.user['id']
        psn_game = query(
            "SELECT id FROM psn_games WHERE npwr_id = ? AND user_id = ?",
            (npwr_id, user_id), one=True,
        )
        if not psn_game:
            return error(_('PSN game not found'), 404)

        psn_game_id = psn_game['id']

        # Update all trophies in this group with the new name
        execute("""
            UPDATE psn_trophies
            SET group_name = ?, group_name_set_by_hand = 1
            WHERE psn_game_id = ? AND group_id = ? AND user_id = ?
        """, (new_name, psn_game_id, group_id, user_id))
        
        logger.info(f"Updated group name for {npwr_id} group {group_id} to '{new_name}'")
        
        return success(name=new_name)
        
    except Exception as e:
        logger.error(f"Error updating group name: {e}")
        return error(_('An internal error occurred'), 500)


@bp.route('/api/psn/status')
@login_required
def api_psn_status():
    """Get PSN configuration and sync status"""
    # Check if library is available
    if not PSNAWP_AVAILABLE:
        return jsonify({
            'success': False,
            'configured': False,
            'error': _('PSNAWP library not installed. Run: pip install psnawp')
        })

    psn_username = psn_setting('psn_username')
    psn_npsso = psn_setting('psn_npsso')

    configured = bool(psn_username and psn_npsso)

    if not configured:
        return success(
            configured=False,
            username='',
            game_count=0,
        )

    # Test the connection (uses token cache)
    try:
        psnawp, psn_error = create_psn_client(psn_npsso)
        if psn_error:
            return jsonify({
                'success': False,
                'configured': True,
                'error': psn_error
            })
        client = psnawp.me()
        online_id = client.online_id

        # Get game count
        try:
            titles = list(client.title_stats())
            game_count = len(titles)
        except (requests.RequestException, OSError, ValueError) as e:
            logger.warning(f"Failed to fetch PSN title stats: {e}")
            game_count = 0

        return success(
            configured=True,
            username=online_id,
            game_count=game_count,
        )
    except Exception:
        return jsonify({
            'success': False,
            'configured': True,
            'error': _('An internal error occurred')
        })


@bp.route('/api/psn/token-info')
@login_required
def api_psn_token_info():
    """Say whether the user must act on their PSN sign-in (PASS-59-111).

    Only a refused NPSSO needs the user. Sony's 10-day session is not
    reported: when it lapses, the next request signs in again from the NPSSO.
    """
    cached = load_psn_tokens()
    if not cached:
        return jsonify({'has_token': False, 'refused': False})

    refused_at = cached.get('npsso_refused_at')
    if refused_at:
        return jsonify({'has_token': False, 'refused': True, 'refused_at': refused_at})

    return jsonify({'has_token': True, 'refused': False})


@bp.route('/api/psn/save-npsso', methods=['POST'])
@login_required
def api_psn_save_npsso():
    """Quick-save NPSSO token from the setup wizard (saves + tests in one step)."""
    data = json_body()
    npsso = (data.get('npsso') or '').strip()
    username = (data.get('username') or '').strip()

    if not npsso:
        return error(_('No NPSSO token provided'), 400)

    from services.database import get_request_db
    db = get_request_db()
    row = db.execute("SELECT psn_npsso FROM user_settings WHERE user_id = ?",
                     (g.user['id'],)).fetchone()
    # The box shows only a mask of the stored token: testing it as it
    # stands tests the stored one (PASS-59-295).
    from routes.scraper import is_masked_sentinel
    if is_masked_sentinel(npsso):
        npsso = (row[0] if row else None) or ''
        if not npsso:
            return error(_('No NPSSO token provided'), 400)
    is_new = not row or row[0] != npsso

    # A new token signs in by itself; otherwise the cached session would
    # answer and the token would go unused until it expired. Nothing is saved
    # until the sign-in works, so a refused token leaves a working one alone
    # (PASS-59-111).
    psnawp, psn_error = create_psn_client(npsso, use_cache=not is_new)
    if psn_error:
        return error(psn_error, 400)

    try:
        online_id = psnawp.me().online_id
        db.execute("UPDATE user_settings SET psn_npsso = ?, psn_username = ? WHERE user_id = ?",
                   (npsso, username or online_id or '', g.user['id']))
        db.commit()
        return success(username=online_id or username)
    except Exception as e:
        # PASS-59-114 — the exception text stays in the log, not the reply.
        logger.error(f"PSN NPSSO save failed: {e}")
        return error(_('Could not connect to PSN'), 502)


# -----------------------------------------------------------------------------
# PSN BULK REFRESH API ROUTES
# -----------------------------------------------------------------------------

@bp.route('/api/psn/bulk-refresh/start', methods=['POST'])
@editor_required
def api_psn_bulk_refresh_start():
    """Start a bulk PSN trophy refresh job"""
    from services.jobs import psn_refresh_job

    data = json_body()
    npwr_ids = data.get('npwr_ids', [])
    return_url = data.get('return_url', '/psn-trophies')

    if not npwr_ids:
        return error(_('No games selected'), 400)

    # Get user's NPSSO token
    npsso = psn_setting('psn_npsso')

    if not npsso:
        return error(_('PSN NPSSO not configured'), 400)

    result = psn_refresh_job.start(npwr_ids, npsso, return_url, user_id=g.user['id'])
    return job_reply(result)


@bp.route('/api/psn/bulk-refresh/status')
@login_required
def api_psn_bulk_refresh_status():
    """Get status of PSN bulk refresh job.

    The progress fields are shared -- any signed-in user may see THAT a
    refresh is running, which the nav badge and toast both need. The game
    being refreshed and the error are the owner's (status_for_viewer).
    """
    from services.jobs import psn_refresh_job
    from services.jobs.base import status_for_viewer
    status = status_for_viewer(psn_refresh_job, g.user['id'])
    # `success` is the reply flag; the job's success count goes out as
    # `success_count` (PASS-59-431).
    status['success_count'] = status.pop('success', 0)
    return jsonify({**status, 'success': True})


# The three control routes pass the caller's id so the job can refuse a
# request from someone who does not own the running refresh (2026-09-01).
@bp.route('/api/psn/bulk-refresh/pause', methods=['POST'])
@editor_required
def api_psn_bulk_refresh_pause():
    """Pause the PSN bulk refresh job"""
    from services.jobs import psn_refresh_job
    return jsonify(psn_refresh_job.pause(caller_id=g.user['id']))


@bp.route('/api/psn/bulk-refresh/resume', methods=['POST'])
@editor_required
def api_psn_bulk_refresh_resume():
    """Resume the PSN bulk refresh job"""
    from services.jobs import psn_refresh_job
    return jsonify(psn_refresh_job.resume(caller_id=g.user['id']))


@bp.route('/api/psn/bulk-refresh/cancel', methods=['POST'])
@editor_required
def api_psn_bulk_refresh_cancel():
    """Cancel the PSN bulk refresh job"""
    from services.jobs import psn_refresh_job
    return jsonify(psn_refresh_job.cancel(caller_id=g.user['id']))



