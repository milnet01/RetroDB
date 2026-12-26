"""
ScreenScraper.fr API Scraper for RetroDB
https://www.screenscraper.fr/

ScreenScraper is one of the most comprehensive retro gaming databases.
It provides game metadata, box art, screenshots, manuals, videos, and more.

API Documentation: https://www.screenscraper.fr/webapi2.php
"""

import requests
import logging
import re
import os
import threading
from contextlib import contextmanager

from services import rom_identity
from services.game_utils import is_arcade_set

from . import service_limits
from .base_scraper import SourceDown, http_get, _http_session
from scraper.title_normalizer import retry_without_accents

logger = logging.getLogger(__name__)

# ScreenScraper does not say when its day ends, so a spent limit is asked about
# again after this long: one call an hour, against a run's thousands.
_LIMIT_RECHECK_SECONDS = 3600
_one_at_a_time = threading.Lock()
# Requests to ScreenScraper under way: API calls and media downloads together
# stay within account_max_threads (PASS-59-696).
_thread_freed = threading.Condition()
_threads_in_use = 0


@contextmanager
def thread_slot():
    """Hold one of the account's threads, waiting while all are in use."""
    global _threads_in_use
    with _thread_freed:
        _thread_freed.wait_for(lambda: _threads_in_use < max(1, account_max_threads))
        _threads_in_use += 1
    try:
        yield
    finally:
        with _thread_freed:
            _threads_in_use -= 1
            _thread_freed.notify_all()

# ScreenScraper API endpoints
API_BASE = "https://api.screenscraper.fr/api2"
MEDIA_BASE = "https://third.screenscraper.fr/api2"
GAME_INFO_URL = f"{API_BASE}/jeuInfos.php"
GAME_SEARCH_URL = f"{API_BASE}/jeuRecherche.php"
SYSTEMS_URL = f"{API_BASE}/systemesListe.php"
USER_INFO_URL = f"{API_BASE}/ssuserInfos.php"

# Software identifier for RetroDB
SOFTWARE_NAME = "RetroDB"

