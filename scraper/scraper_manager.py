# =============================================================================
# SCRAPER MANAGER
# =============================================================================
# Coordinates multiple scraping sources:
# - TheGamesDB (platform-specific boxart)
# - IGDB (comprehensive metadata)
# - ES-DE (local gamelist.xml)
# - RAWG.io (detailed game info, ESRB ratings)
# - ScreenScraper (comprehensive retro gaming database)
#
# Scoring / noise-stripping live in scraper.match_scorer + scraper.title_normalizer.
# ScreenScraper result cache lives in scraper.scraper_cache.
# =============================================================================

import copy
import logging
import sys
import os
import json
import time
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

try:
    from circuitbreaker import circuit, CircuitBreakerError
    _CB_AVAILABLE = True
except ImportError:
    _CB_AVAILABLE = False
    # Define a dummy exception so except clauses don't fail at parse time
    class CircuitBreakerError(Exception):
        pass

# Add parent directory to path for config import
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    import config
except ImportError:
    config = None

# Cache helpers — re-exported for hybrid_scraper and any legacy importer.
# get_cached_screenscraper_result MUST be re-exported here: hybrid_scraper
# imports it from this module, and its absence raised an ImportError that the
# surrounding try/except swallowed, silently disabling ScreenScraper-as-primary
# scraping entirely.
from scraper import service_limits
from scraper.scraper_cache import (
    cache_screenscraper_result,
    get_cached_screenscraper_result,
)
from scraper.match_scorer import (
    EXACT_WORDS_SCORE,
    MIN_TITLE_SCORE,
    calculate_ss_score,
    calculate_tgdb_score,
    calculate_igdb_score,
    calculate_rawg_score,
    calculate_mobygames_score,
)

# Settings file path.
# Pass 57.5 — anchored to config.BASE_DIR, the same expression the writers in
# routes/scraper.py use. The old repo-root derivation agreed with them from a
# source checkout but not from a PyInstaller bundle, where BASE_DIR sits next to
# the launcher and this module's __file__ sits under _internal/ — so the routes
# would have written one file and the scrapers read another. Falls back to the
# repo root only when config itself failed to import (see above).
# config.SCRAPER_SETTINGS_FILE carries the test suite's override (PASS-59-239).
SCRAPER_SETTINGS_FILE = getattr(config, 'SCRAPER_SETTINGS_FILE', None) or os.path.join(
    config.BASE_DIR if config else os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    'data', 'scraper_settings.json',
)

# Minimum match score for bulk scrape auto-selection
# A score of 200 means roughly "close title match with platform confirmation" —
# anything below is likely the wrong game. Configurable via Settings page.
MIN_MATCH_SCORE = 200

# The minimum score each of the Settings page's Strict / Normal / Loose choices
# stores (Normal is MIN_MATCH_SCORE). The page reads this one table for the
# radio buttons and for what a choice saves.
MATCH_PRESET_SCORES = {'strict': 300, 'normal': MIN_MATCH_SCORE, 'loose': 100}

# The match_criteria used when none is saved.
DEFAULT_MATCH_CRITERIA = {'title_quality': 'close', 'platform_required': True}

# Source order when the user has saved none. ScreenScraper first as preferred by
# the user; RAWG next to last, having no covers and no per-version data;
# MobyGames last, the slowest to ask (PASS-59-183). The Settings
# page reads it from here; templates/game_detail.html's fallback repeats it.
DEFAULT_SCRAPER_PRIORITY = ['screenscraper', 'esde', 'tgdb', 'igdb', 'rawg', 'mobygames']

def rawg_key_from(api_keys):
    """The RAWG key from saved API keys: `rawg` first, then `rawg_api_key`,
    the name an older settings file or config used. Callers add the
    config.RAWG_API_KEY fallback themselves where they want it."""
    return api_keys.get('rawg', '') or api_keys.get('rawg_api_key', '')


_settings_cache = None
_settings_cache_time = 0
_SETTINGS_CACHE_TTL = 30  # seconds
# Pass 48.5 — bulk-scrape runs this from worker threads; the lock makes the
# check-then-rebuild-then-store sequence atomic so two threads can't race on the
# module-global cache (and a reader never sees a half-populated rebuild).
_settings_lock = threading.Lock()


