# =============================================================================
# RETRODB - Game Search & Comparison Routes
# =============================================================================
# External scraper search, local-library search, similar-games recommendations,
# and side-by-side game comparison.
# =============================================================================

import logging
import re

from flask import Blueprint, render_template, request
from flask_babel import gettext as _

from services.api_helpers import handle_api_errors, success, error
from services.auth import login_required, permission_required
from services.database import query
from services.game_query import HAS_SYSTEM_SQL, escape_like, listed_sql, whole_value_param, whole_value_sql
from services.normalization import split_names

logger = logging.getLogger(__name__)

bp = Blueprint('games_search', __name__)

# Scraper manager with graceful fallback when scrapers are unavailable
try:
    from scraper.scraper_manager import scraper_manager
    search_games = scraper_manager.search_games
except ImportError:
    def search_games(*args, **kwargs):
        return []


# The editor's search answers after this long and names the sources still
# searching (PASS-59-387, user 2026-12-08).
SEARCH_DEADLINE_S = 5


@bp.route('/api/games/search')
@permission_required('scrape')   # asks every scraper: spends their allowance (PASS-59-363)
@handle_api_errors
def api_search_games():
    """Search games API for scraping."""
    title = request.args.get('title', '')
    system = request.args.get('system', '')
    folder = request.args.get('folder', '')

    if not title:
        return error(_('Title required'), 400)

    from services.game_utils import strip_rom_tags
    clean_title = strip_rom_tags(title)
    clean_title = re.sub(r'\s+', ' ', clean_title).strip()

    if len(clean_title) < 2:
        clean_title = title

    from services.game_utils import arcade_search_title, is_arcade_set
    if is_arcade_set(folder):
        clean_title = arcade_search_title(clean_title)

    late = []
    results = search_games(clean_title, system, system_folder=folder, limit=15,
                           deadline=SEARCH_DEADLINE_S, late=late,
                           mobygames_single_try=True)

    rom_path = request.args.get('rom_path', '')
    if rom_path and results:
        from services.game_utils import extract_filename_hints
        from services.jobs.bulk_scrape import _extract_year_from_result
        hints = extract_filename_hints(rom_path)
        hint_year = hints.get('year')
        if hint_year:
            for r in results:
                result_year = _extract_year_from_result(r)
                if result_year and result_year == hint_year:
                    r['score'] = r.get('score', 0) + 50

    return success(results=results, late=late)


@bp.route('/api/games/find')
@login_required
def api_local_search_games():
    """Search local game library by title. Used by lists, compare, etc."""
    q = request.args.get('q', '').strip()
    # Floor at 1: SQLite reads a negative LIMIT as "no limit", so
    # ?limit=-1 returned the whole library.
    limit = min(max(request.args.get('limit', 20, type=int), 1), 50)

    if not q or len(q) < 2:
        return success(games=[])

    escaped_q = escape_like(q)
    games_list = query(f"""
        SELECT g.id, g.title, g.boxart, s.name AS system_name
        FROM games g
        LEFT JOIN systems s ON g.system_id = s.id
        WHERE g.title LIKE ? ESCAPE '\\' COLLATE NOCASE AND {listed_sql('g')}
        ORDER BY g.title COLLATE NOCASE, g.id
        LIMIT ?
    """, (f'%{escaped_q}%', limit))

    return success(games=games_list or [])


@bp.route('/api/games/<int:game_id>/similar')
@login_required
def api_similar_games(game_id):
    """Find similar games based on genre, developer, and franchise."""
    try:
        game = query("SELECT genre, developer, franchise, system_id, version_group_id "
                     "FROM games WHERE id = ?", [game_id], one=True)
        if not game:
            return success(games=[])

        similar = []
        seen_ids = {game_id}
        # A version group is one game: the game's own versions are not
        # "similar", and another game shows once (PASS-59-249).
        seen_groups = {game['version_group_id']} if game['version_group_id'] else set()
        listed = f"{listed_sql('g')} AND {HAS_SYSTEM_SQL}"

        def _take(matches, reason, most=5):
            taken = 0
            for m in matches:
                group = m['version_group_id']
                if taken == most:
                    break
                if m['id'] in seen_ids or (group and group in seen_groups):
                    continue
                taken += 1
                similar.append({'id': m['id'], 'title': m['title'], 'boxart': m['boxart'],
                                'system_name': m['system_name'], 'reason': reason})
                seen_ids.add(m['id'])
                if group:
                    seen_groups.add(group)

        # Only columns idx_games_list_name holds, and a + before the sorted title
        # to keep SQLite off the title index: neither way reads a game row.
        columns = ("g.id, g.title, g.boxart, g.version_group_id, "
                   "(SELECT name FROM systems WHERE id = g.system_id) AS system_name")

        # Match by franchise first (strongest signal)
        if game['franchise']:
            franchises = [f.strip() for f in game['franchise'].split(',') if f.strip()]
            for franchise in franchises[:2]:
                _take(query(f"""
                    SELECT {columns}
                    FROM games g
                    WHERE {whole_value_sql('g.franchise')} AND g.id != ? AND {listed}
                    ORDER BY +g.title, g.id LIMIT 10
                """, [whole_value_param(franchise), game_id]), f'Same franchise: {franchise}')

        # Match by genre + developer
        if game['genre'] and game['developer']:
            genres = [g.strip() for g in game['genre'].split(',') if g.strip()]
            devs = split_names(game['developer'])
            if genres and devs:
                _take(query(f"""
                    SELECT {columns}
                    FROM games g
                    WHERE {whole_value_sql('g.genre')} AND {whole_value_sql('g.developer')}
                      AND g.id != ? AND {listed}
                    ORDER BY +g.title, g.id LIMIT 10
                """, [whole_value_param(genres[0]), whole_value_param(devs[0]), game_id]),
                    'Same genre & developer')

        # Match by genre on same system (weaker signal, fill remaining)
        if len(similar) < 8 and game['genre']:
            genres = [g.strip() for g in game['genre'].split(',') if g.strip()]
            if genres:
                # Materialise the set once; placeholders and bind values must
                # iterate the same sequence (set iteration order is unstable).
                seen_ids_list = list(seen_ids)
                placeholders = ','.join(['?'] * len(seen_ids_list))
                _take(query(f"""
                    SELECT {columns}
                    FROM games g
                    WHERE {whole_value_sql('g.genre')} AND g.system_id = ?
                      AND g.id NOT IN ({placeholders}) AND {listed}
                    ORDER BY RANDOM() LIMIT ?
                """, [whole_value_param(genres[0]), game['system_id']] + seen_ids_list
                    + [2 * (8 - len(similar))]), 'Similar genre on same system',
                    most=8 - len(similar))

        return success(games=similar[:8])
    except Exception as e:
        logger.error("Similar games error: %s", e, exc_info=True)
        return error(_('An internal error occurred'), 500)


@bp.route('/compare')
@login_required
def compare_games_page():
    """Side-by-side game comparison page."""
    game_ids = request.args.getlist('id', type=int)[:2]
    games = []
    if game_ids:
        placeholders = ','.join('?' for _ in game_ids)
        rows = query(f"""
            SELECT g.*, s.name AS system_name, s.folder AS system_folder
            FROM games g
            JOIN systems s ON g.system_id = s.id
            WHERE g.id IN ({placeholders})
        """, tuple(game_ids))
        by_id = {r['id']: r for r in rows}
        games = [by_id[gid] for gid in game_ids if gid in by_id]
    return render_template('compare_games.html', games=games)
