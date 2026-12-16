"""
HLTB (HowLongToBeat) lookup module for RetroDB

Uses the HowLongToBeat API directly via the /api/search/site endpoint (HLTB
keeps renaming it; see _get_auth_token for the full history).
"""

import logging
import time
from difflib import SequenceMatcher

from . import service_limits
from .base_scraper import http_get, http_post
from .match_scorer import canonical_title, sequel_numbers_agree

# Alternate titles asked after the primary one (PASS-59-413 PF03b#1).
MAX_ALTERNATES = 3

logger = logging.getLogger(__name__)

# Map RetroDB system folders to HLTB platform filter strings
SYSTEM_TO_HLTB_PLATFORM = {
    # Nintendo consoles
    'nes': 'NES', 'famicom': 'NES',
    'snes': 'Super Nintendo', 'superfamicom': 'Super Nintendo',
    'n64': 'Nintendo 64',
    'gc': 'Nintendo GameCube', 'gamecube': 'Nintendo GameCube',
    'wii': 'Wii', 'wiiu': 'Wii U',
    'switch': 'Nintendo Switch',
    # Nintendo handhelds
    'gb': 'Game Boy', 'gbc': 'Game Boy Color', 'gba': 'Game Boy Advance',
    'nds': 'Nintendo DS', 'n3ds': 'Nintendo 3DS',
    'virtualboy': 'Virtual Boy',
    # Sony
    'psx': 'PlayStation', 'ps2': 'PlayStation 2', 'ps3': 'PlayStation 3',
    'ps4': 'PlayStation 4', 'ps5': 'PlayStation 5',
    'psp': 'PlayStation Portable', 'psvita': 'PlayStation Vita',
    # Microsoft
    'xbox': 'Xbox', 'xbox360': 'Xbox 360',
    'xboxone': 'Xbox One', 'xboxseriesx': 'Xbox Series X/S',
    # Sega
    'mastersystem': 'Sega Master System', 'sms': 'Sega Master System',
    'genesis': 'Sega Mega Drive/Genesis', 'megadrive': 'Sega Mega Drive/Genesis',
    'segacd': 'Sega CD', 'sega32x': 'Sega 32X', '32x': 'Sega 32X',
    'saturn': 'Sega Saturn', 'dreamcast': 'Dreamcast',
    'gamegear': 'Sega Game Gear', 'gg': 'Sega Game Gear',
    # Atari
    'atari2600': 'Atari 2600', 'atari5200': 'Atari 5200', 'atari7800': 'Atari 7800',
    'atarilynx': 'Atari Lynx', 'lynx': 'Atari Lynx',
    'atarijaguar': 'Atari Jaguar', 'jaguar': 'Atari Jaguar',
    'atarist': 'Atari ST',
    # NEC
    'tg16': 'TurboGrafx-16', 'pcengine': 'TurboGrafx-16',
    'tg16cd': 'TurboGrafx-CD', 'pcenginecd': 'TurboGrafx-CD',
    # SNK
    'neogeo': 'Neo Geo', 'neogeocd': 'Neo Geo CD',
    'ngp': 'Neo Geo Pocket', 'ngpc': 'Neo Geo Pocket',
    # Computers
    'amiga': 'Amiga', 'amiga500': 'Amiga', 'amiga600': 'Amiga',
    'amiga1200': 'Amiga', 'amigacd32': 'Amiga CD32',
    'c64': 'Commodore 64', 'c128': 'Commodore 64',
    'zxspectrum': 'ZX Spectrum', 'spectrum': 'ZX Spectrum',
    'amstradcpc': 'Amstrad CPC', 'cpc': 'Amstrad CPC',
    'msx': 'MSX', 'msx1': 'MSX', 'msx2': 'MSX',
    'apple2': 'Apple II', 'apple2gs': 'Apple II',
    'dos': 'PC', 'pc': 'PC', 'windows': 'PC', 'scummvm': 'PC',
    # Arcade / 3DO
    'arcade': 'Arcade',
    '3do': '3DO',
    # Mobile
    'ngage': 'N-Gage',
    # Other folder names for the same machines
    'sfc': 'Super Nintendo', 'snesna': 'Super Nintendo',
    'megacd': 'Sega CD', 'megacdjp': 'Sega CD',
    'megadrivejp': 'Sega Mega Drive/Genesis', 'saturnjp': 'Sega Saturn',
    'sega32xjp': 'Sega 32X', 'sega32xna': 'Sega 32X', 'mark3': 'Sega Master System',
    'tg-cd': 'TurboGrafx-CD', 'supergrafx': 'TurboGrafx-16', 'neogeocdjp': 'Neo Geo CD',
    # Systems with their own platform on HowLongToBeat
    'intellivision': 'Intellivision', 'colecovision': 'ColecoVision',
    'cdimono1': 'Philips CD-i', 'vectrex': 'Vectrex',
    'atari800': 'Atari 8-bit Family', 'atarixe': 'Atari 8-bit Family',
    'atarijaguarcd': 'Atari Jaguar CD', 'pcfx': 'NEC PC-FX',
    'pc88': 'NEC PC-88', 'pc98': 'NEC PC-98',
    'wonderswan': 'WonderSwan', 'wonderswancolor': 'WonderSwan',
    'odyssey2': 'Odyssey 2', 'videopac': 'Odyssey 2',
    'gameandwatch': 'Game & Watch', 'sg-1000': 'SG-1000',
    'x68000': 'Sharp X68000', 'x1': 'Sharp X1', 'fmtowns': 'FM Towns', 'fm7': 'FM-7',
    'bbcmicro': 'BBC Micro', 'archimedes': 'Acorn Archimedes',
    'vic20': 'Commodore VIC-20', 'zx81': 'ZX81',
}

