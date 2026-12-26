# =============================================================================
# SCRAPER SETTINGS API BLUEPRINT
# =============================================================================
# Extracted from app.py - handles scraper configuration, API keys, and status checks
# 
# Routes:
#   GET  /api/scraper-settings         - Get scraper priority and settings
#   POST /api/scraper-settings         - Save scraper priority and settings
#   POST /api/scraper-api-keys         - Save API keys
#   GET  /api/check-scraper/<scraper>  - Check if scraper API is online
#   GET  /api/scraper-allowance/<scraper> - Check rate limits
# =============================================================================

from scraper import service_limits
import os
import json
import hashlib
import threading
import time
import urllib.request
import urllib.error
import requests
import logging
from datetime import datetime, timedelta, timezone

from flask import Blueprint, request, jsonify
from flask_babel import gettext as _

import config
from services.api_helpers import handle_api_errors, success, error
from services.atomic_io import atomic_write_json, holding
from services.auth import admin_required
from services.scraper_settings_validators import (
    validate_scraper_settings,
    validate_scraper_api_keys,
)
from scraper.scraper_manager import (
    invalidate_scraper_settings_cache,
    load_scraper_settings,
    rawg_key_from,
)

# Create blueprint
scraper_bp = Blueprint('scraper', __name__)

# Get logger
logger = logging.getLogger(__name__)

# =============================================================================
# CONSTANTS
# =============================================================================

# Path to scraper settings file - EXPORTED for use by app.py settings route.
# Anchored to config.BASE_DIR (writable user-data root) so the file lives
# next to the launcher in a frozen bundle, not inside _internal/.
# config.SCRAPER_SETTINGS_FILE carries the test suite's override (PASS-59-239);
# a config.py copied before it existed falls back to the anchor.
SCRAPER_SETTINGS_FILE = getattr(config, 'SCRAPER_SETTINGS_FILE', None) or os.path.join(
    config.BASE_DIR, 'data', 'scraper_settings.json')


# Held by each save from its read of the settings file to its write.
_settings_file_lock = threading.Lock()


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

# Pass 26.5 — API-key hygiene. Fields listed here are treated as secrets: on
# GET they're masked (`***<last4>`) before the response is serialized, and on
# PUT a value matching MASKED_SENTINEL (three-plus asterisks, optionally with
# last-4-visible tail) is interpreted as "don't change" and falls back to the
# stored value. Non-secret identifiers (client_id, usernames, model names,
# provider selector) are returned verbatim.
SECRET_API_KEY_FIELDS = frozenset({
    'tgdb',
    'tgdb_public',
    'igdb_client_secret',
    'rawg',
    'mobygames_apikey',
    'ra_apikey',
    'ai_gemini_api_key',
    'ai_openai_api_key',
    'ai_claude_api_key',
    'steam_api_key',
    'screenscraper_password',
    'screenscraper_devpassword',
    'screenscraper_devid',
    'removebg_api_key',
    'rawg_api_key',   # the older name rawg_key_from still reads
})

# The fields GET may send as they are. Any field on neither list is masked, so
# a key an older or hand-edited file holds is not sent in plain text.
PLAIN_API_KEY_FIELDS = frozenset({
    'igdb_client_id',
    'screenscraper_username',
    'ra_username',
    'steam_id',
    'ai_provider',
    'ai_gemini_model',
    'ai_gemini_project_id',
    'ai_openai_model',
    'ai_claude_model',
    'ai_claude_web_search',
})

# Passwords show no characters at all, not even the last four (PASS-59-362).
PASSWORD_FIELDS = frozenset({'screenscraper_password', 'screenscraper_devpassword'})

MASKED_SENTINEL_PREFIX = '***'


def mask_api_key(value):
    """Return a display-safe version of `value`: `***<last4>` or `***` if short.

    Empty/None → empty string. The output is intended purely for display — the
    real key stays in scraper_settings.json / config.py.
    """
    if not value:
        return ''
    value = str(value)
    if len(value) <= 4:
        return MASKED_SENTINEL_PREFIX
    return f"{MASKED_SENTINEL_PREFIX}{value[-4:]}"


def is_masked_sentinel(value):
    """True if `value` is a client echo of mask_api_key output (unchanged key)."""
    if not value or not isinstance(value, str):
        return False
    return value.startswith(MASKED_SENTINEL_PREFIX)


def mask_api_keys_for_response(api_keys):
    """Return a copy of `api_keys` with all but PLAIN_API_KEY_FIELDS masked."""
    if not isinstance(api_keys, dict):
        return api_keys
    masked = {}
    for key, value in api_keys.items():
        if key in PASSWORD_FIELDS:
            masked[key] = MASKED_SENTINEL_PREFIX if value else ''
        elif key in PLAIN_API_KEY_FIELDS:
            masked[key] = value
        else:
            masked[key] = mask_api_key(value)
    return masked


