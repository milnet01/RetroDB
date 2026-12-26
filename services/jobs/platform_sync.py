# =============================================================================
# RETRODB - Platform Achievement Sync Job Manager
# =============================================================================
# Background sync of Steam and Xbox achievement progress data.
# =============================================================================

import threading
import time
import logging
from datetime import datetime, timedelta, timezone

from services.jobs.checkpoint import resume_rows, sync_checkpoint
from services.log_redactor import redact
from services.jobs.base import (
    _get_conn, _commit_with_retry,
    persist_job_start, persist_job_progress, persist_job_complete,
    resolve_terminal_status, shutdown_requested,
    acquire_job_singleton_lock, release_singleton_fd,
    pad_resume_game_ids, restore_progress_counts,
    try_acquire_singleton_or_warn,
)

logger = logging.getLogger(__name__)


def N_(message):
    """Mark a message for the catalog without translating it: these are set
    in a job thread, where no reader's language is known (PASS-59-246)."""
    return message


def _say(message):
    """A marked message in the reader's language, inside a request; a raw
    error text, which has no msgid, comes back as it is."""
    if not message:
        return message
    from flask import has_request_context
    if not has_request_context():
        return message
    from flask_babel import gettext
    return gettext(message)


def _shared_steam_credentials():
    """(key, id) from the install-wide scraper settings file, or ('', '')."""
    import os, json
    import config
    settings_file = getattr(config, 'SCRAPER_SETTINGS_FILE', None) or os.path.join(
        config.BASE_DIR, 'data', 'scraper_settings.json')
    try:
        if os.path.exists(settings_file):
            with open(settings_file, 'r', encoding='utf-8') as f:
                keys = json.load(f).get('api_keys', {})
                return keys.get('steam_api_key', ''), keys.get('steam_id', '')
    except Exception as e:
        logger.warning(f"Could not load Steam credentials: {e}")
    return '', ''


def _get_steam_credentials(user_id=None, id_typed=False):
    """Return (steam_api_key, steam_id) for the caller.

    Credentials live in user_settings, keyed by user_id (Pass 31.4). The
    install-wide key in Settings > Scraping is the admins': it serves an
    admin with none of their own, or a caller with no user, and never anyone
    else, whose library would otherwise land under the admin's account
    (PASS-59-241; docs/specs/auth.md allows only the RA fallback for all).

    `id_typed` says the caller supplies the Steam ID, so their own saved key
    counts without a saved ID; the ID returned may then be ''.
    """
    if user_id is None:
        return _shared_steam_credentials()
    is_admin = False
    try:
        conn = _get_conn()
        try:
            row = conn.execute(
                "SELECT us.steam_api_key, us.steam_id, u.role FROM users u "
                "LEFT JOIN user_settings us ON us.user_id = u.id WHERE u.id = ?",
                (user_id,),
            ).fetchone()
        finally:
            conn.close()
        if row:
            if row['steam_api_key'] and (row['steam_id'] or id_typed):
                return row['steam_api_key'], row['steam_id'] or ''
            is_admin = row['role'] == 'admin'
    except Exception as e:
        logger.warning(f"Could not load per-user Steam credentials: {e}")
    return _shared_steam_credentials() if is_admin else ('', '')


def steam_id_for_typed_key(user_id):
    """The saved Steam ID that goes with a key typed with no ID, or ''.

    The caller's own, if saved. The install-wide ID only when the typed key
    replaces the install-wide one: an admin with no key of their own. An
    admin's own key is never paired with it (PASS-59-816).
    """
    conn = _get_conn()
    try:
        row = conn.execute(
            "SELECT us.steam_api_key, us.steam_id, u.role FROM users u "
            "LEFT JOIN user_settings us ON us.user_id = u.id WHERE u.id = ?",
            (user_id,),
        ).fetchone()
    finally:
        conn.close()
    if not row:
        return ''
    if row['steam_id']:
        return row['steam_id']
    if row['role'] == 'admin' and not row['steam_api_key']:
        return _shared_steam_credentials()[1]
    return ''


# Where to save a missing ID: beside the caller's own key, or beside the
# install-wide one.
_ID_NOT_SAVED = (
    N_("Steam ID not saved. Add it under Settings → My Profile."),
    N_("Steam ID not saved. Add it under Settings → Scraping."))
_ID_NOT_SAVED_STORE_ONLY = (
    N_("Steam ID not saved (add it under Settings → My Profile): "
       "only store details were filled."),
    N_("Steam ID not saved (add it under Settings → Scraping): "
       "only store details were filled."))


def _has_own_steam_key(user_id):
    conn = _get_conn()
    try:
        row = conn.execute("SELECT steam_api_key FROM user_settings WHERE user_id = ?",
                           (user_id,)).fetchone()
    finally:
        conn.close()
    return bool(row and row['steam_api_key'])