def load_scraper_settings():
    """Load all scraper settings from file, with config.py as fallback.

    Returns a **deep copy** of the cached dict. Pass 57.5 routed the request-path
    readers through here, and two of them mutate what they get back (the GET
    handler masks `api_keys` before returning it). Handing out the cache object
    itself would let a masked `***` value replace the real key for every
    scraper until the TTL expired.
    """
    global _settings_cache, _settings_cache_time
    with _settings_lock:
        return copy.deepcopy(_load_scraper_settings_locked())


def invalidate_scraper_settings_cache():
    """Drop the cached settings so the next read re-parses the file.

    Pass 57.5 — the 30-second TTL is fine for scraper worker threads but not for
    a save-then-render round trip: without this the Scraper Config page could
    report the pre-save values for up to 30 s. Every writer of
    `scraper_settings.json` calls this after its `atomic_write_json`.
    """
    global _settings_cache, _settings_cache_time
    with _settings_lock:
        _settings_cache = None
        _settings_cache_time = 0


def default_enabled_scrapers():
    """Which scrapers are on when the settings file does not say."""
    return {
        'esde': getattr(config, 'SCRAPER_ESDE_ENABLED', True) if config else True,
        'tgdb': getattr(config, 'SCRAPER_TGDB_ENABLED', True) if config else True,
        'igdb': getattr(config, 'SCRAPER_IGDB_ENABLED', True) if config else True,
        'rawg': getattr(config, 'SCRAPER_RAWG_ENABLED', True) if config else True,
        # Asked only once a key is saved.
        'mobygames': True,
        'screenscraper': getattr(config, 'SCRAPER_SCREENSCRAPER_ENABLED', True) if config else True
    }


def _load_scraper_settings_locked():
    global _settings_cache, _settings_cache_time
    now = time.time()
    if _settings_cache is not None and (now - _settings_cache_time) < _SETTINGS_CACHE_TTL:
        return _settings_cache

    defaults = {
        'priority': list(DEFAULT_SCRAPER_PRIORITY),
        'enabled': default_enabled_scrapers(),
        'api_keys': {}
    }

    try:
        if os.path.exists(SCRAPER_SETTINGS_FILE):
            with open(SCRAPER_SETTINGS_FILE, 'r') as f:
                saved = json.load(f)
                # Merge saved settings with defaults
                if 'priority' in saved:
                    defaults['priority'] = list(saved['priority'])
                    # A list saved before MobyGames existed asks it last
                    # among the online sources, before AI Fill.
                    order = defaults['priority']
                    if 'mobygames' not in order:
                        order.insert(order.index('ai') if 'ai' in order else len(order),
                                     'mobygames')
                if 'enabled' in saved:
                    defaults['enabled'].update(saved['enabled'])
                if 'api_keys' in saved:
                    defaults['api_keys'] = saved['api_keys']
                # Pass through match filtering settings
                for key in ('minimum_match_score', 'match_mode', 'match_criteria'):
                    if key in saved:
                        defaults[key] = saved[key]
                _settings_cache = defaults
                _settings_cache_time = now
                return defaults
    except Exception as e:
        logging.warning(f"Could not load scraper settings: {e}")

    _settings_cache = defaults
    _settings_cache_time = now
    return defaults

def load_scraper_priority():
    """Load scraper priority from settings file"""
    return load_scraper_settings()['priority']

def load_scraper_enabled():
    """Load scraper enabled status from settings file"""
    return load_scraper_settings()['enabled']

def get_match_settings():
    """Load bulk scrape match filtering settings from scraper_settings.json.

    Returns a dict with:
        mode: 'score' or 'criteria'
        min_score: int threshold for score mode
        title_quality: 'exact'|'close'|'partial'|'any' for criteria mode
        platform_required: bool for criteria mode
    """
    settings = load_scraper_settings()
    mode = settings.get('match_mode', 'score')
    min_score = settings.get('minimum_match_score', MIN_MATCH_SCORE)
    criteria = settings.get('match_criteria', {})
    return {
        'mode': mode if mode in ('score', 'criteria') else 'score',
        'min_score': int(min_score) if min_score else MIN_MATCH_SCORE,
        'title_quality': criteria.get('title_quality', DEFAULT_MATCH_CRITERIA['title_quality']),
        'platform_required': criteria.get('platform_required', DEFAULT_MATCH_CRITERIA['platform_required']),
    }


# Title quality thresholds for criteria mode filtering
_TITLE_QUALITY_THRESHOLDS = {
    'exact': EXACT_WORDS_SCORE,
    'close': 150,
    'partial': 50,
    'any': 0,
}


