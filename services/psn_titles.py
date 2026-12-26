# =============================================================================
# RETRODB - Saving PSN titles and trophies
# =============================================================================
# What a sync writes for one PSN game: its row, counts and trophies. The trophy
# pages and the PSN refresh job share it (PASS-59-551, PASS-59-749).
# =============================================================================

import logging

from services.jobs.base import _commit_with_retry, _download_psn_trophy_image as download_psn_trophy_image
from services.psn_client import extract_psn_platform

logger = logging.getLogger('scraper')


_ICON_WORKERS = 4


def _download_trophy_icons(npwr_id, icons):
    """Download (icon url, trophy id) pairs a few at a time rather than one
    after another (PASS-59-389). The downloader keeps its own checks."""
    if not icons:
        return
    from concurrent.futures import ThreadPoolExecutor

    def _one(job):
        icon_url, trophy_id = job
        try:
            download_psn_trophy_image(npwr_id, icon_url, trophy_id=trophy_id)
        except Exception as e:
            logger.warning(f"Could not download trophy icon {trophy_id} for {npwr_id}: {e}")

    with ThreadPoolExecutor(max_workers=_ICON_WORKERS) as pool:
        list(pool.map(_one, icons))


def calculate_rarity_class(rarity):
    """Calculate rarity label and CSS class from percentage"""
    if rarity is None:
        return 'common', 'Common'
    try:
        rarity = float(rarity)
    except (ValueError, TypeError):
        return 'common', 'Common'
    if rarity <= 5:
        return 'ultra-rare', 'Ultra Rare'
    elif rarity <= 15:
        return 'very-rare', 'Very Rare'
    elif rarity <= 30:
        return 'rare', 'Rare'
    else:
        return 'common', 'Common'


def trophy_type_to_letter(trophy_type):
    """Convert PSN API trophy type to single letter"""
    type_map = {
        'platinum': 'P',
        'gold': 'G', 
        'silver': 'S',
        'bronze': 'B'
    }
    return type_map.get(str(trophy_type).lower(), 'B')


# PASS-59-58 — the count columns a PSN sync writes. A reply that omits the
# earned or defined block means "unknown", not zero: writing zeros would wipe
# the stored counts, so a missing value is None and the SQL keeps the column.
_PSN_COUNT_KEYS = ('platinum', 'gold', 'silver', 'bronze')
_PSN_COUNT_COLUMNS = (
    'progress', 'earned_platinum', 'earned_gold', 'earned_silver', 'earned_bronze',
    'total_platinum', 'total_gold', 'total_silver', 'total_bronze',
    'total_trophies', 'earned_trophies',
)


def trophy_group_name(group_id, by_hand, from_api, made_up):
    """The name a trophy group gets at a sync, shared by the single sync and the
    bulk refresh (PASS-59-371): a name a person typed, then Base Game for the
    main set, then Sony's, then one made from the id. `by_hand` maps group id
    to a typed name (group_name_set_by_hand, PASS-59-678); `made_up` collects
    names made this sync."""
    if by_hand.get(group_id):
        return by_hand[group_id]
    if group_id == 'default':
        return 'Base Game'
    if group_id in from_api:
        return from_api[group_id]
    if group_id not in made_up:
        if group_id.isdigit() and len(group_id) == 3:
            made_up[group_id] = f"DLC Trophy Pack {int(group_id)}"
        else:
            sets = sum(1 for name in made_up.values() if name.startswith('DLC Set '))
            made_up[group_id] = f"DLC Set {sets + 1}"
    return made_up[group_id]


def psn_trophy_counts(title):
    """Map a PSN trophy title to the count columns; None where PSN sent nothing."""
    earned, defined = title.earned_trophies, title.defined_trophies
    counts = {}
    for k in _PSN_COUNT_KEYS:
        counts[f'earned_{k}'] = getattr(earned, k) if earned else None
        counts[f'total_{k}'] = getattr(defined, k) if defined else None
    total_earned = sum(counts[f'earned_{k}'] for k in _PSN_COUNT_KEYS) if earned else None
    total = sum(counts[f'total_{k}'] for k in _PSN_COUNT_KEYS) if defined else None
    counts['earned_trophies'] = total_earned
    counts['total_trophies'] = total
    if earned and defined:
        counts['progress'] = int(total_earned / total * 100) if total else 0
    else:
        counts['progress'] = None
    return counts