def steam_account_problem(user_id, otherwise, id_missing=_ID_NOT_SAVED):
    """What to tell a caller whose sync has no Steam account: one of
    `id_missing` when a key is there and only the saved ID is not, else
    `otherwise`. An ID typed on the import page is not saved, so the sync
    cannot use it."""
    key, steam_id = _get_steam_credentials(user_id=user_id, id_typed=True)
    if key and not steam_id:
        own, install_wide = id_missing
        return own if _has_own_steam_key(user_id) else install_wide
    return otherwise


# `store_filled`: a scrape history entry from the Steam store means it has already
# answered for this game, so it is not asked again on every sync. Read as JSON,
# so it does not hang on how the history was spaced.
_STEAM_GAMES_SQL = """
    SELECT g.id, g.title, g.steam_app_id, s.folder AS system_folder,
           CASE WHEN json_valid(g.scrape_history) THEN EXISTS (
               SELECT 1 FROM json_each(g.scrape_history)
               WHERE json_extract(json_each.value, '$.primary_source') = 'steam')
           ELSE 0 END AS store_filled
    FROM games g LEFT JOIN systems s ON s.id = g.system_id
"""


def _fill_from_steam_store(game):
    """Fill this game's empty fields from its Steam store page (PASS-59-218).

    The store says nothing about most of what a scrape finds, so the game still
    counts as waiting for one. No reply records nothing, so the next sync asks
    again. A store that says it has no such app (a delisted game) is recorded
    as an answer, so it is not asked again on every sync.
    """
    from scraper.hybrid_scraper import apply_hybrid_metadata
    from scraper.scrape_steam import app_details_reply

    details, gone = app_details_reply(game['steam_app_id'])
    if gone:
        _note_not_in_store(game['id'])
    elif details:
        apply_hybrid_metadata(
            game['id'], 'steam', game['steam_app_id'], game['system_folder'],
            fill_gaps=False, primary_data=details, mark_scraped=False)


def _note_not_in_store(game_id):
    """Add a Steam entry that filled nothing to the game's scrape history."""
    import json
    from datetime import datetime
    conn = _get_conn()
    try:
        row = conn.execute("SELECT scrape_history FROM games WHERE id = ?", (game_id,)).fetchone()
        try:
            history = json.loads(row[0]) if row and row[0] else []
        except (ValueError, TypeError):
            history = []
        if not isinstance(history, list):
            history = []
        history.append({'timestamp': datetime.now().isoformat(), 'primary_source': 'steam',
                        'sources_used': [], 'fields_filled': [], 'fields_missing': [],
                        'scrape_mode': 'not_in_store'})
        conn.execute("UPDATE games SET scrape_history = ? WHERE id = ?",
                     (json.dumps(history), game_id))
        conn.commit()
    finally:
        conn.close()


def _save_steam_play_time(cursor, game_id, user_id, owned):
    """Keep what Steam says about this person's time with this game."""
    cursor.execute("""
        INSERT INTO platform_play_time
            (user_id, game_id, source, minutes, last_played, updated_at)
        VALUES (?, ?, 'steam', ?, ?, ?)
        ON CONFLICT(user_id, game_id, source) DO UPDATE SET
            minutes = excluded.minutes,
            last_played = excluded.last_played,
            updated_at = excluded.updated_at
    """, (
        user_id, game_id,
        owned.get('playtime_forever', 0),
        owned.get('rtime_last_played', 0),
        datetime.now(timezone.utc).isoformat(),
    ))


def _upsert_steam_progress(cursor, game_id, user_id, app_id, result):
    """UPSERT game_achievement_progress for a Steam game (Pass 38.7).

    Single source of truth for the row-level progress write — used by both
    the bulk-sync job and the single-game route. `result` carries `earned`
    and `total` from the Steam Web API response.
    """
    cursor.execute("""
        INSERT INTO game_achievement_progress
            (game_id, user_id, earned_achievements, total_achievements,
             completion_percentage, last_synced, steam_app_id, source)
        VALUES (?, ?, ?, ?, ?, ?, ?, 'steam')
        ON CONFLICT(game_id, user_id) DO UPDATE SET
            earned_achievements = excluded.earned_achievements,
            total_achievements = excluded.total_achievements,
            completion_percentage = excluded.completion_percentage,
            last_synced = excluded.last_synced,
            steam_app_id = excluded.steam_app_id,
            source = 'steam'
    """, (
        game_id,
        user_id,
        result['earned'],
        result['total'],
        round(result['earned'] / result['total'] * 100, 1) if result['total'] > 0 else 0,
        datetime.now(timezone.utc).isoformat(),
        app_id,
    ))


