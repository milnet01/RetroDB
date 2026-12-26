# =============================================================================
# RETRODB - Bonus Discs Blueprint
# =============================================================================
# Handles bonus disc detection, linking, and management.
# =============================================================================

from flask import Blueprint, request, jsonify
from flask_babel import gettext as _
import os
import re
import logging

from services.database import query, execute, get_db_with_context
from services.game_utils import is_bonus_disc_title, extract_base_game_title
from services.game_query import escape_like
from services.achievement_linking import normalize_title_for_dedup as normalize_title
from services.auth import login_required, editor_required
from services.api_helpers import handle_api_errors, success, error

logger = logging.getLogger(__name__)

bp = Blueprint('bonus_discs', __name__)

# =============================================================================
# BONUS DISC HELPER FUNCTIONS
# =============================================================================

def find_potential_parent_games(bonus_game_id, system_id):
    """
    Find potential parent games for a bonus disc within the same system.

    Returns a list of games that could be the parent.
    """
    bonus_game = query("SELECT title, rom_path FROM games WHERE id = ?", (bonus_game_id,), one=True)
    if not bonus_game:
        return []

    # Try to extract base title from title first, then from ROM filename
    base_title = extract_base_game_title(bonus_game['title'])

    if not base_title and bonus_game.get('rom_path'):
        # Title didn't have bonus pattern, try the filename
        filename = os.path.basename(bonus_game['rom_path'])
        base_title = extract_base_game_title(filename)

    if not base_title:
        return []

    return parent_candidates(base_title, system_id, bonus_game_id)


_EDITION_SUFFIX_RE = re.compile(
    r"\s*(Special|Collector'?s?|Kollector'?s?|Limited|Game of the Year|GOTY|Premium|Deluxe|Ultimate|Gold|Platinum)\s*(Edition)?$",
    re.IGNORECASE)


def _core_title(title):
    """The title without its edition suffix: "Call of Duty 3 Special Edition"
    is "Call of Duty 3"."""
    return _EDITION_SUFFIX_RE.sub('', title).strip()


def _same_game(base_title, candidate_title):
    """True when two titles name one game, however they are punctuated or
    whichever edition they name. A shared start is not enough for the
    auto-link: "God of War" is not "God of War II"."""
    return normalize_title(_core_title(base_title)) == normalize_title(_core_title(candidate_title))


def parent_candidates(base_title, system_id, exclude_id, limit=10, run=query):
    """The main games in a system that a bonus disc with this base title may
    belong to, best match first. The manual link list and the auto-link sweep
    both use it, so they follow one set of matching rules.

    `run` is how the SELECT runs: the sweep passes its own connection's
    execute, so a disc it has just flagged is not offered as a parent."""
    # Strip edition suffixes to get core title for broader matching
    # "Call of Duty 3 Special Edition" -> "Call of Duty 3"
    # "Mortal Kombat - Armageddon Kollectors Edition" -> "Mortal Kombat - Armageddon"
    core_title = _core_title(base_title)

    # Create a normalized version for comparison (remove colons, dashes, extra spaces)
    # This handles cases like "Persona 2 Eternal Punishment" matching "Persona 2: Eternal Punishment"
    def normalize_for_search(title):
        # Remove colons, dashes, and normalize spaces
        return re.sub(r'[\s]+', ' ', re.sub(r'[:\-–]', ' ', title)).strip()

    base_normalized = normalize_for_search(base_title)
    core_normalized = normalize_for_search(core_title)

    # escape_like: so %, _, \ in titles are matched literally
    base_escaped = escape_like(base_title)
    core_escaped = escape_like(core_title)
    base_norm_escaped = escape_like(base_normalized)
    core_norm_escaped = escape_like(core_normalized)

    # Search for games with similar titles in the same system
    # Use REPLACE to normalize DB titles for comparison (remove : and -)
    # This allows "Persona 2 Eternal Punishment" to match "Persona 2: Eternal Punishment"
    # The title as normalize_for_search makes it: colons and both dashes to
    # spaces, then runs of spaces to one (PASS-59-548).
    norm = ("REPLACE(REPLACE(REPLACE(REPLACE(REPLACE(title, ':', ' '), '-', ' '), '–', ' '), "
            "'  ', ' '), '  ', ' ')")
    rows = run(f"""
        SELECT id, title, boxart
        FROM games
        WHERE system_id = ?
          AND id != ?
          AND (is_bonus_disc = 0 OR is_bonus_disc IS NULL)
          AND (
              -- Direct matches
              title LIKE ? ESCAPE '\\'
              OR title LIKE ? ESCAPE '\\'
              -- Normalized matches (remove colons and dashes from both sides)
              OR {norm} LIKE ? ESCAPE '\\'
              OR {norm} LIKE ? ESCAPE '\\'
              -- Reverse: search term contains DB title
              OR ? LIKE title || '%'
              OR ? LIKE title || '%'
          )
        ORDER BY
            CASE
                WHEN title = ? THEN 0
                WHEN title = ? THEN 1
                WHEN {norm} = ? THEN 2
                WHEN {norm} = ? THEN 3
                ELSE 4
            END,
            length(title) DESC,
            title
        LIMIT ?
    """, (system_id, exclude_id,
          f"{base_escaped}%", f"{core_escaped}%",
          f"{base_norm_escaped}%", f"{core_norm_escaped}%",
          base_title, core_title,
          base_title, core_title, base_normalized, core_normalized, limit))

    return [dict(row) for row in rows]