def api_key_defaults():
    """Every API-key field with its config.py fallback (empty where config has none).

    The one table behind both the saved-keys reader below and the Settings page.
    """
    return {
        'tgdb': getattr(config, 'THEGAMESDB_API_KEY', ''),
        'tgdb_public': getattr(config, 'THEGAMESDB_PUBLIC_API_KEY', ''),
        'igdb_client_id': getattr(config, 'IGDB_CLIENT_ID', ''),
        'igdb_client_secret': getattr(config, 'IGDB_CLIENT_SECRET', ''),
        'rawg': getattr(config, 'RAWG_API_KEY', ''),
        'mobygames_apikey': '',
        'ra_username': getattr(config, 'RETROACHIEVEMENTS_USERNAME', ''),
        'ra_apikey': getattr(config, 'RETROACHIEVEMENTS_API_KEY', ''),
        'ai_provider': getattr(config, 'AI_METADATA_PROVIDER', ''),
        'ai_gemini_api_key': getattr(config, 'AI_GEMINI_API_KEY', ''),
        'ai_gemini_model': '',
        'ai_gemini_project_id': '',
        'ai_openai_api_key': getattr(config, 'AI_OPENAI_API_KEY', ''),
        'ai_openai_model': '',
        'ai_claude_api_key': getattr(config, 'AI_CLAUDE_API_KEY', ''),
        'ai_claude_model': '',
        'ai_claude_web_search': '',
        'steam_api_key': '',
        'steam_id': '',
    }


def get_saved_api_keys():
    """Get API keys from saved settings, falling back to config.py"""
    keys = api_key_defaults()

    try:
        # Pass 57.5 — via the manager helper, not a fresh open(): this runs on
        # every /api/check-scraper request.
        saved_keys = load_scraper_settings().get('api_keys', {})
        # Override with saved keys (only if not empty)
        for key, value in saved_keys.items():
            if value:  # Only override if value is not empty
                keys[key] = value
    except Exception as e:
        logger.warning(f"Could not load saved API keys: {e}")

    return keys


# =============================================================================
# ROUTES
# =============================================================================

@scraper_bp.route('/api/scraper-settings', methods=['GET'])
@admin_required
def api_get_scraper_settings():
    """Get scraper priority and settings"""
    try:
        # Pass 57.5 — via the manager helper, not a fresh open(). The helper
        # already applies the config.py defaults this handler used to duplicate
        # in its own file-missing branch, and it hands back a copy, so the
        # masking below cannot leak `***` values into the shared cache.
        settings = load_scraper_settings()

        # Ensure all scrapers are in the settings (for backwards compatibility)
        # Add screenscraper if missing
        if 'screenscraper' not in settings.get('enabled', {}):
            settings.setdefault('enabled', {})['screenscraper'] = False
        if 'screenscraper' not in settings.get('priority', []):
            settings.setdefault('priority', []).append('screenscraper')

        # Add RAWG if missing (for older settings files)
        if 'rawg' not in settings.get('enabled', {}):
            settings.setdefault('enabled', {})['rawg'] = config.SCRAPER_RAWG_ENABLED
        if 'rawg' not in settings.get('priority', []):
            # Insert RAWG before screenscraper if possible
            priority = settings.get('priority', [])
            if 'screenscraper' in priority:
                idx = priority.index('screenscraper')
                priority.insert(idx, 'rawg')
            else:
                priority.append('rawg')
            settings['priority'] = priority

        # Add MobyGames if missing: last in priority, on by default (only
        # asked once a key is saved).
        if 'mobygames' not in settings.get('enabled', {}):
            settings.setdefault('enabled', {})['mobygames'] = True
        if 'mobygames' not in settings.get('priority', []):
            settings.setdefault('priority', []).append('mobygames')

        # Add AI if missing (for older settings files)
        if 'ai' not in settings.get('enabled', {}):
            settings.setdefault('enabled', {})['ai'] = False
        if 'ai' not in settings.get('priority', []):
            settings.get('priority', []).append('ai')

        # Pass 26.5 — mask secret API keys before returning.
        if isinstance(settings.get('api_keys'), dict):
            settings['api_keys'] = mask_api_keys_for_response(settings['api_keys'])

        # The settings stay at the top level beside the usual success flag,
        # so the pages reading .priority and .enabled need no change.
        return jsonify({**settings, 'success': True})
    except Exception as e:
        logger.error(f"Error loading scraper settings: {e}")
        return error(_('An internal error occurred'), 500)


@scraper_bp.route('/api/scraper-settings', methods=['POST'])
@admin_required
@handle_api_errors
@holding(_settings_file_lock)
def api_save_scraper_settings():
    """Save scraper priority and settings"""
    data = request.get_json()

    # Pass 45.11 — every persisted key validated against an allowlist; rejects
    # malformed shapes (string instead of bool, bogus scraper names, etc.) that
    # would otherwise crash scraper_manager on next call.
    ok, reason, data = validate_scraper_settings(data)
    if not ok:
        return error(_('invalid scraper settings: %(reason)s') % {'reason': reason}, 400)

    # Ensure data directory exists
    os.makedirs(os.path.dirname(SCRAPER_SETTINGS_FILE), exist_ok=True)

    # Load existing settings to preserve API keys
    existing = {}
    if os.path.exists(SCRAPER_SETTINGS_FILE):
        with open(SCRAPER_SETTINGS_FILE, 'r', encoding='utf-8') as f:
            existing = json.load(f)

    # Keys are kept from disk: this route never writes them (A14#3).
    if 'api_keys' in existing:
        data['api_keys'] = existing['api_keys']

    # Preserve match filtering settings if not in new data
    for key in ('minimum_match_score', 'match_mode', 'match_criteria'):
        if key in existing and key not in data:
            data[key] = existing[key]

    # Save to file
    atomic_write_json(SCRAPER_SETTINGS_FILE, data)
    # Pass 57.5 — the readers are cached now; without this the settings page
    # would keep reporting the pre-save values for up to the 30-second TTL.
    invalidate_scraper_settings_cache()

    logger.info(f"Saved scraper settings: priority={data.get('priority')}, enabled={data.get('enabled')}")

    return success(message='Settings saved')