def _upsert_ra_progress(cursor, game_id, user_id, ra_game_id, earned, total,
                        earned_points, total_points, has_list):
    """UPSERT game_achievement_progress for a RetroAchievements game
    (PASS-59-551). Used by the bulk sync job and the single-game route.

    `has_list` is whether the reply carried the per-achievement list. Without
    one, the points sums are 0 even though the game has achievements, so a
    stored row keeps its points instead of losing them (Pass 48.4); a new row
    still gets 0.
    """
    keep_points = 1 if (not has_list and total > 0) else 0
    cursor.execute("""
        INSERT INTO game_achievement_progress
            (game_id, user_id, ra_game_id, earned_achievements, total_achievements,
             earned_points, total_points, completion_percentage, last_synced, source)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'ra')
        ON CONFLICT(game_id, user_id) DO UPDATE SET
            ra_game_id = excluded.ra_game_id,
            earned_achievements = excluded.earned_achievements,
            total_achievements = excluded.total_achievements,
            earned_points = CASE WHEN ? THEN game_achievement_progress.earned_points
                                 ELSE excluded.earned_points END,
            total_points = CASE WHEN ? THEN game_achievement_progress.total_points
                                ELSE excluded.total_points END,
            completion_percentage = excluded.completion_percentage,
            last_synced = excluded.last_synced,
            source = 'ra'
    """, (
        game_id, user_id, ra_game_id, earned, total, earned_points, total_points,
        round(earned / total * 100, 1) if total > 0 else 0,
        datetime.now(timezone.utc).isoformat(),
        keep_points, keep_points,
    ))


def _upsert_xbox_progress(cursor, game_id, user_id, title_id, result):
    """UPSERT game_achievement_progress for an Xbox game (Pass 38.7).

    Single source of truth for the row-level progress write — used by both
    the bulk-sync job and the single-game route.
    """
    cursor.execute("""
        INSERT INTO game_achievement_progress
            (game_id, user_id, earned_achievements, total_achievements,
             completion_percentage, last_synced, xbox_title_id, source)
        VALUES (?, ?, ?, ?, ?, ?, ?, 'xbox')
        ON CONFLICT(game_id, user_id) DO UPDATE SET
            earned_achievements = excluded.earned_achievements,
            total_achievements = excluded.total_achievements,
            completion_percentage = excluded.completion_percentage,
            last_synced = excluded.last_synced,
            xbox_title_id = excluded.xbox_title_id,
            source = 'xbox'
    """, (
        game_id,
        user_id,
        result['earned'],
        result['total'],
        round(result['earned'] / result['total'] * 100, 1) if result['total'] > 0 else 0,
        datetime.now(timezone.utc).isoformat(),
        title_id,
    ))


def steam_language(user_id):
    """The Steam API language for a user's chosen locale; 'english' when
    none is set or it cannot be read (PASS-59-218)."""
    from scraper.scrape_steam import STEAM_LANGUAGES
    locale = None
    try:
        conn = _get_conn()
        try:
            row = conn.execute(
                "SELECT locale_preference FROM user_settings WHERE user_id = ?",
                (user_id,),
            ).fetchone()
        finally:
            conn.close()
        if row:
            locale = row[0]
    except Exception as e:
        logger.warning(f"Could not read the language of user {user_id}: {e}")
    return STEAM_LANGUAGES.get(locale, 'english')


def _upsert_steam_achievements(cursor, game_id, app_id, api_key, player_result, user_id,
                               *, lang='english'):
    """Upsert individual Steam achievements for a game (Pass 31.2 — per user).

    Merges player progress with achievement schema (for icons, and names and
    descriptions in `lang`).
    Returns the number of rows upserted.
    """
    from scraper.scrape_steam import get_achievement_schema

    achievements = player_result.get('achievements', [])
    if not achievements:
        return 0

    # Build schema lookup. The schema is asked for only when an achievement
    # has no stored row with an icon in this language: one request per game
    # on every sync is wasted once they are stored (PASS-59-414 PF03b#11).
    stored = {row[0] for row in cursor.execute(
        "SELECT apiname FROM steam_achievements "
        "WHERE game_id = ? AND user_id = ? AND icon_url != '' AND lang = ?",
        (game_id, user_id, lang))}
    schema_map = {}
    if any(a.get('apiname') and a['apiname'] not in stored for a in achievements):
        try:
            schema = get_achievement_schema(api_key, app_id, lang=lang)
            for s in schema:
                schema_map[s.get('name', '')] = s
        except Exception as e:
            logger.warning(f"Could not fetch schema for app {app_id}: {e}")

    count = 0
    for ach in achievements:
        apiname = ach.get('apiname', '')
        if not apiname:
            continue
        schema_entry = schema_map.get(apiname, {})
        # A failed or partial schema call keeps the stored name, text, icons,
        # hidden flag and language rather than blanking them (PASS-59-371).
        from_schema = 1 if schema_entry else 0
        cursor.execute("""
            INSERT INTO steam_achievements
                (game_id, user_id, apiname, name, description, icon_url, icon_locked_url,
                 hidden, lang, achieved, unlock_time)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(game_id, apiname, user_id) DO UPDATE SET
                name = CASE WHEN ? THEN excluded.name ELSE steam_achievements.name END,
                description = CASE WHEN ? THEN excluded.description ELSE steam_achievements.description END,
                icon_url = CASE WHEN ? THEN excluded.icon_url ELSE steam_achievements.icon_url END,
                icon_locked_url = CASE WHEN ? THEN excluded.icon_locked_url ELSE steam_achievements.icon_locked_url END,
                hidden = CASE WHEN ? THEN excluded.hidden ELSE steam_achievements.hidden END,
                lang = CASE WHEN ? THEN excluded.lang ELSE steam_achievements.lang END,
                achieved = excluded.achieved,
                unlock_time = excluded.unlock_time
        """, (
            game_id,
            user_id,
            apiname,
            schema_entry.get('displayName', ach.get('name', apiname)),
            schema_entry.get('description', ach.get('description', '')),
            schema_entry.get('icon', ''),
            schema_entry.get('icongray', ''),
            1 if schema_entry.get('hidden') else 0,
            lang if from_schema else '',
            1 if ach.get('achieved') else 0,
            ach.get('unlocktime', 0),
            *([from_schema] * 6),
        ))
        count += 1
    return count


