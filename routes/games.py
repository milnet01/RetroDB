# =============================================================================
# RETRODB - Games Blueprint
# =============================================================================
# Handles game pages, game API endpoints, and game management.
# =============================================================================

from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash, g, make_response, abort
from flask_babel import get_locale, gettext as _, ngettext
from scraper.service_limits import AI_SOURCES
from services.service_stop_text import stop_sentences
import hashlib
import os
from collections import Counter
import json
import logging
from datetime import datetime, timezone

import config
import settings_manager
from services.database import query, execute, safe_column
from services.auth import login_required, editor_required, has_permission, permission_required
from services.api_helpers import handle_api_errors, success, error
from services.game_utils import (
    reset_game_title_from_filename,
    get_ra_supported_systems,
    get_preferred_rating, get_all_ratings,
    normalize_players_value,
    RATING_COLUMNS, RATING_SYSTEMS, RATING_SYSTEM_KEYS, PLATFORM_NAME_MAP,
)
from services.field_sources import (
    HAND_EDITED_FIELDS, ai_marks, hand_edit_history, rating_board_starts,
)
from services.game_query import (
    get_retroachievements_info, get_trophy_info_for_game,
    get_bonus_discs_for_game, _get_filter_options, _build_games_query,
    invalidate_filter_cache, CARD_SELECT_SQL, MULTI_FILTER_FIELDS,
    listed_sql, one_row_per_group, whole_value_param, whole_value_sql,
)
from services.analytics import invalidate_analytics_cache
from services.normalization import split_names
from services.box_faces import faces_for
from services.box_scans import scans_for
from services.release_dates import display_release_dates
from services.launch_resolver import (has_achievements, keyboard_core, launch_checker,
                                     launch_emulator_name, rom_launch_problem,
                                     rom_problem_checker)
from services.mame_names import BIOS
from services.game_metadata_service import (
    build_game_card,
    apply_hybrid_metadata_to_game,
    normalize_game_edit, cross_map_ratings, edit_title_lock,
    refused_release_date,
    import_source_for_rom_path,
)
from services.game_query import load_game
from services.hltb_service import HLTBError, hand_typed_times, save_manual_times
from services.playtime import playtime_boxes
from services import apply_progress, game_status, rpcs3_compat, upscale_queue

# The completion-status whitelist, shared by the single-edit endpoint
# (api_update_completion) and bulk edit (Pass 48.5). Each person's status
# lives in user_game_status (PASS-59-332).
VALID_COMPLETION_STATUSES = game_status.STATUSES

# How the game page's search message names each source a result came from.
_SOURCE_NAMES = {
    'esde': 'ES-DE', 'thegamesdb': 'TGDB', 'igdb': 'IGDB', 'rawg': 'RAWG',
    'mobygames': 'MobyGames', 'screenscraper': 'ScreenScraper',
    # scrape_screenscraper.py labels its own results 'ScreenScraper'.
    'ScreenScraper': 'ScreenScraper',
}
from services.achievement_linking import (
    build_rpcs3_trophy_map, lookup_rpcs3_info,
)
from services import game_media_service
from services.game_media_service import (
    ALLOWED_IMAGE_EXT, ALLOWED_VIDEO_EXT, image_dir,
    remove_media_file, save_upload, save_screenshots,
)
from services.image_utils import media_folder
from services.media_cleanup import shown_screenshots
from services.media_paths import video_dir

logger = logging.getLogger(__name__)

bp = Blueprint('games', __name__)