# System ID mappings from ES-DE/RetroDB folder names to ScreenScraper system IDs
# Full list: https://www.screenscraper.fr/webapi2.php
SYSTEM_ID_MAP = {
    # Nintendo
    "nes": 3,
    "famicom": 3,
    "fds": 106,
    "snes": 4,
    "sfc": 4,
    "satellaview": 107,
    "sufami": 108,
    "n64": 14,
    "n64dd": 122,
    "gamecube": 13,
    "gc": 13,
    "wii": 16,
    "wiiu": 18,
    "switch": 225,
    "gb": 9,
    "gbc": 10,
    "gba": 12,
    "nds": 15,
    "3ds": 17,
    "n3ds": 17,
    "virtualboy": 11,
    "pokemon-mini": 211,
    "pokemini": 211,
    "gameandwatch": 52,

    # Sega
    "genesis": 1,
    "megadrive": 1,
    "megadrivejp": 1,
    "mastersystem": 2,
    "sms": 2,
    "gamegear": 21,
    "sg-1000": 109,
    "sc-3000": 109,
    "segacd": 20,
    "sega32x": 19,
    "sega32xjp": 19,
    "sega32xna": 19,
    "saturn": 22,
    "saturnjp": 22,
    "dreamcast": 23,
    "naomi2": 56,
    
    # Sony
    "psx": 57,
    "ps2": 58,
    "ps3": 59,
    "ps4": 60,
    "ps5": 284,
    "psp": 61,
    "psvita": 62,

    # Microsoft
    "xbox": 32,
    "xbox360": 33,
    "xboxone": 34,
    
    # Atari
    "atari2600": 26,
    "atari5200": 40,
    "atari7800": 41,
    "atarijaguar": 27,
    "atarijaguarcd": 171,
    "atarilynx": 28,
    "atarist": 42,
    "atari800": 43,
    "atarixe": 43,
    
    # NEC
    "pcengine": 31,
    "tg16": 31,
    "pcenginecd": 114,
    "tg-cd": 114,
    "supergrafx": 105,
    "pcfx": 72,
    
    # SNK
    "neogeo": 142,
    "neogeocd": 70,
    "ngp": 25,
    "ngpc": 82,
    
    # Other Consoles
    "3do": 29,
    "colecovision": 48,
    "intellivision": 115,
    "odyssey2": 104,
    "vectrex": 102,
    "channelf": 80,
    "astrocade": 44,
    "astrocde": 44,
    "cdimono1": 133,
    "cdi": 133,
    
    # Computers
    "amiga": 64,
    "amstradcpc": 65,
    "c64": 66,
    "vic20": 73,
    "msx": 113,
    "msx1": 113,
    "msx2": 116,
    "msxturbor": 118,
    "zxspectrum": 76,
    "dos": 135,
    "windows9x": 137,
    "windows": 138,
    "pc": 138,
    "pc88": 221,
    "pc98": 208,
    "x68000": 79,
    "sharp-x1": 220,
    "fm7": 97,
    "fmtowns": 253,
    
    # Handhelds
    "wonderswan": 45,
    "wonderswancolor": 46,
    "gp32": 101,
    "ngauge": 30,
    
    # Arcade
    "arcade": 75,
    "mame": 75,
    "fbneo": 75,
    "fba": 75,
    "cps1": 6,
    "cps2": 7,
    "cps3": 8,
    "naomi": 56,
    "atomiswave": 53,
    "model2": 54,
    "model3": 55,
    
    # Other
    "scummvm": 123,
    "ports": 137,
    # Other folder names for the same machines
    "megacd": 20, "megacdjp": 20, "ngage": 30, "x1": 220, "neogeocdjp": 70,
    "naomigd": 56, "snesna": 4, "mark3": 2, "videopac": 104,
    "amiga600": 64, "amiga1200": 64, "cps": 75,
    # Numbers from Skyscraper's platforms_idmap.csv (PASS-59-201)
    "amigacd32": 130, "cdtv": 129, "apple2": 86, "apple2gs": 217, "zx81": 77,
    "ti99": 205, "samcoupe": 213, "oric": 131, "trs-80": 144, "coco": 144,
    "macintosh": 146, "bbcmicro": 37, "dragon32": 91, "plus4": 99, "moto": 141,
    "daphne": 49, "supervision": 207, "gamecom": 121, "tic80": 222,
    "arcadia": 94, "crvision": 241, "scv": 67, "vsmile": 120, "pv1000": 74,
    "megaduck": 90, "palm": 219,
}

def get_system_id(system_folder):
    """Convert ES-DE/RetroDB system folder name to ScreenScraper system ID"""
    folder_lower = system_folder.lower()
    return SYSTEM_ID_MAP.get(folder_lower)


def check_credentials(username, password, dev_id=None, dev_password=None):
    """Test if ScreenScraper credentials are valid"""
    try:
        params = auth_params(username, password, dev_id, dev_password)

        with thread_slot():
            response = http_get(USER_INFO_URL, params=params, timeout=30)

        if response is not None and response.status_code == 200:
            data = response.json()
            if "response" in data and "ssuser" in data["response"]:
                user_info = data["response"]["ssuser"]
                return {
                    "valid": True,
                    "username": user_info.get("id", username),
                    "level": user_info.get("niveau", "Unknown"),
                    "contribution": user_info.get("contribution", "0"),
                    "threads": user_info.get("maxthreads", "1"),
                    "requests_today": user_info.get("requeststoday", "0"),
                    "max_requests": user_info.get("maxrequestsperday", "20000"),
                }

        return {"valid": False, "error": "Invalid credentials or API unavailable"}

    except Exception as e:
        return {"valid": False, "error": str(e)}


@retry_without_accents
def search_game(game_title, system_folder, username, password, dev_id=None, dev_password=None):
    """
    Search for a game by title on ScreenScraper
    
    Args:
        game_title: Name of the game to search for
        system_folder: ES-DE system folder name
        username: ScreenScraper username
        password: ScreenScraper password
        dev_id: Optional developer ID
        dev_password: Optional developer password
    
    Returns:
        List of matching games or None if error
    """
    system_id = get_system_id(system_folder)
    if not system_id:
        logger.warning(f"ScreenScraper: Unknown system folder '{system_folder}' - no mapping found")
        return None
    
    results = None
    for query in search_queries(game_title):
        logger.info(f"ScreenScraper: Searching for '{query}' (original: '{game_title}') on system {system_folder} (ID: {system_id})")
        results = _search_once(query, system_id, username, password, dev_id, dev_password)
        if results:
            break
    return results