def _upsert_xbox_achievements(cursor, game_id, achievements, user_id):
    """Upsert individual Xbox achievements for a game (Pass 31.2 — per user).

    Returns the number of rows upserted.
    """
    from scraper.scrape_xbox import unlock_time as _unlock_time

    count = 0
    for ach in achievements:
        ach_id = str(ach.get('id') or '')
        if not ach_id:
            continue

        name = ach.get('name', '')
        description = ach.get('description', '')
        achieved = 1 if ach.get('progressState') == 'Achieved' else 0
        unlock_time = _unlock_time(ach)

        # Extract gamerscore from rewards
        gamerscore = 0
        for reward in ach.get('rewards') or []:
            if reward.get('type') == 'Gamerscore':
                try:
                    gamerscore = int(reward.get('value', 0))
                except (ValueError, TypeError):
                    pass

        # Extract icon URLs from mediaAssets
        icon_url = ''
        icon_locked_url = ''
        for asset in ach.get('mediaAssets') or []:
            if asset.get('type') == 'Icon':
                icon_url = asset.get('url', '')
            elif asset.get('type') == 'LockedIcon':
                icon_locked_url = asset.get('url', '')

        cursor.execute("""
            INSERT INTO xbox_achievements
                (game_id, user_id, achievement_id, name, description, icon_url, icon_locked_url,
                 gamerscore, achieved, unlock_time)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(game_id, achievement_id, user_id) DO UPDATE SET
                name = excluded.name,
                description = excluded.description,
                icon_url = excluded.icon_url,
                icon_locked_url = excluded.icon_locked_url,
                gamerscore = excluded.gamerscore,
                achieved = excluded.achieved,
                unlock_time = excluded.unlock_time
        """, (
            game_id, user_id, ach_id, name, description, icon_url, icon_locked_url,
            gamerscore, achieved, unlock_time,
        ))
        count += 1
    return count