def _flash_picture_refused(files):
    """Say why a chosen picture was not saved: too large, or no picture."""
    limit = game_media_service.MAX_IMAGE_SIZE
    if any(f.stream.seek(0, 2) > limit for f in files):
        flash(_('File too large (> %(max)s MB).', max=limit // (1024 * 1024)), "error")
    else:
        flash(_('Invalid image file'), "error")


def _as_stored(value):
    """A column value for comparing: NULL and '' are one."""
    return '' if value is None else str(value)


def _as_posted(value):
    """A form value for comparing: browsers send a textarea's lines as CRLF."""
    return str(value).replace('\r\n', '\n').strip()


def _edit_loaded_from_form():
    """The text values the edit window was opened with, {} when not sent."""
    try:
        loaded = json.loads(request.form.get('edit_loaded') or '{}')
    except ValueError:
        return {}
    return loaded if isinstance(loaded, dict) else {}


# The game fields the edit window changes as text: the form POST on the game
# page and the JSON edit route both take exactly these.
EDITABLE_FIELDS = (
    'title', 'sort_title', 'franchise', 'similar_games', 'edition',
    'release_date', 'region', 'publisher', 'developer',
    'genre', 'modes', 'players', 'units_sold', 'campaign', 'game_structure', 'perspective', 'dimension',
    'controller_support', 'save_type', 'other_platforms',
    *RATING_COLUMNS,
    'description',
)

# Scraper manager with graceful fallback when scrapers are unavailable.
# The apply path is served by services.game_metadata_service (imported above)
# so routes/games.py and both bulk-scrape sites share one code path. Search
# stays on the manager — it's an orchestration concern, not merge.
try:
    from scraper.scraper_manager import scraper_manager
    search_games = scraper_manager.search_games
except ImportError:
    def search_games(*args, **kwargs):
        return []


# The Library and console page headers. PASS-59-106: a version group is one
# game (in total_games and total_missing), and total_roms counts rows. A BIOS
# set is not counted (PASS-59-227).
_LIST_COUNTS_SQL = f"""
    SELECT
        COUNT(DISTINCT CASE WHEN COALESCE(is_bonus_disc, 0) = 0
                            THEN COALESCE(version_group_id, -id) END) AS total_games,
        COUNT(CASE WHEN COALESCE(is_bonus_disc, 0) = 0 THEN 1 END) AS total_roms,
        COUNT(DISTINCT CASE WHEN scraped = 0 AND COALESCE(is_bonus_disc, 0) = 0
                            THEN COALESCE(version_group_id, -id) END) AS total_missing,
        COUNT(CASE WHEN is_bonus_disc = 1 THEN 1 END) AS bonus_count
    FROM games
    WHERE COALESCE(arcade_category, '') != '{BIOS}'
"""


def _select_all_cap():
    """Most ids Select all and Previous / Next read (Pass 25.8)."""
    return 20 * int(getattr(config, 'MAX_LIST_ROWS', 500))


@bp.route('/games')
@login_required
def all_games():
    """All games listing page — lightweight shell, data loaded via /api/games"""
    try:
        systems = query(f"""
            SELECT s.*, COUNT(g.id) AS rom_count
            FROM systems s
            LEFT JOIN games g ON s.id = g.system_id
                AND COALESCE(g.arcade_category, '') != '{BIOS}'
            GROUP BY s.id
            HAVING rom_count > 0
            ORDER BY s.name COLLATE NOCASE
        """)

        counts = query(_LIST_COUNTS_SQL, one=True)
        total_games = counts['total_games']
        total_roms = counts['total_roms']
        total_missing = counts['total_missing']
        bonus_count = counts['bonus_count']

        ra_systems = get_ra_supported_systems()
        filter_options = _get_filter_options()

        # Get available first letters for alphabet nav
        letter_rows = query(f"""
            SELECT DISTINCT UPPER(SUBSTR(COALESCE(g.sort_title, g.title), 1, 1)) AS letter
            FROM games g
            WHERE {listed_sql('g')}
            ORDER BY letter
        """)
        available_letters = [r['letter'] for r in letter_rows if r['letter']]

        return render_template('all_games.html',
                             systems=systems,
                             total_games=total_games,
                             total_roms=total_roms,
                             total_missing=total_missing,
                             bonus_count=bonus_count,
                             ra_systems=ra_systems,
                             filter_options=filter_options,
                             available_letters=available_letters)
    except Exception as e:
        logger.error(f"All games error: {e}", exc_info=True)
        abort(500)


def _add_can_launch(games, rows):
    """PASS-59-91 §4.5 — mark each card the caller can start from the list:
    they hold the launch permission, the game's emulator mapping resolves, and
    its ROM passes the launch's own file checks. `games` and `rows` are
    parallel lists."""
    allowed = has_permission(settings_manager.get_setting('launch_required_permission', 'launch'))
    can_launch = launch_checker() if allowed else None
    rom_problem = rom_problem_checker()
    for card, row in zip(games, rows):
        card['can_launch'] = bool(
            can_launch
            and can_launch(row['system_id'], row['emulator_override_id'],
                           has_achievements(row))
            and not rom_problem(row['rom_path']))


def _filter_params(extra=()):
    """The Library's filters from the query string, shared by /api/games
    and /api/games/ids. A multi-value field (PASS-53-11) arrives as a
    repeated param, ?genre=A&genre=B, and becomes a list."""
    single = ('system', 'system_type', 'rating', 'source', 'search', 'letter',
              'show_bonus', 'ra_only', 'not_rating', *extra)
    params = {k: request.args.get(k) for k in single if request.args.get(k)}
    for field in MULTI_FILTER_FIELDS:
        for key in (field, f'not_{field}'):
            values = [v for v in request.args.getlist(key) if v]
            if values:
                params[key] = values
    # PASS-53-2 — the Unscraped filter button
    if request.args.get('unscraped') == '1':
        params['_unscraped'] = True
    # PASS-59-284 — the dashboard's "Games missing box art" opens this
    if request.args.get('no_boxart') == '1':
        params['_no_boxart'] = True
    return params


@bp.route('/api/games')
@login_required
@handle_api_errors
def api_games():
    """Paginated games API for the all-games page"""
    # Floor page at 1: a 0/negative page makes offset = (page-1)*per_page
    # negative, which SQLite clamps to 0 but leaves total_pages/has_more math
    # wrong, silently serving page-1 data for page=0.
    page = max(request.args.get('page', 1, type=int), 1)
    per_page = min(max(request.args.get('per_page', 100, type=int), 1), 200)

    params = _filter_params(extra=('sort',))

    # Count queries — PASS-59-106: `total` counts cards (one per version
    # group), `total_roms` every row, under the same filters.
    count_sql, count_vals = _build_games_query(params, count_only=True)
    total = query(count_sql, tuple(count_vals), one=True)['total']
    roms_sql, roms_vals = _build_games_query(params, count_only=True, group_versions=False)
    total_roms = query(roms_sql, tuple(roms_vals), one=True)['total']

    # Data query with pagination (Pass 31.1 — scope the psn subquery to caller).
    data_sql, data_vals = _build_games_query(params, user_id=g.user['id'])
    offset = (page - 1) * per_page
    data_sql += " LIMIT ? OFFSET ?"
    data_vals.extend([per_page, offset])
    rows = query(data_sql, tuple(data_vals))

    total_pages = (total + per_page - 1) // per_page if total > 0 else 1

    try:
        rpcs3_trophy_map = build_rpcs3_trophy_map(rows)
    except Exception as e:
        logger.debug(f"RPCS3 trophy lookup skipped: {e}")
        rpcs3_trophy_map = {}

    games = [
        build_game_card(row, lookup_rpcs3_info(row, rpcs3_trophy_map))
        for row in rows
    ]
    _add_can_launch(games, rows)
    if any(row['disc_serial'] is None and rpcs3_compat.applies_to(row) for row in rows):
        rpcs3_compat.fill_missing_serials()

    return success(
        games=games,
        total=total,
        total_roms=total_roms,
        page=page,
        per_page=per_page,
        total_pages=total_pages,
        has_more=page < total_pages,
    )



@bp.route('/api/games/ids')
@login_required
@handle_api_errors
def api_games_ids():
    """Lightweight endpoint returning only IDs matching current filters (for bulk select)."""
    params = _filter_params()
    ids_sql, ids_vals = _build_games_query(params, ids_only=True)

    # Pass 25.8 — a cap well past any likely library stops a runaway reply.
    # One row past it tells the page the list was cut (PASS-59-249).
    cap = _select_all_cap()
    rows = query(ids_sql + f" LIMIT {cap + 1}", tuple(ids_vals))
    ids = [r['id'] for r in rows[:cap]]
    if len(rows) <= cap:
        return success(ids=ids, total=len(ids), truncated=False)
    count_sql, count_vals = _build_games_query(params, count_only=True)
    total = query(count_sql, tuple(count_vals), one=True)['total']
    return success(ids=ids, total=total, truncated=True)


@bp.route('/api/games/neighbors')
@login_required
@handle_api_errors
def api_games_neighbors():
    """The games before and after `id` in a Library or console list, under
    that list's filters and sort (the same params as /api/games), for the
    game page's Previous / Next links. A version the list folds into its
    group's card is placed at that card, and a game the filters no longer
    match is placed where it would sit. `found` is False when the game is
    on another console."""
    game_id = request.args.get('id', type=int)
    if not game_id:
        return error(_('No IDs provided'), 400)
    params = _filter_params(extra=('sort',))
    game = query("SELECT system_id FROM games WHERE id = ?", (game_id,), one=True)
    if game and str(game['system_id']) == params.get('system', str(game['system_id'])):
        params['_keep_id'] = game_id
    ids_sql, ids_vals = _build_games_query(params, ids_only=True)
    # Pass 25.8 — the same cap as /api/games/ids.
    ids_sql += f" LIMIT {_select_all_cap()}"
    ids = [r['id'] for r in query(ids_sql, tuple(ids_vals))]

    position = {gid: i for i, gid in enumerate(ids)}
    index = position.get(game_id)
    if index is None:
        siblings = query("""
            SELECT id FROM games
            WHERE version_group_id = (SELECT version_group_id FROM games WHERE id = ?)
        """, (game_id,))
        index = min((position[r['id']] for r in siblings if r['id'] in position), default=None)
    if index is None:
        return success(found=False, total=len(ids))

    def _neighbor(i):
        if not 0 <= i < len(ids):
            return None
        row = query("SELECT id, title FROM games WHERE id = ?", (ids[i],), one=True)
        return {'id': row['id'], 'title': row['title']} if row else None

    return success(found=True, position=index + 1, total=len(ids),
                   prev=_neighbor(index - 1), next=_neighbor(index + 1))


@bp.route('/api/games/card-data')
@login_required
@handle_api_errors
def api_games_card_data():
    """Get card-compatible game data for specific game IDs (for live card refresh)."""
    ids_param = request.args.get('ids', '')
    if not ids_param:
        return error(_('No IDs provided'), 400)

    game_ids = []
    for part in ids_param.split(','):
        part = part.strip()
        if part.isdigit():
            game_ids.append(int(part))
    if not game_ids or len(game_ids) > 50:
        return error(_('Provide 1-50 valid IDs'), 400)

    placeholders = ','.join('?' * len(game_ids))
    sql = f"{CARD_SELECT_SQL} WHERE g.id IN ({placeholders})"
    rows = query(sql, (g.user['id'], g.user['id'], g.user['id'], *game_ids))

    try:
        rpcs3_trophy_map = build_rpcs3_trophy_map(rows)
    except Exception:
        rpcs3_trophy_map = {}

    games = [
        build_game_card(row, lookup_rpcs3_info(row, rpcs3_trophy_map))
        for row in rows
    ]
    _add_can_launch(games, rows)

    # Pass 21.1 — ETag. It is a hash of the reply itself, so every input a
    # card shows is in it: progress, launch setup, ROM files, RPCS3 status
    # (PASS-59-249). Pass 40.5 — the user id is in it too, so one user's
    # browser never serves another user's cards as a 304. CWE-524.
    resp = success(games=games)
    etag_payload = f"cd:{g.user['id']}:".encode() + resp.get_data()
    etag = f'W/"{hashlib.md5(etag_payload, usedforsecurity=False).hexdigest()}"'
    if request.headers.get('If-None-Match') == etag:
        resp = make_response('', 304)
    resp.headers['ETag'] = etag
    resp.headers['Cache-Control'] = 'private, must-revalidate'
    return resp


def _unreadable_date_message():
    """Why an edit with an unreadable release date was not saved."""
    return _("Not saved: the release date could not be read. "
             "Write it as YYYY-MM-DD, YYYY-MM or YYYY.")


@bp.route('/game/<int:game_id>', methods=['GET', 'POST'])
@login_required
def game_detail(game_id):
    """Individual game detail and scraping page"""
    try:
        game = load_game(game_id)

        if not game:
            flash(_("Game not found"), "error")
            return redirect(url_for('games.all_games'))

        # Get full system info
        system = query("SELECT * FROM systems WHERE id = ?", (game['system_id'],), one=True)

        search_results = None
        message = None
        message_category = 'success'

        if request.method == 'POST':
            action = request.form.get('action')

            # Pass 31.8 — the sibling JSON route /api/game/<id>/edit uses
            # @editor_required; this form-POST dispatcher must match it so
            # viewer role can't mutate games by POSTing multipart/form-data.
            if action in ('apply', 'edit_metadata', 'reset') and not has_permission('edit'):
                abort(403)
            # 'search' writes nothing but asks every scraper, spending their
            # allowance, so it needs the scrape permission (PASS-59-363).
            if action == 'search' and not has_permission('scrape'):
                abort(403)

            if action == 'search':
                title = request.form.get('title', game['title'])
                system_name = game['system_name']

                try:
                    logger.info("Searching for: %r on %s", title, system_name)
                    search_results = search_games(title, system_name, limit=10)

                    if not search_results:
                        message = _("No results found. Try modifying the search title.")
                        message_category = 'warning'
                    else:
                        # Every source that answered, so the parts add up to the total.
                        by_source = Counter(_SOURCE_NAMES.get(r.get('source'), r.get('source') or '?')
                                            for r in search_results)
                        message = ngettext('Found %(num)s result (%(sources)s)',
                                           'Found %(num)s results (%(sources)s)',
                                           len(search_results),
                                    sources=', '.join(f'{name}: {n}' for name, n in by_source.items()))
                except Exception as e:
                    message = _("An error occurred during search")
                    message_category = 'error'
                    logger.error(f"Search error: {e}")

            elif action == 'edit_metadata':
                try:
                    # Pass 42.1 — normalize through the shared helper so the
                    # form-POST and JSON edit paths agree on every transform
                    # (strip + empty-as-None, release_date validation, players
                    # coercion, rating cross-map, sort_title auto-generation,
                    # similar_games re-join).  controller_support has a custom
                    # text override that takes priority over the dropdown,
                    # so it is built before the helper runs.
                    controller_support_input = (
                        request.form.get('edit_controller_support_custom', '').strip()
                        or request.form.get('edit_controller_support', '').strip()
                    )
                    # controller_support is set just below; the launch
                    # arguments only the form carries.
                    _form_keys = tuple(k for k in EDITABLE_FIELDS
                                       if k != 'controller_support') + ('launch_args_override',)
                    # A field the form did not send keeps its value; it was
                    # blanked before (PASS-59-242).
                    def _stored(key):
                        value = game[key] if key in game.keys() else None
                        return '' if value is None else str(value)
                    _payload = {
                        k: request.form.get(f'edit_{k}', _stored(k))
                        for k in _form_keys
                    }
                    _payload['controller_support'] = (
                        controller_support_input
                        if ('edit_controller_support' in request.form
                            or 'edit_controller_support_custom' in request.form)
                        else _stored('controller_support'))
                    # A field still as the page showed it was not edited: it
                    # takes what is stored now, which a scrape may have filled
                    # since the page was opened.
                    for k, shown in _edit_loaded_from_form().items():
                        if k in _payload and _as_posted(_payload[k]) == _as_posted(shown):
                            _payload[k] = _stored(k)
                    _normalized = normalize_game_edit(_payload)
                    # Refused before anything is written or uploaded.
                    if refused_release_date(_payload, _normalized, game['release_date']):
                        flash(_unreadable_date_message(), 'error')
                        return redirect(url_for('games.game_detail', game_id=game_id))
                    title = _normalized.get('title') or ''
                    sort_title = _normalized.get('sort_title') or ''
                    publisher = _normalized.get('publisher') or ''
                    developer = _normalized.get('developer') or ''
                    genre = _normalized.get('genre') or ''
                    # Absent only for the stored value sent back unread.
                    release_date = _normalized.get('release_date',
                                                   _payload['release_date'] and game['release_date']) or ''
                    region = _normalized.get('region') or ''
                    franchise = _normalized.get('franchise') or ''
                    other_platforms = _normalized.get('other_platforms') or ''
                    modes = _normalized.get('modes') or ''
                    campaign = _normalized.get('campaign') or ''
                    game_structure = _normalized.get('game_structure') or ''
                    perspective = _normalized.get('perspective') or ''
                    dimension = _normalized.get('dimension') or ''
                    controller_support = _normalized.get('controller_support') or ''
                    players = _normalized.get('players')
                    units_sold = _normalized.get('units_sold')
                    esrb_rating = _normalized.get('esrb_rating') or ''
                    pegi_rating = _normalized.get('pegi_rating') or ''
                    cero_rating = _normalized.get('cero_rating') or ''
                    usk_rating = _normalized.get('usk_rating') or ''
                    acb_rating = _normalized.get('acb_rating') or ''
                    fpb_rating = _normalized.get('fpb_rating') or ''
                    grac_rating = _normalized.get('grac_rating') or ''
                    classind_rating = _normalized.get('classind_rating') or ''
                    china_rating = _normalized.get('china_rating') or ''
                    save_type = _normalized.get('save_type') or ''
                    similar_games = _normalized.get('similar_games') or ''
                    edition = _normalized.get('edition') or ''
                    description = _normalized.get('description') or ''
                    # PASS-59-329 — the 3D box's case; '' lets the builder
                    # choose. A form without the list keeps the stored one.
                    from services.box3d import build as box_build
                    box_case = game['box_case'] or ''
                    if 'edit_box_case' in request.form:
                        picked = request.form.get('edit_box_case', '').strip()
                        if not picked or picked in box_build.case_choices(game['system_folder']):
                            box_case = picked
                    rebuild_box = (box_case != (game['box_case'] or '')
                                   or edition != (game['edition'] or ''))

                    # Pass 44 — multi-emulator launch overrides. INTEGER column,
                    # parsed separately because normalize_game_edit() only
                    # handles strings.
                    # PASS-59-149 — no Launch section (no ROM file to play)
                    # sends neither field; keep what the game has.
                    has_launch_section = 'edit_emulator_override_id' in request.form
                    emu_override_raw = request.form.get('edit_emulator_override_id', '').strip()
                    try:
                        emulator_override_id = int(emu_override_raw) if emu_override_raw else None
                    except ValueError:
                        emulator_override_id = None
                    if not has_launch_section:
                        emulator_override_id = game['emulator_override_id']
                    # PASS-59-53 — the args reach the emulator's argv, so only
                    # manage_settings may change them (PASS-59-64 §4.2).
                    if has_permission('manage_settings') and has_launch_section:
                        launch_args_override = _normalized.get('launch_args_override')
                    else:
                        launch_args_override = game['launch_args_override']

                    boxart_filename = game['boxart']
                    boxart_3d_filename = game['boxart_3d'] if game['boxart_3d'] else ''
                    fanart_filename = game['fanart']
                    logo_filename = game['game_logo'] or ''
                    back_filename = game['boxart_back'] or ''
                    screenshots = game['screenshots'] or ''
                    video_filename = game['video'] if game['video'] else ''

                    # Files go only once the UPDATE below no longer points
                    # at them, so a failed save loses no picture (PASS-59-175):
                    # a ticked removal, and the file an upload replaces. A
                    # file another game or a wishlist item also names stays
                    # (PASS-59-303, PASS-59-370: delete_unshared_media checks).
                    to_delete = []

                    def _drop_later(filename, media_type):
                        to_delete.append((filename, media_type))

                    def _remove(field, media_type, current):
                        if request.form.get(field) == '1' and current:
                            _drop_later(current, media_type)
                            return ''
                        return current

                    boxart_filename = _remove('remove_boxart', 'boxart', boxart_filename)
                    boxart_3d_filename = _remove('remove_boxart_3d', 'boxart_3d', boxart_3d_filename)
                    fanart_filename = _remove('remove_fanart', 'fanart', fanart_filename)
                    logo_filename = _remove('remove_game_logo', 'game_logo', logo_filename)
                    back_filename = _remove('remove_boxart_back', 'boxart_back', back_filename)
                    video_filename = _remove('remove_video', 'video', video_filename)

                    # Uploads go through the scraper's image pipeline
                    # (format, size, responsive variants), except that a
                    # small one is left for the background upscaler, which
                    # the game is listed for after the UPDATE.
                    upscale_after_save = False

                    def _upload(field, media_type, prefix, current):
                        nonlocal upscale_after_save
                        with upscale_queue.defer_for(media_type) as deferred:
                            uploaded = save_upload(request.files.get(field), image_dir(media_folder(media_type)),
                                                   game_id, prefix, ALLOWED_IMAGE_EXT, image_type=media_type)
                        if not uploaded:
                            chosen = request.files.get(field)
                            if chosen and chosen.filename:
                                _flash_picture_refused([chosen])
                            return current
                        upscale_after_save |= deferred
                        if current and current != uploaded:
                            _drop_later(current, media_type)
                        return uploaded

                    boxart_filename = _upload('custom_boxart', 'boxart', 'custom', boxart_filename)
                    boxart_3d_filename = _upload('custom_boxart_3d', 'boxart_3d', 'custom_3d', boxart_3d_filename)
                    fanart_filename = _upload('custom_fanart', 'fanart', 'custom_fanart', fanart_filename)
                    logo_filename = _upload('custom_game_logo', 'game_logo', 'custom_logo', logo_filename)
                    back_filename = _upload('custom_boxart_back', 'boxart_back', 'custom_back', back_filename)

                    video_upload = request.files.get('custom_video')
                    uploaded = save_upload(video_upload, video_dir(), game_id, 'custom', ALLOWED_VIDEO_EXT)
                    if uploaded:
                        video_filename = uploaded
                    elif video_upload and video_upload.filename:
                        flash(_("Video not saved: it must be an MP4, WebM or OGG file "
                                "of up to %(mb)s MB.",
                                mb=config.MAX_VIDEO_SIZE // (1024 * 1024)), "error")

                    shots_before = screenshots
                    chosen_shots = [f for f in request.files.getlist('custom_screenshots')
                                    if f and f.filename]
                    with upscale_queue.defer_for('screenshots') as deferred:
                        screenshots, duplicate_shots = save_screenshots(
                            chosen_shots,
                            game_id,
                            screenshots,
                        )
                    added = (len([s for s in screenshots.split(',') if s.strip()])
                             - len([s for s in (shots_before or '').split(',') if s.strip()]))
                    if len(chosen_shots) > added + duplicate_shots:
                        _flash_picture_refused(chosen_shots)
                    upscale_after_save |= deferred and screenshots != shots_before
                    if duplicate_shots:
                        flash(_("Screenshots not added because they match ones the game "
                                "already has: %(count)s", count=duplicate_shots), "warning")

                    _note_hand_edits(game_id, _payload)

                    # Only the columns this save changes are written: the rest
                    # may have been filled since the game was read above, while
                    # the uploads were being processed.
                    _new_values = {
                        'title': title or game['title'], 'sort_title': sort_title,
                        'publisher': publisher, 'developer': developer, 'genre': genre,
                        'release_date': release_date, 'region': region,
                        'franchise': franchise, 'other_platforms': other_platforms,
                        'modes': modes, 'campaign': campaign,
                        'game_structure': game_structure, 'perspective': perspective,
                        'dimension': dimension, 'controller_support': controller_support,
                        'players': players, 'units_sold': units_sold,
                        'esrb_rating': esrb_rating, 'pegi_rating': pegi_rating,
                        'cero_rating': cero_rating, 'usk_rating': usk_rating,
                        'acb_rating': acb_rating, 'fpb_rating': fpb_rating,
                        'grac_rating': grac_rating, 'classind_rating': classind_rating,
                        'china_rating': china_rating, 'save_type': save_type,
                        'similar_games': similar_games, 'edition': edition,
                        'description': description, 'boxart': boxart_filename,
                        'boxart_3d': boxart_3d_filename, 'fanart': fanart_filename,
                        'game_logo': logo_filename, 'boxart_back': back_filename,
                        'screenshots': screenshots, 'video': video_filename,
                        'emulator_override_id': emulator_override_id,
                        'launch_args_override': launch_args_override,
                        'title_locked': edit_title_lock(
                            game['title'], game['title_locked'], title,
                            request.form.get('edit_title_locked') == '1'),
                        'box_case': box_case,
                    }
                    _changed = {column: value for column, value in _new_values.items()
                                if _as_stored(value) != _as_stored(game[column])}
                    if _changed:
                        # The column names are the literals above.
                        sets = ', '.join(f"{column} = NULLIF(?, '')" for column in _changed)
                        execute(f"UPDATE games SET {sets} WHERE id = ?",  # noqa: S608
                                (*_changed.values(), game_id))
                    if to_delete:
                        # The same "still named" check delete_unshared_media makes.
                        from services.media_cleanup import names_still_used
                        still_named = names_still_used([f for f, _t in to_delete])
                    for old_file, media_type in to_delete:
                        if os.path.basename(old_file) not in still_named:
                            remove_media_file(old_file, media_type)
                    # A built box follows a new case or edition at once; an
                    # imported one is left alone (build_for_game never raises).
                    if rebuild_box:
                        box_build.build_for_game(game_id)
                    if upscale_after_save:
                        upscale_queue.enqueue(game_id)

                    bad_time = _save_typed_play_times(game_id, {
                        key: request.form[f'edit_playtime_{key}']
                        for key in ('main', 'extra', 'complete', 'loaded')
                        if f'edit_playtime_{key}' in request.form})
                    if bad_time:
                        flash(bad_time, 'error')

                    # The form sends every field; log the ones it changed.
                    _log_game_edit(game_id, game['title'],
                                   [k for k, v in _normalized.items()
                                    if k in game.keys()
                                    and str(game[k] or '') != str(v or '')])
                    message = _("Metadata updated successfully!")

                    # Pass 42.1 — match api_game_edit's cache discipline.  The
                    # filter + analytics caches were stale until the next
                    # full-rescrape if the user edited only via the form.
                    invalidate_filter_cache()
                    invalidate_analytics_cache()
                    upscale_queue.forget_cleared()

                    game = load_game(game_id)

                except Exception as e:
                    message = _("An error occurred updating metadata")
                    message_category = 'error'
                    logger.error(f"Edit metadata error: {e}", exc_info=True)

            elif action == 'reset':
                try:
                    # Reset all metadata
                    # The scraped fields are bulk Clear Scraped Data's list
                    # (PASS-59-415); Reset also drops the hand choices.
                    from services.game_cleanup import scraped_fields_null_clause
                    execute(f"""
                        UPDATE games SET {scraped_fields_null_clause()},
                            scrape_history = NULL, sort_title = NULL,
                            scraped = 0, title_locked = 0, box_case = NULL
                        WHERE id = ?
                    """, (game_id,))
                    # Its files go too, unless another game or wishlist item
                    # still uses one; and the lists see the change
                    # (PASS-59-242), as after an edit.
                    from services.media_cleanup import delete_unshared_media
                    delete_unshared_media(game, box_faces=False)
                    # A box built from the scans goes; an imported one stays.
                    from services.box_faces import remove_if_built
                    remove_if_built(game)
                    invalidate_filter_cache()
                    invalidate_analytics_cache()
                    upscale_queue.forget_cleared()

                    new_title = reset_game_title_from_filename(game_id)
                    # Pass 34.7: log the destructive reset.
                    user_id = (g.user or {}).get('id') if g.user else None
                    logger.info(
                        "game_reset game_id=%s title=%r user_id=%s",
                        game_id, game['title'], user_id,
                    )
                    message = _("All metadata cleared. Title reset to: %(title)s", title=new_title)

                    game = load_game(game_id)

                except Exception as e:
                    message = _("An error occurred resetting metadata")
                    message_category = 'error'
                    logger.error(f"Reset error: {e}")

        # Parse scrape_history JSON if present
        if game is None:
            flash(_("Game not found after update"), "error")
            return redirect(url_for('games.all_games'))

        game_dict = dict(game)
        # Each person's own status (PASS-59-332), not the shared column.
        game_dict['completion_status'] = game_status.status_for(g.user['id'], game_id)
        rpcs3_compat.ensure_serial(game_dict)
        game_dict['rpcs3_compat'] = rpcs3_compat.status_for_game(game_dict)
        game_dict['rpcs3_compat_missing'] = (rpcs3_compat.applies_to(game_dict)
                                             and not rpcs3_compat.available())
        if game_dict.get('scrape_history'):
            try:
                game_dict['scrape_history'] = json.loads(game_dict['scrape_history'])
            except (ValueError, TypeError):
                game_dict['scrape_history'] = []
        else:
            game_dict['scrape_history'] = []

        # Hide screenshots missing on disk; the stored list is never changed here.
        if game_dict.get('screenshots'):
            game_dict['screenshots'] = ', '.join(shown_screenshots(game_dict['screenshots'])) or None

        # The page's code and template read a field as game.x, game['x'] or
        # game.get('x'); a missing field reads as None rather than raising.
        class GameObj:
            def __init__(self, d):
                for k, v in d.items():
                    setattr(self, k, v)
            def __getitem__(self, key):
                return getattr(self, key, None)
            def get(self, key, default=None):
                return getattr(self, key, default)

        game = GameObj(game_dict)

        bonus_discs = get_bonus_discs_for_game(game_id)

        parent_game = None
        if game_dict.get('is_bonus_disc') and game_dict.get('parent_game_id'):
            parent_game = query("""
                SELECT id, title, boxart FROM games WHERE id = ?
            """, (game_dict['parent_game_id'],), one=True)

        # Compute preferred rating for display
        pref_sys = settings_manager.load_settings().get('preferred_rating_system', 'esrb')
        pref_rating_val, pref_rating_img, pref_rating_crossmapped = get_preferred_rating(game, pref_sys)
        pref_rating_name = RATING_SYSTEMS.get(pref_sys, {}).get('name', pref_sys.upper())
        pref_rating_region = RATING_SYSTEMS.get(pref_sys, {}).get('region', '')
        all_ratings = get_all_ratings(game)
        ai_mark = ai_marks(game_dict)
        for rating in all_ratings:
            rating['ai_guess'] = RATING_SYSTEMS[rating['system']]['db_column'] in ai_mark['ratings']
        pref_col = RATING_SYSTEMS.get(pref_sys, {}).get('db_column')
        # A cross-mapped rating is only as sure as the guesses it was made from.
        pref_guess = bool(ai_mark['ratings']) if pref_rating_crossmapped else pref_col in ai_mark['ratings']
        is_admin = (getattr(g, 'user', None) or {}).get('role') == 'admin'
        shown_guesses = ai_mark['ratings'] if is_admin else ({pref_col} if pref_guess else set())

        # Achievement & trophy progress for the caller (Pass 31.2).
        achievement_progress = query("""
            SELECT earned_achievements, total_achievements,
                   completion_percentage, source
            FROM game_achievement_progress WHERE game_id = ? AND user_id = ?
        """, (game_id, g.user['id']), one=True)

        # PSN trophy progress (if linked).
        # psn_games has two parallel column families — `defined_*` (legacy,
        # never populated by any writer) and `total_*` (canonical, written
        # by every sync path). Alias `total_*` -> the `defined_*` names the
        # template expects so per-category breakdowns stop rendering as
        # "earned / 0". The `defined_*` columns themselves can be dropped
        # in a future migration pass.
        # Pass 31.1 — show the caller's own PSN progress for this game.
        psn_progress = query("""
            SELECT pg.id, pg.npwr_id, pg.progress,
                   pg.earned_bronze, pg.earned_silver, pg.earned_gold, pg.earned_platinum,
                   pg.total_bronze   AS defined_bronze,
                   pg.total_silver   AS defined_silver,
                   pg.total_gold     AS defined_gold,
                   pg.total_platinum AS defined_platinum,
                   (pg.earned_bronze + pg.earned_silver + pg.earned_gold + pg.earned_platinum) AS earned_total,
                   pg.total_trophies AS defined_total
            FROM psn_games pg
            WHERE pg.linked_game_id = ? AND pg.user_id = ?
        """, (game_id, g.user['id']), one=True)

        # Steam achievement count (Pass 31.2 — per user).
        steam_counts = None
        if game_dict.get('steam_app_id'):
            steam_counts = query("""
                SELECT COUNT(*) AS total,
                       SUM(CASE WHEN achieved = 1 THEN 1 ELSE 0 END) AS earned
                FROM steam_achievements WHERE game_id = ? AND user_id = ?
            """, (game_id, g.user['id']), one=True)
            if steam_counts and not steam_counts['total']:
                steam_counts = None

        # What Steam says about this person's time with the game (PASS-59-218).
        steam_play = query("""
            SELECT minutes, last_played FROM platform_play_time
            WHERE game_id = ? AND user_id = ? AND source = 'steam' AND minutes > 0
        """, (game_id, g.user['id']), one=True)

        # Xbox achievement count (Pass 31.2 — per user).
        xbox_counts = None
        if game_dict.get('xbox_title_id'):
            xbox_counts = query("""
                SELECT COUNT(*) AS total,
                       SUM(CASE WHEN achieved = 1 THEN 1 ELSE 0 END) AS earned,
                       SUM(CASE WHEN achieved = 1 THEN gamerscore ELSE 0 END) AS earned_gs,
                       SUM(gamerscore) AS total_gs
                FROM xbox_achievements WHERE game_id = ? AND user_id = ?
            """, (game_id, g.user['id']), one=True)
            if xbox_counts and not xbox_counts['total']:
                xbox_counts = None

        # Decode alternate_titles (stored as JSON list of {title, region?,
        # note?, source?}). PASS-59-105: re-normalize so names stored with a
        # raw source tag show a region too, name each region in the user's
        # language, and list region-tagged names first, grouped by region.
        from scraper.metadata_normalizer import merge_alt_titles
        from services.i18n import region_display_name
        alternate_titles = merge_alt_titles(game_dict.get('alternate_titles'), [])
        for alt in alternate_titles:
            if alt.get('region'):
                alt['region_label'] = region_display_name(alt['region'], get_locale())
        alternate_titles.sort(key=lambda a: (not a.get('region_label'), a.get('region_label') or ''))
        release_dates = display_release_dates(game_dict.get('release_dates'), get_locale())

        # PASS-59-106 §4.4 — the other regional versions this game is linked to.
        from scraper.metadata_normalizer import alt_title_region
        from services.version_groups import members as version_members, ai_summary
        versions = version_members(game_id) if game_dict.get('version_group_id') else []
        version_ai_summary = ai_summary(game_id) if len(versions) > 1 else None
        for version in versions:
            code, _note = alt_title_region(version['region_label'])
            version['region_name'] = (region_display_name(code, get_locale()) if code
                                      else version['region_label'])

        edit_loaded = {key: _as_stored(game_dict[key])
                       for key in (*EDITABLE_FIELDS, 'launch_args_override')
                       if key in game_dict}

        return render_template('game_detail.html',
                             game=game,
                             edit_loaded=edit_loaded,
                             playtime_boxes=playtime_boxes(game['playtime_estimate']),
                             system=system,
                             search_results=search_results,
                             message=message,
                             message_category=message_category,
                             bonus_discs=bonus_discs,
                             parent_game=parent_game,
                             versions=versions,
                             version_ai_summary=version_ai_summary,
                             alternate_titles=alternate_titles,
                             release_dates=release_dates,
                             pref_rating={'value': pref_rating_val, 'image': pref_rating_img,
                                          'crossmapped': pref_rating_crossmapped, 'ai_guess': pref_guess,
                                          'name': pref_rating_name,
                                          'region': pref_rating_region, 'system': pref_sys},
                             all_ratings=all_ratings,
                             platform_name_map=PLATFORM_NAME_MAP,
                             ai_mark=ai_mark,
                             guess_board_starts=', '.join(rating_board_starts(shown_guesses)),
                             retroachievements=get_retroachievements_info(game),
                             trophy_info=get_trophy_info_for_game(game['title'], game['system_name']),
                             achievement_progress=achievement_progress,
                             psn_progress=psn_progress,
                             steam_counts=steam_counts,
                             steam_play=steam_play,
                             # PASS-59-332 — this person's Play-button time
                             # and the question a quiet session left.
                             retrodb_play_minutes=game_status.play_seconds(
                                 g.user['id'], game_id) // 60,
                             play_question=game_status.pending_question(g.user['id'], game_id),
                             xbox_counts=xbox_counts,
                             # PASS-59-149 — the cards' rule: an imported game
                             # with no ROM file has nothing to play.
                             can_play=rom_launch_problem(game['rom_path']) is None,
                             # PASS-59-152 — its hotkeys wait behind Scroll Lock.
                             keyboard_play=keyboard_core(game['system_id'],
                                                         game['emulator_override_id'],
                                                         has_achievements(game)),
                             # PASS-59-197 — named on the Emulator settings card.
                             play_emulator=launch_emulator_name(game['system_id'],
                                                                game['emulator_override_id'],
                                                                game['system_name'],
                                                                has_achievements(game)),
                             # PASS-59-153 — its images still await upscaling.
                             upscale_pending=upscale_queue.pending_status(game_id)[1],
                             # PASS-59-142 — imported Slipcase faces, or None.
                             box_faces=faces_for(game),
                             # PASS-59-329 — the cases the Edit window offers.
                             box_case_options=_box_case_options(game),
                             # PASS-59-325 — what the open box shows inside.
                             box_scans=scans_for(game))
    except Exception as e:
        logger.error(f"Game detail error: {e}", exc_info=True)
        abort(500)


# =============================================================================
# GAME API ROUTES
# =============================================================================

@bp.route('/api/game/<int:game_id>/detail')
@login_required
def api_game_detail(game_id):
    """Get game detail for modal display"""
    game = load_game(game_id)

    if not game:
        return error(_('Game not found'), 404)

    bonus_count = query(
        "SELECT COUNT(*) as cnt FROM games WHERE parent_game_id = ? AND is_bonus_disc = 1",
        (game_id,), one=True
    )['cnt']

    # Achievement progress data (Pass 31.2 — per user).
    gap = query("""
        SELECT earned_achievements, total_achievements,
               completion_percentage, source
        FROM game_achievement_progress WHERE game_id = ? AND user_id = ?
    """, (game_id, g.user['id']), one=True)

    # PSN trophies (Pass 31.1 — scope to caller).
    psn = query("""
        SELECT (pg.earned_bronze + pg.earned_silver + pg.earned_gold + pg.earned_platinum) AS psn_earned,
               COUNT(pt.id) AS psn_total
        FROM psn_games pg
        LEFT JOIN psn_trophies pt ON pt.psn_game_id = pg.id
        WHERE pg.linked_game_id = ? AND pg.user_id = ?
        GROUP BY pg.linked_game_id
    """, (game_id, g.user['id']), one=True)

    try:
        rpcs3_info = lookup_rpcs3_info(game, build_rpcs3_trophy_map([game]))
    except Exception:
        rpcs3_info = None
    rpcs3_compat.ensure_serial(game)

    screenshots = shown_screenshots(game['screenshots'])

    return success(
        game={
            'id': game['id'],
            'title': game['title'],
            'title_locked': bool(game['title_locked']),
            'sort_title': game['sort_title'],
            'system_id': game['system_id'],
            'system_name': game['system_name'],
            'system_folder': game['system_folder'],
            'release_date': game['release_date'],
            'description': game['description'],
            'publisher': game['publisher'],
            'developer': game['developer'],
            'genre': game['genre'],
            'franchise': game['franchise'],
            'similar_games': game['similar_games'],
            'edition': game['edition'],
            'region': game['region'],
            'modes': game['modes'],
            'campaign': game['campaign'],
            'game_structure': game['game_structure'],
            'perspective': game['perspective'],
            'dimension': game['dimension'],
            'controller_support': game['controller_support'],
            'save_type': game['save_type'],
            'other_platforms': game['other_platforms'],
            'boxart': game['boxart'],
            'boxart_3d': game['boxart_3d'],
            'fanart': game['fanart'],
            'game_logo': game['game_logo'],
            'boxart_back': game['boxart_back'],
            'screenshots': screenshots[:5],
            'video': game['video'],
            'esrb_rating': game['esrb_rating'],
            'pegi_rating': game['pegi_rating'],
            'cero_rating': game.get('cero_rating'),
            'usk_rating': game.get('usk_rating'),
            'acb_rating': game.get('acb_rating'),
            'fpb_rating': game.get('fpb_rating'),
            'grac_rating': game.get('grac_rating'),
            'classind_rating': game.get('classind_rating'),
            'china_rating': game.get('china_rating'),
            'critic_score': game['critic_score'],
            'user_score': game['user_score'],
            'units_sold': game['units_sold'],
            'release_dates': display_release_dates(game['release_dates'], get_locale()),
            'rpcs3_compat': rpcs3_compat.status_for_game(game),
            'players': game['players'],
            'completion_status': game_status.status_for(g.user['id'], game_id),
            'has_retroachievements': game['has_retroachievements'],
            'ra_achievement_count': game['ra_achievement_count'],
            'achievement_earned': gap['earned_achievements'] if gap else None,
            'achievement_total': (gap['total_achievements'] if gap and gap['total_achievements']
                                  else game['ra_achievement_count']),
            'achievement_source': gap['source'] if gap else None,
            'psn_earned': psn['psn_earned'] if psn else None,
            'psn_total': psn['psn_total'] if psn else None,
            'rpcs3_earned': rpcs3_info['earned'] if rpcs3_info else None,
            'rpcs3_total': rpcs3_info['total'] if rpcs3_info else None,
            'bonus_disc_count': bonus_count,
            'file_size': game['file_size'],
            # An imported game's path is a made-up key, not a file.
            'rom_path': None if import_source_for_rom_path(game['rom_path']) else game['rom_path'],
            'scraped': game['scraped'],
            'playtime_estimate': game['playtime_estimate'],
            'playtime_boxes': playtime_boxes(game['playtime_estimate']),
            'playtime_source': game['playtime_source'],
            'playtime_source_id': game['playtime_source_id'],
            'playtime_reports': game['playtime_reports'],
            'hltb_match_name': game['hltb_match_name'],
            'hltb_match_platform': game['hltb_match_platform'],
            'hltb_match_confidence': game['hltb_match_confidence']
        },
    )


@bp.route('/api/game/<int:game_id>/apply-metadata', methods=['POST'])
@editor_required
@handle_api_errors
def api_game_apply_metadata(game_id):
    """Start the Search Metadata apply in the background (PASS-59-108).

    Returns a task id; the page polls api_apply_metadata_progress for the
    gauge. Fallbacks are the ticked results, fetched by ID, plus AI; with
    none ticked, only AI (PASS-59-134).
    """
    data = request.get_json() or {}

    game = query("""
        SELECT g.id, s.folder AS system_folder
        FROM games g JOIN systems s ON g.system_id = s.id
        WHERE g.id = ?
    """, (game_id,), one=True)
    if not game:
        return error(_('Game not found'), 404)

    source, _sep, source_id = (data.get('game_source') or '').partition('_')
    if not source or not source_id:
        return error(_('No game selected.'), 400)

    explicit_secondary = data.get('secondary_selections')
    if not isinstance(explicit_secondary, list):
        explicit_secondary = []

    task = apply_progress.start(
        game_id, apply_hybrid_metadata_to_game,
        db_game_id=game_id,
        primary_source=source,
        primary_id=source_id,
        system_folder=game['system_folder'] or '',
        explicit_secondary=explicit_secondary,
    )
    return success(task_id=task.id)


@bp.route('/api/apply-metadata/<task_id>')
@editor_required
@handle_api_errors
def api_apply_metadata_progress(task_id):
    """Progress of one background apply: percent, current step, finished."""
    task = apply_progress.get(task_id)
    if not task:
        return error(_('This metadata apply is no longer running.'), 404)

    snap = task.snapshot()
    if snap['finished']:
        if snap['applied']:
            # Flashed once, so it shows on the page the gauge reloads into.
            if not task.flashed:
                task.flashed = True
                result = task.result
                flash(_('Metadata applied from %(sources)s! '
                        '(%(filled)d fields filled, %(missing)d still missing)',
                        sources=', '.join(result.get('sources_used', [])),
                        filled=len(result.get('filled_fields', [])),
                        missing=len(result.get('missing_fields', []))), 'success')
                # Why the AI filled nothing, when it refused (PASS-59-189).
                for said in stop_sentences(AI_SOURCES):
                    flash(said, 'warning')
        else:
            snap['error'] = _('Failed to apply metadata.')
    return jsonify({'success': True, **snap})


def _box_case_options(game):
    """The cases the Edit window lists for the game's built 3D box."""
    from services.box3d import build as box_build
    return box_build.case_choices(game['system_folder'])


def _log_game_edit(game_id, title, fields):
    """One `game_edit` log line for every metadata edit, form or JSON (Pass
    34.7), so "who changed this game?" has an answer. Field names only: the
    values stay out of the log, to keep personal data out and lines short."""
    user = getattr(g, 'user', None)
    logger.info("game_edit game_id=%s title=%r user_id=%s fields=%s",
                game_id, title, user.get('id') if user else None, sorted(fields))


# The stored play-time text is short; a longer "loaded" value is not one.
MAX_LOADED_PLAYTIME_LEN = 2000


def _save_typed_play_times(game_id, boxes):
    """Store the play times typed into an edit window's three boxes.

    boxes holds main, extra, complete (the box texts) and loaded (the stored
    time as the window first showed it), or none of them: an older window sends
    no boxes and play time is left alone. A save that touched no box writes
    nothing. A changed one is stored by hand and credited to the person
    (_note_hand_edits). Returns None, or the text of a rejected box.
    """
    if not any(key in boxes for key in ('main', 'extra', 'complete')):
        return None
    loaded = boxes.get('loaded')
    if loaded is not None and (not isinstance(loaded, str) or len(loaded) > MAX_LOADED_PLAYTIME_LEN):
        return _('The play time the window opened with is not valid')
    try:
        changed, text = hand_typed_times(boxes.get('main'), boxes.get('extra'),
                                         boxes.get('complete'), boxes.get('loaded'))
        if changed:
            _note_hand_edits(game_id, {'playtime_estimate': text})
            save_manual_times(game_id, boxes.get('main'), boxes.get('extra'), boxes.get('complete'))
    except HLTBError as problem:
        return problem.message
    return None


def _note_hand_edits(game_id, new_values, conn=None):
    """Credit a person for the marked fields this edit changes, so a corrected
    AI rating stops showing as a guess (PASS-59-211). Pass `conn` to write
    inside the caller's transaction.

    `new_values` are the fields as sent, before `normalize_game_edit`: a
    rating it converts from another board was not typed (PASS-59-257)."""
    columns = ', '.join(HAND_EDITED_FIELDS)
    sql = f"SELECT scrape_history, {columns} FROM games WHERE id = ?"
    if conn is None:
        row = query(sql, (game_id,), one=True)
    else:
        cursor = conn.execute(sql, (game_id,))
        found = cursor.fetchone()
        row = dict(zip([d[0] for d in cursor.description], found)) if found else None
    if row:
        history = hand_edit_history(row['scrape_history'], row, new_values)
        if history:
            update = ("UPDATE games SET scrape_history = ? WHERE id = ?", (history, game_id))
            if conn is None:
                execute(*update)
            else:
                conn.execute(*update)


@bp.route('/api/game/<int:game_id>/edit', methods=['POST'])
@editor_required
@handle_api_errors
def api_game_edit(game_id):
    """Save game edits from modal"""
    data = request.get_json() or {}

    game = query("SELECT id, title, title_locked, edition, release_date FROM games WHERE id = ?",
                 (game_id,), one=True)
    if not game:
        return error(_('Game not found'), 404)

    allowed_fields = EDITABLE_FIELDS

    # Pass 42.1 — single source of truth shared with the form-POST edit
    # path: strip + empty-as-None, release_date validation, players coercion
    # (Pass 40.6), rating cross-map, sort_title auto-generation.
    payload = {k: data[k] for k in allowed_fields if k in data}
    normalized = normalize_game_edit(payload)
    if refused_release_date(payload, normalized, game['release_date']):
        return error(_unreadable_date_message(), 422, field='release_date')
    # title is NOT NULL: a blank one keeps the stored title, as the
    # form-POST twin does (`title or game['title']`), so the rest still saves.
    if 'title' in normalized and not normalized['title']:
        del normalized['title']

    updates = []
    values = []
    for field in allowed_fields:
        if field in normalized:
            updates.append(f"{field} = ?")
            values.append(normalized[field])
    if 'title' in normalized or 'title_locked' in data:
        keep = data.get('title_locked')
        updates.append("title_locked = ?")
        values.append(edit_title_lock(game['title'], game['title_locked'],
                                      normalized.get('title'),
                                      None if keep is None else bool(keep)))

    times = {key: data[f'playtime_{key}']
             for key in ('main', 'extra', 'complete', 'loaded') if f'playtime_{key}' in data}
    if not updates and not times:
        return error(_('No fields to update'), 400)

    bad_time = _save_typed_play_times(game_id, times)
    if bad_time:
        return error(bad_time, 400)
    if not updates:
        return success()

    _log_game_edit(game_id, game['title'], [u.split(' = ')[0] for u in updates])

    values.append(game_id)

    _note_hand_edits(game_id, payload)
    execute(f"""
        UPDATE games SET {', '.join(updates)} WHERE id = ?
    """, tuple(values))

    invalidate_filter_cache()
    invalidate_analytics_cache()

    # PASS-59-329 — a built 3D box follows a new edition at once.
    if 'edition' in payload and (str(payload['edition'] or '').strip()
                                  != (game['edition'] or '')):
        from services.box3d import build as box_build
        box_build.build_for_game(game_id)

    return success()





@bp.route('/api/games/bulk-edit', methods=['POST'])
@editor_required
@handle_api_errors
def api_games_bulk_edit():
    """Bulk edit multiple games at once"""
    data = request.get_json() or {}
    game_ids = data.get('game_ids', [])
    fields = data.get('fields', {})
    field_modes = data.get('field_modes', {})

    if not game_ids:
        return error(_('No games selected'), 400)
    # A string would be walked character by character: "12" edits games 1 and 2.
    # PASS-59-370 — never more than Select all can pick, which also keeps the
    # id list under SQLite's parameter limit.
    if not isinstance(game_ids, list) or len(game_ids) > _select_all_cap() or not all(
            isinstance(i, int) and not isinstance(i, bool) for i in game_ids):
        return error(_('Invalid game selection'), 400)

    if not fields or not isinstance(fields, dict):
        return error(_('No fields to update'), 400)
    if not isinstance(field_modes, dict):
        field_modes = {}

    # Pass 48.5 — validate completion_status against the same whitelist the
    # single-edit endpoint enforces (bulk edit previously stored the raw value).
    if 'completion_status' in fields:
        cs = fields['completion_status']
        if cs not in ('', None) and cs not in VALID_COMPLETION_STATUSES:
            return error(_('Invalid completion status'), 422, field='completion_status')

    # Pass 32.12: gate this set at a single safe_column() call site per
    # interpolation; the allowlist itself is frozen below so a future edit
    # can't bypass the validator by mutating the list in flight.
    bulk_allowed_fields = frozenset({
        'completion_status', 'genre', 'publisher', 'developer',
        *RATING_COLUMNS,
        'region', 'players',
        'game_structure', 'perspective', 'dimension', 'campaign', 'franchise', 'modes',
    })

    # Fields that support append mode
    # region is a single-value, dropdown-driven field (not comma-separated
    # multi-value) — appending would corrupt it into "USA, Europe", which the
    # filters / default_region / detail display all treat as one value.
    appendable_fields = ['genre', 'publisher', 'developer', 'franchise', 'game_structure', 'perspective', 'dimension']

    # Separate append fields from replace fields
    append_fields = {}
    replace_updates = []
    replace_values = []
    hand_status = None

    for field, value in fields.items():
        if field not in bulk_allowed_fields:
            continue
        if field == 'completion_status':
            # Each person's own (PASS-59-332): never the shared UPDATE.
            hand_status = value or None
            continue
        # Pass 32.12: every f-string insertion of `field` goes through
        # safe_column(). The allowlist check above already narrows the set,
        # but this makes the SQL interpolation contract explicit at the
        # insertion point instead of trusting an earlier comment.
        safe_field = safe_column(field, bulk_allowed_fields)
        if value == '':
            value = None

        mode = field_modes.get(field, 'replace')
        # VD-L5 — an append asked of a single-value field is refused, not
        # quietly turned into a replace.
        if mode == 'append' and safe_field not in appendable_fields:
            return error(_('%(field)s cannot be appended to') % {'field': safe_field}, 400,
                         field=safe_field)
        if mode == 'append' and safe_field in appendable_fields and value:
            if not isinstance(value, str):
                return error(_('%(field)s must be text', field=safe_field), 400)
            append_fields[safe_field] = value
        else:
            if safe_field == 'players':
                # players is INTEGER; coerce ranges/junk to the max int like the
                # form-POST and JSON edit paths do, so bulk edit can't store a
                # string in the column.
                value = normalize_players_value(value)
            replace_updates.append(f"{safe_field} = ?")
            replace_values.append(value)

    if not replace_updates and not append_fields and not hand_status:
        return error(_('No valid fields to update'), 400)

    # PASS-59-370 — only games that exist; a game deleted since the page
    # loaded is skipped rather than failing the edit partway.
    game_ids = [r['id'] for r in query(
        f"SELECT id FROM games WHERE id IN ({','.join('?' * len(game_ids))})",
        tuple(game_ids))]
    if not game_ids:
        return error(_('Game not found'), 404)

    from services.database import get_db_with_context

    with get_db_with_context() as conn:
        cursor = conn.cursor()
        edited = {f: v for f, v in fields.items()
                  if f in bulk_allowed_fields and f != 'completion_status'}
        for bulk_game_id in game_ids:
            _note_hand_edits(bulk_game_id, edited, conn)

        # Handle standard replace updates
        if replace_updates:
            placeholders = ','.join('?' for _ in game_ids)
            values = replace_values + list(game_ids)
            cursor.execute(f"""
                UPDATE games SET {', '.join(replace_updates)}
                WHERE id IN ({placeholders})
            """, tuple(values))

        # Handle append fields — batch updates per field. Pass 32.12:
        # re-validate through safe_column() at every interpolation site so
        # the contract holds even if the outer loop's allowlist logic is
        # ever refactored.
        if append_fields:
            placeholders = ','.join('?' for _ in game_ids)
            for field, new_value in append_fields.items():
                safe_field = safe_column(field, bulk_allowed_fields)
                # Games with empty field: set directly in one batch
                cursor.execute(
                    f"UPDATE games SET {safe_field} = ? WHERE id IN ({placeholders}) AND ({safe_field} IS NULL OR {safe_field} = '')",
                    (new_value, *game_ids)
                )
                # Games with existing values: check for duplicates, batch the appends
                rows = cursor.execute(
                    f"SELECT id, {safe_field} FROM games WHERE id IN ({placeholders}) AND {safe_field} IS NOT NULL AND {safe_field} != ''",
                    tuple(game_ids)
                ).fetchall()

                updates = []
                for row in rows:
                    current = row[1]
                    # split_names keeps "Name, Inc." whole, so it is not appended twice.
                    existing = [v.lower() for v in split_names(current)]
                    if new_value.lower() not in existing:
                        updates.append((f"{current}, {new_value}", row[0]))

                if updates:
                    cursor.executemany(
                        f"UPDATE games SET {safe_field} = ? WHERE id = ?",
                        updates
                    )

        # Pass 48.5 — cross-map ratings like the single-edit path. When a bulk
        # edit set any rating system, fill each game's still-empty rating
        # systems from whatever ratings it now holds. cross_map_ratings only
        # fills empties, so a curated value in another system is never
        # overwritten (safe across a heterogeneous selection).
        rating_columns = [f'{k}_rating' for k in RATING_SYSTEM_KEYS]
        applied_ratings = [c for c in rating_columns if c in fields and c in bulk_allowed_fields]
        if applied_ratings:
            col_list = ', '.join(rating_columns)
            placeholders = ','.join('?' for _ in game_ids)
            rows = cursor.execute(
                f"SELECT id, {col_list} FROM games WHERE id IN ({placeholders})",
                tuple(game_ids),
            ).fetchall()
            for row in rows:
                current = {RATING_SYSTEM_KEYS[i]: (row[i + 1] or '') for i in range(len(RATING_SYSTEM_KEYS))}
                mapped = cross_map_ratings(current)
                changed = {
                    f'{k}_rating': mapped[k]
                    for k in RATING_SYSTEM_KEYS
                    if mapped.get(k) and mapped[k] != current[k]
                }
                if changed:
                    set_clause = ', '.join(
                        f"{safe_column(c, bulk_allowed_fields)} = ?" for c in changed
                    )
                    cursor.execute(
                        f"UPDATE games SET {set_clause} WHERE id = ?",
                        (*changed.values(), row[0]),
                    )

        conn.commit()

    # PASS-59-370 — after the shared fields commit, so a bulk edit that fails
    # leaves every status as it was.
    if hand_status:
        game_status.set_by_hand(g.user['id'], game_ids, hand_status)

    # Pass 34.7: keep structured — user_id + field names + count only.
    user_id = getattr(g, 'user', None) and g.user.get('id')
    logger.info(
        "games_bulk_edit count=%d user_id=%s fields=%s",
        len(game_ids), user_id, list(fields.keys()),
    )

    invalidate_filter_cache()
    invalidate_analytics_cache()

    return success(
        updated=len(game_ids),
    )



@bp.route('/api/game/<int:game_id>/completion', methods=['POST'])
@permission_required('track_progress')
def api_update_completion(game_id):
    """Set the signed-in person's own completion status (PASS-59-332):
    a self-tracking action, so 'track_progress' is enough."""
    try:
        data = request.get_json() or {}
        status = data.get('status', 'not_started')

        if status not in VALID_COMPLETION_STATUSES:
            return error(_('Invalid status'), 422, field='status')

        game_status.set_by_hand(g.user['id'], [game_id], status)
        invalidate_analytics_cache()

        return success(status=status)
    except Exception as e:
        logger.error(f"Completion update error: {e}")
        return error(_('An internal error occurred'), 500)


@bp.route('/api/game/<int:game_id>/play-question', methods=['GET', 'POST'])
@permission_required('track_progress')
@handle_api_errors
def api_play_question(game_id):
    """The one-click question after a long session that showed no sign of
    play (PASS-59-332 §4.4). GET: is it waiting, and the session's minutes.
    POST {answer: true|false}: answer it once."""
    uid = g.user['id']
    if request.method == 'GET':
        return success(question=game_status.pending_question(uid, game_id))
    yes = bool((request.get_json(silent=True) or {}).get('answer'))
    answered = game_status.answer(uid, game_id, yes)
    if answered and yes:
        invalidate_analytics_cache()
    return success(answered=answered, status=game_status.status_for(uid, game_id))


@bp.route('/api/game/<int:game_id>/track-view', methods=['POST'])
@permission_required('track_progress')
def api_track_view(game_id):
    """Track that a game was viewed (for recently viewed).

    Pass 41.9 — write into per-user `user_game_views` table (migration 010)
    instead of the shared `games.last_viewed` column. The shared-column
    shape leaked viewing history across users; the per-user upsert keys
    on (user_id, game_id) so each user's panel reflects only their own
    navigation.
    """
    try:
        user_id = g.user['id'] if g.user else None
        if user_id is None:
            return error(_('Not authenticated'), 401)
        now_iso = datetime.now(timezone.utc).isoformat()
        execute(
            "INSERT INTO user_game_views (user_id, game_id, last_viewed) "
            "VALUES (?, ?, ?) "
            "ON CONFLICT(user_id, game_id) DO UPDATE SET "
            "last_viewed = excluded.last_viewed",
            (user_id, game_id, now_iso),
        )
        return success()
    except Exception as e:
        logger.error(f"track-view error: {e}")
        return error(_('An internal error occurred'), 500)


@bp.route('/api/filter-games')
@login_required
@handle_api_errors
def api_filter_games():
    """Filter games by genre, publisher, developer, franchise, or player mode"""
    filter_type = request.args.get('type', '')
    filter_value = request.args.get('value', '')
    sort_by = request.args.get('sort', 'title')

    if not filter_type or not filter_value:
        return error(_('Filter type and value required'), 400)

    column_map = {
        'genre': 'genre',
        'publisher': 'publisher',
        'developer': 'developer',
        'modes': 'modes',
        'franchise': 'franchise',
        'series': 'franchise'
    }

    column = column_map.get(filter_type)
    if not column:
        return error(_('Invalid filter type'), 400)

    if sort_by == 'release_date':
        order_clause = "ORDER BY g.release_date ASC, COALESCE(g.sort_title, g.title) COLLATE NOCASE"
    elif sort_by == 'platform':
        order_clause = "ORDER BY s.name COLLATE NOCASE, COALESCE(g.sort_title, g.title) COLLATE NOCASE"
    else:
        order_clause = "ORDER BY COALESCE(g.sort_title, g.title) COLLATE NOCASE"

    # Pass 25.8 — hard row cap. Previously uncapped; a filter matching every
    # genre on a 50 000-game library would ship every row in one response.
    limit_clause = f"LIMIT {int(getattr(config, 'MAX_LIST_ROWS', 500))}"

    # The Library's own rules: no bonus discs or BIOS sets, and one row per
    # version group (PASS-59-249). The dashboard's "Single" and "Multi" player
    # buckets also match by player count; every other value matches whole, as
    # the Library's modes filter does.
    if filter_type == 'modes' and 'single' in filter_value.lower():
        match, match_values = f"(g.{column} LIKE '%Single%' OR g.players = 1)", []
    elif filter_type == 'modes' and 'multi' in filter_value.lower():
        match, match_values = f"(g.{column} LIKE '%Multi%' OR g.players > 1)", []
    else:
        match = whole_value_sql(f'g.{column}')
        match_values = [whole_value_param(filter_value)]
    where, values = one_row_per_group(f"{match} AND {listed_sql('g')}", match_values)
    games = query(f"""
        SELECT g.*, s.name AS system_name
        FROM games g
        JOIN systems s ON g.system_id = s.id
        WHERE {where}
        {order_clause}
        {limit_clause}
    """, tuple(values))

    result_games = []
    # Pass 48.5 — loop var `row` (not `g`) to avoid shadowing `from flask import g`.
    for row in games:
        result_games.append({
            'id': row['id'],
            'title': row['title'],
            'system_name': row['system_name'],
            'boxart': row['boxart'],
            'genre': row['genre'],
            'release_date': row['release_date'],
            'publisher': row['publisher'],
            'developer': row['developer']
        })

    return success(games=result_games, sort=sort_by)


