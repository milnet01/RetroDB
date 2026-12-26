# =============================================================================
# RAWG.io SCRAPER
# =============================================================================
# Fetches game metadata from RAWG.io API
# API Documentation: https://rawg.io/apidocs
# =============================================================================

import logging
import os
import re
import sys

# Add parent directory to path for config import
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scraper import service_limits
from scraper.base_scraper import http_get, on_one_platform, per_game_screenshots_fit, safe_json
from scraper.title_normalizer import retry_without_accents
import config as _config

# Pass 45.14 — cap RAWG JSON response, mirroring RA + AI + ScreenScraper.
_RAWG_MAX_BYTES = getattr(_config, 'MAX_API_RESPONSE_BYTES', 10 * 1024 * 1024)

logger = logging.getLogger(__name__)

BASE_URL = "https://api.rawg.io/api"

# Platform mapping from ES-DE folder names to RAWG platform IDs.
# Full list: https://api.rawg.io/api/platforms?key=YOUR_KEY
# Only systems RAWG lists: a folder missing here (Intellivision, ColecoVision,
# PC Engine, Commodore 64, Virtual Boy, arcade, DOS...) is not searched on
# RAWG, so games from other platforms never match instead (user, 2026-10-27).
# That includes systems RAWG files under another platform: Commodore 64 under
# Commodore / Amiga, DOS under PC.
PLATFORM_MAP = {
    # Nintendo
    'nes': 49,            # NES
    'famicom': 49,
    'snes': 79,           # SNES
    'snesna': 79,
    'sfc': 79,
    'superfamicom': 79,
    'n64': 83,            # Nintendo 64
    'gc': 105,            # GameCube
    'gamecube': 105,
    'wii': 11,            # Wii
    'wiiu': 10,           # Wii U
    'switch': 7,          # Nintendo Switch
    'gb': 26,             # Game Boy
    'gameboy': 26,
    'gbc': 43,            # Game Boy Color
    'gba': 24,            # Game Boy Advance
    'nds': 9,             # Nintendo DS
    'n3ds': 8,            # Nintendo 3DS
    '3ds': 8,

    # Sony
    'psx': 27,            # PlayStation
    'ps1': 27,
    'playstation': 27,
    'ps2': 15,            # PlayStation 2
    'ps3': 16,            # PlayStation 3
    'ps4': 18,            # PlayStation 4
    'ps5': 187,           # PlayStation 5
    'psp': 17,            # PlayStation Portable
    'psvita': 19,         # PlayStation Vita
    'vita': 19,

    # Sega
    'genesis': 167,       # Sega Genesis/Mega Drive
    'megadrive': 167,
    'megadrivejp': 167,
    'mastersystem': 74,   # Sega Master System
    'sms': 74,
    'segacd': 119,        # Sega CD
    'megacd': 119,
    'megacdjp': 119,
    'mark3': 74,          # Sega Mark III
    'sega32x': 117,       # Sega 32X
    '32x': 117,
    'sega32xjp': 117,
    'sega32xna': 117,
    'saturn': 107,        # Sega Saturn
    'saturnjp': 107,
    'dreamcast': 106,     # Sega Dreamcast
    'dc': 106,
    'gamegear': 77,       # Sega Game Gear
    'gg': 77,

    # Other
    'neogeo': 12,         # Neo Geo
    'neogeocd': 12,
    'neogeocdjp': 12,
    'atari2600': 23,      # Atari 2600
    'atari5200': 31,      # Atari 5200
    'atari7800': 28,      # Atari 7800
    'atari800': 25,       # Atari 8-bit
    'atarixe': 50,        # Atari XEGS
    'atarilynx': 46,      # Atari Lynx
    'lynx': 46,
    'atarijaguar': 112,   # Atari Jaguar
    'jaguar': 112,
    'atarist': 34,        # Atari ST
    '3do': 111,           # 3DO
    'apple2': 41,         # Apple II
    'macintosh': 55,      # Classic Macintosh
    'amiga': 166,         # Commodore / Amiga
    'amiga600': 166,
    'amiga1200': 166,

    # Microsoft
    'xbox': 80,           # Xbox
    'xbox360': 14,        # Xbox 360
    'xboxone': 1,         # Xbox One
    'xboxseriesx': 186,   # Xbox Series X/S

    # PC
    'pc': 4,              # PC
    'windows': 4,
    'steam': 4,
}

