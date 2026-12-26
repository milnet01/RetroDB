# =============================================================================
# RETRODB - ROM scanning helpers
# =============================================================================
# The scanner itself is scraper/scan_roms.py. This holds what other code
# shares with it: the unset-path error, the systeminfo.txt reader and the
# ROM-type check.
# =============================================================================

import logging
import os

from services.disc_files import playlist_reads_as


logger = logging.getLogger(__name__)


class RomPathNotConfigured(RuntimeError):
    """Raised when the scanner runs without a usable ROM folder. The HTTP
    layer turns it into a 4xx with a message saying how to fix it, instead
    of a scan that reports 0 games.

    The folder comes from settings_manager.get_effective_path at call time;
    config.ROM_PATH is only the empty default and never changes."""


# Folders under the ROM root the library scan never reads as a system.
NOT_SYSTEM_FOLDERS = ('downloads', 'themes', 'roms')

# Files people keep beside their games that were never games themselves.
NOT_GAMES = frozenset((
    '.txt', '.nfo', '.diz', '.md', '.pdf', '.doc', '.htm', '.html', '.url', '.xml', '.json',
    '.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp', '.mp4', '.mp3',
    '.sav', '.srm', '.state', '.auto', '.mcr', '.mcd', '.cht', '.ips', '.bps', '.ups',
    '.md5', '.sha1', '.sfv', '.log', '.ini', '.cfg', '.db', '.bak', '.lpl', '.retrodb-tmp'))


def parse_systeminfo(system_path):
    """Parse ES-DE systeminfo.txt for supported file extensions."""
    info_file = os.path.join(system_path, 'systeminfo.txt')
    extensions = set()

    if not os.path.exists(info_file):
        return extensions

    current_key = None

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

    return extensions


def accepted_types(folder, system_path):
    """The file types the scan reads in a system folder; a PS3 folder's
    `.iso` files whatever its list says, as scan_roms reads it."""
    return {'.iso'} if folder.lower() == 'ps3' else parse_systeminfo(system_path)


def lists_rom(path, extensions):
    """Whether a system that lists `extensions` has the file `path` as a ROM:
    by its type, or as a playlist of files of its types (PASS-59-847)."""
    ext = os.path.splitext(path)[1].lower()
    return ext in extensions or (ext == '.m3u' and playlist_reads_as(path, extensions))


def rom_type_problem(rom_path, rom_root, extensions_by_folder=None):
    """Why `rom_path` is not a ROM type its system lists, or None if it is.

    The system folder is the first folder under `rom_root`, as the scanners
    walk it; its systeminfo.txt holds the allowed extensions (a PS3 folder
    also admits `.iso` and `.ps3`, as its scan does). A missing or
    empty list is a problem too, since the scan admits nothing there
    (PASS-59-95). `rom_path` may be a name not yet on disk, for a rename.
    `extensions_by_folder`, a dict, keeps each folder's list for a caller
    checking many ROMs at once (PASS-59-376).
    """
    try:
        rel = os.path.relpath(os.path.realpath(os.path.dirname(rom_path)),
                              os.path.realpath(rom_root))
    except ValueError:
        rel = os.pardir
    folder = rel.split(os.sep)[0]
    if folder in ('', os.curdir, os.pardir):
        return f"{rom_path} is not inside a system folder under {rom_root}"
    system_path = os.path.join(rom_root, folder)
    if extensions_by_folder is None:
        extensions = parse_systeminfo(system_path)
    else:
        if system_path not in extensions_by_folder:
            extensions_by_folder[system_path] = parse_systeminfo(system_path)
        extensions = extensions_by_folder[system_path]
    if folder.lower() == 'ps3':
        # PASS-59-616 — the scan admits a PS3 .iso or .PS3 folder whatever
        # systeminfo.txt says (scraper/scan_roms.py), so this check does too.
        extensions = set(extensions or ()) | {'.iso', '.ps3'}
    if not extensions:
        return ("no file types are listed for this system: "
                f"{os.path.join(system_path, 'systeminfo.txt')} is missing or empty")
    ext = os.path.splitext(rom_path)[1].lower()
    if not lists_rom(rom_path, extensions):
        return (f"'{ext or '(none)'}' is not a ROM type for this system "
                f"(allowed: {' '.join(sorted(extensions))})")
    return None