class PSNTrophyListError(Exception):
    """A game's counts were saved but its trophy list was not."""


class PSNNoPlatformError(PSNTrophyListError):
    """PSN lists no console for this title, so it has no trophy list to
    fetch; trying again changes nothing."""


def _trophy_type_letter(raw):
    """One letter (P, G, S or B) for a PSN trophy type: an enum, a value or text."""
    name = 'bronze'
    if raw is not None:
        if hasattr(raw, 'name'):
            name = raw.name.lower()
        elif hasattr(raw, 'value'):
            name = str(raw.value).lower()
        else:
            name = str(raw).lower().split('.')[-1]
    return trophy_type_to_letter(name)


def _psn_trophy_row(trophy, psn_game_id, user_id, group_names, by_hand, made_up):
    """One psn_trophies row for a PSN trophy object, or None when it has no id.
    Returns (row, earned_date, icon_url)."""
    trophy_id = getattr(trophy, 'trophy_id', None)
    if trophy_id is None:
        return None
    group_id = getattr(trophy, 'trophy_group_id', None) or 'default'
    group_name = trophy_group_name(group_id, by_hand, group_names, made_up)
    icon = getattr(trophy, 'trophy_icon_url', None)
    earned = getattr(trophy, 'earned', None)
    if earned is None:
        earned = getattr(trophy, 'is_earned', None)
    earned_date = None
    when = getattr(trophy, 'earned_date_time', None)
    if when:
        earned_date = when.isoformat()
        earned = True  # a date means it is earned
    rarity = getattr(trophy, 'trophy_earn_rate', None)
    _rarity_class, rarity_label = calculate_rarity_class(rarity)
    # Pass 31.1 — user_id on psn_trophies is a denormalised lookup aid; the
    # owner also follows from psn_games.user_id.
    row = (psn_game_id, user_id, trophy_id, group_id, group_name,
           getattr(trophy, 'trophy_name', '') or '',
           getattr(trophy, 'trophy_detail', '') or '',
           _trophy_type_letter(getattr(trophy, 'trophy_type', None)), icon,
           rarity, rarity_label, 1 if earned else 0, earned_date)
    return row, earned_date, icon


def _psn_group_names(client, npwr_id, platform_enum, trophies):
    """Group id to Sony's group name. A game whose trophies all sit in the
    default group has no DLC to name, so the paced call is skipped
    (PASS-59-390). A failed call leaves the names made up from the ids."""
    names = {'default': 'Base Game'}
    if all((getattr(t, 'trophy_group_id', None) or 'default') == 'default'
           for t in trophies):
        return names
    try:
        summary = client.trophy_groups_summary(npwr_id, platform=platform_enum)
        for grp in getattr(summary, 'trophy_groups', None) or ():
            gid = getattr(grp, 'trophy_group_id', None)
            gname = getattr(grp, 'trophy_group_name', None)
            if gid and gname:
                names[gid] = gname
    except Exception as ge:
        logger.warning(f"Could not fetch trophy groups summary: {ge}")
    return names