class SteamSyncJob:
    """Manages Steam achievement sync jobs in background"""

    def __init__(self):
        self._lock = threading.Lock()
        self._thread = None
        self._singleton_fd = None
        self.reset()

    def reset(self):
        """Reset job state"""
        self.job_id = None
        self.running = False
        self.completed = False
        self.cancelled = False
        self.current_index = 0
        self.total_games = 0
        self.success_count = 0
        self.failed_count = 0
        self.skipped_count = 0
        self.current_game_title = ""
        self.error_message = None
        # A finished run's word to the user that is not a failure (VD-L3).
        self.note_message = None
        self._resume_game_ids = None  # Set by resume_from_params for proper resume
        self._user_id = None  # Pass 31.4 — caller's user_id for credential lookup

    def get_status(self):
        """Get current sync status"""
        with self._lock:
            percent = int((self.current_index / self.total_games * 100)) if self.total_games > 0 else 0
            return {
                'job_id': self.job_id,
                'running': self.running,
                'completed': self.completed,
                'cancelled': self.cancelled,
                'current': self.current_index,
                'total': self.total_games,
                'percent': percent,
                'success': self.success_count,
                'failed': self.failed_count,
                'skipped': self.skipped_count,
                'current_game': self.current_game_title,
                'error': _say(self.error_message),
                'note': _say(self.note_message),
            }

    def start(self, user_id=None):
        """Start Steam achievement sync for all Steam-imported games.

        Pass 31.4 — `user_id` selects whose stored Steam credentials to use.
        Legacy callers without a user_id fall back to the scraper_settings.json
        keys (single-tenant compat).
        """
        with self._lock:
            if self.running:
                return {'success': False, 'error': _say(N_('Sync already running'))}
            singleton_fd = acquire_job_singleton_lock('steam_sync')
            if singleton_fd is None:
                return {
                    'success': False,
                    'error': _say(N_('Steam sync is already running on another worker process.')),
                }
            self.reset()
            self._singleton_fd = singleton_fd
            self.job_id = f"steam_sync_{int(time.time())}"
            self.running = True
            self._user_id = user_id

        self._thread = threading.Thread(target=self._run_sync, daemon=True)
        self._thread.start()
        return {'success': True, 'job_id': self.job_id}

    def cancel(self):
        """Cancel the sync"""
        with self._lock:
            if self.running and not self.completed:
                self.cancelled = True
                return {'success': True}
            return {'success': False, 'error': _say(N_('No running sync to cancel'))}

    def resume_from_params(self, params, progress=None):
        """Resume Steam sync from persisted params after server restart.

        Uses persisted game_ids, user_id, and progress to continue from where
        it left off. Pre-31 snapshots without a user_id are dropped: every
        per-user upsert would fail `user_id NOT NULL` (migration 009) while
        the job still reported `completed`.
        """
        game_ids = params.get('game_ids')
        resume_index = progress.get('current', 0) if progress else 0
        user_id = params.get('user_id')

        if not user_id:
            logger.info("Steam sync resume skipped: params missing user_id (pre-Pass-31 snapshot)")
            return False

        if resume_index > 0 and game_ids:
            remaining_ids = game_ids[resume_index:]

            with self._lock:
                if self.running:
                    return False
                singleton_fd = try_acquire_singleton_or_warn('steam_sync')
                if singleton_fd is None:
                    return False
                self.reset()
                self._singleton_fd = singleton_fd
                self.job_id = f"steam_sync_{int(time.time())}_resume"
                self._resume_game_ids = pad_resume_game_ids(resume_index, remaining_ids)
                self.running = True
                self._user_id = user_id
                restore_progress_counts(self, resume_index, progress)

            self._thread = threading.Thread(target=self._run_sync, daemon=True)
            self._thread.start()

            logger.info(
                f"Resumed Steam sync: {resume_index}/{len(game_ids)} done "
                f"({self.success_count}ok/{self.failed_count}fail/{self.skipped_count}skip), "
                f"continuing with {len(remaining_ids)} remaining"
            )
            return True

        # No progress data — start from scratch for the originating user.
        result = self.start(user_id=user_id)
        if result.get('success'):
            logger.info("Auto-resumed Steam achievement sync (from start)")
        return result.get('success', False)

    def _run_sync(self):
        """Background sync thread"""
        from scraper.scrape_steam import get_owned_games, get_player_achievements

        _last_persist_time = time.time()
        persist_id = None

        try:
            steam_api_key, steam_id = _get_steam_credentials(user_id=self._user_id)
            has_account = bool(steam_api_key and steam_id)

            # Use pre-set game IDs from resume, or query from DB
            if self._resume_game_ids is not None:
                game_ids = self._resume_game_ids
                self._resume_game_ids = None

                conn = _get_conn()
                games = resume_rows(conn, _STEAM_GAMES_SQL + " WHERE g.id IN ({ids})", game_ids)
                conn.close()
            else:
                conn = _get_conn()
                c = conn.cursor()
                c.execute(f"{_STEAM_GAMES_SQL} "
                          "WHERE g.steam_app_id IS NOT NULL AND g.steam_app_id != ''")
                games = [dict(row) for row in c.fetchall()]
                conn.close()

            # The store needs no account, so a sync without one still fills
            # games from it. With nothing to fill, it has nothing to do.
            if not has_account and all(g is None or g['store_filled'] for g in games):
                # Reads the database, so not under the lock a status poll takes.
                problem = steam_account_problem(
                    self._user_id, N_("Steam API key or Steam ID not configured"))
                with self._lock:
                    self.completed = True
                    self.running = False
                    self.error_message = problem
                release_singleton_fd(self)
                return

            with self._lock:
                self.total_games = len(games)

            # Persist job start for crash recovery (include game IDs + user_id
            # for resume; Pass 31.4 keeps credentials bound to the originating
            # user across restarts).
            persist_id = persist_job_start('steam_sync', {
                'game_ids': [g['id'] if g is not None else None for g in games],
                'user_id': self._user_id,
            })

            if not games:
                with self._lock:
                    self.completed = True
                    self.running = False
                    self.error_message = N_("No Steam games found to sync")
                release_singleton_fd(self)
                persist_job_complete(persist_id, status='completed', error="No Steam games found")
                return

            language = steam_language(self._user_id)
            owned_games = {}
            if has_account:
                owned_games = {str(owned.get('appid')): owned
                               for owned in get_owned_games(steam_api_key, steam_id) or []}

            answered = refused = 0
            sync_conn = _get_conn()
            try:
                sync_cursor = sync_conn.cursor()

                for i, game in enumerate(games):
                    # Skip None placeholders (already-processed items from resume)
                    if game is None:
                        continue

                    with self._lock:
                        if self.cancelled:
                            break
                        self.current_index = i + 1
                        self.current_game_title = game['title']

                    progress, _last_persist_time = sync_checkpoint(
                        self, i, len(games), _last_persist_time)
                    if progress:
                        persist_job_progress(persist_id, progress)

                    try:
                        if not game['store_filled']:
                            try:
                                _fill_from_steam_store(game)
                            except Exception as e:
                                # Play time and achievements do not need the store.
                                logger.warning(f"Steam store details not applied for game "
                                               f"{game['id']}: {redact(str(e))}")
                        owned = owned_games.get(str(game['steam_app_id']))
                        if owned and self._user_id:
                            _save_steam_play_time(sync_cursor, game['id'], self._user_id, owned)
                            _commit_with_retry(sync_conn)

                        result = None
                        if has_account:
                            result = get_player_achievements(
                                steam_api_key, steam_id, game['steam_app_id'], lang=language)
                        if result is None or result.get('no_stats'):
                            # No answer to an asked question is a failure; a
                            # game with no achievements is only skipped.
                            with self._lock:
                                if has_account and result is None:
                                    refused += 1
                                    self.failed_count += 1
                                else:
                                    answered += 1
                                    self.skipped_count += 1
                            if has_account:
                                # A request was made: keep the 1 s pace (PASS-49-7).
                                shutdown_requested.wait(1.0)
                            continue

                        # Save individual achievements first: it may fetch the
                        # schema over the network, which must happen before this
                        # game's first write opens the transaction (PASS-59-389).
                        _upsert_steam_achievements(
                            sync_cursor, game['id'], game['steam_app_id'],
                            steam_api_key, result, self._user_id, lang=language)
                        # Upsert into game_achievement_progress (Pass 31.2 — per user).
                        _upsert_steam_progress(
                            sync_cursor, game['id'], self._user_id,
                            game['steam_app_id'], result)

                        # Commit each game immediately. Batching across games left
                        # a prior game's writes uncommitted, so the next game's
                        # except-branch rollback() discarded them while
                        # success_count had already counted them (silent data
                        # loss). Per-game commit also shortens the write-lock hold.
                        _commit_with_retry(sync_conn)

                        with self._lock:
                            self.success_count += 1

                    except Exception as e:
                        logger.error(f"Error syncing Steam achievements for game {game['id']}: {e}")
                        try:
                            sync_conn.rollback()
                        except Exception:
                            pass
                        with self._lock:
                            self.failed_count += 1

                    # Rate limit: 1 request per second — Pass 40.10:
                    # shutdown-aware sleep so SIGTERM collapses the wait.
                    shutdown_requested.wait(1.0)

            finally:
                sync_conn.close()

            note = None
            if not has_account:
                # The store filled what it could; say why nothing else was.
                note = steam_account_problem(
                    self._user_id,
                    N_("Steam API key or Steam ID not configured: "
                       "only store details were filled."),
                    id_missing=_ID_NOT_SAVED_STORE_ONLY)
            with self._lock:
                self.completed = True
                self.running = False
                _final_status = resolve_terminal_status(self.cancelled)
                if refused and not answered and not self.success_count:
                    self.error_message = N_(
                        "Could not get achievements from Steam. Try again later, "
                        "and check that your game details are public.")
                self.note_message = note
            release_singleton_fd(self)

            if persist_id:
                persist_job_complete(persist_id, status=_final_status)

        except Exception as e:
            logger.error(f"Steam sync error: {e}")
            with self._lock:
                self.completed = True
                self.running = False
                self.error_message = redact(str(e))
            release_singleton_fd(self)
            if persist_id:
                persist_job_complete(persist_id, status='failed', error=str(e))