def search_queries(game_title):
    """The spellings to search ScreenScraper with, in order (PASS-59-147).

    Its search is strict, so cleaning stays minimal: dropping an apostrophe,
    hyphen, "&", "*" or accent makes it find nothing. A subtitle needs
    " : " ("Alone in the Dark : The New Nightmare"); a spaced dash is taken
    as one. Where the whole title finds nothing, the part before the colon
    still finds the game, and the title score picks it from the results.
    """
    # Remove parenthesized noise (region codes, disc indicators, etc.)
    title = re.sub(r'\([^)]*\)', '', game_title)
    title = re.sub(r'\[[^\]]*\]', '', title)
    # Remove backslashes (never in real titles)
    title = title.replace('\\', ' ')
    title = re.sub(r'\s*:\s*| - ', ' : ', title)
    title = ' '.join(title.split())
    queries = [title]
    head = title.split(' : ')[0]
    if head and head != title:
        queries.append(head)
    return queries


def _search_once(sanitized_title, system_id, username, password, dev_id, dev_password):
    """One ScreenScraper search for one spelling; the list of games, or None."""
    dev_id, dev_password = _usable_dev_creds(dev_id, dev_password)
    # Try with dev credentials first, then without if they fail
    for attempt, use_dev_creds in enumerate([(True, dev_id, dev_password), (False, None, None)]):
        _, current_dev_id, current_dev_pass = use_dev_creds
        
        # Skip second attempt if we didn't have dev credentials to begin with
        if attempt == 1 and not dev_id:
            break
            
        try:
            params = auth_params(username, password, current_dev_id, current_dev_pass) + [
                ("recherche", sanitized_title),
                ("systemeid", str(system_id)),
            ]

            logger.debug(f"ScreenScraper API URL: {GAME_SEARCH_URL}")
            response = _ss_request_with_retry(GAME_SEARCH_URL, params, timeout=60)

            if response is None:
                if service_limits.stopped(service_limits.SCREENSCRAPER):
                    return None  # a stop: nothing sent
                # No reply: raised so the breaker counts it (PASS-59-694).
                raise SourceDown("ScreenScraper did not answer")
            if response.status_code >= 500:
                raise SourceDown(f"ScreenScraper server error {response.status_code}")
            # A refused developer login can also arrive as 401 or 403.
            if attempt == 0 and dev_id and response.status_code != 200 and _dev_creds_rejected(response):
                logger.warning("ScreenScraper: Dev credentials rejected, retrying without them...")
                service_limits.remember(_dev_note(dev_id), _DEV_REJECTED_SECONDS)
                continue

            logger.info(f"ScreenScraper response status: {response.status_code}")
            
            if response.status_code == 200:
                kind = _classify_reply(response)
                response_text = (response.text or '').strip()
                if kind == REPLY_EMPTY:
                    logger.info("ScreenScraper: Empty response (game not found)")
                    return None
                if kind == REPLY_NOT_FOUND:
                    logger.info("ScreenScraper: No game found")
                    return None
                if kind == REPLY_QUOTA:
                    return None
                if kind == REPLY_DEV_LOGIN:
                    # Dev credentials rejected - retry without them
                    if attempt == 0 and dev_id:
                        logger.warning("ScreenScraper: Dev credentials rejected, retrying without them...")
                        service_limits.remember(_dev_note(dev_id), _DEV_REJECTED_SECONDS)
                        continue  # Try again without dev credentials
                    logger.warning(f"ScreenScraper: Credentials error: {response_text[:100]}")
                    return None
                if kind == REPLY_ERROR:
                    logger.info(f"ScreenScraper: API message: {response_text[:100]}")
                    return None
                if kind == REPLY_OTHER:
                    logger.info(f"ScreenScraper: Non-JSON response (game not found): {response_text[:50]}")
                    return None


                # Try to parse JSON
                try:
                    data = response.json()
                except Exception:
                    logger.info("ScreenScraper: Could not parse response as JSON (game likely not found)")
                    return None

                _note_account_limits(data)

                if "response" in data and "jeux" in data["response"]:
                    results = data["response"]["jeux"]
                    # Handle SS API quirk: single result may be a dict instead of list
                    if isinstance(results, dict):
                        results = [results]
                    elif not isinstance(results, list):
                        logger.warning(f"ScreenScraper: Unexpected jeux type: {type(results)}")
                        return None
                    # Filter out empty/null results but keep valid ones with any truthy id
                    valid_results = []
                    for r in results:
                        if not isinstance(r, dict) or not r:
                            logger.debug(f"ScreenScraper: Skipping non-dict result: {type(r)}")
                            continue
                        rid = r.get('id')
                        if rid is not None and rid != '' and rid != 0:
                            valid_results.append(r)
                        else:
                            # Log what we're filtering to help debug missing results
                            r_name = ''
                            noms = (r.get('noms') or [])
                            if noms and isinstance(noms, list) and len(noms) > 0:
                                r_name = noms[0].get('text', '') if isinstance(noms[0], dict) else ''
                            logger.info(f"ScreenScraper: Filtered result with id={rid!r}, keys={list(r.keys())[:5]}, name='{r_name}'")
                    logger.info(f"ScreenScraper found {len(valid_results)} valid games (raw: {len(results)})")
                    if attempt == 1:
                        logger.info("ScreenScraper: Success without dev credentials")
                    return valid_results
                else:
                    logger.info("ScreenScraper: No 'jeux' in response")
            else:
                logger.warning(f"ScreenScraper API returned status {response.status_code}: {_body_start(response)}")
            
            return None

        except SourceDown:
            raise
        except Exception as e:
            logger.error(f"ScreenScraper unexpected error: {e}")
            return None

    return None


