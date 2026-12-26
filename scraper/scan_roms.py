# =============================================================================
# ROM SCANNER
# =============================================================================
# Scans ES-DE formatted ROM directories and adds games to database
# =============================================================================

import os
import logging
import sys
from datetime import datetime, timezone

# Add parent directory to path for config import
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config
import settings_manager
from services.system_catalog import SYSTEM_NAME_MAP
from scraper.base_scraper import get_scraper_conn
from services.rom_scanner import NOT_SYSTEM_FOLDERS, RomPathNotConfigured, parse_systeminfo
from services.game_utils import derive_title_from_filename, find_image_file, get_system_type

logger = logging.getLogger(__name__)

# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def is_folder_game(name):
    """Whether a folder of this name is one whole game, so the files inside it
    are never ROMs of their own."""
    return name.upper().endswith('.PS3')


def _rom_entries(system_path, is_ps3, extensions):
    """(path, file name) of each ROM in one system folder, in directory order.

    PS3 keeps .PS3 game folders and .iso files, whatever systeminfo.txt
    lists; every other system keeps the regular files whose extension it
    lists. Hidden entries and systeminfo.txt itself are never ROMs. A listing
    error reaches the caller, which records the system as failed.
    """
    names = os.listdir(system_path)

    for name in names:
        path = os.path.join(system_path, name)
        if name.startswith('.') or name == 'systeminfo.txt':
            continue
        if is_ps3:
            wanted = ((os.path.isdir(path) and is_folder_game(name))
                      or (os.path.isfile(path) and name.lower().endswith('.iso')))
        else:
            wanted = (os.path.isfile(path)
                      and os.path.splitext(name)[1].lower() in extensions)
        if wanted:
            yield path, name


def _add_game(c, system_id, path, name, is_computer=False):
    """Insert one ROM that is not in the library yet; True when it was added.

    The title comes from the file name through derive_title_from_filename,
    the one title rule (PASS-59-106); a computer system also drops the year
    and publisher tags, as Reset Title does. The INSERT OR IGNORE and the rowcount
    check cover another scan adding the same rom_path since the SELECT
    (rom_path is UNIQUE).
    """
    c.execute("SELECT id FROM games WHERE rom_path = ?", (path,))
    if c.fetchone():
        return False
    title = derive_title_from_filename(name, is_computer)
    c.execute("""
        INSERT OR IGNORE INTO games (system_id, title, rom_path, scraped, created_at)
        VALUES (?, ?, ?, 0, ?)
    """, (system_id, title, path, datetime.now(timezone.utc).isoformat()))
    if c.rowcount == 0:
        return False
    logger.debug(f"Added game: {title}")
    return True


# =============================================================================
# MAIN SCANNER
# =============================================================================