@scraper_bp.route('/api/scraper-api-keys', methods=['POST'])
@admin_required
@handle_api_errors
@holding(_settings_file_lock)
def api_save_api_keys():
    """Save scraper API keys"""
    data = request.get_json()

    # Ensure data directory exists
    os.makedirs(os.path.dirname(SCRAPER_SETTINGS_FILE), exist_ok=True)

    # Load existing settings
    existing = {}
    if os.path.exists(SCRAPER_SETTINGS_FILE):
        with open(SCRAPER_SETTINGS_FILE, 'r', encoding='utf-8') as f:
            existing = json.load(f)

    # Pass 26.5 — for every secret field, treat `***<anything>` as "unchanged"
    # and keep the stored value. The frontend sends the masked display value
    # back on save when the user didn't retype the key.
    prior_keys = existing.get('api_keys', {}) if isinstance(existing.get('api_keys'), dict) else {}
    if isinstance(data, dict):
        for field in SECRET_API_KEY_FIELDS:
            if field in data and is_masked_sentinel(data[field]):
                data[field] = prior_keys.get(field, '')

    # Pass 45.11 — every field allowlisted; values type-checked. Runs AFTER
    # masked-sentinel substitution so the cleaned data round-trips even if the
    # frontend echoes the *** display value.
    ok, reason, data = validate_scraper_api_keys(data)
    if not ok:
        return error(_('invalid api keys: %(reason)s') % {'reason': reason}, 400)

    # Merge, so a key this form does not post (removebg_api_key) survives.
    if not isinstance(existing.get('api_keys'), dict):
        existing['api_keys'] = {}
    existing['api_keys'].update(data)

    # Save to file
    atomic_write_json(SCRAPER_SETTINGS_FILE, existing)
    invalidate_scraper_settings_cache()

    # New keys may be what a stopped service was waiting for. Only once they
    # are the ones read, or a running scrape stops it again with the old key.
    service_limits.clear_stops()
    clear_status_cache()

    logger.info("Saved API keys for scrapers")

    return success(message='API keys saved')


# A status check spends the outside service's allowance (TheGamesDB) or a call
# to the AI provider, so a result is served again for this long. Saving keys
# clears it; `?force=1` (the Settings "Check now" action) skips it.
STATUS_CACHE_SECONDS = 600
_status_cache = {}
_status_cache_lock = threading.Lock()


def clear_status_cache():
    """Forget every stored status result, e.g. after the keys change."""
    with _status_cache_lock:
        _status_cache.clear()


def _status_cache_key(scraper, api_keys):
    """The scraper plus a fingerprint of the saved keys, so a changed key misses."""
    blob = json.dumps(api_keys, sort_keys=True, default=str)
    return (scraper, hashlib.sha256(blob.encode('utf-8')).hexdigest())


def _is_settled(payload):
    """A result worth keeping: not an internal error or a passing network fault."""
    if not isinstance(payload, dict) or 'error' in payload:
        return False
    reason = str(payload.get('reason') or '')
    return not reason.startswith(('Connection', 'Timeout', 'Error:', 'HTTP 5'))


@scraper_bp.route('/api/check-scraper/<scraper>')
@admin_required
def api_check_scraper(scraper):
    """Check if a scraper API is online, reusing a result under ten minutes old."""
    force = request.args.get('force') in ('1', 'true')
    key = _status_cache_key(scraper, get_saved_api_keys())
    now = time.time()
    if not force:
        with _status_cache_lock:
            hit = _status_cache.get(key)
        if hit and now - hit[0] < STATUS_CACHE_SECONDS:
            return jsonify({**hit[1], 'cached': True, 'checked_at': int(hit[0])})
    response = _check_scraper_live(scraper)
    payload = response.get_json(silent=True)
    if _is_settled(payload):
        with _status_cache_lock:
            _status_cache[key] = (now, payload)
    return response


def _http_error_reason(e, fields, by_status=None):
    """Why a service refused a request: its own message, else a fixed one.

    Reads the first of `fields` found in the JSON body of the HTTPError `e`.
    When the body cannot be read as JSON, `by_status` maps a status code to
    a fixed message. With neither, the reason is 'HTTP <code>'.
    """
    reason = f'HTTP {e.code}'
    try:
        data = json.loads(e.read().decode('utf-8'))
        for field in fields:
            if field in data:
                reason = data[field]
                break
    except (ValueError, KeyError, OSError):
        reason = (by_status or {}).get(e.code, reason)
    return reason