def passes_match_filter(result, match_settings):
    """Check whether a search result passes the active match filter.

    Args:
        result: Search result dict (must have 'score'; may have 'title_score', 'platform_match')
        match_settings: Dict from get_match_settings()

    Returns:
        True if the result passes the filter.
    """
    if match_settings['mode'] == 'criteria':
        threshold = _TITLE_QUALITY_THRESHOLDS.get(match_settings['title_quality'], 150)
        title_score = result.get('title_score', result.get('score', 0))
        if title_score < threshold:
            return False
        if match_settings['platform_required'] and not result.get('platform_match'):
            return False
        return True
    else:
        # Score mode (default). Platform and bonus points alone reach the
        # minimum, so the title has to match as well.
        title_score = result.get('title_score', result.get('score', 0))
        return (result.get('score', 0) >= match_settings['min_score']
                and title_score >= MIN_TITLE_SCORE)


def get_api_key(service, key_name=None):
    """Get an API key from scraper_settings.json, falling back to config.py.

    Centralized credential access for all scrapers. Avoids each scraper
    implementing its own settings file loading logic.

    Args:
        service: Service name matching scraper_settings.json keys
                 (e.g., 'tgdb_apikey', 'igdb_client_id', 'ra_apikey')
        key_name: Optional config.py attribute name to fall back to.
                  If not provided, returns empty string on miss.

    Returns:
        The API key string, or empty string if not found.
    """
    settings = load_scraper_settings()
    api_keys = settings.get('api_keys', {})
    value = api_keys.get(service, '')
    if value:
        return value
    # Fallback to config.py
    if key_name and config:
        return getattr(config, key_name, '')
    return ''

from .scrape_thegamesdb import (
    search_games as search_tgdb,
    fetch_game_details as fetch_tgdb,
)
from .scrape_igdb import (
    search_games as search_igdb,
    fetch_game_details as fetch_igdb,
)

logger = logging.getLogger(__name__)

# Try to import ES-DE scraper (always try, check enabled status dynamically)
ESDE_AVAILABLE = False
try:
    from .scrape_esde import (
        search_esde_games as search_esde,
        fetch_esde_game_details as fetch_esde,
    )
    from .platform_names import normalize_external_platform_name
    ESDE_AVAILABLE = True
except ImportError:
    logger.warning("ES-DE scraper module not available")

# Try to import RAWG.io scraper
RAWG_AVAILABLE = False
try:
    from .scrape_rawg import (
        search_games as search_rawg,
        get_game_details as fetch_rawg,
    )
    RAWG_AVAILABLE = True
    logger.info("RAWG.io scraper module loaded successfully")
except ImportError:
    logger.warning("RAWG.io scraper module not available")

from .scrape_mobygames import (
    search_games as search_mobygames,
    fetch_game_details as fetch_mobygames,
)

# Try to import ScreenScraper scraper
SCREENSCRAPER_AVAILABLE = False
try:
    from .scrape_screenscraper import (
        search_game as search_screenscraper,
    )
    SCREENSCRAPER_AVAILABLE = True
    logger.info("ScreenScraper scraper module loaded successfully")
except ImportError as e:
    logger.warning(f"ScreenScraper scraper module not available: {e}")

# Try to import AI metadata scraper
AI_AVAILABLE = False
try:
    import scraper.scrape_ai
    AI_AVAILABLE = True
    logger.info("AI metadata scraper module loaded successfully")
except ImportError as e:
    logger.debug(f"AI metadata scraper module not available: {e}")


# =============================================================================
# CIRCUIT BREAKERS — skip dead API sources after consecutive failures
# =============================================================================
# After 5 consecutive failures, the circuit opens and the source is skipped
# for 2 minutes before allowing a test request through.

if _CB_AVAILABLE:
    _tgdb_breaker = circuit(failure_threshold=5, recovery_timeout=120, expected_exception=Exception)
    _igdb_breaker = circuit(failure_threshold=5, recovery_timeout=120, expected_exception=Exception)
    _rawg_breaker = circuit(failure_threshold=5, recovery_timeout=120, expected_exception=Exception)
    _mobygames_breaker = circuit(failure_threshold=5, recovery_timeout=120, expected_exception=Exception)
    _screenscraper_breaker = circuit(failure_threshold=5, recovery_timeout=120, expected_exception=Exception)
    _ai_breaker = circuit(failure_threshold=5, recovery_timeout=120, expected_exception=Exception)
