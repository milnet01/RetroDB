# settings_manager.py - Manages user-editable settings
# ================================================================================
# This module handles all user-configurable settings via the web interface.
# Settings are stored in data/settings.json (paths, preferences, server config).
# API keys are stored separately in data/scraper_settings.json.
# ================================================================================

import copy
import os
import json
import logging
import sys
import threading
from datetime import datetime, timezone

from services.atomic_io import atomic_write_json
import config

logger = logging.getLogger(__name__)

# Default settings file location.  Pinned to config.BASE_DIR so the file lives
# next to the executable in a PyInstaller frozen bundle (Pass 46.3 part 2),
# not inside _internal/. config.SETTINGS_FILE carries the test suite's override
# (PASS-59-239); a config.py copied before it existed falls back to the anchor.
SETTINGS_FILE = getattr(config, 'SETTINGS_FILE', None) or os.path.join(
    config.BASE_DIR, 'data', 'settings.json')

# In-memory cache for settings
_settings_cache = None
_settings_cache_mtime = None
# Pass 59.42 — True while the last load hit an existing settings.json it could
# not read, so what load_settings() returned was DEFAULTS, not the user's file.
# save_settings() must then not write that dict over the file.
_settings_read_failed = False
_settings_cache_lock = threading.Lock()
# set_setting reads, changes and saves: two at once in this process would
# each save a copy missing the other's change (PASS-59-249).
_settings_write_lock = threading.RLock()

def default_scan_paths() -> str:
    """Where Detect looks for emulators unless the admin says otherwise,
    joined like PATH (';' on Windows).  Linux: a manual /mnt/Emulators tree,
    Downloads, ~/.local/bin and /opt.  Windows: an Emulators folder at home
    or on C:, and Downloads.  macOS: both Applications folders and
    Downloads."""
    if sys.platform == 'win32':
        folders = (r'~\Emulators', r'~\Downloads', r'C:\Emulators')
    elif sys.platform == 'darwin':
        folders = ('/Applications', '~/Applications', '~/Downloads')
    else:
        folders = ('/mnt/Emulators', '~/Downloads', '~/.local/bin', '/opt')
    return os.pathsep.join(folders)


# The region choices a fresh install offers. Anything that needs the list when
# the setting is missing reads this one.
DEFAULT_REGION_OPTIONS = ('USA', 'Europe', 'Japan', 'World')

# The levels each log category can be switched on or off for. The Logging card
# and the settings validator both read this one tuple.
LOG_LEVELS = ('info', 'warning', 'error')

# Default values for user-editable settings
DEFAULT_SETTINGS = {
    # Setup wizard completion flag
    'setup_completed': False,

    # Paths - configured via Settings page or setup wizard
    'rom_path': '',
    'esde_gamelists_path': '',
    'esde_downloaded_media_path': '',
    'rpcs3_trophy_path': '',
    'bios_path': '',            # PASS-59-352: BIOS files for the built-in RetroArch
    
    # Server settings.  Only the port is user-editable — see _RETIRED_SETTINGS
    # below for why the bind address and debug mode are environment-only.
    'server_port': 5000,

    # UI Preferences
    'preferred_boxart': '2d',  # '2d' or '3d' - if 3d, falls back to 2d when unavailable
    'preferred_rating_system': 'esrb',  # esrb, pegi, cero, usk, acb, fpb, grac, classind
    
    # Scraper priority and enablement live in data/scraper_settings.json
    # (scraper.scraper_manager.load_scraper_settings), not here.

    # Feature toggles
    # PASS-59-169 — check GitHub for a new RetroDB once a day (admins see it)
    'update_check_auto': True,
    'enable_mist_effect': True,

    # Notification timeout settings (in seconds)
    'notification_timeouts': {
        'success': 3,
        'info': 3,
        'warning': 5,
        'error': 8
    },
    
    # ROM naming convention per system type
    # Each value is a list of tag keys in order. Title is always first (implicit).
    # Available tags: region, year, publisher, developer, genre, system_type, system_name
    'naming_convention': {
        'console':  ['region'],
        'handheld': ['region'],
        'computer': ['year', 'publisher'],
        'engine':   ['region'],
    },

    # Region options and default
    'region_options': list(DEFAULT_REGION_OPTIONS),
    'default_region': 'USA',

    # Article placement in game titles and ROM filenames
    # 'beginning' = natural: "The Legend of Zelda", "A Bug's Life"
    # 'end' = sort-friendly: "Legend of Zelda, The", "Bug's Life, A"
    'article_placement': 'beginning',

    # Pass 44 — multi-emulator launch settings.  See spec §Settings.
    'retroarch_binary':              '',
    'retroarch_cores_dir':           '',
    'launcher_backend':              'local',
    'launch_required_permission':    'launch',
    'launch_concurrent_same_game':   'reject',
    # PASS-59-81 — Play may download the player's missing core (admin switch).
    'player_core_downloads':         True,
    # Folders Detect walks for emulator programs (default_scan_paths).
    'emulator_scan_paths': default_scan_paths(),

    # Logging settings
    'logging': {
        'scraping': {
            'info': True,
            'warning': True,
            'error': True
        },
        'rom_tools': {
            'info': False,
            'warning': True,
            'error': True
        },
        'rom_reports': {
            'info': False,
            'warning': True,
            'error': True
        },
        'image_resize': {
            'info': True,
            'warning': True,
            'error': True
        }
    }
}