def _screenscraper_params(api_keys):
    """The query for ScreenScraper's ssuserInfos.php, in the order it needs.

    The developer id and password come BEFORE the user's ssid and password.
    """
    from scraper.scrape_screenscraper import auth_params
    return auth_params(
        api_keys.get('screenscraper_username', ''),
        api_keys.get('screenscraper_password', ''),
        api_keys.get('screenscraper_devid'),
        api_keys.get('screenscraper_devpassword'))


# ---- one live check per service --------------------------------------------
# Each takes the saved API keys and the request timeout and returns the JSON
# reply for /api/check-scraper/<scraper>.

def _check_tgdb(api_keys, timeout):
    """TheGamesDB: try the public key first (per-IP), then the private (monthly pool)."""
    scraper = 'tgdb'
    tgdb_public = api_keys.get('tgdb_public', '') or getattr(config, 'THEGAMESDB_PUBLIC_API_KEY', '')
    tgdb_private = api_keys.get('tgdb') or getattr(config, 'THEGAMESDB_API_KEY', '')

    keys_to_try = []
    if tgdb_public:
        keys_to_try.append(('public', tgdb_public))
    if tgdb_private:
        keys_to_try.append(('private', tgdb_private))

    if not keys_to_try:
        return jsonify({'online': False, 'scraper': scraper, 'reason': 'No API key'})

    last_error = 'Connection error'
    for key_type, key in keys_to_try:
        try:
            url = f'https://api.thegamesdb.net/v1/Platforms?apikey={key}'
            req = urllib.request.Request(url, headers={'User-Agent': 'RetroDB/1.0'})
            urllib.request.urlopen(req, timeout=timeout)
            result = {'online': True, 'scraper': scraper}
            if key_type == 'private' and tgdb_public:
                result['note'] = 'Public key failed, using private key'
            return jsonify(result)
        except urllib.error.HTTPError as e:
            if e.code in (403, 429):
                logger.warning(f"TGDB {key_type} key returned {e.code}, trying next...")
                last_error = f'{key_type.title()} key: monthly limit reached or invalid'
                continue
            last_error = _http_error_reason(
                e, ('message', 'error', 'status'), {401: 'Invalid API key'})
        except Exception as e:
            logger.error(f"TGDB check error ({key_type}): {e}")
            last_error = 'Connection error'

    return jsonify({'online': False, 'scraper': scraper, 'reason': last_error})


def _check_igdb(api_keys, timeout):
    """IGDB: ask Twitch for a token with the saved client id and secret."""
    scraper = 'igdb'
    client_id = api_keys.get('igdb_client_id', '')
    client_secret = api_keys.get('igdb_client_secret', '')
    if not (client_id and client_secret):
        return jsonify({'online': False, 'scraper': scraper, 'reason': 'No credentials'})
    try:
        url = f'https://id.twitch.tv/oauth2/token?client_id={client_id}&client_secret={client_secret}&grant_type=client_credentials'
        req = urllib.request.Request(url, method='POST', headers={'User-Agent': 'RetroDB/1.0'})
        urllib.request.urlopen(req, timeout=timeout)
        return jsonify({'online': True, 'scraper': scraper})
    except urllib.error.HTTPError as e:
        reason = _http_error_reason(
            e, ('message', 'error'),
            {401: 'Invalid client ID or secret', 403: 'Access forbidden'})
        return jsonify({'online': False, 'scraper': scraper, 'reason': reason})
    except Exception as e:
        logger.error(f"IGDB check error: {e}")
        return jsonify({'online': False, 'scraper': scraper, 'reason': 'Connection error'})


def _check_rawg(api_keys, timeout):
    """RAWG.io: one games request; a good reply has a "results" array."""
    scraper = 'rawg'
    rawg_key = rawg_key_from(api_keys)
    if not rawg_key:
        return jsonify({'online': False, 'scraper': scraper, 'reason': 'No API key'})
    try:
        url = f'https://api.rawg.io/api/games?key={rawg_key}&page_size=1'
        req = urllib.request.Request(url, headers={'User-Agent': 'RetroDB/1.0'})
        response = urllib.request.urlopen(req, timeout=timeout)
        data = response.read().decode('utf-8')
        if '"results"' in data:
            return jsonify({'online': True, 'scraper': scraper})
        # No results: say what RAWG said, if it said anything.
        try:
            json_data = json.loads(data)
            if 'error' in json_data:
                return jsonify({'online': False, 'scraper': scraper, 'reason': json_data['error']})
            elif 'detail' in json_data:
                return jsonify({'online': False, 'scraper': scraper, 'reason': json_data['detail']})
        except (ValueError, KeyError):
            pass
        return jsonify({'online': False, 'scraper': scraper, 'reason': 'Invalid response'})
    except urllib.error.HTTPError as e:
        reason = _http_error_reason(
            e, ('error', 'detail'),
            {401: 'Invalid API key', 403: 'Access forbidden', 429: 'Rate limit exceeded'})
        return jsonify({'online': False, 'scraper': scraper, 'reason': reason})
    except Exception as e:
        logger.error(f"RAWG check error: {e}")
        return jsonify({'online': False, 'scraper': scraper, 'reason': 'Connection error'})