def get_game_by_id(game_id, username, password, dev_id=None, dev_password=None, system_id=None,
                   raise_on_outage=False):
    """
    Get game information by ScreenScraper game ID
    
    Args:
        game_id: ScreenScraper game ID
        username: ScreenScraper username
        password: ScreenScraper password
        dev_id: Optional developer ID
        dev_password: Optional developer password
        system_id: Optional ScreenScraper system ID
        raise_on_outage: Raise SourceDown when no reply came or the server
            answered with an error, so a caller can tell "down" from "not found".
    
    Returns:
        Dictionary with game data or None if not found
    """
    try:
        extra = [("gameid", str(game_id))]
        if system_id:
            extra.append(("systemeid", str(system_id)))
        logger.debug(f"ScreenScraper fetching game ID: {game_id}, system ID: {system_id}")
        response = _request_with_dev_fallback(GAME_INFO_URL, username, password,
                                              dev_id, dev_password, extra)

        if response is None:
            logger.warning(f"ScreenScraper request failed for game ID: {game_id}")
            if raise_on_outage:
                raise SourceDown("ScreenScraper did not answer")
            return None

        if response.status_code == 404:
            logger.debug(f"Game not found: {game_id}")
            return None

        if response.status_code != 200:
            logger.warning(f"ScreenScraper API error: {response.status_code}")
            if raise_on_outage and response.status_code >= 500:
                raise SourceDown(f"ScreenScraper server error {response.status_code}")
            return None

        if _classify_reply(response) == REPLY_QUOTA:
            return None
        data = response.json()
        _note_account_limits(data)

        if "response" not in data or "jeu" not in data["response"]:
            return None

        return data["response"]["jeu"]

    except SourceDown:
        raise
    except Exception as e:
        logger.error(f"Error fetching game by ID: {e}")
        return None


def identify_by_file(rom_path, system_folder, serial, username, password,
                     dev_id=None, dev_password=None):
    """The raw `jeu` record for this exact file, or None (PASS-59-217).

    A reply counts only when the service says it knows the file: it answers by
    file name too, so a CRC is accepted only if it comes back. A serial is sent
    with a made-up file name, so that only the serial can match.
    """
    system_id = get_system_id(system_folder)
    if not system_id:
        return None

    def ask(**search):
        extra = [("systemeid", str(system_id)), *search.items()]
        return _jeu_from_reply(_request_with_dev_fallback(
            GAME_INFO_URL, username, password, dev_id, dev_password, extra))

    if is_arcade_set(system_folder):
        # A set is many files, so it has no one CRC; MAME's file names are its identity.
        name = os.path.basename(rom_path or '')
        record = ask(romnom=name, romtype='rom') if name else None
        found = (record or {}).get('rom') or {}
        if str(found.get('romfilename') or '').lower() == name.lower() and _is_a_game(record):
            return {**record, '_matched_file': True}
        return None
    identity = rom_identity.file_identity(rom_path)
    if identity:
        record = ask(romnom=identity['name'], romtaille=str(identity['size']),
                     crc=identity['crc'], romtype='rom')
        found = (record or {}).get('rom') or {}
        if str(found.get('romcrc') or '').upper() == identity['crc'] and _is_a_game(record):
            return {**record, '_matched_file': True}
    if serial:
        record = ask(serialnum=serial, romnom=f'{serial}.iso', romtype='rom')
        if record and _is_a_game(record):
            return {**record, '_matched_file': True}
    return None