HLTB_BASE_URL = "https://howlongtobeat.com"
HLTB_HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36',
    'referer': 'https://howlongtobeat.com/',
    'Content-Type': 'application/json',
    'accept': '*/*',
    'origin': 'https://howlongtobeat.com'
}

# Cache the auth token (and the hp fingerprint, when init sends one) to avoid
# repeated init requests. /api/search/site/init now returns only {token}, so
# hpKey/hpVal stay None; if HLTB sends them again, they must be echoed on every
# search as a body key and as x-hp-* headers.
_auth_token = None
_hp_key = None
_hp_val = None
_auth_token_time = 0
_AUTH_TOKEN_TTL = 300  # 5 minutes

# The site publishes no limit. A 429 that outlasts http_post's retries stops it
# for this long.
TOO_MANY_REQUESTS_WAIT_SECONDS = 900

# A title with a different sequel number scores at most this, under every bar
# that accepts a match.
SEQUEL_SCORE_CAP = 0.5

# A site's game released more than this many years after ours is another game.
# Later than the game's own date, not earlier: a port comes after its original.
YEAR_MISMATCH_GAP = 1


class HLTBUnavailable(Exception):
    """HowLongToBeat could not be asked (no token, no reply, an error status),
    which is not the same as it having no match."""


def _stop_if_told(response):
    if response is not None and response.status_code == 429:
        service_limits.stop(service_limits.HOWLONGTOBEAT, TOO_MANY_REQUESTS_WAIT_SECONDS)


def title_score(search_title, result_name):
    """How alike two titles are, 0 to 1, and low for another game of a series."""
    score = SequenceMatcher(None, canonical_title(search_title),
                            canonical_title(result_name)).ratio()
    if not sequel_numbers_agree(result_name, search_title):
        return min(score, SEQUEL_SCORE_CAP)
    return score


def result_score(search_title, result):
    """The best title_score over a result's name and its comma-separated
    game_alias: the PS2 Altered Beast is listed as "Project Altered Beast"."""
    names = [result.get('game_name', '')]
    names += [a.strip() for a in str(result.get('game_alias') or '').split(',') if a.strip()]
    return max(title_score(search_title, name) for name in names)


def on_platform(hltb_platform, profile_platform):
    """True when a result's comma-separated list names this platform whole, so
    "Game Boy" is not found inside "Game Boy Advance"."""
    listed = {name.strip().lower() for name in str(profile_platform).split(',')}
    return hltb_platform.lower() in listed


def _platform_text(result):
    """A result's profile_platform as one comma-separated string."""
    listed = result.get('profile_platform') or ''
    if isinstance(listed, (list, tuple)):
        return ', '.join(str(p) for p in listed)
    return listed


def release_year(release_date):
    """The year of a stored date as text, or None."""
    year = str(release_date or '')[:4]
    return year if len(year) == 4 and year.isdigit() else None