# RAWG tags that say where people play, as canonical modes. A plain "Multiplayer"
# tag is left out: it means online as much as local.
_TAG_MODES = {
    'local multiplayer': 'Local Multiplayer',
    'online multiplayer': 'Online Multiplayer',
    'split screen': 'Split-Screen',
    'local co-op': 'Local Co-op',
    'online co-op': 'Online Co-op',
    'co-op': 'Co-op',
}


def _modes_from_tags(tags, one_version):
    """Modes from a record's tags. Tags describe every version, so a record on
    several platforms says only that the game can be played alone."""
    modes = []
    for tag in tags or []:
        name = (tag.get('name') or '').strip().lower()
        mode = 'Single-Player' if name in ('singleplayer', 'single-player') else _TAG_MODES.get(name)
        if mode and mode not in modes and (one_version or mode == 'Single-Player'):
            modes.append(mode)
    return modes


def _get_api_key():
    """Get the RAWG API key from saved settings, falling back to config.py."""
    import config
    from scraper.scraper_manager import load_scraper_settings, rawg_key_from
    return (rawg_key_from(load_scraper_settings().get('api_keys', {}))
            or getattr(config, 'RAWG_API_KEY', ''))


# The free plan allows 20,000 requests a month. A spent month is asked about
# again after this long, because a reply does not say when it ends.
_LIMIT_RECHECK_SECONDS = 86400


def _last_allowed_call(response):
    try:
        return int(response.headers.get('X-RateLimit-Remaining', 1)) <= 0
    except (TypeError, ValueError):
        return False


def _make_request(endpoint, params=None, max_retries=2):
    """Make a request to RAWG API with retry logic"""
    api_key = _get_api_key()
    if not api_key:
        logger.warning("RAWG API key not configured")
        return None

    if not service_limits.wait_for_turn(service_limits.RAWG):
        return None

    if params is None:
        params = {}

    params['key'] = api_key

    url = f"{BASE_URL}/{endpoint}"

    response = http_get(url, params=params, timeout=20, retries=max_retries, max_bytes=_RAWG_MAX_BYTES)

    if response is None:
        logger.warning(f"RAWG request failed (no response): {url}")
        return None

    if response.status_code == 200:
        if _last_allowed_call(response):
            service_limits.stop(service_limits.RAWG, _LIMIT_RECHECK_SECONDS)
        return safe_json(response)
    else:
        logger.warning(f"RAWG request failed: {response.status_code} - URL: {url}")
        if response.status_code in (401, 403, 429) and 'limit' in response.text.lower():
            service_limits.stop(service_limits.RAWG, _LIMIT_RECHECK_SECONDS)
        return None


def platform_id(system_folder):
    """RAWG platform for this system folder, or None."""
    return PLATFORM_MAP.get(system_folder.lower()) if system_folder else None