def auto_detect_bonus_discs(system_id=None):
    """
    Scan games and auto-detect bonus discs based on title patterns. A disc a
    person unlinked or unmarked (not_bonus_disc = 1) is skipped (PASS-59-262),
    and so is a game with bonus discs of its own, which the manual route
    refuses to mark too (PASS-59-548).

    Args:
        system_id: Optional - limit scan to specific system

    Returns:
        dict with 'detected' count and list of 'games'
    """
    if system_id:
        games = query("""
            SELECT g.id, g.title, g.system_id, g.rom_path, s.name as system_name
            FROM games g
            JOIN systems s ON g.system_id = s.id
            WHERE g.system_id = ? AND (g.is_bonus_disc = 0 OR g.is_bonus_disc IS NULL)
              AND g.not_bonus_disc = 0
              AND NOT EXISTS (SELECT 1 FROM games c
                              WHERE c.parent_game_id = g.id AND c.is_bonus_disc = 1)
        """, (system_id,))
    else:
        games = query("""
            SELECT g.id, g.title, g.system_id, g.rom_path, s.name as system_name
            FROM games g
            JOIN systems s ON g.system_id = s.id
            WHERE (g.is_bonus_disc = 0 OR g.is_bonus_disc IS NULL)
              AND g.not_bonus_disc = 0
              AND NOT EXISTS (SELECT 1 FROM games c
                              WHERE c.parent_game_id = g.id AND c.is_bonus_disc = 1)
        """)

    detected = []
    for game in games:
        # Check both title and ROM filename for bonus disc patterns
        title_match = is_bonus_disc_title(game['title'])
        rom_match = False
        filename = None
        if game.get('rom_path'):
            # Extract filename from path and check it too
            filename = os.path.basename(game['rom_path'])
            rom_match = is_bonus_disc_title(filename)

        if title_match or rom_match:
            # Extract base title from whichever source matched
            base_title = extract_base_game_title(game['title'])
            match_source = 'title'

            if not base_title and filename:
                base_title = extract_base_game_title(filename)
                match_source = 'filename'

            # If we matched on filename but title extraction worked, still note it
            if rom_match and not title_match:
                match_source = 'filename'

            detected.append({
                'id': game['id'],
                'title': game['title'],
                'system_id': game['system_id'],
                'system_name': game.get('system_name', 'Unknown'),
                'base_title': base_title,
                'match_source': match_source,
                'filename': filename if rom_match else None
            })

    return {
        'detected': len(detected),
        'games': detected
    }


def _has_bonus_discs(game_id):
    """A game with bonus discs of its own stays a main game (PASS-59-249)."""
    return query("SELECT 1 FROM games WHERE parent_game_id = ? AND is_bonus_disc = 1 LIMIT 1",
                 (game_id,), one=True) is not None