def _get_auth_token():
    """Get or refresh the HLTB auth token + hp fingerprint.

    Returns a (token, hp_key, hp_val) tuple, or (None, None, None) on failure.
    """
    global _auth_token, _hp_key, _hp_val, _auth_token_time

    if _auth_token and (time.time() - _auth_token_time) < _AUTH_TOKEN_TTL:
        return _auth_token, _hp_key, _hp_val

    try:
        # HLTB endpoint: /api/search/site/init is current (2026-10). HLTB
        # renames it every few months, and the search endpoint moves with it.
        # To find the next name, grep "api/" in the site's own JS chunks
        # (_next/static/chunks/*.js). Past names, all dead (404): /api/finder,
        # /api/find/init, /api/bleed/init. The init response carries only
        # {token}; the `if hk and hv` guard in _build_request tolerates that.
        init_url = f"{HLTB_BASE_URL}/api/search/site/init?t={int(time.time() * 1000)}"
        if not service_limits.wait_for_turn(service_limits.HOWLONGTOBEAT):
            return None, None, None
        resp = http_get(init_url, headers=HLTB_HEADERS, timeout=15)
        _stop_if_told(resp)
        if resp is None:
            logger.warning("HLTB: Auth token request failed (no response)")
            return None, None, None
        if resp.status_code == 200:
            data = resp.json()
            _auth_token = data.get('token', '')
            _hp_key = data.get('hpKey')
            _hp_val = data.get('hpVal')
            _auth_token_time = time.time()
            logger.debug("HLTB: Got new auth token")
            return _auth_token, _hp_key, _hp_val
        else:
            logger.warning(f"HLTB: Auth token request failed with status {resp.status_code}")
    except Exception as e:
        logger.error(f"HLTB: Failed to get auth token: {e}")

    return None, None, None


def _search_hltb(game_title, platform='', year=None):
    """Search HLTB for a game using the /api/search/site endpoint.

    Args:
        game_title: Game title to search for
        platform: HLTB platform string (e.g. 'Commodore 64', 'PlayStation 2')
        year: Release year string to filter by (e.g. '1989')
    """
    token, hp_key, hp_val = _get_auth_token()
    if not token:
        logger.error("HLTB: No auth token available")
        return None

    # HLTB's filters are include-lists; the old string platform and
    # rangeYear forms are silently ignored by /api/search/site.
    def _include(values):
        return {'mode': 'include', 'values': values}

    def _build_request(tok, hk, hv):
        """Compose (headers, payload) for a search call using a given token set."""
        headers = {**HLTB_HEADERS, 'x-auth-token': tok}
        body = {
            'searchType': 'games',
            'searchTerms': game_title.split(),
            'searchPage': 1,
            'size': 20,
            'searchOptions': {
                'games': {
                    'userId': 0,
                    'platform': _include([platform] if platform else []),
                    'sortCategory': 'popular',
                    'rangeCategory': 'main',
                    'rangeTime': {'min': 0, 'max': 0},
                    'gameplay': {'perspective': _include([]), 'flow': _include([]),
                                 'genre': _include([])},
                    'year': _include([str(year)] if year else []),
                    'modifier': ''
                },
                'users': {'sortCategory': 'postcount'},
                'lists': {'sortCategory': 'follows'},
                'filter': '',
                'sort': 0,
                'randomizer': 0
            },
            'useCache': True
        }
        # HLTB's anti-bot fingerprint: hp_key/hp_val are echoed in both a header
        # pair AND as a body key (body[hp_key] = hp_val). Missing either is a 403.
        if hk and hv:
            headers['x-hp-key'] = hk
            headers['x-hp-val'] = hv
            body[hk] = hv
        return headers, body

    search_headers, payload = _build_request(token, hp_key, hp_val)

    if not service_limits.wait_for_turn(service_limits.HOWLONGTOBEAT):
        return None
    try:
        resp = http_post(
            f"{HLTB_BASE_URL}/api/search/site",
            headers=search_headers,
            json_data=payload,
            timeout=30
        )
        _stop_if_told(resp)
        if resp is None:
            logger.warning("HLTB: Search request failed (no response)")
            return None

        if resp.status_code == 403:
            # Token expired / fingerprint rotated — clear cache and retry once.
            global _auth_token, _hp_key, _hp_val, _auth_token_time
            _auth_token = None
            _hp_key = None
            _hp_val = None
            _auth_token_time = 0
            logger.info("HLTB: Token expired, refreshing...")
            token, hp_key, hp_val = _get_auth_token()
            if token:
                search_headers, payload = _build_request(token, hp_key, hp_val)
                if not service_limits.wait_for_turn(service_limits.HOWLONGTOBEAT):
                    return None
                resp = http_post(
                    f"{HLTB_BASE_URL}/api/search/site",
                    headers=search_headers,
                    json_data=payload,
                    timeout=30
                )
                _stop_if_told(resp)
                if resp is None:
                    logger.warning("HLTB: Retry after token refresh failed (no response)")
                    return None

        if resp.status_code == 200:
            data = resp.json()
            return data.get('data', [])
        else:
            logger.warning(f"HLTB: Search failed with status {resp.status_code}")

    except Exception as e:
        logger.error(f"HLTB: Search request failed: {e}")

    return None