def auth_params(username, password, dev_id, dev_password):
    """The login parameters every ScreenScraper request carries, with devid and
    devpassword first as the service requires. The one place that builds them;
    routes/scraper.py uses it too."""
    params = []
    if dev_id and dev_password:
        params.append(("devid", dev_id))
        params.append(("devpassword", dev_password))
    params.extend([("softname", SOFTWARE_NAME), ("ssid", username),
                   ("sspassword", password), ("output", "json")])
    return params


# Developer credentials the service refused are not sent again for an hour, or
# until the keys are saved (service_limits.clear_stops), PASS-59-411 PF03a#9.
_DEV_REJECTED = 'screenscraper_dev_rejected'
_DEV_REJECTED_SECONDS = 3600


def _dev_note(dev_id):
    """The remembered-refusal note for this developer id, so a refusal of an
    old id cannot hold back a new one saved meanwhile."""
    import hashlib
    return f"{_DEV_REJECTED}:{hashlib.sha256(str(dev_id).encode()).hexdigest()[:16]}"


def _usable_dev_creds(dev_id, dev_password):
    """The developer login, or none while a recent refusal is remembered."""
    if dev_id and service_limits.remembered(_dev_note(dev_id)):
        return None, None
    return dev_id, dev_password


def _stop_on_quota_words(response_lower):
    """True, after stopping the service, when a plain-text reply names the
    quota (PASS-59-247). Every reader of a reply shares this (A09b#3)."""
    if response_lower and ("quota" in response_lower or "maximum" in response_lower
                           or "api fermé" in response_lower):
        logger.warning("ScreenScraper: API quota/rate limit reached")
        service_limits.stop(service_limits.SCREENSCRAPER, _LIMIT_RECHECK_SECONDS)
        return True
    return False


# What a 200 reply from ScreenScraper turned out to be (_classify_reply).
REPLY_JSON = 'json'
REPLY_EMPTY = 'empty'
REPLY_NOT_FOUND = 'not_found'
REPLY_QUOTA = 'quota'
REPLY_DEV_LOGIN = 'dev_login'
REPLY_ERROR = 'error'
REPLY_OTHER = 'other'


def _classify_reply(response):
    """What a 200 reply is: one of the REPLY_* kinds. The single place that
    reads a reply's words, so a new phrase is added once. A reply naming the
    quota also stops the service (PASS-59-247). Used by _search_once,
    get_game_by_id and _jeu_from_reply."""
    text = (getattr(response, 'text', '') or '').strip()
    if not text:
        return REPLY_EMPTY
    if text.startswith(('{', '[')):
        return REPLY_JSON
    lower = text.lower()
    if "aucun jeu" in lower or "no game" in lower:
        return REPLY_NOT_FOUND
    if _stop_on_quota_words(lower):
        return REPLY_QUOTA
    if _names_dev_login(lower):
        return REPLY_DEV_LOGIN
    if "erreur" in lower or "error" in lower:
        return REPLY_ERROR
    return REPLY_OTHER


def _body_start(response, limit=200):
    """The first characters of a reply's body, reading no more than a chunk of
    it: an error page can be any size (A09b#10)."""
    try:
        chunk = next(iter(response.iter_content(chunk_size=limit)), b'')
        response.close()
        return chunk.decode('utf-8', 'replace')[:limit]
    except Exception:
        return str(getattr(response, 'text', '') or '')[:limit]


def _names_dev_login(text_lower):
    """True when a plain-text reply refuses the developer login, not when it
    merely mentions developers ("Erreur de login : Vérifier vos identifiants
    développeur !") (PASS-59-692)."""
    return bool(_DEV_LOGIN_WORDS.search(text_lower))