def save_psn_game_trophies(client, npwr_id, psn_game, target_title, conn, user_id):
    """Save one PSN game for one user: its title, platform, icon and counts,
    then its trophies. Shared by the single-game sync and the bulk refresh
    (PASS-59-551), so both follow one set of rules. Returns the number of
    trophies saved.

    Network calls come before each write, so the write lock is held only for
    the brief batch. The counts are committed before the trophy list is
    fetched; a failure after that raises PSNTrophyListError and leaves the
    game unmarked, so it is synced again (PASS-59-381). `conn` is the
    caller's connection and stays open."""
    counts = psn_trophy_counts(target_title)
    icon_url = getattr(target_title, 'title_icon_url', None) or None
    if icon_url:
        download_psn_trophy_image(npwr_id, icon_url)
    count_sets = ',\n            '.join(f'{c} = COALESCE(?, {c})' for c in _PSN_COUNT_COLUMNS)
    conn.execute(f"""
        UPDATE psn_games SET
            title = ?,
            platform = ?,
            icon_url = COALESCE(?, icon_url),
            {count_sets},
            last_updated = datetime('now')
        WHERE npwr_id = ? AND user_id = ?
    """, (target_title.title_name, extract_psn_platform(target_title), icon_url,
          *(counts[c] for c in _PSN_COUNT_COLUMNS), npwr_id, user_id))
    _commit_with_retry(conn)

    try:
        title_platform = target_title.title_platform
        if not title_platform:
            raise PSNNoPlatformError("No platform available")
        platform_enum = next(iter(title_platform))
        # include_progress is required for earned status and dates; "all"
        # fetches the base game and every DLC group.
        trophies = list(client.trophies(
            np_communication_id=npwr_id, platform=platform_enum,
            trophy_group_id="all", include_progress=True))
        group_names = _psn_group_names(client, npwr_id, platform_enum, trophies)
        # Names a person typed, which a sync keeps.
        by_hand = {r['group_id']: r['group_name'] for r in conn.execute(
            "SELECT DISTINCT group_id, group_name FROM psn_trophies "
            "WHERE psn_game_id = ? AND group_name_set_by_hand = 1", (psn_game['id'],))}
        made_up = {}

        rows, icon_jobs, dates = [], [], []
        for trophy in trophies:
            try:
                built = _psn_trophy_row(trophy, psn_game['id'], user_id,
                                        group_names, by_hand, made_up)
            except Exception as te:
                logger.warning(f"Error syncing trophy: {te}")
                continue
            if built is None:
                continue
            row, earned_date, icon = built
            rows.append(row)
            if icon:
                icon_jobs.append((icon, row[2]))
            if row[11] and earned_date:
                dates.append(earned_date)
        _download_trophy_icons(npwr_id, icon_jobs)

        conn.executemany("""
            INSERT INTO psn_trophies (
                psn_game_id, user_id, trophy_id, group_id, group_name,
                name, description, trophy_type, icon_url,
                rarity, rarity_label, earned, earned_date
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(psn_game_id, trophy_id) DO UPDATE SET
                group_id = excluded.group_id,
                -- a name typed since by_hand was read stays
                group_name = CASE WHEN group_name_set_by_hand = 1
                                  THEN group_name ELSE excluded.group_name END,
                name = excluded.name,
                description = excluded.description,
                trophy_type = excluded.trophy_type,
                icon_url = excluded.icon_url,
                rarity = excluded.rarity,
                rarity_label = excluded.rarity_label,
                earned = excluded.earned,
                earned_date = excluded.earned_date
        """, rows)
        # Marked synced only once the trophies are saved (PASS-59-381).
        conn.execute("""
            UPDATE psn_games SET
                trophies_synced = 1,
                first_trophy_earned = COALESCE(?, first_trophy_earned),
                last_trophy_earned = COALESCE(?, last_trophy_earned)
            WHERE npwr_id = ? AND user_id = ?
        """, (min(dates, default=None), max(dates, default=None), npwr_id, user_id))
        _commit_with_retry(conn)
    except PSNTrophyListError:
        raise
    except Exception as te:
        try:
            conn.rollback()
        except Exception:
            pass
        raise PSNTrophyListError(str(te)) from te
    return len(rows)


def upsert_psn_title(conn, user_id, title, platform, icon_url, linked_game_id):
    """Insert or update one psn_games row from the full sync (Pass 31.1 —
    per-user rows; conflict key is (npwr_id, user_id)). A new row gets 0 for
    an unknown count; an existing row keeps what it has."""
    counts = [psn_trophy_counts(title)[c] for c in _PSN_COUNT_COLUMNS]
    cols = ', '.join(_PSN_COUNT_COLUMNS)
    values = ', '.join('COALESCE(?, 0)' for _ in _PSN_COUNT_COLUMNS)
    updates = ',\n            '.join(
        f'{c} = COALESCE(?, psn_games.{c})' for c in _PSN_COUNT_COLUMNS)
    conn.execute(f"""
        INSERT INTO psn_games (
            npwr_id, user_id, title, platform, icon_url, {cols},
            last_updated, linked_game_id
        ) VALUES (?, ?, ?, ?, ?, {values}, datetime('now'), ?)
        ON CONFLICT(npwr_id, user_id) DO UPDATE SET
            title = excluded.title,
            platform = excluded.platform,
            icon_url = COALESCE(excluded.icon_url, psn_games.icon_url),
            {updates},
            last_updated = datetime('now'),
            -- A link a person set stays; the sync's own it checks again (PASS-59-260).
            linked_game_id = CASE WHEN psn_games.link_set_by_hand = 1
                                  THEN psn_games.linked_game_id
                                  ELSE excluded.linked_game_id END
    """, (title.np_communication_id, user_id, title.title_name, platform, icon_url,
          *counts, linked_game_id, *counts))