@retry_without_accents
def search_games(title, system_folder=None, limit=10):
    """Search for games on RAWG"""
    results = []
    
    params = {
        'search': title,
        'page_size': limit,
        'search_precise': 'true',  # More precise search results
        'exclude_additions': 'true',  # Exclude DLCs/editions from results
    }
    
    rawg_platform = platform_id(system_folder)
    if system_folder and not rawg_platform:
        logger.info(f"RAWG: no platform for system folder '{system_folder}' — not searched")
        return results
    if rawg_platform:
        params['platforms'] = rawg_platform
    logger.info(f"RAWG: Searching with platform_id={rawg_platform} for system_folder={system_folder}")

    data = _make_request('games', params)

    # Fallback: if precise search returns 0 results, retry without search_precise.
    # The platform filter stays: a match from another platform is the wrong game.
    if data and 'results' in data and len(data['results']) == 0:
        logger.info(f"RAWG precise search returned 0 results for '{title}', retrying with fuzzy search")
        params.pop('search_precise', None)
        data = _make_request('games', params)

    if data is None and _get_api_key() and not service_limits.stopped(service_limits.RAWG):
        # No reply, or an HTTP error: raised, so the caller's circuit breaker
        # can skip RAWG for a while (A09a#2). No key or a spent allowance is
        # "nothing found", as before.
        raise ConnectionError(f"RAWG search failed for '{title}'")
    if not data or 'results' not in data:
        logger.warning(f"RAWG search returned no data for '{title}'")
        return results
    
    for game in data['results']:
        # Extract platforms
        platforms = []
        platform_match = False
        matched_platform_name = None
        
        if game.get('platforms'):
            for p in game['platforms']:
                plat = p.get('platform', {})
                plat_info = {
                    'id': plat.get('id'),
                    'name': plat.get('name', '')
                }
                if rawg_platform and plat.get('id') == rawg_platform:
                    platform_match = True
                    matched_platform_name = plat.get('name', '')
                    # Put matched platform first
                    platforms.insert(0, plat_info)
                else:
                    platforms.append(plat_info)
        
        # Build result
        result = {
            'id': game.get('id'),
            'slug': game.get('slug'),
            'name': game.get('name', ''),
            'description': '',  # Not available in search results
            'source': 'rawg',
            'release_date': game.get('released', ''),
            'platforms': platforms,
            'image': game.get('background_image'),
            'platform_match': platform_match,
            'matched_platform': matched_platform_name,  # Specific matched platform
            'playtime': game.get('playtime'),  # average hours its users play (0 = none)
            'rating': game.get('rating'),  # RAWG user rating (0-5)
            'metacritic': game.get('metacritic'),  # Metacritic score
            # Same key as get_game_details, different format: search results carry the ESRB slug
            # (e.g. 'teen'); details carry the mapped code ('T').
            'esrb_rating': game.get('esrb_rating', {}).get('slug') if game.get('esrb_rating') else None
        }
        
        results.append(result)
    
    return results