def format_playtime(hours):
    """Format hours into readable string"""
    if hours is None:
        return None

    try:
        hours = float(hours)
        if hours < 1:
            return f"{int(hours * 60)} mins"
        elif hours == int(hours):
            return f"{int(hours)} hrs"
        else:
            return f"{hours:.1f} hrs"
    except (ValueError, TypeError):
        return str(hours)


def _seconds_to_hours(seconds):
    """Convert HLTB API seconds to hours (or None if 0)"""
    if not seconds or seconds == 0:
        return None
    return round(seconds / 3600, 1)


# A title scoring at least this is a near-exact match. The wider search steps
# stop at one on the game's own platform: a year filter alone could return only
# "Art of Fighting 2" for a search of "Art of Fighting" (1992).
GOOD_MATCH = 0.95


class _Ladder:
    """One lookup's fixed inputs and the search ladder built from them.

    The steps run narrow to wide: platform and year, platform, year, none.
    `unreachable` collects the labels of steps HLTB did not answer.
    """

    def __init__(self, game_title, system_folder, year):
        self.game_title = game_title
        self.hltb_platform = ''
        if system_folder:
            self.hltb_platform = SYSTEM_TO_HLTB_PLATFORM.get(system_folder.lower(), '')
        self.wanted_year = int(release_year(year) or 0)
        self.steps = []
        if self.hltb_platform and year:
            self.steps.append(('platform+year', self.hltb_platform, year))
        if self.hltb_platform:
            self.steps.append(('platform', self.hltb_platform, None))
        if year:
            self.steps.append(('year', '', year))
        self.steps.append(('unfiltered', '', None))
        self.unreachable = []

    def year_gap(self, found):
        """How far a result's year is from ours."""
        if not self.wanted_year:
            return 0
        found_year = found.get('release_world')
        return abs(found_year - self.wanted_year) if found_year else 9999

    def fits_platform(self, found):
        """On the game's own platform, or nothing to tell by."""
        listed = _platform_text(found)
        return not self.hltb_platform or not listed or on_platform(self.hltb_platform, listed)

    def rank(self, found, score):
        """Higher is better: a near-exact title, then the game's own platform,
        then the closer title, then the nearest year."""
        return (score >= GOOD_MATCH, self.fits_platform(found), score, -self.year_gap(found))

    def search_title(self, search_title):
        """Run the graduated-fallback search for one title.

        Returns (best_result, best_score, scored), where scored holds every
        result seen as (result, score). A wider step runs until a near-exact
        title on the game's own platform turns up.
        """
        seen = {}
        best = None
        for label, plat, yr in self.steps:
            rows = _search_hltb(search_title, platform=plat, year=yr)
            if rows is None:
                # HLTB did not answer: a wider step would only ask again.
                self.unreachable.append(label)
                break
            for r in rows:
                key = r.get('game_id') or id(r)
                if key in seen:
                    continue
                seen[key] = (r, result_score(search_title, r))
                if best is None or self.rank(*seen[key]) > self.rank(*best):
                    best = seen[key]
            best_name = best[0].get('game_name', '') if best else ''
            best_score = best[1] if best else 0.0
            logger.info(f"HLTB: [{label}] for '{search_title}' best={best_name!r} score={best_score:.4f}")
            if best and best[1] >= GOOD_MATCH and self.fits_platform(best[0]):
                break
        if not best:
            return None, 0.0, []
        return best[0], best[1], list(seen.values())

    def describe(self, found, score):
        """One result in the shape lookup_playtime returns."""
        profile_platform = _platform_text(found) or None
        release_world = found.get('release_world') or None
        return {
            'game_id': found.get('game_id'),
            # HLTB's count of users who timed the game (comp_all_count), NOT
            # how many players the game supports; games.players is that.
            'players': found.get('comp_all_count') or None,
            'match_name': found.get('game_name', self.game_title),
            'match_platform': profile_platform,
            'match_confidence': round(score * 100),
            'platform_mismatch': not self.fits_platform(found),
            'year_mismatch': bool(self.wanted_year and release_world
                                  and release_world > self.wanted_year + YEAR_MISMATCH_GAP),
            'main_story': _seconds_to_hours(found.get('comp_main', 0)),
            'main_plus_sides': _seconds_to_hours(found.get('comp_plus', 0)),
            'completionist': _seconds_to_hours(found.get('comp_100', 0)),
            'release_world': release_world,
        }