def _check_mobygames(api_keys, timeout):
    """MobyGames: one request only; the key goes in params so it is URL-encoded
    and never logged."""
    scraper = 'mobygames'
    moby_key = api_keys.get('mobygames_apikey', '')
    if not moby_key:
        return jsonify({'online': False, 'scraper': scraper, 'reason': 'No API key'})
    # Its place in line, not its stop (scrapers.md §10): MobyGames
    # refuses a request sooner than its pace allows.
    service_limits.take_turn(service_limits.MOBYGAMES)
    try:
        r = requests.get(
            'https://api.mobygames.com/v2/games',
            # The id alone: whole records took up to 50 s (2026-11-21).
            params={'title': 'Tetris', 'limit': 1, 'include': 'game_id',
                    'api_key': moby_key},
            headers={'User-Agent': 'RetroDB/1.0'},
            timeout=timeout,
        )
    except (requests.RequestException, OSError):
        return jsonify({'online': False, 'scraper': scraper, 'reason': 'Connection error'})
    # A check skips the stop, not the turn (scrapers.md §10), but what the
    # reply says of the key and the hour applies to scrapes too.
    from scraper.scrape_mobygames import read_limits
    read_limits(r)
    if r.status_code == 200:
        return jsonify({'online': True, 'scraper': scraper})
    if r.status_code in (401, 403):
        reason = 'Invalid API key'
    elif r.status_code == 429:
        reason = 'Rate limit exceeded'
    else:
        reason = f'HTTP {r.status_code}'
    return jsonify({'online': False, 'scraper': scraper, 'reason': reason})


def _screenscraper_user_info(api_keys):
    """Ask ssuserInfos.php about the account, holding one of its threads: a
    scrape may be using the others (PASS-59-829). 30 s: the API can be slow."""
    from scraper.scrape_screenscraper import USER_INFO_URL, thread_slot
    with thread_slot():
        return requests.get(USER_INFO_URL, params=_screenscraper_params(api_keys),
                            timeout=30, headers={'User-Agent': 'RetroDB/1.0'})


def _check_screenscraper(api_keys, timeout):
    """ScreenScraper: its user-info call."""
    scraper = 'screenscraper'
    ss_username = api_keys.get('screenscraper_username', '')
    ss_password = api_keys.get('screenscraper_password', '')
    ss_devid = api_keys.get('screenscraper_devid', '')
    ss_devpassword = api_keys.get('screenscraper_devpassword', '')

    # Booleans only: the username and developer id are credentials.
    logger.info(
        "ScreenScraper check configured: "
        f"has_username={bool(ss_username)}, has_password={bool(ss_password)}, "
        f"has_devid={bool(ss_devid)}, has_devpass={bool(ss_devpassword)}"
    )

    if not (ss_username and ss_password):
        return jsonify({'online': False, 'scraper': scraper, 'reason': 'No credentials'})
    try:
        # Pass 33.11: raw devid is credential material, so it is
        # not logged (PASS-59-362).
        logger.debug("ScreenScraper checking with a developer id")

        response = _screenscraper_user_info(api_keys)
        data = response.text

        # Pass 33.11: the check endpoint's upstream response body can
        # contain the logged-in user's ssid / session envelope. Log
        # only the status code at INFO; body preview stays at DEBUG.
        logger.info(f"ScreenScraper response status: {response.status_code}")
        logger.debug(f"ScreenScraper response (first 300 chars): {data[:300]}")

        if response.status_code == 200:
            if '"ssuser"' in data or '"success": "true"' in data or '"success":"true"' in data:
                return jsonify({'online': True, 'scraper': scraper})
            elif 'Erreur de login' in data or 'login' in data.lower():
                return jsonify({'online': False, 'scraper': scraper, 'reason': 'Invalid credentials'})
            else:
                return jsonify({'online': False, 'scraper': scraper, 'reason': 'Unknown response'})
        elif response.status_code == 403:
            return jsonify({'online': False, 'scraper': scraper, 'reason': 'Access denied - check dev credentials'})
        else:
            return jsonify({'online': False, 'scraper': scraper, 'reason': f'HTTP {response.status_code}'})

    except requests.exceptions.Timeout:
        logger.error("ScreenScraper timeout after 30 seconds")
        return jsonify({'online': False, 'scraper': scraper, 'reason': 'Timeout - API may be slow'})
    except requests.exceptions.ConnectionError as e:
        logger.error(f"ScreenScraper connection error: {e}")
        return jsonify({'online': False, 'scraper': scraper, 'reason': 'Connection failed'})
    except Exception as e:
        logger.error(f"ScreenScraper check error: {type(e).__name__}: {e}")
        return jsonify({'online': False, 'scraper': scraper, 'reason': f'Error: {type(e).__name__}'})