_DEV_LOGIN_WORDS = re.compile(
    r'identifiants? d[ée]veloppeur|\bdev(?:eloper)?[ _-]?(?:login|credentials?|id|password)\b')


def _bounded_text(response, limit=4096):
    """A reply's body as text, reading no more than `limit` bytes of one not
    yet read. What was read stays on the reply, so a later .text sees it
    (PASS-59-692)."""
    if getattr(response, '_content', False) is False:
        try:
            chunk = next(iter(response.iter_content(chunk_size=limit)), b'')
            response.close()
        except Exception:
            chunk = b''
        response._content = chunk
    return (response.text or '')[:limit]


def _dev_creds_rejected(response):
    """True for ScreenScraper's plain-text refusal of the developer login."""
    if response is None or response.status_code not in (200, 401, 403):
        return False
    text = _bounded_text(response).strip()
    if text.startswith(('{', '[')):
        return False
    return _names_dev_login(text.lower())


def _request_with_dev_fallback(url, username, password, dev_id, dev_password, extra):
    """One call, asked again without the developer login when the service
    refuses it, as the search does (A09b#2). A not-found is never retried."""
    dev_id, dev_password = _usable_dev_creds(dev_id, dev_password)
    response = _ss_request_with_retry(
        url, auth_params(username, password, dev_id, dev_password) + list(extra), timeout=60)
    if dev_id and dev_password and _dev_creds_rejected(response):
        logger.warning("ScreenScraper: Dev credentials rejected, retrying without them...")
        service_limits.remember(_dev_note(dev_id), _DEV_REJECTED_SECONDS)
        response = _ss_request_with_retry(
            url, auth_params(username, password, None, None) + list(extra), timeout=60)
    return response


def _jeu_from_reply(response):
    """A jeuInfos reply's game record, or None for anything else."""
    if response is None or response.status_code != 200:
        return None
    if _classify_reply(response) == REPLY_QUOTA:
        return None
    try:
        data = response.json()
    except ValueError:
        return None
    _note_account_limits(data)
    return (data.get("response") or {}).get("jeu") or None


def _is_a_game(record):
    """ScreenScraper files demos and tools under records marked as no game."""
    if str(record.get('notgame', '')).lower() == 'true':
        return False
    return not any(str(n.get('text', '')).startswith('ZZZ(notgame)') for n in record.get('noms') or [])


# How many downloads this account may run at once, as its last reply said;
# a free account's 1 until one says (PASS-59-412).
account_max_threads = 1


def _note_account_limits(data):
    """Keep to the limits a reply states for this account (PASS-59-215)."""
    global account_max_threads
    user = (data.get('response') or {}).get('ssuser') if isinstance(data, dict) else None
    if not isinstance(user, dict):
        return

    def number(field):
        try:
            return int(user.get(field))
        except (TypeError, ValueError):
            return 0

    if number('maxthreads') > 0:
        account_max_threads = number('maxthreads')
    per_minute = number('maxrequestspermin')
    if per_minute > 0:
        service_limits.set_pace(service_limits.SCREENSCRAPER, 60 / per_minute)
    for used, allowed in (('requeststoday', 'maxrequestsperday'),
                          ('requestskotoday', 'maxrequestskoperday')):
        if 0 < number(allowed) <= number(used):
            service_limits.stop(service_limits.SCREENSCRAPER, _LIMIT_RECHECK_SECONDS)


def _ss_request_with_retry(url, params, timeout=60, retries=2):
    """Take the one-at-a-time lock and a thread slot, then make the call with
    _ss_request, which does the retrying. Call this, not _ss_request: it skips
    both."""
    with _one_at_a_time, thread_slot():
        return _ss_request(url, params, timeout, retries)


def _refused_as_too_large(response):
    """A reply over the size cap, as an empty 413: the service answered, so a
    caller must not count it as down (PASS-59-704). Closing returns the pooled
    connection a streamed reply holds (PASS-59-247)."""
    response.close()
    response.status_code = 413
    response._content = b''
    return response


