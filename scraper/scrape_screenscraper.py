"""
ScreenScraper.fr API Scraper for RetroDB
https://www.screenscraper.fr/

ScreenScraper is one of the most comprehensive retro gaming databases.
It provides game metadata, box art, screenshots, manuals, videos, and more.

API Documentation: https://www.screenscraper.fr/webapi2.php
"""

import requests
import logging
import hashlib
import re
import os
import threading

from services import rom_identity
from services.game_utils import is_arcade_set

from . import service_limits
from .base_scraper import SourceDown, http_get, _http_session
from .ss_regions import by_region
from scraper.title_normalizer import retry_without_accents

logger = logging.getLogger(__name__)

# ScreenScraper does not say when its day ends, so a spent limit is asked about
# again after this long: one call an hour, against a run's thousands.
_LIMIT_RECHECK_SECONDS = 3600
_one_at_a_time = threading.Lock()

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

# Language priority
LANGUAGE_PRIORITY = ["en", "us", "wor", "eu", "uk"]


def get_system_id(system_folder):
    """Convert ES-DE/RetroDB system folder name to ScreenScraper system ID"""
    folder_lower = system_folder.lower()
    return SYSTEM_ID_MAP.get(folder_lower)


def calculate_checksums(file_path):
    """Calculate CRC32, MD5, and SHA1 checksums for a file"""
    checksums = {"crc": None, "md5": None, "sha1": None}
    
    if not os.path.exists(file_path) or not os.path.isfile(file_path):
        return checksums
    
    # Skip large files (> 100MB) to avoid memory issues
    file_size = os.path.getsize(file_path)
    if file_size > 100 * 1024 * 1024:
        logger.debug(f"Skipping checksum for large file: {file_path}")
        return checksums
    
    try:
        import zlib
        
        md5_hash = hashlib.md5(usedforsecurity=False)
        sha1_hash = hashlib.sha1(usedforsecurity=False)
        crc32_value = 0
        
        with open(file_path, 'rb') as f:
            for chunk in iter(lambda: f.read(8192), b''):
                md5_hash.update(chunk)
                sha1_hash.update(chunk)
                crc32_value = zlib.crc32(chunk, crc32_value)
        
        checksums["crc"] = format(crc32_value & 0xFFFFFFFF, '08X')
        checksums["md5"] = md5_hash.hexdigest()
        checksums["sha1"] = sha1_hash.hexdigest()
        
    except Exception as e:
        logger.error(f"Error calculating checksums: {e}")
    
    return checksums


def check_credentials(username, password, dev_id=None, dev_password=None):
    """Test if ScreenScraper credentials are valid"""
    try:
        # Build params with correct order: devid/devpassword MUST come before ssid/sspassword
        params = []
        if dev_id and dev_password:
            params.append(("devid", dev_id))
            params.append(("devpassword", dev_password))
        params.extend([
            ("softname", SOFTWARE_NAME),
            ("ssid", username),
            ("sspassword", password),
            ("output", "json")
        ])
        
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
        use_dev, current_dev_id, current_dev_pass = use_dev_creds
        
        # Skip second attempt if we didn't have dev credentials to begin with
        if attempt == 1 and not dev_id:
            break
            
        try:
            # Build params with correct order: devid/devpassword MUST come before ssid/sspassword
            params = []
            if use_dev and current_dev_id and current_dev_pass:
                params.append(("devid", current_dev_id))
                params.append(("devpassword", current_dev_pass))
            params.extend([
                ("softname", SOFTWARE_NAME),
                ("ssid", username),
                ("sspassword", password),
                ("output", "json"),
                ("recherche", sanitized_title),
                ("systemeid", str(system_id)),
            ])
            
            logger.debug(f"ScreenScraper API URL: {GAME_SEARCH_URL}")
            response = _ss_request_with_retry(GAME_SEARCH_URL, params, timeout=60)

            if response is None:
                if service_limits.stopped(service_limits.SCREENSCRAPER):
                    return None  # a stop: nothing sent
                # No reply: raised so the breaker counts it (PASS-59-694).
                raise SourceDown("ScreenScraper did not answer")
            if response.status_code >= 500:
                raise SourceDown(f"ScreenScraper server error {response.status_code}")

            logger.info(f"ScreenScraper response status: {response.status_code}")
            
            if response.status_code == 200:
                # Check for empty response (common "not found" response)
                if not response.text or not response.text.strip():
                    logger.info("ScreenScraper: Empty response (game not found)")
                    return None
                
                # Check if response looks like JSON before parsing
                response_text = response.text.strip()
                if not response_text.startswith('{') and not response_text.startswith('['):
                    # Plain text response - likely an error or "not found" message
                    response_lower = response_text.lower()
                    if "aucun jeu" in response_lower or "no game" in response_lower:
                        logger.info("ScreenScraper: No game found")
                        return None
                    elif _stop_on_quota_words(response_lower):
                        return None
                    elif _names_dev_login(response_lower):
                        # Dev credentials rejected - retry without them
                        if attempt == 0 and dev_id:
                            logger.warning("ScreenScraper: Dev credentials rejected, retrying without them...")
                            service_limits.remember(_dev_note(dev_id), _DEV_REJECTED_SECONDS)
                            continue  # Try again without dev credentials
                        else:
                            logger.warning(f"ScreenScraper: Credentials error: {response_text[:100]}")
                            return None
                    elif "erreur" in response_lower or "error" in response_lower:
                        logger.info(f"ScreenScraper: API message: {response_text[:100]}")
                        return None
                    else:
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