def _check_ai(api_keys, timeout):
    """The AI metadata provider: scrape_ai.check_api_status reads the model's info."""
    scraper = 'ai'
    try:
        from scraper.scrape_ai import check_api_status as check_ai_status
        result = check_ai_status()
        return jsonify({
            'online': result.get('online', False),
            'scraper': scraper,
            'reason': result.get('reason', ''),
            'provider': result.get('provider', ''),
            'model': result.get('model', '')
        })
    except ImportError:
        return jsonify({'online': False, 'scraper': scraper, 'reason': 'AI module not available'})
    except Exception as e:
        logger.error(f"AI check error: {e}")
        return jsonify({'online': False, 'scraper': scraper, 'reason': 'Connection error'})


_LIVE_CHECKS = {
    'tgdb': _check_tgdb,
    'igdb': _check_igdb,
    'rawg': _check_rawg,
    'mobygames': _check_mobygames,
    'screenscraper': _check_screenscraper,
    'ai': _check_ai,
}


def _check_scraper_live(scraper):
    """One live call to the scraper's own service."""
    api_keys = get_saved_api_keys()
    check = _LIVE_CHECKS.get(scraper)
    try:
        if check is None:
            return jsonify({'online': False, 'scraper': scraper, 'reason': 'Unknown scraper'})
        return check(api_keys, 5)
    except Exception as e:
        logger.error(f"Error checking scraper {scraper}: {e}")
        return jsonify({'online': False, 'scraper': scraper, 'error': _('An internal error occurred')})


@scraper_bp.route('/api/scraper-allowance/<scraper>')
@admin_required
def api_scraper_allowance(scraper):
    """
    Check rate limit allowance for scrapers that support it.
    
    TGDB returns: remaining_monthly_allowance, extra_allowance, allowance_refresh_timer
    ScreenScraper returns: maxrequestsperday, requeststoday, maxrequestspermin, etc.
    """
    api_keys = get_saved_api_keys()
    allowance = _ALLOWANCES.get(scraper)

    try:
        if allowance is None:
            return error(_('Allowance check not supported for %(scraper)s') % {'scraper': scraper}, 404)
        return allowance(api_keys)
    except Exception as e:
        logger.error(f"Error checking allowance for {scraper}: {e}")
        return error(_('An internal error occurred'), 500)


# ---- one allowance reader per service ---------------------------------------
# Each takes the saved API keys and returns the JSON reply for
# /api/scraper-allowance/<scraper>.

def _reset_date_after(seconds):
    """'YYYY-MM-DD HH:MM UTC' for `seconds` from now, or None when not a positive number."""
    try:
        secs = int(seconds)
    except (ValueError, TypeError):
        return None
    if secs <= 0:
        return None
    return (datetime.now(timezone.utc) + timedelta(seconds=secs)).strftime('%Y-%m-%d %H:%M UTC')