def get_game_details(game_id, db_game_id=None):
    """Get detailed information about a specific game by ID or slug.

    `db_game_id` is the library game being filled. With it, the screenshots
    request is skipped when the merger would refuse the pictures anyway
    (PASS-59-161), so the call is not spent against RAWG's monthly allowance."""
    # A RAWG id is a number or a slug; anything else would change the path.
    if not re.fullmatch(r'[A-Za-z0-9_-]+', str(game_id)):
        logger.warning(f"RAWG game id refused: {str(game_id)[:40]!r}")
        return None
    data = _make_request(f'games/{game_id}')
    
    if not data:
        return None
    
    game = data

    # RAWG keeps one record for every version of a game. On a record listing
    # several platforms the credits and age rating may belong to another
    # version, so they are left for a source that knows (PASS-59-208).
    one_version = on_one_platform(game)
    
    # Extract developers
    developers = []
    if game.get('developers'):
        developers = [d.get('name') for d in game['developers'] if d.get('name')]
    
    # Extract publishers
    publishers = []
    if game.get('publishers'):
        publishers = [p.get('name') for p in game['publishers'] if p.get('name')]
    
    # Extract genres
    genres = []
    if game.get('genres'):
        genres = [g.get('name') for g in game['genres'] if g.get('name')]
    
    # Extract ESRB rating
    esrb_rating = None
    if game.get('esrb_rating'):
        esrb_map = {
            'everyone': 'E',
            'everyone-10-plus': 'E10+',
            'teen': 'T',
            'mature': 'M',
            'adults-only': 'AO',
            'rating-pending': 'RP'
        }
        esrb_slug = game['esrb_rating'].get('slug', '')
        esrb_rating = esrb_map.get(esrb_slug, game['esrb_rating'].get('name', ''))
    
    # Get screenshots
    screenshot_urls = []
    # Need separate API call for screenshots
    # unless the merger will refuse them (per_game_screenshots_fit): the first
    # reply already lists the platforms, so that is known before asking.
    screenshots_data = None
    if db_game_id is None or per_game_screenshots_fit(game, db_game_id):
        screenshots_data = _make_request(f'games/{game_id}/screenshots')
    if screenshots_data and 'results' in screenshots_data:
        screenshot_urls = [s.get('image') for s in screenshots_data['results'][:5] if s.get('image')]
    
    # Convert RAWG rating (0-5) to 0-100 scale for consistency
    user_score = None
    user_score_count = None
    if game.get('rating'):
        user_score = round(game['rating'] * 20, 1)  # Convert 0-5 to 0-100
        user_score_count = game.get('ratings_count', 0)

    # RAWG's detail endpoint returns alternative_names as a flat list of strings
    # (no region metadata). Keep them verbatim so the merger can dedupe.
    alternative_names = []
    for alt in game.get('alternative_names') or []:
        if isinstance(alt, str) and alt.strip():
            alternative_names.append(alt.strip())

    result = {
        'id': game.get('id'),
        'slug': game.get('slug'),
        # RAWG can add the year to a name: "Sonic the Hedgehog (1991)".
        'name': re.sub(r'\s*\((?:19|20)\d\d\)$', '', game.get('name', '')),
        'description': game.get('description_raw', ''),
        'release_date': game.get('released', ''),
        'developer': ', '.join(developers) if developers and one_version else None,
        'publisher': ', '.join(publishers) if publishers and one_version else None,
        'genre': ', '.join(genres) if genres else None,
        'esrb_rating': esrb_rating if one_version else None,
        'players': None,  # RAWG holds no player count; its tags only hint at one
        'modes': ', '.join(_modes_from_tags(game.get('tags'), one_version)) or None,
        # RAWG has no cover: background_image is wide art or a screenshot, so it
        # is fanart and never box art (PASS-59-203).
        'fanart_url': game.get('background_image') or game.get('background_image_additional'),
        'screenshot_urls': screenshot_urls,
        'platforms': game.get('platforms') or [],
        'metacritic': game.get('metacritic'),  # Critic score (0-100)
        'user_score': user_score,  # Converted to 0-100 scale
        'user_score_count': user_score_count,
        'playtime': game.get('playtime'),  # Average playtime in hours
        'website': game.get('website'),
        # On a many-console record these can name another console's release.
        'alternative_names': alternative_names if one_version else [],
        'source': 'rawg'
    }

    return result


def check_api_status():
    """Check if RAWG API is available"""
    if not _get_api_key():
        return False

    data = _make_request('games', {'page_size': 1})
    return data is not None


# =============================================================================
# MAIN (for testing)
# =============================================================================

if __name__ == "__main__":
    logging.basicConfig(level=logging.DEBUG)
    
    print("Testing RAWG API...")
    
    if check_api_status():
        print("✅ API is working")
        
        results = search_games("Super Mario World", "snes")
        print("\nSearch results for 'Super Mario World':")
        for r in results[:3]:
            print(f"  - {r['name']} ({r['release_date']}) [ID: {r['id']}] ESRB: {r.get('esrb_rating')}")
        
        if results:
            details = get_game_details(results[0]['id'])
            if details:
                print(f"\nDetails for {details['name']}:")
                print(f"  Developer: {details['developer']}")
                print(f"  Publisher: {details['publisher']}")
                print(f"  Genre: {details['genre']}")
                print(f"  ESRB: {details['esrb_rating']}")
                print(f"  Metacritic: {details['metacritic']}")
                print(f"  User Score: {details['user_score']}")
    else:
        print("❌ API not available")