def get_game_info(rom_path, system_folder, username, password, dev_id=None, dev_password=None,
                  use_checksums=True, own_region=None):
    """
    Get game information from ScreenScraper
    
    Args:
        rom_path: Path to the ROM file
        system_folder: ES-DE system folder name
        username: ScreenScraper username
        password: ScreenScraper password
        dev_id: Optional developer ID
        dev_password: Optional developer password
        use_checksums: Whether to calculate and use file checksums
    
    Returns:
        Dictionary with game data or None if not found
    """
    system_id = get_system_id(system_folder)
    if not system_id:
        logger.warning(f"Unknown system for ScreenScraper: {system_folder}")
        return None
    
    # Get ROM filename and size
    rom_name = os.path.basename(rom_path)
    rom_size = 0
    
    if os.path.exists(rom_path):
        if os.path.isfile(rom_path):
            rom_size = os.path.getsize(rom_path)
        elif os.path.isdir(rom_path):
            # For PS3 games (folder-based), use folder name
            rom_name = os.path.basename(rom_path.rstrip('/\\'))
    
    # Calculate checksums upfront (if needed) - only once
    checksums = {"crc": None, "md5": None, "sha1": None}
    if use_checksums and os.path.isfile(rom_path):
        checksums = calculate_checksums(rom_path)
    
    dev_id, dev_password = _usable_dev_creds(dev_id, dev_password)
    # Try with dev credentials first, then without if they fail
    for attempt, use_dev_creds in enumerate([(True, dev_id, dev_password), (False, None, None)]):
        use_dev, current_dev_id, current_dev_pass = use_dev_creds
        
        # Skip second attempt if we didn't have dev credentials to begin with
        if attempt == 1 and not dev_id:
            break
        
        try:
            # Build params with correct order: devid/devpassword MUST come before ssid/sspassword
            params = []
            if use_dev and current_dev_id and current_dev_pass:
                params.append(("devid", current_dev_id))
                params.append(("devpassword", current_dev_pass))
            params.extend([
                ("softname", SOFTWARE_NAME),
                ("ssid", username),
                ("sspassword", password),
                ("output", "json"),
                ("systemeid", str(system_id)),
                ("romnom", rom_name),
                ("romtype", "rom"),
            ])

            if rom_size > 0:
                params.append(("romtaille", str(rom_size)))

            # Add checksums for better matching
            if checksums["crc"]:
                params.append(("crc", checksums["crc"]))
            if checksums["md5"]:
                params.append(("md5", checksums["md5"]))
            if checksums["sha1"]:
                params.append(("sha1", checksums["sha1"]))
            
            logger.debug(f"ScreenScraper request for: {rom_name}")
            response = _ss_request_with_retry(GAME_INFO_URL, params, timeout=60)

            if response is None:
                return {"error": "timeout", "message": "Request failed after retries"}

            if response.status_code == 404:
                logger.debug(f"Game not found: {rom_name}")
                return None
            
            if response.status_code == 430:
                logger.warning("ScreenScraper: Daily request limit reached")
                return {"error": "rate_limit", "message": "Daily request limit reached"}
            
            if response.status_code == 423:
                logger.warning("ScreenScraper: API closed for non-contributors")
                return {"error": "api_closed", "message": "API closed - try again later or contribute to ScreenScraper"}
            
            if response.status_code == 200:
                # Check for plain text error response (dev credentials issue)
                response_text = response.text.strip()
                if response_text and not response_text.startswith('{'):
                    response_lower = response_text.lower()
                    # The search's rule (PASS-59-247): a reply in words
                    # naming a quota stops the service.
                    if _stop_on_quota_words(response_lower):
                        return None
                    if _names_dev_login(response_lower):
                        if attempt == 0 and dev_id:
                            logger.warning("ScreenScraper: Dev credentials rejected, retrying without them...")
                            service_limits.remember(_dev_note(dev_id), _DEV_REJECTED_SECONDS)
                            continue  # Try again without dev credentials
                        else:
                            logger.warning(f"ScreenScraper: Credentials error: {response_text[:100]}")
                            return None
                
                try:
                    data = response.json()
                except Exception:
                    logger.warning("ScreenScraper: Invalid JSON response")
                    return None
                # The pace and daily stop this account's reply states.
                _note_account_limits(data)
                
                if "response" not in data or "jeu" not in data["response"]:
                    return None
                
                if attempt == 1:
                    logger.info("ScreenScraper: Success without dev credentials")
                return parse_game_data(data["response"]["jeu"], own_region)
            
            if response.status_code != 200:
                logger.warning(f"ScreenScraper API error: {response.status_code}")
                return None

        except Exception as e:
            logger.error(f"ScreenScraper error: {e}")
            return None

    return None