def _next_month_reset():
    """The 1st of next month, 00:00 UTC, as 'YYYY-MM-DD HH:MM UTC'."""
    now = datetime.now(timezone.utc)
    if now.month == 12:
        reset_dt = now.replace(year=now.year + 1, month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
    else:
        reset_dt = now.replace(month=now.month + 1, day=1, hour=0, minute=0, second=0, microsecond=0)
    return reset_dt.strftime('%Y-%m-%d %H:%M UTC')


def _tgdb_limit_body(key):
    """The JSON body of TheGamesDB's allowance call for `key`, and the response."""
    r = requests.get(f'https://api.thegamesdb.net/v1/API/Limit?apikey={key}', timeout=10)
    # Parse the allowance from the body whatever the status code.
    try:
        data = r.json()
    except (ValueError, json.JSONDecodeError):
        data = None
    return r, data


def _allowance_tgdb(api_keys):
    tgdb_private = api_keys.get('tgdb') or getattr(config, 'THEGAMESDB_API_KEY', '')
    tgdb_public = api_keys.get('tgdb_public', '') or getattr(config, 'THEGAMESDB_PUBLIC_API_KEY', '')

    if not tgdb_private and not tgdb_public:
        return error(_('No TGDB API key configured'), 400)

    result = {
        'success': True,
        'scraper': 'tgdb',
        'public_key_configured': bool(tgdb_public),
        'private_key_configured': bool(tgdb_private),
    }

    # The allowance check is the one call the API says it does not count.
    if tgdb_private:
        try:
            r, data = _tgdb_limit_body(tgdb_private)
            if data and data.get('remaining_monthly_allowance') is not None:
                refresh_timer = data.get('allowance_refresh_timer')
                result['remaining_monthly'] = data.get('remaining_monthly_allowance', 'Unknown')
                result['extra_allowance'] = data.get('extra_allowance', 0)
                result['refresh_timer'] = refresh_timer if refresh_timer else 'Unknown'
                result['reset_date'] = (_reset_date_after(refresh_timer)
                                        if refresh_timer is not None else None)
                result['raw'] = {
                    'remaining_monthly_allowance': data.get('remaining_monthly_allowance'),
                    'extra_allowance': data.get('extra_allowance'),
                    'allowance_refresh_timer': data.get('allowance_refresh_timer')
                }
            elif r.status_code in (403, 429):
                result['remaining_monthly'] = 0
                result['private_key_error'] = 'Monthly allowance exceeded'
            elif r.status_code != 200:
                result['private_key_error'] = f'HTTP {r.status_code}'
        except Exception as e:
            logger.error(f"TGDB private key allowance check error: {e}")
            result['private_key_error'] = 'Connection error'

    if tgdb_public:
        try:
            r, pub_data = _tgdb_limit_body(tgdb_public)
            if pub_data and pub_data.get('remaining_monthly_allowance') is not None:
                result['public_key_status'] = 'active'
                result['public_remaining_monthly'] = pub_data.get('remaining_monthly_allowance')
                result['public_extra_allowance'] = pub_data.get('extra_allowance', 0)
                pub_reset = _reset_date_after(pub_data.get('allowance_refresh_timer'))
                if pub_reset:
                    result['public_reset_date'] = pub_reset
            elif r.status_code in (403, 429):
                result['public_key_status'] = 'exhausted'
                result['public_remaining_monthly'] = 0
            elif r.status_code == 200:
                result['public_key_status'] = 'active'
            else:
                result['public_key_status'] = f'HTTP {r.status_code}'
        except (requests.RequestException, OSError):
            result['public_key_status'] = 'error'

    return jsonify(result)


def _allowance_screenscraper(api_keys):
    if not api_keys.get('screenscraper_username') or not api_keys.get('screenscraper_password'):
        return error(_('No ScreenScraper credentials configured'), 400)

    r = _screenscraper_user_info(api_keys)

    if r.status_code != 200:
        return error(_('ScreenScraper answered HTTP %(code)s') % {'code': r.status_code}, 502)
    try:
        data = r.json()
        user_data = data.get('response', {}).get('ssuser', {})
        if not user_data:
            # Try alternate response format
            user_data = data.get('ssuser', {})
        return success(
            scraper='screenscraper',
            max_requests_per_day=user_data.get('maxrequestsperday', 'Unknown'),
            requests_today=user_data.get('requeststoday', 0),
            max_requests_per_min=user_data.get('maxrequestspermin', 'Unknown'),
            max_download_speed=user_data.get('maxdownloadspeed', 'Unknown'),
            max_threads=user_data.get('maxthreads', 'Unknown'),
            user_level=user_data.get('niveau', 'Unknown'),
            contribution=user_data.get('contribution', 'Unknown'),
            raw=user_data,
        )
    except json.JSONDecodeError:
        return error(_('Invalid JSON response from ScreenScraper'), 502)
    except Exception as e:
        logger.error(f"Error parsing ScreenScraper response: {e}")
        return error(_('Error parsing API response'), 502)


def _allowance_igdb(api_keys):
    # IGDB has no rate limit endpoint. It uses Twitch OAuth tokens, which
    # have limits of their own.
    return success(
        scraper='igdb',
        note='IGDB uses Twitch OAuth tokens. Rate limits are typically 4 requests/second.',
        limit_type='requests_per_second',
        limit=4,
    )


def _allowance_rawg(api_keys):
    rawg_key = rawg_key_from(api_keys) or getattr(config, 'RAWG_API_KEY', '')
    if not rawg_key:
        return error(_('No RAWG API key configured'), 400)

    # A lightweight call, to read the rate limit headers.
    try:
        r = requests.get(f'https://api.rawg.io/api/games?key={rawg_key}&page_size=1', timeout=10)
        if r.status_code != 200:
            return error(_('RAWG answered HTTP %(code)s') % {'code': r.status_code}, 502)
        headers = r.headers

        result = {
            'success': True,
            'scraper': 'rawg',
            'limit_type': 'requests_per_month',
            'limit': 20000,
            'reset_date': _next_month_reset(),
        }

        remaining = headers.get('X-RateLimit-Remaining') or headers.get('x-ratelimit-remaining')
        limit = headers.get('X-RateLimit-Limit') or headers.get('x-ratelimit-limit')
        if remaining is not None:
            result['remaining'] = int(remaining)
        if limit is not None:
            result['limit'] = int(limit)

        return jsonify(result)
    except (requests.RequestException, OSError, ValueError) as e:
        # The type only: a request error's text holds the URL, key included.
        logger.warning("RAWG allowance check failed: %s", type(e).__name__)
        return error(_('Could not reach RAWG.'), 502)


def _allowance_retroachievements(api_keys):
    return success(
        scraper='retroachievements',
        note=_('RetroAchievements does not publish rate limits.'),
        limit_type='unknown',
    )


def _allowance_mobygames(api_keys):
    # No allowance to ask for: MobyGames sets a pace per plan, which
    # each reply states and service_limits keeps to. Asking would
    # spend a request.
    return success(
        scraper='mobygames',
        key_configured=bool(api_keys.get('mobygames_apikey')),
        limit_type='pace',
    )


# The rate-limit headers each AI provider sends, as
# (result key, header name, is a whole number). A number is kept when the
# header is present; a text value (a reset time) only when it is not empty.
_AI_LIMIT_HEADERS = {
    'claude': (
        ('requests_limit', 'anthropic-ratelimit-requests-limit', True),
        ('requests_remaining', 'anthropic-ratelimit-requests-remaining', True),
        ('requests_reset', 'anthropic-ratelimit-requests-reset', False),
        ('tokens_limit', 'anthropic-ratelimit-tokens-limit', True),
        ('tokens_remaining', 'anthropic-ratelimit-tokens-remaining', True),
        ('tokens_reset', 'anthropic-ratelimit-tokens-reset', False),
        ('input_tokens_limit', 'anthropic-ratelimit-input-tokens-limit', True),
        ('input_tokens_remaining', 'anthropic-ratelimit-input-tokens-remaining', True),
    ),
    'openai': (
        ('requests_limit', 'x-ratelimit-limit-requests', True),
        ('requests_remaining', 'x-ratelimit-remaining-requests', True),
        ('requests_reset', 'x-ratelimit-reset-requests', False),
        ('tokens_limit', 'x-ratelimit-limit-tokens', True),
        ('tokens_remaining', 'x-ratelimit-remaining-tokens', True),
        ('tokens_reset', 'x-ratelimit-reset-tokens', False),
    ),
    # Gemini sends the standard headers when it sends any.
    'gemini': (
        ('requests_limit', 'x-ratelimit-limit', True),
        ('requests_remaining', 'x-ratelimit-remaining', True),
        ('requests_reset', 'x-ratelimit-reset', False),
    ),
}


def _read_limit_headers(headers, provider):
    """The provider's rate-limit headers as result fields (see _AI_LIMIT_HEADERS)."""
    found = {}
    for key, header, is_number in _AI_LIMIT_HEADERS[provider]:
        value = headers.get(header)
        if is_number:
            if value is not None:
                found[key] = int(value)
        elif value:
            found[key] = value
    return found


def _ai_test_request(provider, model, prompt):
    """(url, body) of a tiny generation request for `provider`, or None if unknown."""
    if provider == 'gemini':
        return (f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',
                {'contents': [{'parts': [{'text': prompt}]}],
                 'generationConfig': {'maxOutputTokens': 20}})
    if provider == 'openai':
        return ('https://api.openai.com/v1/chat/completions',
                {'model': model, 'messages': [{'role': 'user', 'content': prompt}],
                 'max_tokens': 20})
    if provider == 'claude':
        return ('https://api.anthropic.com/v1/messages',
                {'model': model, 'max_tokens': 20,
                 'messages': [{'role': 'user', 'content': prompt}]})
    return None


def _allowance_ai(api_keys):
    """Test the AI key with a minimal call, and read the rate limits from its reply."""
    from scraper.scrape_ai import get_active_provider, PROVIDERS, provider_auth_headers
    provider_config = get_active_provider()
    if not provider_config:
        return error(_('No AI provider configured'), 400)

    provider = provider_config['provider']
    model = provider_config['model']
    provider_name = PROVIDERS.get(provider, {}).get('name', provider)

    request_parts = _ai_test_request(provider, model, 'Return this exact JSON: {"status": "ok"}')
    if request_parts is None:
        return error(_('Unknown AI provider: %(provider)s') % {'provider': provider}, 400)
    url, payload = request_parts
    # The key goes in a header, never the address (Pass 26.2).
    headers = {'Content-Type': 'application/json'}
    headers.update(provider_auth_headers(
        provider, provider_config['api_key'], provider_config.get('project_id', '')))

    try:
        response = requests.post(url, json=payload, headers=headers, timeout=15)

        # A refused key is not a working one: say what the provider
        # answered, so a 402 (no credit) does not look like success.
        if response.status_code != 200:
            refused = {
                401: _('%(provider)s refused the API key. Check the key and save it again.'),
                403: _('%(provider)s refused the API key. Check the key and save it again.'),
                402: _('%(provider)s wants payment: the account has no credit or billing is off.'),
                429: _('%(provider)s says a usage limit is reached. Try again later or check your plan.'),
            }.get(response.status_code,
                  _('%(provider)s answered with error %(code)s.'))
            return error(refused % {'provider': provider_name,
                                    'code': response.status_code}, 502)

        result = {
            'success': True,
            'scraper': 'ai',
            'provider': provider_name,
            'model': model,
        }
        result.update(_read_limit_headers(response.headers, provider))

        # Gemini free tier: 15 RPM / 1500 RPD for Flash, 2 RPM / 50 RPD for Pro
        if provider == 'gemini' and not result.get('requests_limit'):
            if 'flash' in model.lower():
                result['static_rpm'] = 15
                result['static_rpd'] = 1500
            elif 'pro' in model.lower():
                result['static_rpm'] = 2
                result['static_rpd'] = 50

        return jsonify(result)

    except (requests.RequestException, OSError, ValueError) as e:
        logger.error(f"AI rate limit check error: {e}")
        return error(_('Connection error: %(error)s') % {'error': type(e).__name__}, 502)


_ALLOWANCES = {
    'tgdb': _allowance_tgdb,
    'screenscraper': _allowance_screenscraper,
    'igdb': _allowance_igdb,
    'rawg': _allowance_rawg,
    'retroachievements': _allowance_retroachievements,
    'mobygames': _allowance_mobygames,
    'ai': _allowance_ai,
}
