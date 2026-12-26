"""Files in the ROM folders that the library scan passes over, and disc files
that would stop a game starting (PASS-59-767, PASS-59-768).

Both only read the disk. Each problem is a dict: `system` (the folder),
`filename` (relative to that folder), `kind`, and `items`, whose meaning
depends on the kind and is given beside each function.
"""
import os

from scraper.scan_roms import is_folder_game
from services.disc_files import SHEETS, named_tracks, playlist_discs, sheet_tracks, tracks_in
from services.game_utils import DISC_SYSTEM_FOLDERS
from services.rom_scanner import NOT_SYSTEM_FOLDERS, lists_rom, parse_systeminfo

# Files people keep beside their games that were never games themselves.
_NOT_GAMES = frozenset((
    '.txt', '.nfo', '.diz', '.md', '.pdf', '.doc', '.htm', '.html', '.url', '.xml', '.json',
    '.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp', '.mp4', '.mp3',
    '.sav', '.srm', '.state', '.auto', '.mcr', '.mcd', '.cht', '.ips', '.bps', '.ups',
    '.md5', '.sha1', '.sfv', '.log', '.ini', '.cfg', '.db', '.bak', '.lpl', '.retrodb-tmp'))
_NOT_GAME_FOLDERS = frozenset((
    'media', 'images', 'videos', 'manuals', 'saves', 'states', 'screenshots', 'bios', 'cheats'))


def _ext(name):
    return os.path.splitext(name)[1].lower()


def system_folders(rom_root):
    """(folder, path) of each folder the library scan reads as a system."""
    return [(name, os.path.join(rom_root, name)) for name in sorted(os.listdir(rom_root), key=str.lower)
            if not name.startswith('.') and name not in NOT_SYSTEM_FOLDERS
            and os.path.isdir(os.path.join(rom_root, name))]


def _entries(folder):
    """(file names, sub-folder names) of a folder, hidden ones left out."""
    files, folders = [], []
    try:
        with os.scandir(folder) as found:
            for entry in found:
                if not entry.name.startswith('.'):
                    (folders if entry.is_dir() else files).append(entry.name)
    except OSError:
        pass  # a folder that cannot be read has nothing to report
    return sorted(files), sorted(folders)


def _files_under(folder):
    return [os.path.join(where, name) for where, _dirs, names in os.walk(folder)
            for name in names if not name.startswith('.')]


def _in_use(system_path, files):
    """Real paths the playlists and disc sheets at the top of a system folder
    name: parts of a game the scan does see."""
    used = tracks_in(system_path)
    for name in files:
        if _ext(name) == '.m3u':
            used.update(os.path.realpath(disc) for disc in playlist_discs(os.path.join(system_path, name)))
    return used


def skipped_files(rom_root):
    """What the library scan passes over, by kind:

    - `wrong-type`: the system does not list this file type. `accepted` holds
      the types it lists; `items` the other system folders that list this one.
    - `subfolder`: a folder of files of a listed type, which the scan does not
      open. `items` holds their names.
    - `no-list`: a folder with files but no list of types, so nothing in it is
      read. `items` is empty.
    """
    folders = system_folders(rom_root)
    listed = {}
    for folder, path in folders:
        try:
            listed[folder] = parse_systeminfo(path)
        except OSError:
            listed[folder] = set()
    problems = []
    for folder, path in folders:
        files, subfolders = _entries(path)
        is_ps3 = folder.lower() == 'ps3'
        accepted = {'.iso'} if is_ps3 else listed[folder]  # as scan_roms reads PS3
        if not accepted:
            if any(_ext(f) not in _NOT_GAMES for f in files):
                problems.append({'system': folder, 'filename': '', 'kind': 'no-list', 'items': []})
            continue
        used = _in_use(path, files)
        for name in files:
            ext = _ext(name)
            full = os.path.join(path, name)
            readable = ext in accepted if is_ps3 else lists_rom(full, accepted)
            if readable or ext in _NOT_GAMES or os.path.realpath(full) in used:
                continue
            problems.append({
                'system': folder, 'filename': name, 'kind': 'wrong-type', 'accepted': sorted(accepted - {'.'}),
                'items': [f for f, types in listed.items() if ext and f != folder and ext in types]})
        for name in subfolders:
            if name.lower() in _NOT_GAME_FOLDERS or (is_ps3 and is_folder_game(name)):
                continue
            inside = [f for f in _files_under(os.path.join(path, name))
                      if _ext(f) in accepted and _ext(f) not in _NOT_GAMES]
            if inside and not any(os.path.realpath(f) in used for f in inside):
                problems.append({'system': folder, 'filename': name + '/', 'kind': 'subfolder',
                                 'items': sorted(os.path.basename(f) for f in inside)})
    return problems


def _missing_tracks(sheet):
    """Track names a sheet holds that are not a file inside its folder."""
    present = {os.path.basename(t) for t in sheet_tracks(sheet) if os.path.isfile(t)}
    return [name for name in named_tracks(sheet) if os.path.basename(name) not in present]


def broken_discs(rom_root):
    """Disc files that would stop a game starting, by kind:

    - `missing-track`: a .cue or .gdi naming files that are not there.
    - `missing-disc`: a .m3u naming discs that are not there.
    - `no-sheet`: a .bin on a disc system that no .cue or .gdi names.
    - `empty-folder`: a game folder with nothing in it.

    `items` holds the missing names for the first two.
    """
    problems = []

    def add(system, path, name, kind, items=()):
        problems.append({'system': system, 'filename': os.path.relpath(name, path).replace(os.sep, '/'),
                         'kind': kind, 'items': list(items)})

    for system, path in system_folders(rom_root):
        _files, subfolders = _entries(path)
        for folder in [path] + [os.path.join(path, d) for d in subfolders if not is_folder_game(d)]:
            files, inner = _entries(folder)
            if folder != path and not files and not inner:
                add(system, path, folder, 'empty-folder')
                continue
            tracks = tracks_in(folder) | (tracks_in(path) if folder != path else set())
            for name in files:
                full = os.path.join(folder, name)
                ext = _ext(name)
                if ext in SHEETS:
                    missing = _missing_tracks(full)
                    if missing:
                        add(system, path, full, 'missing-track', missing)
                elif ext == '.m3u':
                    missing = [os.path.basename(d) for d in playlist_discs(full) if not os.path.exists(d)]
                    if missing:
                        add(system, path, full, 'missing-disc', missing)
                elif ext == '.bin' and system.lower() in DISC_SYSTEM_FOLDERS \
                        and os.path.realpath(full) not in tracks:
                    add(system, path, full, 'no-sheet')
    return problems