def link_bonus_disc_to_parent(bonus_game_id, parent_game_id):
    """
    Link a bonus disc to its parent game.

    Returns success status and message; a failure also carries `code`, the
    HTTP status the route answers with (PASS-59-114).
    """
    try:
        # Verify both games exist and are in the same system
        bonus = query("SELECT id, title, system_id FROM games WHERE id = ?", (bonus_game_id,), one=True)
        parent = query("SELECT id, title, system_id, is_bonus_disc FROM games WHERE id = ?",
                       (parent_game_id,), one=True)

        if not bonus:
            return {'success': False, 'error': _('Bonus disc not found'), 'code': 404}
        if not parent:
            return {'success': False, 'error': _('Parent game not found'), 'code': 404}
        if bonus['system_id'] != parent['system_id']:
            return {'success': False, 'error': _('Bonus disc and parent game must be in the same system'),
                    'code': 400}
        # One level only, so no link can loop (PASS-59-249): the parent is a
        # main game, and a game with bonus discs of its own stays a main game.
        if (bonus['id'] == parent['id'] or parent['is_bonus_disc'] == 1
                or _has_bonus_discs(bonus['id'])):
            return {'success': False, 'error': _('A bonus disc links to a main game, one level only'),
                    'code': 400}

        # Update the bonus disc
        execute("""
            UPDATE games
            SET is_bonus_disc = 1, not_bonus_disc = 0, parent_game_id = ?
            WHERE id = ?
        """, (parent_game_id, bonus_game_id))

        logger.info(f"Linked bonus disc '{bonus['title']}' to parent '{parent['title']}'")
        return {'success': True, 'message': f"Linked '{bonus['title']}' to '{parent['title']}'"}

    except Exception as e:
        logger.error(f"Error linking bonus disc: {e}")
        return {'success': False, 'error': _('An internal error occurred'), 'code': 500}


def unlink_bonus_disc(bonus_game_id):
    """
    Remove the bonus disc link from a game.
    """
    try:
        execute("""
            UPDATE games
            SET is_bonus_disc = 0, not_bonus_disc = 1, parent_game_id = NULL
            WHERE id = ?
        """, (bonus_game_id,))

        return {'success': True, 'message': 'Bonus disc unlinked'}

    except Exception as e:
        logger.error(f"Error unlinking bonus disc: {e}")
        return {'success': False, 'error': _('An internal error occurred'), 'code': 500}


def get_bonus_discs_for_game(parent_game_id):
    """
    Get all bonus discs linked to a parent game.
    """
    return query("""
        SELECT id, title, boxart, rom_path
        FROM games
        WHERE parent_game_id = ? AND is_bonus_disc = 1
        ORDER BY title
    """, (parent_game_id,))


# =============================================================================
# BONUS DISC ROUTES
# =============================================================================

@bp.route('/api/bonus-discs/detect')
@login_required
@handle_api_errors
def api_detect_bonus_discs():
    """Detect potential bonus discs based on title patterns"""
    system_id = request.args.get('system_id', type=int)
    result = auto_detect_bonus_discs(system_id)
    return jsonify({'success': True, **result})


@bp.route('/api/bonus-discs/potential-parents/<int:game_id>')
@login_required
@handle_api_errors
def api_get_potential_parents(game_id):
    """Get potential parent games for a bonus disc"""
    game = query("SELECT system_id FROM games WHERE id = ?", (game_id,), one=True)
    if not game:
        return error(_('Game not found'), 404)

    parents = find_potential_parent_games(game_id, game['system_id'])
    return success(parents=parents)


@bp.route('/api/bonus-discs/link', methods=['POST'])
@editor_required
@handle_api_errors
def api_link_bonus_disc():
    """Link a bonus disc to its parent game"""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error(_('Request body must be a JSON object'), 400)
    bonus_id = data.get('bonus_id')
    parent_id = data.get('parent_id')

    if not bonus_id or not parent_id:
        return error(_('Missing bonus_id or parent_id'), 400)

    result = link_bonus_disc_to_parent(bonus_id, parent_id)
    if not result['success']:
        return error(result['error'], result['code'])
    return jsonify(result)


@bp.route('/api/bonus-discs/unlink/<int:game_id>', methods=['POST'])
@editor_required
@handle_api_errors
def api_unlink_bonus_disc(game_id):
    """Unlink a bonus disc from its parent"""
    result = unlink_bonus_disc(game_id)
    if not result['success']:
        return error(result['error'], result['code'])
    return jsonify(result)