def scan_roms(failed=None):
    """Scan ROM directories and add games to database.

    PASS-59-405 — a system folder that fails part-way is logged and the
    scan goes on; pass a list as `failed` to get a {'folder', 'error'}
    entry for each, so the caller can say which systems are incomplete.

    Resolves rom_path at call time via settings_manager — config.ROM_PATH
    is the hardcoded `""` default and is never mutated at runtime (v3.6.5).
    Raises RomPathNotConfigured when rom_path is empty/missing so the HTTP
    layer can surface a remediation message instead of a silent 0-result.
    """
    rom_path = settings_manager.get_effective_path('rom_path', config.ROM_PATH)

    logger.info("=" * 60)
    logger.info("Starting ROM scan")
    logger.info(f"ROM Path: {rom_path}")
    logger.info("=" * 60)

    if not rom_path or not rom_path.strip():
        raise RomPathNotConfigured(
            "ROM path not configured. Go to Settings → Paths to set it."
        )

    if not os.path.isdir(rom_path):
        # PASS-59-616 — a missing folder is an error, not a scan that found
        # nothing (an unplugged drive looks like an empty library otherwise).
        logger.error(f"ROM path does not exist: {rom_path}")
        raise RomPathNotConfigured(
            f"ROM folder not found: {rom_path}. Check the drive is connected, "
            "or set the folder in Settings → Paths.")
    
    conn = get_scraper_conn()
    c = conn.cursor()

    new_games = 0
    systems_processed = 0
    
    # Sort system folders alphabetically
    try:
        folders = sorted(os.listdir(rom_path), key=str.lower)
    except Exception as e:
        logger.error(f"Error listing ROM directory: {e}")
        conn.close()
        raise RomPathNotConfigured(
            f"ROM folder could not be read: {rom_path}. Check the drive is "
            "connected and may be read.") from e

    for folder in folders:
        system_path = os.path.join(rom_path, folder)
        
        if not os.path.isdir(system_path):
            continue
        
        # Skip hidden folders and these three names: a system folder called
        # "downloads", "themes" or "roms" is never scanned.
        if folder.startswith('.') or folder in NOT_SYSTEM_FOLDERS:
            continue
        
        # Get system name from mapping or generate from folder name
        system_name = SYSTEM_NAME_MAP.get(folder, folder.replace('_', ' ').title())
        
        # System logo in static/images/systems/, any supported extension: a
        # PNG-only check set the logo of every SVG-only system (genesis, ...)
        # to NULL on each scan.
        system_logo, _ = find_image_file(
            os.path.join(config.STATIC_PATH, 'images', 'systems'), folder)
        
        # Insert or update system
        c.execute("INSERT OR IGNORE INTO systems (name, folder, logo) VALUES (?, ?, ?)", 
                  (system_name, folder, system_logo))
        c.execute("SELECT id FROM systems WHERE folder = ?", (folder,))
        result = c.fetchone()
        
        if not result:
            logger.warning(f"Could not get system ID for: {folder}")
            continue
        
        system_id = result[0]
        
        # Update system name and logo (a logo already set is kept when none
        # is found on disk)
        c.execute("UPDATE systems SET name = ?, logo = COALESCE(?, logo) WHERE folder = ?", 
                  (system_name, system_logo, folder))
        # Saved per console, never held across the whole walk: a play session
        # or an edit made during a long scan would wait, then fail with
        # "database is locked" (PASS-59-406). A scan that stops keeps the
        # consoles it finished; the next one adds the rest.
        conn.commit()
        
        # Get supported extensions from systeminfo.txt. The shared reader raises
        # on an unreadable file; this system is skipped, the scan goes on.
        try:
            extensions = parse_systeminfo(system_path)
        except OSError as e:
            logger.error(f"Error parsing systeminfo.txt: {e}")
            extensions = set()
            # PS3 needs no extension list, so it is still scanned.
            if failed is not None and folder.lower() != 'ps3':
                failed.append({'folder': folder, 'error': str(e)})
        
        # Special handling for PS3 - scan for .PS3 folders AND .iso files
        is_ps3 = folder.lower() == 'ps3'
        
        if not extensions and not is_ps3:
            logger.warning(f"[SKIP] No extensions found for {folder}")
            continue
        
        systems_processed += 1
        rom_count = 0
        
        # Scan for ROM files (and PS3 folders)
        try:
            is_computer = get_system_type(folder) == 'computer'
            # Listed in full first: the first insert locks the database until
            # the commit, and checking a slow drive's files takes a while.
            entries = list(_rom_entries(system_path, is_ps3, extensions))
            for path, name in entries:
                if _add_game(c, system_id, path, name, is_computer):
                    rom_count += 1
                    new_games += 1
        except Exception as e:
            logger.error(f"Error scanning {folder}: {e}")
            if failed is not None:
                failed.append({'folder': folder, 'error': str(e)})
            conn.commit()
            continue

        conn.commit()
        if rom_count > 0:
            logger.info(f"[OK] {system_name}: {rom_count} new ROMs")
    
    conn.commit()
    conn.close()

    # PASS-59-181 — a console the scan added gets its shipped museum page.
    from services.museum_seed import apply_museum_seed_at
    apply_museum_seed_at(config.DB_PATH)
    
    logger.info("=" * 60)
    logger.info("ROM scan complete")
    logger.info(f"Systems processed: {systems_processed}")
    logger.info(f"New games added: {new_games}")
    logger.info("=" * 60)
    
    return new_games


# =============================================================================
# COMMAND LINE INTERFACE
# =============================================================================

if __name__ == '__main__':
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s'
    )
    
    new_games = scan_roms()
    print(f"\nScan complete. Added {new_games} new games.")
