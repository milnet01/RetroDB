# =============================================================================
# ROM SCANNER
# =============================================================================
# Scans ES-DE formatted ROM directories and adds games to database
# =============================================================================

import os
import logging
import re
import sys
from datetime import datetime, timezone

# Add parent directory to path for config import
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config
import settings_manager
from services.system_catalog import SYSTEM_NAME_MAP
from scraper.base_scraper import get_scraper_conn
from services.rom_scanner import RomPathNotConfigured
from services.game_utils import find_image_file

logger = logging.getLogger(__name__)

# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def parse_systeminfo(system_path):
    """Parse ES-DE systeminfo.txt for supported extensions"""
    info_file = os.path.join(system_path, 'systeminfo.txt')
    extensions = set()
    
    if not os.path.exists(info_file):
        return extensions
    
    current_key = None
    
    try:
        with open(info_file, 'r', encoding='utf-8', errors='ignore') as f:
            for line in f:
                line = line.strip()
                
                if not line:
                    current_key = None
                    continue
                
                if line.endswith(':'):
                    current_key = line[:-1].strip().lower()
                    continue
                
                if current_key == 'supported file extensions':
                    for ext in line.split():
                        if ext.startswith('.'):
                            extensions.add(ext.lower())
    except Exception as e:
        logger.error(f"Error parsing systeminfo.txt: {e}")
    
    return extensions


_TITLE_TAG = re.compile(
    r'\((?:USA|Europe|Japan|World|En|Fr|De|Es|It|U|E|J|W'
    r'|Demo|Proto|Beta|Sample|Unl|Hack|PD|Pirate)\)'
    r'|\[!\]'
    r'|\(Rev(?![a-z])'               # (Rev A), (Rev 1) — not (Revenge)
    r'|\(v\d'                        # (v1.1) — not (vol. 2)
    r'|\[[bhaoptf](?:\d|\])')         # [b1], [h1C], [a] — not [hyper]


def clean_title(filename):
    """Convert ROM filename into a clean title"""
    name = os.path.splitext(filename)[0]
    
    # Cut at the first tag. PASS-59-616 — a tag start ("(v", "[h") counts
    # only as a whole tag, so "Game (vol. 2)" and "Space [hyper]" keep theirs.
    cut = _TITLE_TAG.search(name)
    if cut:
        name = name[:cut.start()]
    
    # Clean up remaining artifacts
    name = name.replace('_', ' ')
    name = name.replace('  ', ' ')
    
    # Normalize colon formatting: " : " -> ": " and " :" -> ":"
    name = name.replace(' : ', ': ')
    name = name.replace(' :', ':')
    
    # Convert ' - ' to ': ' for subtitle separation (common ROM naming convention)
    # Only convert if followed by uppercase letter (indicates subtitle)
    name = re.sub(r' - (?=[A-Z])', ': ', name)
    
    name = name.strip()
    
    return name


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
        return 0

    for folder in folders:
        system_path = os.path.join(rom_path, folder)
        
        if not os.path.isdir(system_path):
            continue
        
        # Skip hidden folders and special directories
        if folder.startswith('.') or folder in ['downloads', 'themes', 'roms']:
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
        
        # Get supported extensions from systeminfo.txt
        extensions = parse_systeminfo(system_path)
        
        # Special handling for PS3 - scan for .PS3 folders AND .iso files
        is_ps3 = folder.lower() == 'ps3'
        
        if not extensions and not is_ps3:
            logger.warning(f"[SKIP] No extensions found for {folder}")
            continue
        
        systems_processed += 1
        rom_count = 0
        
        # Scan for ROM files (and PS3 folders)
        try:
            # For PS3, we scan for .PS3 folders and .iso files (non-recursive)
            if is_ps3:
                # Scan top-level directory only (no recursion)
                try:
                    entries = os.listdir(system_path)
                except OSError as e:
                    logger.error(f"Cannot read PS3 directory: {e}")
                    entries = []
                
                for entry in entries:
                    entry_path = os.path.join(system_path, entry)
                    
                    # Skip hidden files
                    if entry.startswith('.'):
                        continue
                    
                    # Check for .PS3 game folders
                    if os.path.isdir(entry_path) and entry.upper().endswith('.PS3'):
                        # Check if game already exists
                        c.execute("SELECT id FROM games WHERE rom_path = ?", (entry_path,))
                        if c.fetchone():
                            continue
                        
                        # Clean up the title (remove .PS3 extension from folder name)
                        title = clean_title(entry[:-4])
                        
                        # Insert new game
                        c.execute("""
                            INSERT OR IGNORE INTO games (system_id, title, rom_path, scraped, created_at)
                            VALUES (?, ?, ?, 0, ?)
                        """, (system_id, title, entry_path, datetime.now(timezone.utc).isoformat()))
                        if c.rowcount == 0:
                            continue  # another scan added it since the check (rom_path is UNIQUE)

                        rom_count += 1
                        new_games += 1
                        logger.debug(f"Added PS3 game (folder): {title}")
                    
                    # Check for .iso files (RPCS3 now supports ISO)
                    elif os.path.isfile(entry_path) and entry.lower().endswith('.iso'):
                        # Check if game already exists
                        c.execute("SELECT id FROM games WHERE rom_path = ?", (entry_path,))
                        if c.fetchone():
                            continue
                        
                        # Clean up the title (remove .iso extension)
                        title = clean_title(entry)
                        
                        # Insert new game
                        c.execute("""
                            INSERT OR IGNORE INTO games (system_id, title, rom_path, scraped, created_at)
                            VALUES (?, ?, ?, 0, ?)
                        """, (system_id, title, entry_path, datetime.now(timezone.utc).isoformat()))
                        if c.rowcount == 0:
                            continue  # another scan added it since the check (rom_path is UNIQUE)

                        rom_count += 1
                        new_games += 1
                        logger.debug(f"Added PS3 game (ISO): {title}")
            else:
                # Regular ROM scanning for non-PS3 systems
                for file in os.listdir(system_path):
                    file_path = os.path.join(system_path, file)
                    
                    # Skip special files
                    if file.startswith('.') or file == 'systeminfo.txt':
                        continue
                    
                    # Skip directories for non-PS3 systems
                    if not os.path.isfile(file_path):
                        continue
                    
                    # Check extension
                    ext = os.path.splitext(file)[1].lower()
                    if ext not in extensions:
                        continue
                    
                    # Check if game already exists
                    c.execute("SELECT id FROM games WHERE rom_path = ?", (file_path,))
                    if c.fetchone():
                        continue
                    
                    # Clean up the title
                    title = clean_title(file)
                    
                    # Insert new game
                    c.execute("""
                        INSERT OR IGNORE INTO games (system_id, title, rom_path, scraped, created_at)
                        VALUES (?, ?, ?, 0, ?)
                    """, (system_id, title, file_path, datetime.now(timezone.utc).isoformat()))
                    if c.rowcount == 0:
                        continue  # another scan added it since the check (rom_path is UNIQUE)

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