@bp.route('/api/bonus-discs/mark', methods=['POST'])
@editor_required
@handle_api_errors
def api_mark_bonus_disc():
    """Manually mark a game as a bonus disc (without linking to parent)"""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error(_('Request body must be a JSON object'), 400)
    game_id = data.get('game_id')
    is_bonus = data.get('is_bonus', True)

    if not game_id:
        return error(_('Missing game_id'), 400)

    if not query("SELECT 1 FROM games WHERE id = ?", (game_id,), one=True):
        return error(_('Game not found'), 404)

    if is_bonus:
        if _has_bonus_discs(game_id):
            return error(_('A bonus disc links to a main game, one level only'), 400)
        execute("UPDATE games SET is_bonus_disc = 1, not_bonus_disc = 0 WHERE id = ?", (game_id,))
    else:
        # Unmarking also detaches it: a kept parent_game_id still counts toward
        # the parent's bonus discs (game detail counts by parent_game_id alone).
        execute("UPDATE games SET is_bonus_disc = 0, not_bonus_disc = 1, parent_game_id = NULL "
                "WHERE id = ?",
                (game_id,))

    return success()


@bp.route('/api/bonus-discs/for-game/<int:game_id>')
@login_required
@handle_api_errors
def api_get_bonus_discs_for_game(game_id):
    """Get all bonus discs linked to a parent game"""
    bonus_discs = get_bonus_discs_for_game(game_id)
    return success(
        bonus_discs=[dict(b) for b in bonus_discs],
    )


@bp.route('/api/bonus-discs/stats')
@login_required
@handle_api_errors
def api_bonus_disc_stats():
    """Get statistics about bonus discs"""
    total_bonus = query("SELECT COUNT(*) as count FROM games WHERE is_bonus_disc = 1", one=True)['count']
    linked = query("SELECT COUNT(*) as count FROM games WHERE is_bonus_disc = 1 AND parent_game_id IS NOT NULL", one=True)['count']
    unlinked = total_bonus - linked

    # Count unique parent games that have bonus content
    parents_with_bonus = query("SELECT COUNT(DISTINCT parent_game_id) as count FROM games WHERE is_bonus_disc = 1 AND parent_game_id IS NOT NULL", one=True)['count']

    # Get list of current bonus discs
    bonus_list = query("""
        SELECT g.id, g.title, g.boxart, g.system_id, g.parent_game_id,
               s.name as system_name,
               p.title as parent_title
        FROM games g
        JOIN systems s ON g.system_id = s.id
        LEFT JOIN games p ON g.parent_game_id = p.id
        WHERE g.is_bonus_disc = 1
        ORDER BY s.name, g.title
    """)

    return success(
        total_bonus=total_bonus,
        linked=linked,
        unlinked=unlinked,
        parents_with_bonus=parents_with_bonus,
        bonus_discs=[dict(b) for b in bonus_list],
    )


@bp.route('/api/bonus-discs/auto-link', methods=['POST'])
@editor_required
@handle_api_errors
def api_auto_link_bonus_discs():
    """Auto-detect and link bonus discs to their parent games"""
    system_id = request.args.get('system_id', type=int)

    # Detect bonus discs
    result = auto_detect_bonus_discs(system_id)

    # One transaction for the whole sweep: an interruption rolls every flag
    # back instead of leaving an arbitrary prefix of the library flagged.
    linked_count = 0
    with get_db_with_context() as conn:
        # Mark every disc first, so no game picked as a parent below is
        # marked a bonus disc later in the sweep (PASS-59-249).
        # One marked "not a bonus disc" since detection ran is left alone.
        marked = [game for game in result['games'] if conn.execute(
            "UPDATE games SET is_bonus_disc = 1 "
            "WHERE id = ? AND COALESCE(not_bonus_disc, 0) = 0", (game['id'],)).rowcount]
        for game in marked:
            # Try to find and link parent
            if game['base_title']:
                # The same matching the manual link list uses, run on this
                # transaction so the discs flagged above are not parents.
                parents = parent_candidates(
                    game['base_title'], game['system_id'], game['id'],
                    run=lambda sql, params: conn.execute(sql, params).fetchall())
                parents = [p for p in parents if _same_game(game['base_title'], p['title'])]
                if parents:
                    conn.execute("UPDATE games SET parent_game_id = ? WHERE id = ?",
                                 (parents[0]['id'], game['id']))
                    linked_count += 1

    return success(
        detected=result['detected'],
        linked=linked_count,
        message=f"Detected {result['detected']} bonus discs, linked {linked_count} to parent games",
    )