def _ss_request(url, params, timeout, retries):
    """One ScreenScraper request with its retries, WITHOUT the lock: go through
    _ss_request_with_retry. Retry logic covers transient failures.

    Retries on timeouts, 429 (too fast) and 5xx (server errors) with exponential
    backoff. 430 and 431 mean the day's limit is spent, so they stop the service
    instead. Returns the Response object, or None when no reply came or nothing
    was sent because the service is stopped.

    Pass 25.7 — enforce MAX_API_RESPONSE_BYTES (default 10 MB) on successful
    responses. A giant SS JSON body would OOM the worker during `.json()`
    parse; bail before Python has to allocate the decode buffer. Such a reply
    comes back as _refused_as_too_large leaves it.
    """
    import time as _time

    try:
        import config as _config
        max_bytes = getattr(_config, 'MAX_API_RESPONSE_BYTES', 10 * 1024 * 1024)
    except Exception:
        max_bytes = 10 * 1024 * 1024

    for attempt in range(retries + 1):
        if not service_limits.wait_for_turn(service_limits.SCREENSCRAPER):
            return None
        try:
            # Shared session for connection pooling (Pass 26.1); stream=True is
            # required for the response-size cap below so we can abort before
            # buffering the whole body.
            response = _http_session.get(url, params=params, timeout=timeout, stream=True)

            if response.status_code == 200:
                declared = int(response.headers.get('Content-Length', 0) or 0)
                if declared and declared > max_bytes:
                    logger.warning(
                        f"ScreenScraper response too large ({declared} > {max_bytes}) — skipping"
                    )
                    return _refused_as_too_large(response)
                # Force full body read under the cap so downstream .json()
                # gets a bounded payload. Abort as soon as we exceed max_bytes
                # rather than letting requests buffer the whole body.
                buf = bytearray()
                for chunk in response.iter_content(chunk_size=64 * 1024):
                    if not chunk:
                        continue
                    buf.extend(chunk)
                    if len(buf) > max_bytes:
                        logger.warning(
                            f"ScreenScraper response exceeded {max_bytes} bytes mid-stream — discarding"
                        )
                        return _refused_as_too_large(response)
                # Re-inject the bounded body so callers can still use .json()/.text.
                response._content = bytes(buf)
                return response
            elif response.status_code in (430, 431):
                logger.warning(f"ScreenScraper daily limit reached ({response.status_code})")
                service_limits.stop(service_limits.SCREENSCRAPER, _LIMIT_RECHECK_SECONDS)
                return response
            elif response.status_code == 429:
                service_limits.slow_down(service_limits.SCREENSCRAPER)
                if attempt < retries:
                    wait = 2 ** attempt
                    logger.warning(f"ScreenScraper rate limited ({response.status_code}), waiting {wait}s...")
                    response.close()
                    _time.sleep(wait)
                    continue
                return response
            elif response.status_code >= 500:
                # SS is notorious for 5xx errors under load — retry these
                if attempt < retries:
                    wait = 2 ** (attempt + 1)
                    logger.warning(f"ScreenScraper server error ({response.status_code}), retrying in {wait}s...")
                    response.close()
                    _time.sleep(wait)
                    continue
                logger.warning(f"ScreenScraper server error ({response.status_code}) after {retries + 1} attempts")
                return response
            else:
                return response

        except requests.exceptions.Timeout:
            if attempt < retries:
                wait = 1 * (attempt + 1)
                logger.warning(f"ScreenScraper timeout (attempt {attempt + 1}), retrying in {wait}s...")
                _time.sleep(wait)
                continue
            logger.warning(f"ScreenScraper timed out after {retries + 1} attempts")
            return None
        except requests.exceptions.ConnectionError:
            if attempt < retries:
                wait = 1 * (attempt + 1)
                logger.warning(f"ScreenScraper connection error (attempt {attempt + 1}), retrying in {wait}s...")
                _time.sleep(wait)
                continue
            return None
        except Exception as e:
            logger.error(f"ScreenScraper request error: {e}")
            return None

    return None


if __name__ == "__main__":
    # Test the module
    import sys
    
    if len(sys.argv) >= 3:
        username = sys.argv[1]
        password = sys.argv[2]
        
        print("Testing ScreenScraper credentials...")
        result = check_credentials(username, password)
        print(f"Result: {result}")
    else:
        print("Usage: python scrape_screenscraper.py <username> <password>")