def parse_game_data(jeu, own_region=None):
    """Parse ScreenScraper JSON response into RetroDB format"""
    result = {
        "source": "ScreenScraper",
        "id": jeu.get("id"),
        "screenscraper_id": jeu.get("id"),
    }
    
    # Get title (prefer English/region name)
    names = (jeu.get("noms") or [])
    result["title"] = next((n["text"] for n in by_region(names, own_region) if n.get("text")), "")
    
    # Get description/synopsis
    synopsis_list = (jeu.get("synopsis") or [])
    # Wrong-language text would stop an English source filling the field.
    result["description"] = get_localized_text(synopsis_list, "text", lang_key="langue", any_language=False)
    
    # Get release date
    dates = (jeu.get("dates") or [])
    ordered_dates = by_region(dates, own_region)
    if ordered_dates:
        result["release_date"] = ordered_dates[0].get("text", "")
    result["dates"] = dates
    
    # Get developer
    # The `{}` / `""` defaults do NOT fire when the key is present with an
    # explicit JSON null, which ScreenScraper sends for unset fields — so
    # this was None.get / None.lower, aborting parse_game_data and losing
    # the ENTIRE record over one null field (Pass 59.28).
    developer = jeu.get("developpeur") or {}
    result["developer"] = developer.get("text", "")
    
    # Get publisher
    publisher = jeu.get("editeur") or {}
    result["publisher"] = publisher.get("text", "")
    
    # Get genres
    genres = (jeu.get("genres") or [])
    genre_names = []
    for genre in genres:
        names = (genre.get("noms") or [])
        genre_name = get_localized_text(names, "text", lang_key="langue")
        if genre_name:
            genre_names.append(genre_name)
    result["genres"] = ", ".join(genre_names)

    # Get franchise/series (familles)
    familles = (jeu.get("familles") or [])
    franchise_names = []
    for famille in familles:
        names = (famille.get("noms") or [])
        franchise_name = get_localized_text(names, "text", lang_key="langue")
        if franchise_name:
            franchise_names.append(franchise_name)
    result["franchise"] = ", ".join(dict.fromkeys(franchise_names))

    # Get game modes
    modes_list = (jeu.get("modes") or [])
    mode_names = []
    for mode in modes_list:
        names = (mode.get("noms") or [])
        mode_name = get_localized_text(names, "text", lang_key="langue")
        if mode_name:
            mode_names.append(mode_name)
    result["modes"] = ", ".join(mode_names) if mode_names else ""

    # Get player count
    joueurs = jeu.get("joueurs") or {}
    result["players"] = joueurs.get("text", "")
    
    # Get community rating (note) - ScreenScraper uses 0-20 scale, convert to 0-100
    note = (jeu.get("note") or {}).get("text", "")
    if note:
        try:
            note_value = float(note)
            # Convert 0-20 scale to 0-100
            result["user_score"] = round(note_value * 5, 1)
        except (ValueError, TypeError):
            result["user_score"] = None
    else:
        result["user_score"] = None
    
    # Get classification/age ratings - capture BOTH ESRB and PEGI separately
    classifications = (jeu.get("classifications") or [])
    result["esrb_rating"] = None
    result["pegi_rating"] = None
    
    for classification in classifications:
        rating_type = (classification.get("type") or "").upper()
        rating_text = classification.get("text", "")
        
        if rating_type == "PEGI" and rating_text:
            result["pegi_rating"] = f"PEGI {rating_text}"
        elif rating_type == "ESRB" and rating_text:
            # Normalize ESRB rating text
            esrb_text = rating_text.upper().strip()
            if esrb_text in ['E', 'EVERYONE']:
                result["esrb_rating"] = 'E'
            elif esrb_text in ['E10', 'E10+', 'EVERYONE 10+']:
                result["esrb_rating"] = 'E10+'
            elif esrb_text in ['T', 'TEEN']:
                result["esrb_rating"] = 'T'
            elif esrb_text in ['M', 'MATURE', 'MATURE 17+']:
                result["esrb_rating"] = 'M'
            elif esrb_text in ['AO', 'ADULTS ONLY', 'ADULTS ONLY 18+']:
                result["esrb_rating"] = 'AO'
            elif esrb_text in ['RP', 'RATING PENDING']:
                result["esrb_rating"] = 'RP'
            elif esrb_text in ['EC', 'EARLY CHILDHOOD']:
                result["esrb_rating"] = 'EC'
            else:
                result["esrb_rating"] = esrb_text
    
    # Get media URLs
    medias = (jeu.get("medias") or [])
    result["media"] = parse_media(medias, own_region)
    
    # The matched file is `rom`; `roms` lists every file known for the game.
    rom = jeu.get("rom") or {}
    if rom:
        result["rom_info"] = {
            "romfilename": rom.get("romfilename", ""),
            "romregions": rom.get("romregions", ""),
        }
    
    return result