def lookup_playtime(game_title, system_folder=None, year=None, alternate_titles=None,
                    raise_unavailable=False):
    """
    Look up playtime data from HowLongToBeat.

    When the primary title doesn't produce a near-exact match, retries with any
    provided alternate titles (e.g. regional release names like the US
    "S.C.A.T." for the EU-named "Action in New York"). The title that actually
    produced the best match is returned in `search_term_used`; if it differs
    from the primary title, `matched_via_alternate` is True so the UI can ask
    the user to confirm before saving.

    Args:
        game_title: Primary title to search for.
        system_folder: Optional system folder for platform filtering.
        year: Optional release year string (e.g. '1989').
        alternate_titles: Optional iterable of alt-title strings. Only tried
            if the primary title's best match falls below GOOD_MATCH.

    Returns:
        dict with playtime data or None if not found. A search that could not
        reach HLTB stops the ladder at once; with `raise_unavailable` and no
        match found, that raises HLTBUnavailable instead of returning None.
    """
    try:
        ladder = _Ladder(game_title, system_folder, year)

        # Try the primary title first.
        result, best_score, scored = ladder.search_title(game_title)
        search_term_used = game_title

        # If the primary title didn't yield a great match, try alternates
        # (regional names, romanised forms) one at a time. Keep the overall
        # best match across all attempts.
        if best_score < GOOD_MATCH and alternate_titles:
            # An alternate that reads the same as one already asked (case,
            # accents, article, numerals) is skipped, and at most
            # MAX_ALTERNATES are asked: each costs up to four paced requests.
            tried = {canonical_title(game_title) or game_title.lower()}
            for alt in alternate_titles:
                if ladder.unreachable or len(tried) > MAX_ALTERNATES:
                    break
                if not alt:
                    continue
                alt_clean = str(alt).strip()
                if not alt_clean:
                    continue
                alt_key = canonical_title(alt_clean) or alt_clean.lower()
                if alt_key in tried:
                    continue
                tried.add(alt_key)
                logger.info(f"HLTB: Retrying with alternate title '{alt_clean}' (primary score={best_score:.4f})")
                alt_result, alt_score, alt_scored = ladder.search_title(alt_clean)
                if alt_result and alt_score > best_score:
                    result = alt_result
                    best_score = alt_score
                    scored = alt_scored
                    search_term_used = alt_clean
                    logger.info(f"HLTB: Alt title '{alt_clean}' produced better match (score={alt_score:.4f})")
                if best_score >= GOOD_MATCH:
                    break

        if not result:
            if ladder.unreachable and raise_unavailable:
                raise HLTBUnavailable(f"HLTB did not answer for '{game_title}'")
            logger.info(f"HLTB: No results for '{game_title}'"
                        + (f" or {len(alternate_titles)} alternate(s)" if alternate_titles else ""))
            return None

        found = ladder.describe(result, best_score)
        found['search_term_used'] = search_term_used
        found['matched_via_alternate'] = search_term_used.lower() != game_title.lower()

        # Several same-named games, none on the game's platform: the person
        # picks. Nearest year first, so the first choice is the one shown.
        if found['platform_mismatch']:
            logger.info(f"HLTB: Platform mismatch — requested '{ladder.hltb_platform}', "
                        f"result has '{found['match_platform']}'")
            named = sorted((pair for pair in scored if pair[1] >= GOOD_MATCH),
                           key=lambda pair: ladder.rank(*pair), reverse=True)
            if len(named) > 1:
                found['choices'] = [ladder.describe(*pair) for pair in named]

        logger.info(f"HLTB: Found '{found['match_name']}' for '{game_title}' "
                    f"(main={found['main_story']}h, extra={found['main_plus_sides']}h, "
                    f"complete={found['completionist']}h, confidence={best_score:.0%}, "
                    f"year={found['release_world']})")
        return found

    except HLTBUnavailable:
        raise
    except Exception as e:
        logger.error(f"HLTB lookup error for '{game_title}': {e}")
        return None