# Log categories that were once persisted under "logging" and have no logger
# now (log_manager.LOGGER_CATEGORIES). load_settings() drops them, and the
# validator accepts and discards them, so an old settings.json still loads
# and saves.
RETIRED_LOG_CATEGORIES = frozenset({'system'})

# Keys that were once persisted here and are no longer part of the settings
# surface.  An existing settings.json still holds them, so load_settings()
# drops them on the way in — otherwise they linger in the loaded dict, get
# re-saved forever, and show up in GET /api/settings as settings that
# configure nothing.
#
# Both are server bind configuration and are now environment-only
# (RETRODB_HOST / RETRODB_DEBUG), deliberately:
#   - debug_mode would let a Settings request turn on Flask's debug server,
#     and the Werkzeug debugger is an interactive Python console in the
#     browser — a remote-code-execution surface reachable from a settings
#     form.  Admin-gated is not the same as safe.
#   - server_host changes which interfaces the app answers on, which is not
#     something a web form should be able to do to its own host.
# `server_port` is genuinely benign and stays.
#
# scraper_priority / scraper_enabled were stored here but read from nowhere;
# the live values are in scraper_settings.json (PASS-59-63). The last six were
# stored and validated, and nothing read them (PASS-59-311).
_RETIRED_SETTINGS = frozenset({'server_host', 'debug_mode',
                               'scraper_priority', 'scraper_enabled',
                               'items_per_page', 'default_sort', 'default_sort_order',
                               'show_unscraped_first', 'enable_animations',
                               'enable_scanlines'})


class _UnreadSettings(dict):
    """Defaults handed out because settings.json could not be read. The mark
    travels with the dict, so another reader's good load cannot clear it."""


def ensure_settings_dir():
    """Ensure the data directory exists"""
    os.makedirs(os.path.dirname(SETTINGS_FILE), exist_ok=True)


def _invalidate_cache():
    """Invalidate the settings cache (called after saving)"""
    global _settings_cache, _settings_cache_mtime
    with _settings_cache_lock:
        _settings_cache = None
        _settings_cache_mtime = None


def _deep_merge(base, override):
    """Deep merge two dictionaries, with override values taking precedence"""
    result = base.copy()
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def load_settings():
    """Load settings from JSON file, merging with defaults. Uses in-memory caching."""
    with _settings_cache_lock:
        # A deep copy, so a caller changing a nested setting cannot change it
        # for everyone.
        return copy.deepcopy(_cached_settings())


def _cached_settings():
    """The settings themselves, read again when the file changed. The caller
    holds _settings_cache_lock, and copies what it hands out."""
    global _settings_cache, _settings_cache_mtime, _settings_read_failed
    
    ensure_settings_dir()
    
    # Check if we can use cached settings
    if _settings_cache is not None:
        # Check if file has been modified externally
        try:
            current_mtime = os.path.getmtime(SETTINGS_FILE) if os.path.exists(SETTINGS_FILE) else None
            if current_mtime == _settings_cache_mtime:
                return _settings_cache
        except OSError:
            pass
    
    # Need to load from disk - start with deep copy of defaults
    settings = copy.deepcopy(DEFAULT_SETTINGS)
    
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, 'r', encoding='utf-8') as f:
                saved = json.load(f)
                # Drop keys that are no longer part of the surface before
                # merging, so a settings.json written by an older version
                # degrades quietly instead of carrying dead keys forward.
                saved = {k: v for k, v in saved.items()
                         if k not in _RETIRED_SETTINGS}
                if isinstance(saved.get('logging'), dict):
                    saved['logging'] = {
                        k: v for k, v in saved['logging'].items()
                        if k not in RETIRED_LOG_CATEGORIES}
                # Deep merge saved settings with defaults (saved takes precedence)
                settings = _deep_merge(settings, saved)
                logger.debug("Loaded user settings from settings.json")
            
            # Update cache
            _settings_cache = settings
            _settings_cache_mtime = os.path.getmtime(SETTINGS_FILE)
            _settings_read_failed = False
        except Exception as e:
            logger.warning(f"Could not load settings.json: {e}")
            settings = _UnreadSettings(settings)
            _settings_cache = settings
            _settings_cache_mtime = None
            _settings_read_failed = True
    else:
        # No file exists, cache the defaults
        _settings_cache = settings
        _settings_cache_mtime = None
        _settings_read_failed = False
    
    return _settings_cache