def parse_media(medias, own_region=None):
    """Parse media list and select best options by region"""
    result = {}
    
    media_type_map = {
        "box-2D": "boxart_front",
        "box-2D-back": "boxart_back",
        "box-3D": "boxart_3d",
        "screenshot": "screenshot",
        "ss": "screenshot",
        "sstitle": "titlescreen",  # Title screen
        "screenmarquee": "marquee",
        "wheel": "wheel",
        "wheel-hd": "wheel_hd",
        "fanart": "fanart",
        "video": "video",
        "video-normalized": "video",
        "manuel": "manual",
        "maps": "map",
    }
    
    # Group media by type
    media_by_type = {}
    for media in medias:
        media_type = media.get("type", "")
        if media_type not in media_by_type:
            media_by_type[media_type] = []
        media_by_type[media_type].append(media)
    
    # Select best media for each type based on region
    for ss_type, retrodb_type in media_type_map.items():
        if ss_type in media_by_type:
            media_list = media_by_type[ss_type]
            selected = select_best_media(media_list, own_region)
            if selected:
                result[retrodb_type] = selected.get("url", "")
    
    return result


def select_best_media(media_list, own_region=None):
    """The media entry nearest the game's region, or None."""
    ordered = by_region(media_list, own_region)
    return ordered[0] if ordered else None


def get_localized_text(items, text_key="text", lang_key=None, region_key=None, any_language=True):
    """Get text from a list of localized items, preferring English. With
    any_language false, text in no wanted language gives ""."""
    if not items:
        return ""
    
    # Try language-based selection
    if lang_key:
        for lang in LANGUAGE_PRIORITY:
            for item in items:
                if (item.get(lang_key) or "").lower() == lang:
                    return item.get(text_key, "")
    
    # Try region-based selection
    if region_key:
        for item in by_region(items):
            return item.get(text_key, "")
    
    # Fall back to first item
    if any_language and items:
        return items[0].get(text_key, "")
    
    return ""


