"""How much disk space each system's files take, and what converting discs to
CHD could save (PASS-59-769). Only reads the disk."""
import os
import shutil

from scraper.rom_tools import CHD_SOURCE_SUFFIXES, CHD_UNREADABLE_SYSTEMS, chd_system_of
from services.disc_files import sheet_tracks
from services.rom_folder_check import system_folders

# File types that already hold their data compressed.
_COMPRESSED = frozenset((
    '.zip', '.7z', '.rar', '.gz', '.xz', '.zst', '.chd', '.cso', '.zso', '.rvz', '.wia', '.gcz',
    '.wbfs', '.pbp', '.nsz', '.xcz', '.wua'))
# The share of a disc a CHD saves on a system that has no CHD yet: the low end
# of the 30-70% the CHD Converter page gives.
_TYPICAL_SAVING = 0.3
_CHD_SAMPLE = 20
_CHD_MAGIC = b'MComprHD'


def _chd_unpacked_size(path):
    """The unpacked size a version 5 CHD's header states, or 0."""
    try:
        with open(path, 'rb') as f:
            header = f.read(40)
    except OSError:
        return 0
    if len(header) < 40 or header[:8] != _CHD_MAGIC or int.from_bytes(header[12:16], 'big') != 5:
        return 0
    return int.from_bytes(header[32:40], 'big')


def _walk_sizes(folder):
    """{path: bytes} of every file under a folder, hidden ones left out."""
    sizes = {}
    for where, dirs, names in os.walk(folder):
        dirs[:] = [d for d in dirs if not d.startswith('.')]
        for name in names:
            path = os.path.join(where, name)
            if not name.startswith('.') and name != 'systeminfo.txt':
                try:
                    sizes[path] = os.path.getsize(path)
                except OSError:
                    continue  # a broken link takes no space
    return sizes


def _convertible_bytes(sizes):
    """Bytes of the discs the CHD Converter would offer: an .iso, or a .cue or
    .gdi with its tracks, with no .chd beside it."""
    tracks = {os.path.realpath(t) for path in sizes if path.lower().endswith(('.cue', '.gdi'))
              for t in sheet_tracks(path)}
    by_real_path = {os.path.realpath(p): n for p, n in sizes.items()}
    counted = {}
    for path in sizes:
        stem, ext = os.path.splitext(path)
        real = os.path.realpath(path)
        if (ext.lower() not in CHD_SOURCE_SUFFIXES or os.path.exists(stem + '.chd')
                or (ext.lower() == '.iso' and real in tracks)):
            continue
        for part in [real] + [os.path.realpath(t) for t in sheet_tracks(path)]:
            counted[part] = by_real_path.get(part, 0)  # once, however many sheets name it
    return sum(counted.values())


def _chd_saving(sizes):
    """The share this system's own CHDs saved, from a sample of them: opening
    every one takes most of a minute on a hard disk."""
    chds = sorted(p for p in sizes if p.lower().endswith('.chd'))
    packed = unpacked = 0
    for path in chds[::max(1, len(chds) // _CHD_SAMPLE)][:_CHD_SAMPLE]:
        size = _chd_unpacked_size(path)
        if size:
            packed, unpacked = packed + sizes[path], unpacked + size
    return max(0, 1 - packed / unpacked) if unpacked else _TYPICAL_SAVING


def storage_report(rom_root):
    """{'systems': [...], 'drives': [...]}. Each system has `system`, `files`,
    `bytes`, `compressed` (bytes in files already compressed) and `saving`
    (bytes a CHD conversion could save, an estimate). Each drive the system
    folders are on has `free` and `total` bytes."""
    systems, drives = [], {}
    for folder, path in system_folders(rom_root):
        sizes = _walk_sizes(path)
        try:
            device = os.stat(path).st_dev
            if device not in drives:
                usage = shutil.disk_usage(path)
                drives[device] = {'free': usage.free, 'total': usage.total}
        except OSError:
            continue  # the drive went away during the scan
        if not sizes:
            continue
        reads_chd = chd_system_of(os.path.join(path, 'x'), rom_root) not in CHD_UNREADABLE_SYSTEMS
        convertible = _convertible_bytes(sizes) if reads_chd else 0
        systems.append({
            'system': folder, 'files': len(sizes), 'bytes': sum(sizes.values()),
            'compressed': sum(n for p, n in sizes.items()
                              if os.path.splitext(p)[1].lower() in _COMPRESSED),
            'saving': round(convertible * _chd_saving(sizes)) if convertible else 0})
    return {'systems': systems, 'drives': list(drives.values())}