else:
    # Fallback: no-op decorator when circuitbreaker not installed
    def _noop_breaker(func):
        return func
    _tgdb_breaker = _noop_breaker
    _igdb_breaker = _noop_breaker
    _rawg_breaker = _noop_breaker
    _mobygames_breaker = _noop_breaker
    _screenscraper_breaker = _noop_breaker
    _ai_breaker = _noop_breaker

# A source whose search answers a service_limits stop with an empty list, by
# the name it is stopped under (PASS-59-694).
_STOP_NAMES = {
    'tgdb': service_limits.THEGAMESDB,
    'mobygames': service_limits.MOBYGAMES,
    'screenscraper': service_limits.SCREENSCRAPER,
}


class ScraperManager:
    """Manages multiple scraping sources"""

    def __init__(self):
        # Sources are determined dynamically now
        pass

    def search_games(self, title, system_name=None, system_folder=None, limit=10,
                     deadline=None, late=None, sources=None, searched_empty=None,
                     mobygames_when=None, mobygames_single_try=False):
        """
        Search games using ALL available sources simultaneously
        Shows results from TheGamesDB, IGDB, ES-DE, RAWG, ScreenScraper and
        MobyGames (which may be asked after the others, see `mobygames_when`)
        so user can choose

        `deadline` (seconds) answers with what has arrived by then, adding
        each source still searching to the list `late`; its results are
        dropped, though the source still spends its request allowance. None
        waits for every source (PASS-59-387).

        `sources` names the sources to ask ('esde', 'tgdb', 'igdb', 'rawg',
        'screenscraper', 'mobygames'); None asks every enabled one.
        `searched_empty`, a list, gets the name of each source that was asked
        and answered with nothing, so a later search for the same title can
        skip it. `mobygames_when` asks MobyGames only after the others, and
        only when it returns True for their results (priority boost
        included); None asks it with the rest. `mobygames_single_try` asks
        MobyGames once, with no respelled retry, for a search a person
        waits on (PASS-59-414).
        """
        all_results = []

        # Load enabled status dynamically
        enabled = load_scraper_enabled()

        logger.info(f"Searching for: '{title}' on system: {system_name} (folder: {system_folder})")
        logger.info(f"Enabled scrapers: {enabled}")

        def _note(name, found):
            # A source asked that answered with nothing. Every search raises
            # on an outage (PASS-59-694), so an empty list here is "nothing
            # found" or a service_limits stop; a stopped source is not noted.
            stop_name = _STOP_NAMES.get(name)
            if stop_name and service_limits.stopped(stop_name):
                return
            if not found and searched_empty is not None:
                searched_empty.append(name)

        # Each source below is a self-contained worker that returns its list of
        # normalised candidates (or [] on failure — every worker swallows and
        # logs its own exception exactly as the old sequential blocks did). The
        # online sources hit independent hosts, so we fire them concurrently
        # on a thread pool: the per-game search cost drops from the SUM of the
        # round-trips to the MAX of them (the docstring's long-standing intent).
        # Results are reassembled in the canonical source order afterwards, so
        # downstream ordering/scoring/priority-boost is identical to the old
        # straight-line path. requests.Session (base_scraper._http_session),
        # the per-source circuit breakers, and the lock-guarded settings/SS
        # caches are all safe under this bounded concurrency.
        def _src_esde():
            results = []
            # ES-DE is local (fastest); still runs on its own thread so a slow
            # gamelist parse can't hold up the network sources.
            if ESDE_AVAILABLE and enabled.get('esde', True) and system_folder:
                try:
                    esde_results = search_esde(title, system_folder, limit)
                    _note('esde', esde_results)
                    if esde_results:
                        logger.info(f"ES-DE found {len(esde_results)} results")
                        # ES-DE results already have score calculated; store as
                        # title_score for criteria-mode filtering (before boost).
                        for r in esde_results:
                            r['title_score'] = r.get('score', 0)
                        results = esde_results
                except Exception as e:
                    logger.error(f"ES-DE search failed: {e}")
            return results

        def _src_tgdb():
            results = []
            if enabled.get('tgdb', True):
                try:
                    tgdb_results = _tgdb_breaker(search_tgdb)(title, system_name, limit)
                    _note('tgdb', tgdb_results)
                    if tgdb_results:
                        logger.info(f"TheGamesDB found {len(tgdb_results)} results")
                        for result in tgdb_results:
                            result['source'] = 'thegamesdb'
                            result['scraper'] = 'thegamesdb'
                            result['score'] = calculate_tgdb_score(result, title)
                        results = tgdb_results
                except CircuitBreakerError:
                    logger.info("TheGamesDB circuit breaker open — skipping (recent failures)")
                except Exception as e:
                    logger.error(f"TheGamesDB search failed: {e}")
            return results

        def _src_igdb():
            results = []
            if enabled.get('igdb', True):
                try:
                    igdb_results = _igdb_breaker(search_igdb)(title, system_name, limit)
                    _note('igdb', igdb_results)
                    if igdb_results:
                        logger.info(f"IGDB found {len(igdb_results)} results")
                        for result in igdb_results:
                            result['source'] = 'igdb'
                            result['scraper'] = 'igdb'
                            result['score'] = calculate_igdb_score(result, title)
                        results = igdb_results
                except CircuitBreakerError:
                    logger.info("IGDB circuit breaker open — skipping (recent failures)")
                except Exception as e:
                    logger.error(f"IGDB search failed: {e}")
            return results

        def _src_rawg():
            results = []
            if RAWG_AVAILABLE and enabled.get('rawg', True):
                try:
                    rawg_results = _rawg_breaker(search_rawg)(title, system_folder, limit)
                    _note('rawg', rawg_results)
                    if rawg_results:
                        logger.info(f"RAWG found {len(rawg_results)} results")
                        for result in rawg_results:
                            result['source'] = 'rawg'
                            result['scraper'] = 'rawg'
                            result['score'] = calculate_rawg_score(result, title)
                        results = rawg_results
                except CircuitBreakerError:
                    logger.info("RAWG circuit breaker open — skipping (recent failures)")
                except Exception as e:
                    logger.error(f"RAWG search failed: {e}")
            return results

        def _src_mobygames():
            results = []
            if enabled.get('mobygames', True) and get_api_key('mobygames_apikey'):
                try:
                    moby_results = _mobygames_breaker(search_mobygames)(
                        title, system_folder, limit, single_try=mobygames_single_try)
                    _note('mobygames', moby_results)
                    for result in moby_results:
                        result['score'] = calculate_mobygames_score(result, title)
                    results = moby_results
                except CircuitBreakerError:
                    logger.info("MobyGames circuit breaker open — skipping (recent failures)")
                except Exception as e:
                    logger.error(f"MobyGames search failed: {e}")
            return results

        def _src_screenscraper():
            results = []
            logger.info(f"ScreenScraper check: available={SCREENSCRAPER_AVAILABLE}, enabled={enabled.get('screenscraper', False)}, folder={system_folder}")
            if SCREENSCRAPER_AVAILABLE and enabled.get('screenscraper', False) and system_folder:
                try:
                    settings = load_scraper_settings()
                    api_keys = settings.get('api_keys', {})
                    ss_username = api_keys.get('screenscraper_username', '')
                    ss_password = api_keys.get('screenscraper_password', '')
                    ss_devid = api_keys.get('screenscraper_devid', '')
                    ss_devpassword = api_keys.get('screenscraper_devpassword', '')

                    # Pass 33.11: username and devid are credentials when paired
                    # with the password/devpassword, so don't write them at INFO.
                    logger.debug(
                        f"ScreenScraper credentials: username={ss_username}, "
                        f"has_password={bool(ss_password)}, devid={ss_devid}"
                    )
                    logger.info(
                        f"ScreenScraper configured: has_username={bool(ss_username)}, "
                        f"has_password={bool(ss_password)}, has_devid={bool(ss_devid)}"
                    )

                    if ss_username and ss_password:
                        logger.info(f"ScreenScraper searching for: '{title}' on system: {system_folder}")
                        ss_results = _screenscraper_breaker(search_screenscraper)(
                            title, system_folder,
                            ss_username, ss_password,
                            ss_devid, ss_devpassword
                        )
                        _note('screenscraper', ss_results)
                        if ss_results:
                            logger.info(f"ScreenScraper found {len(ss_results)} results")
                            for result in ss_results:
                                parsed = self._parse_ss_result(result, system_folder)
                                parsed['score'] = calculate_ss_score(parsed, title)
                                results.append(parsed)
                        else:
                            logger.info("ScreenScraper returned no results")
                    else:
                        logger.warning("ScreenScraper: No credentials configured")
                except CircuitBreakerError:
                    logger.info("ScreenScraper circuit breaker open — skipping (recent failures)")
                except Exception as e:
                    logger.error(f"ScreenScraper search failed: {e}")
                    import traceback
                    logger.error(traceback.format_exc())
            return results

        # Load priority settings for the priority boost
        priority = load_scraper_priority()
        source_map = {
            'esde': 'esde',
            'tgdb': 'thegamesdb',
            'igdb': 'igdb',
            'rawg': 'rawg',
            'screenscraper': 'screenscraper',
            'mobygames': 'mobygames',
            'ai': 'ai'
        }

        def _boost(results):
            # Apply priority boost (higher priority = higher boost)
            # Each priority position adds 10 points: the first of N listed
            # sources gets N * 10 (60 when six are listed)
            # With sort-by-score-only in bulk scrape, this is the sole mechanism for
            # scraper preference — meaningful enough to break ties, not override better matches
            for result in results:
                result_source = result.get('source', '')
                for idx, prio_key in enumerate(priority):
                    if source_map.get(prio_key) == result_source:
                        priority_boost = (len(priority) - idx) * 10  # First = N*10, then 10 less each
                        result['score'] = result.get('score', 0) + priority_boost
                        break

        # Canonical order preserved on reassembly (ES-DE, TGDB, IGDB, RAWG, SS).
        _source_workers = [
            ('esde', _src_esde),
            ('tgdb', _src_tgdb),
            ('igdb', _src_igdb),
            ('rawg', _src_rawg),
            ('screenscraper', _src_screenscraper),
            ('mobygames', _src_mobygames),
        ]
        if sources is not None:
            _source_workers = [(n, fn) for n, fn in _source_workers if n in sources]
        # MobyGames' pace is the slowest, so with `mobygames_when` it waits for
        # the others and is asked only when they found no good match (PF02#5).
        _moby_later = mobygames_when is not None
        _first = [(n, fn) for n, fn in _source_workers
                  if not (_moby_later and n == 'mobygames')]
        _results_by_name = {}
        _started = time.monotonic()

        def _collect(workers, timeout):
            _future_to_name = {_ex.submit(fn): name for name, fn in workers}
            try:
                for _fut in as_completed(_future_to_name, timeout=timeout):
                    _name = _future_to_name[_fut]
                    try:
                        _results_by_name[_name] = _fut.result()
                    except Exception as e:
                        # Workers already swallow their own errors; this is a
                        # belt-and-braces guard so one crashing source can't sink
                        # the whole search.
                        logger.error(f"{_name} search worker crashed: {e}")
                        _results_by_name[_name] = []
                    _boost(_results_by_name[_name])
            except TimeoutError:
                _missed = [n for n, _ in workers if n not in _results_by_name]
                logger.info(f"Search answered after {deadline}s without: {', '.join(_missed)}")
                if late is not None:
                    late.extend(_missed)

        _ex = ThreadPoolExecutor(max_workers=max(len(_source_workers), 1),
                                 thread_name_prefix='src-search')
        try:
            _collect(_first, deadline)
            _moby = [(n, fn) for n, fn in _source_workers if n == 'mobygames']
            if _moby_later and _moby:
                _found = [r for n, _ in _first for r in _results_by_name.get(n, [])]
                if mobygames_when(_found):
                    _left = (None if deadline is None
                             else max(0.0, deadline - (time.monotonic() - _started)))
                    _collect(_moby, _left)
                else:
                    logger.info("MobyGames not asked: another source found a good match")
        finally:
            # With a deadline, a late source finishes in the background and
            # its answer is dropped.
            _ex.shutdown(wait=deadline is None, cancel_futures=True)
        for _name, _ in _source_workers:
            all_results.extend(_results_by_name.get(_name, []))

        # Sort by score (keeps best matches at top, with priority boost applied)
        all_results.sort(key=lambda x: x.get('score', 0), reverse=True)

        # Return top results (will include mix of all sources)
        final_results = all_results[:limit * 2]  # Return more results for 4-column display

        # Normalize platform names across all scrapers for consistency
        if ESDE_AVAILABLE:
            for result in final_results:
                if result.get('platform'):
                    result['platform'] = normalize_external_platform_name(result['platform'])
                if result.get('matched_platform'):
                    result['matched_platform'] = normalize_external_platform_name(result['matched_platform'])
                if result.get('platforms'):
                    for p in result['platforms']:
                        if isinstance(p, dict) and p.get('name'):
                            p['name'] = normalize_external_platform_name(p['name'])

        # Log summary
        esde_count = sum(1 for r in final_results if r.get('source') == 'esde')
        tgdb_count = sum(1 for r in final_results if r.get('source') == 'thegamesdb')
        igdb_count = sum(1 for r in final_results if r.get('source') == 'igdb')
        rawg_count = sum(1 for r in final_results if r.get('source') == 'rawg')
        ss_count = sum(1 for r in final_results if r.get('source') == 'screenscraper')
        moby_count = sum(1 for r in final_results if r.get('source') == 'mobygames')
        logger.info(f"Returning {len(final_results)} results (ES-DE: {esde_count}, TGDB: {tgdb_count}, IGDB: {igdb_count}, RAWG: {rawg_count}, SS: {ss_count}, MobyGames: {moby_count})")
        logger.info(f"Using scraper priority: {priority}")

        return final_results

    def _parse_ss_result(self, result, system_folder):
        """Convert a raw ScreenScraper API result into our common result shape.

        Also caches the full raw record under `gameid:systemid` so the hybrid
        scraper can pull it back without re-fetching when the user picks it.
        """
        # System identity
        system_info = result.get('systeme', {})
        ss_system_id = system_info.get('id', '')
        ss_system_name = system_info.get('text', '')

        region, region_text = self._pick_ss_region(result.get('dates', []))

        # Platform match: did ScreenScraper return a result whose system ID
        # matches the folder we searched under?
        platform_match = False
        if system_folder:
            from scraper.scrape_screenscraper import get_system_id
            searched_ss_id = get_system_id(system_folder)
            if searched_ss_id and str(searched_ss_id) == str(ss_system_id):
                platform_match = True

        game_id = result.get('id')
        cache_screenscraper_result(game_id, ss_system_id, result)

        name = self._get_ss_localized_text(result.get('noms', []), 'text')

        # Alternate names — every regional release except the one used as primary.
        alt_titles = []
        primary_lower = (name or '').strip().lower()
        for nom in result.get('noms') or []:
            if not isinstance(nom, dict):
                continue
            alt_name = (nom.get('text') or '').strip()
            if not alt_name or alt_name.lower() == primary_lower:
                continue
            alt_titles.append({
                'title': alt_name,
                'region': (nom.get('region') or nom.get('langue') or '').strip() or None,
            })

        return {
            'id': f"{game_id}:{ss_system_id}",
            'name': name,
            'source': 'screenscraper',
            'scraper': 'screenscraper',
            'release_date': region_text if region_text else self._get_ss_localized_text(result.get('dates', []), 'text'),
            'platform': ss_system_name,
            'platforms': [{'name': ss_system_name}] if ss_system_name else [],
            'region': region,
            'platform_match': platform_match,
            'matched_platform': ss_system_name if platform_match else None,
            'alternate_titles': alt_titles,
        }

    @staticmethod
    def _pick_ss_region(dates):
        """The region and date nearest the user's preferred regions."""
        from scraper.ss_regions import by_region
        for d in by_region(dates):
            return (d.get('region') or '').upper() or None, d.get('text', '')
        return None, None

    def _get_ss_localized_text(self, items, text_key='text'):
        """The first non-empty text, nearest the user's preferred regions."""
        from scraper.ss_regions import by_region
        for item in by_region(items):
            if item.get(text_key):
                return item[text_key]
        return ''

    def fetch_game_details(self, game_id, source, system_folder=None):
        """Fetch game details from specified source"""
        logger.info(f"Fetching details from {source} for ID: {game_id}")

        try:
            if source == 'thegamesdb':
                return fetch_tgdb(game_id)
            elif source == 'igdb':
                return fetch_igdb(game_id)
            elif source == 'esde' and ESDE_AVAILABLE:
                return fetch_esde(game_id, system_folder)
            elif source == 'rawg' and RAWG_AVAILABLE:
                return fetch_rawg(game_id)
            elif source == 'mobygames':
                return fetch_mobygames(game_id, system_folder)
            else:
                logger.error(f"Unknown source: {source}")
                return None
        except Exception as e:
            logger.error(f"Error fetching details from {source}: {e}")
            return None

    # Metadata-apply orchestration lives in services.game_metadata_service
    # (apply_hybrid_metadata_to_game). Callers should
    # go through that service rather than reaching back into the manager.


# Create global instance
scraper_manager = ScraperManager()