def scrape(game_title, system_folder, rom_path=None, settings=None):
    """
    Main entry point for ScreenScraper scraping
    
    Args:
        game_title: Title of the game
        system_folder: ES-DE system folder name
        rom_path: Optional path to ROM file (for checksum matching)
        settings: Dictionary with scraper settings including credentials
    
    Returns:
        Dictionary with scraped data or None
    """
    if not settings:
        logger.error("ScreenScraper requires credentials in settings")
        return None
    
    username = settings.get("screenscraper_username")
    password = settings.get("screenscraper_password")
    dev_id = settings.get("screenscraper_devid")
    dev_password = settings.get("screenscraper_devpassword")
    
    if not username or not password:
        logger.error("ScreenScraper username and password required")
        return None
    
    # If we have a ROM path, try to get game info by file matching first
    if rom_path and os.path.exists(rom_path):
        result = get_game_info(
            rom_path, 
            system_folder, 
            username, 
            password,
            dev_id,
            dev_password
        )
        if result and "error" not in result:
            return result
    
    # Fall back to title search
    games = search_game(game_title, system_folder, username, password, dev_id, dev_password)
    if games and len(games) > 0:
        # Get full info for first match
        first_match = games[0]
        # Return basic info from search
        return {
            "source": "ScreenScraper",
            "screenscraper_id": first_match.get("id"),
            "title": get_localized_text((first_match.get("noms") or []), "text", region_key="region"),
        }
    
    return None


def get_game_by_id(game_id, username, password, dev_id=None, dev_password=None, system_id=None):
    """
    Get game information by ScreenScraper game ID
    
    Args:
        game_id: ScreenScraper game ID
        username: ScreenScraper username
        password: ScreenScraper password
        dev_id: Optional developer ID
        dev_password: Optional developer password
        system_id: Optional ScreenScraper system ID
    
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
            return None

        if response.status_code == 404:
            logger.debug(f"Game not found: {game_id}")
            return None

        if response.status_code != 200:
            logger.warning(f"ScreenScraper API error: {response.status_code}")
            return None

        if _stop_on_quota_words(_plain_text_reply(response)):
            return None
        data = response.json()
        _note_account_limits(data)

        if "response" not in data or "jeu" not in data["response"]:
            return None

        return data["response"]["jeu"]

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


def _auth_params(username, password, dev_id, dev_password):
    """Credentials, with devid and devpassword first as the service requires."""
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


def _plain_text_reply(response):
    """The lower-cased body of a 200 reply that is not JSON, else ''."""
    text = (getattr(response, 'text', '') or '').strip()
    if not text or text.startswith(('{', '[')):
        return ''
    return text.lower()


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
        url, _auth_params(username, password, dev_id, dev_password) + list(extra), timeout=60)
    if dev_id and dev_password and _dev_creds_rejected(response):
        logger.warning("ScreenScraper: Dev credentials rejected, retrying without them...")
        service_limits.remember(_dev_note(dev_id), _DEV_REJECTED_SECONDS)
        response = _ss_request_with_retry(
            url, _auth_params(username, password, None, None) + list(extra), timeout=60)
    return response


def _jeu_from_reply(response):
    """A jeuInfos reply's game record, or None for anything else."""
    if response is None or response.status_code != 200:
        return None
    if _stop_on_quota_words(_plain_text_reply(response)):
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
    """One ScreenScraper call at a time: a free account's maxthreads is 1."""
    with _one_at_a_time:
        return _ss_request(url, params, timeout, retries)


def _ss_request(url, params, timeout, retries):
    """Make a ScreenScraper API request with retry logic for transient failures.

    Retries on timeouts, 429 (too fast) and 5xx (server errors) with exponential
    backoff. 430 and 431 mean the day's limit is spent, so they stop the service
    instead. Returns the Response object, or None with nothing sent if stopped.

    Pass 25.7 — enforce MAX_API_RESPONSE_BYTES (default 10 MB) on successful
    responses. A giant SS JSON body would OOM the worker during `.json()`
    parse; bail before Python has to allocate the decode buffer.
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
                    # A streamed reply holds its pooled connection until
                    # closed (PASS-59-247).
                    response.close()
                    return None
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
                        response.close()
                        return None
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