# How long a stored total stands in for one the title history left out: an
# add-on can raise it without anything being unlocked.
_XBOX_TOTAL_DAYS = 30


def _synced_lately(last_synced):
    since = datetime.now(timezone.utc) - timedelta(days=_XBOX_TOTAL_DAYS)
    return last_synced > since.isoformat()


def xbox_unchanged_ids(titles, games):
    """Ids of synced games whose earned and total counts in the title history
    match the stored ones. Nothing when the history is missing or carries no
    counts, so every game is asked about, as before (PASS-59-393). For some
    games it gives the earned count with a total of 0; the earned count then
    decides, for a game synced lately (PASS-59-706)."""
    counts = {}
    for title in titles or ():
        ach = title.get('achievement') if isinstance(title, dict) else None
        if isinstance(ach, dict) and 'currentAchievements' in ach and 'totalAchievements' in ach:
            counts[str(title.get('titleId'))] = (ach['currentAchievements'],
                                                 ach['totalAchievements'])
    unchanged = set()
    for g in games:
        earned, total = counts.get(str(g['xbox_title_id']), (None, None))
        if not (g.get('last_synced') and g.get('total_achievements')):
            continue
        if earned == g.get('earned_achievements') and (
                total == g['total_achievements']
                or (total == 0 and _synced_lately(g['last_synced']))):
            unchanged.add(g['id'])
    return unchanged