def last_read_failed():
    """True when the last load could not parse settings.json, so the settings
    in hand are defaults (PASS-59-360: setup must not reopen on that)."""
    return _settings_read_failed


def _settings_file_parses():
    try:
        with open(SETTINGS_FILE, 'r', encoding='utf-8') as f:
            return isinstance(json.load(f), dict)
    except Exception:
        return False


def _guard_unreadable_file(settings):
    """Pass 59.42 — decide whether a save may proceed after a failed read.

    The caller's dict was built from DEFAULTS, so writing it would destroy the
    user's file. If the file still does not parse, move it aside to
    ``settings.json.corrupt-<UTC timestamp>`` so it stays recoverable, and let
    the save through. If it parses now, the failure was transient: refuse, and
    let the next load read the real file.
    """
    global _settings_read_failed
    defaults_in_hand = _settings_read_failed or isinstance(settings, _UnreadSettings)
    if not defaults_in_hand or not os.path.exists(SETTINGS_FILE):
        return True
    if _settings_file_parses():
        logger.error("Refusing to save settings: the last read of settings.json "
                     "failed, so the settings in hand are defaults")
        _invalidate_cache()
        return False
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    kept = f"{SETTINGS_FILE}.corrupt-{stamp}"
    os.replace(SETTINGS_FILE, kept)
    logger.error(f"settings.json could not be read; kept it as {kept}")
    _settings_read_failed = False
    return True


def save_settings(settings):
    """Save settings to JSON file"""
    ensure_settings_dir()

    try:
        if not _guard_unreadable_file(settings):
            return False
        atomic_write_json(SETTINGS_FILE, settings)
        logger.info("Saved user settings to settings.json")
        
        # Invalidate cache so next load picks up new values
        _invalidate_cache()
        
        return True
    except Exception as e:
        logger.error(f"Could not save settings: {e}")
        return False


def get_setting(key, default=None):
    """Get a single setting value"""
    # Only this value is copied: some callers read one per game (PASS-59-718).
    with _settings_cache_lock:
        settings = _cached_settings()
        return copy.deepcopy(settings[key]) if key in settings else default


def set_setting(key, value):
    """Set a single setting value"""
    with _settings_write_lock:
        settings = load_settings()
        settings[key] = value
        return save_settings(settings)


def update_settings(changes):
    """Write `changes` over the saved settings under the write lock, so two
    saves at once cannot each drop the other's change (PASS-59-418).
    Returns the keys whose value changed, or None when the save failed."""
    with _settings_write_lock:
        settings = load_settings()
        changed = [k for k, v in changes.items() if settings.get(k) != v]
        settings.update(changes)
        return changed if save_settings(settings) else None


def get_effective_path(setting_key, config_fallback=''):
    """
    Get the effective path from settings.json.
    The config_fallback parameter exists for backwards compatibility but
    is always empty in normal operation — all paths are set via the web UI.
    """
    settings = load_settings()
    user_value = settings.get(setting_key, '')
    
    if isinstance(user_value, str) and user_value.strip():
        return user_value.strip()
    return config_fallback


def reset_to_defaults():
    """Reset all settings to defaults, except that setup stays done.

    `setup_completed` and `rom_path` are kept: with both at their defaults,
    /api/setup and /api/setup/browse-folders answer without a sign-in
    (PASS-59-265).
    """
    with _settings_write_lock:
        current = load_settings()
        settings = DEFAULT_SETTINGS.copy()
        for key in ('setup_completed', 'rom_path'):
            if key in current:
                settings[key] = current[key]
        return save_settings(settings)


# =============================================================================
# SETTINGS THAT REQUIRE RESTART
# =============================================================================

# A key belongs here only if a restart genuinely applies it.  `server_port` is
# read by server_port.resolve_server_port() in app.py's startup path, so a
# restart really does pick it up; `server_host` and `debug_mode` used to sit
# here promising the same thing while nothing ever read them.  `rom_path` is
# resolved each time it is used, so a save applies it at once (PASS-59-311).
RESTART_REQUIRED_SETTINGS = [
    'server_port',
]

def requires_restart(changed_keys):
    """Check if any of the changed settings require a restart"""
    return any(key in RESTART_REQUIRED_SETTINGS for key in changed_keys)