class XboxSyncJob:
    """Manages Xbox achievement sync jobs in background.

    Each user's OpenXBL key lives in `user_platform_tokens` (PASS-59-261), so
    the job must know whose key to call with. `start(user_id=…)` captures that
    at dispatch time and the worker thread reaches back through `self._user_id`.
    """

    def __init__(self):
        self._lock = threading.Lock()
        self._thread = None
        self._singleton_fd = None
        self.reset()

    def reset(self):
        """Reset job state"""
        self.job_id = None
        self.running = False
        self.completed = False
        self.cancelled = False
        self.current_index = 0
        self.total_games = 0
        self.success_count = 0
        self.failed_count = 0
        self.skipped_count = 0
        self.current_game_title = ""
        self.error_message = None
        self._resume_game_ids = None  # Set by resume_from_params for proper resume
        self._user_id = None  # Pass 27.3 — whose Xbox tokens to authenticate with

    def get_status(self):
        """Get current sync status"""
        with self._lock:
            percent = int((self.current_index / self.total_games * 100)) if self.total_games > 0 else 0
            return {
                'job_id': self.job_id,
                'running': self.running,
                'completed': self.completed,
                'cancelled': self.cancelled,
                'current': self.current_index,
                'total': self.total_games,
                'percent': percent,
                'success': self.success_count,
                'failed': self.failed_count,
                'skipped': self.skipped_count,
                'current_game': self.current_game_title,
                'error': _say(self.error_message),
            }

    def start(self, user_id=None):
        """Start Xbox achievement sync for all Xbox-imported games.

        Args:
            user_id: RetroDB users.id whose OpenXBL key the calls use.
                Required for new starts; resume paths read it back from
                persisted params.
        """
        if not user_id:
            return {'success': False, 'error': 'user_id required for Xbox sync'}
        with self._lock:
            if self.running:
                return {'success': False, 'error': _say(N_('Sync already running'))}
            singleton_fd = acquire_job_singleton_lock('xbox_sync')
            if singleton_fd is None:
                return {
                    'success': False,
                    'error': _say(N_('Xbox sync is already running on another worker process.')),
                }
            self.reset()
            self._singleton_fd = singleton_fd
            self.job_id = f"xbox_sync_{int(time.time())}"
            self._user_id = user_id
            self.running = True

        self._thread = threading.Thread(target=self._run_sync, daemon=True)
        self._thread.start()
        return {'success': True, 'job_id': self.job_id}

    def cancel(self):
        """Cancel the sync"""
        with self._lock:
            if self.running and not self.completed:
                self.cancelled = True
                return {'success': True}
            return {'success': False, 'error': _say(N_('No running sync to cancel'))}

    def resume_from_params(self, params, progress=None):
        """Resume Xbox sync from persisted params after server restart.

        Uses persisted game_ids and progress to continue from where it left off,
        prepending None placeholders for already-processed items and restoring counts.

        `params['user_id']` is the owner whose tokens to authenticate with
        (persisted by `persist_job_start` in `_run_sync`). Pre-Pass-27
        snapshots predate the field; those are dropped rather than
        resumed-under-admin because tokens may have rotated or been
        disconnected since the snapshot was taken.
        """
        game_ids = params.get('game_ids')
        user_id = params.get('user_id')
        resume_index = progress.get('current', 0) if progress else 0

        if not user_id:
            logger.info("Xbox sync resume skipped: params missing user_id (pre-Pass-27 snapshot)")
            return False

        # Checked before the old row is given up: a run that cannot start
        # would lose its saved progress.
        from scraper.scrape_xbox import load_tokens
        if not load_tokens(user_id):
            logger.info("Xbox sync resume refused: no OpenXBL key saved")
            return False

        if resume_index > 0 and game_ids:
            remaining_ids = game_ids[resume_index:]

            with self._lock:
                if self.running:
                    return False
                singleton_fd = try_acquire_singleton_or_warn('xbox_sync')
                if singleton_fd is None:
                    return False
                self.reset()
                self._singleton_fd = singleton_fd
                self.job_id = f"xbox_sync_{int(time.time())}_resume"
                self._user_id = user_id
                self._resume_game_ids = pad_resume_game_ids(resume_index, remaining_ids)
                self.running = True
                restore_progress_counts(self, resume_index, progress)

            self._thread = threading.Thread(target=self._run_sync, daemon=True)
            self._thread.start()

            logger.info(
                f"Resumed Xbox sync: {resume_index}/{len(game_ids)} done "
                f"({self.success_count}ok/{self.failed_count}fail/{self.skipped_count}skip), "
                f"continuing with {len(remaining_ids)} remaining"
            )
            return True

        # No progress data — start from scratch using the persisted user_id.
        result = self.start(user_id=user_id)
        if result.get('success'):
            logger.info("Auto-resumed Xbox achievement sync (from start)")
        return result.get('success', False)

    def _run_sync(self):
        """Background sync thread"""
        from scraper.scrape_xbox import (
            load_tokens, get_achievements, get_title_history, minutes_until_allowed)

        _last_persist_time = time.time()
        persist_id = None

        try:
            session = load_tokens(self._user_id)
            if not session:
                with self._lock:
                    self.completed = True
                    self.running = False
                    self.error_message = N_("Add your OpenXBL key in Settings > My Profile first.")
                release_singleton_fd(self)
                return
            api_key, xuid = session['api_key'], session['xuid']

            # Use pre-set game IDs from resume, or query from DB
            if self._resume_game_ids is not None:
                game_ids = self._resume_game_ids
                self._resume_game_ids = None

                conn = _get_conn()
                games = resume_rows(conn, """
                    SELECT g.id, g.title, g.xbox_title_id, s.folder AS system_folder
                    FROM games g LEFT JOIN systems s ON s.id = g.system_id
                    WHERE g.id IN ({ids})
                """, game_ids)
                conn.close()
            else:
                conn = _get_conn()
                c = conn.cursor()
                # Games this user never synced first, then the longest
                # unsynced: a sync stopped by OpenXBL's hourly count then
                # moves on next time instead of redoing the same games.
                c.execute("""
                    SELECT g.id, g.title, g.xbox_title_id, s.folder AS system_folder,
                           gap.earned_achievements, gap.total_achievements, gap.last_synced
                    FROM games g
                    LEFT JOIN systems s ON s.id = g.system_id
                    LEFT JOIN game_achievement_progress gap
                        ON gap.game_id = g.id AND gap.user_id = ?
                    WHERE g.xbox_title_id IS NOT NULL AND g.xbox_title_id != ''
                    ORDER BY gap.last_synced IS NOT NULL, gap.last_synced, g.id
                """, (self._user_id,))
                games = [dict(row) for row in c.fetchall()]
                conn.close()

                # One call for the played-games list, then only the games
                # whose counts moved: one call per game ran into OpenXBL's
                # hourly limit on big libraries (PASS-59-393).
                if games:
                    unchanged = xbox_unchanged_ids(get_title_history(api_key), games)
                    games = [g for g in games if g['id'] not in unchanged]
                    with self._lock:
                        self.skipped_count += len(unchanged)
                    if not games:
                        with self._lock:
                            self.completed = True
                            self.running = False
                        release_singleton_fd(self)
                        return

            with self._lock:
                self.total_games = len(games)

            # Persist job start for crash recovery (include game IDs for
            # resume plus the owner whose tokens kicked off this sync — Pass
            # 27.3 — so resume_from_params can re-authenticate as the right
            # user rather than silently defaulting to admin).
            persist_id = persist_job_start('xbox_sync', {
                'game_ids': [g['id'] if g is not None else None for g in games],
                'user_id': self._user_id,
            })

            if not games:
                with self._lock:
                    self.completed = True
                    self.running = False
                    self.error_message = N_("No Xbox games found to sync")
                release_singleton_fd(self)
                persist_job_complete(persist_id, status='completed', error="No Xbox games found")
                return

            refused = 0
            sync_conn = _get_conn()
            try:
                sync_cursor = sync_conn.cursor()

                for i, game in enumerate(games):
                    # Skip None placeholders (already-processed items from resume)
                    if game is None:
                        continue

                    with self._lock:
                        if self.cancelled:
                            break
                        self.current_index = i + 1
                        self.current_game_title = game['title']

                    progress, _last_persist_time = sync_checkpoint(
                        self, i, len(games), _last_persist_time)
                    if progress:
                        persist_job_progress(persist_id, progress)

                    try:
                        result = get_achievements(
                            api_key, xuid, game['xbox_title_id'],
                            xbox360=game.get('system_folder') == 'xbox360')

                        if result is None:
                            if minutes_until_allowed(api_key):
                                with self._lock:
                                    self.error_message = N_(
                                        "OpenXBL's hourly limit was reached. Sync again "
                                        "in an hour: it starts with the games not synced yet.")
                                break
                            refused += 1
                            with self._lock:
                                self.failed_count += 1
                            shutdown_requested.wait(0.5)  # keep the pace (PASS-49-7)
                            continue

                        _upsert_xbox_progress(
                            sync_cursor, game['id'], self._user_id,
                            game['xbox_title_id'], result)
                        # Save individual achievements.
                        _upsert_xbox_achievements(
                            sync_cursor, game['id'], result.get('achievements', []), self._user_id)

                        # Commit each game immediately. Batching across games left
                        # a prior game's writes uncommitted, so the next game's
                        # except-branch rollback() discarded them while
                        # success_count had already counted them (silent data
                        # loss). Per-game commit also shortens the write-lock hold.
                        _commit_with_retry(sync_conn)

                        with self._lock:
                            self.success_count += 1

                    except Exception as e:
                        logger.error(f"Error syncing Xbox achievements for game {game['id']}: {e}")
                        try:
                            sync_conn.rollback()
                        except Exception:
                            pass
                        with self._lock:
                            self.failed_count += 1

                    # Pass 40.10 — shutdown-aware rate-limit sleep.
                    shutdown_requested.wait(0.5)

            finally:
                sync_conn.close()

            with self._lock:
                self.completed = True
                self.running = False
                _final_status = resolve_terminal_status(self.cancelled)
                if refused and not self.success_count and not self.error_message:
                    self.error_message = N_(
                        "Could not get achievements from Xbox. Try again later.")
            release_singleton_fd(self)

            if persist_id:
                persist_job_complete(persist_id, status=_final_status)

        except Exception as e:
            logger.error(f"Xbox sync error: {e}")
            with self._lock:
                self.completed = True
                self.running = False
                self.error_message = redact(str(e))
            release_singleton_fd(self)
            if persist_id:
                persist_job_complete(persist_id, status='failed', error=str(e))
