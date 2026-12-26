"""
ROM Tools engine: archive scanning, cleaning and M3U creation, plus the
per-file CHD conversion helper. The routes in routes/tools.py run the CHD
verify and duplicate-finder work themselves.
"""

import filecmp
import os
import shutil
import subprocess
import threading
import time
import re
import fnmatch
import tempfile
from pathlib import Path
from datetime import datetime
from typing import Any
from dataclasses import dataclass, field, asdict
import logging
import posixpath
import uuid

from services.atomic_io import flush_to_disk
from services.child_env import host_env
from services.rom_recycle import BIN_NAME
from services.rom_scanner import NOT_GAMES
from services.disc_files import (
    SHEETS, disc_order, repoint_playlists, sheet_tracks, sheets_naming, track_names, write_new_playlist,
)

logger = logging.getLogger(__name__)

# The most an archive may unpack to, however its header lies about sizes
# (PASS-59-364). Disc images run to several GB; a bomb runs to terabytes.
MAX_EXTRACT_BYTES = 64 * 1024 ** 3
_FREE_SPACE_RESERVE = 1024 ** 3


def _(message, **values):
    """gettext for the errors a user sees. Flask is imported here, so this
    module loads without it; outside an app the English text comes back."""
    from flask_babel import gettext
    return gettext(message, **values)


def _missing_program(program):
    """What a user is told when a program an archive needs is not installed."""
    return _("%(program)s is not installed or not on PATH. Install it, then try again.",
             program=program)


def _folder_bytes(folder):
    """(bytes, disk use) of the files under `folder`. An unpacker may give a file
    its full size before filling it, so only disk use shows progress; its unit
    is the system's, for comparing with an earlier reading only."""
    total = on_disk = 0
    for root, _dirs, names in os.walk(folder):
        for name in names:
            try:
                info = os.lstat(os.path.join(root, name))
            except OSError:
                continue
            total += info.st_size
            on_disk += getattr(info, 'st_blocks', info.st_size)  # none on Windows
    return total, on_disk


def _extract_command(ext, path, folder):
    """What unpacks an archive of type `ext` into `folder`, or None. With an
    empty password, so a protected one fails at once instead of waiting."""
    return {
        ".zip": ["unzip", "-o", "-P", "", str(path), "-d", str(folder)],
        ".7z": ["7z", "x", f"-o{folder}", "-y", "-p", str(path)],
        ".rar": ["unrar", "x", "-o+", "-p-", str(path), str(folder) + "/"],
    }.get(ext)


def _tool_succeeded(cmd, returncode):
    """True when an unpacker finished its work. unzip and 7z exit 1 for a
    warning after doing all of it."""
    return returncode == 0 or (returncode == 1 and cmd[0] in ('unzip', '7z'))


def _is_locked(cmd, result):
    """True when an archive's test failed for want of its password: the archive
    may be sound, so it is not called damaged. unzip exits 82 and unrar 11;
    7z says so in its message."""
    return ((cmd[0], result.returncode) in (('unzip', 82), ('unrar', 11))
            or (cmd[0] == '7z' and b'Wrong password' in (result.stdout or b'') + (result.stderr or b'')))


def _read_small_output(cmd, limit, timeout=60):
    """What `cmd` prints, or None when it fails, runs too long or prints more
    than `limit` bytes. No more than that is ever held in memory."""
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            env=host_env())
    timer = threading.Timer(timeout, proc.kill)
    timer.start()
    try:
        data = proc.stdout.read(limit + 1)
        if len(data) > limit or proc.wait(timeout=timeout) != 0:
            return None
        return data
    finally:
        timer.cancel()
        if proc.poll() is None:
            proc.kill()
        proc.stdout.close()
        proc.wait()


def _reserve_name(folder, stem, ext):
    """A new empty file in `folder` named after `stem`, with `_1`, `_2` and so
    on when the name is taken. Creating it claims the name, so two runs never
    pick the same one."""
    path = folder / f"{stem}{ext}"
    counter = 1
    while True:
        try:
            open(path, 'x', encoding='utf-8').close()
            return path
        except FileExistsError:
            path = folder / f"{stem}_{counter}{ext}"
            counter += 1


def _unzip(path, folder, max_bytes):
    """Unpack a .zip without the unzip program, which Windows does not have.
    Returns (returncode, stderr) as unzip would. zipfile keeps every name
    inside `folder` and reads no more of a member than its stated size."""
    import zipfile
    import zlib
    try:
        with zipfile.ZipFile(path) as zf:
            if sum(member.file_size for member in zf.infolist()) > max_bytes:
                return -9, _('the archive unpacks to more than the limit of %(size)s',
                             size=format_size(max_bytes))
            zf.extractall(folder)
    except (zipfile.BadZipFile, zlib.error, EOFError, OSError) as e:
        return 3, str(e)
    except (RuntimeError, NotImplementedError) as e:  # a password, or a packing it cannot read
        return 82, str(e)
    return 0, ''


def _run_extract(cmd, folder, max_bytes=None, timeout=300):
    """Run an extraction command, stopping it when it writes too much.

    Returns an object with returncode, stdout and stderr, like subprocess.run.
    The command is killed (with its children) when `folder` grows past
    `max_bytes` (default: MAX_EXTRACT_BYTES, and never more than the free space
    less 1 GB) or when it writes nothing for `timeout` seconds, so a big archive
    on a slow drive may take as long as it needs. The check reads what is on disk,
    so an archive whose header lies about its sizes is still stopped. A
    command that is not installed gives returncode 127 and says so in stderr,
    but for unzip, whose work _unzip does.
    """
    import signal
    import types
    if max_bytes is None:
        max_bytes = MAX_EXTRACT_BYTES
        try:
            max_bytes = min(max_bytes, max(0, shutil.disk_usage(folder).free - _FREE_SPACE_RESERVE))
        except OSError:
            pass
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                encoding='utf-8', errors='replace', start_new_session=True, env=host_env())
    except FileNotFoundError:
        code, reason = (_unzip(cmd[4], folder, max_bytes) if cmd[0] == 'unzip'
                        else (127, _missing_program(cmd[0])))
        return types.SimpleNamespace(returncode=code, stdout='', stderr=reason)
    collected = []
    reader = threading.Thread(target=lambda: collected.append(proc.communicate()), daemon=True)
    reader.start()
    deadline = time.monotonic() + timeout
    written = 0
    reason = None
    while reader.is_alive():
        reader.join(0.2)
        if not reader.is_alive():
            break
        size, on_disk = _folder_bytes(folder)
        if on_disk > written:
            written = on_disk
            deadline = time.monotonic() + timeout
        if size > max_bytes:
            reason = _('the archive unpacks to more than the limit of %(size)s',
                       size=format_size(max_bytes))
        elif time.monotonic() > deadline:
            reason = _('nothing was unpacked for %(seconds)s seconds', seconds=timeout)
        if reason:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except (AttributeError, OSError):  # Windows has neither name
                proc.kill()
            reader.join(10)
            break
    out, err = collected[0] if collected else ('', '')
    if reason:
        return types.SimpleNamespace(returncode=-9, stdout=out or '', stderr=reason)
    return types.SimpleNamespace(returncode=proc.returncode, stdout=out or '', stderr=err or '')


# PASS-59-763 — the one home of which systems' discs CHD suits. A folder under
# the ROM root names the system (the ids of services/system_catalog.py).
# PS2 and PSP images are DVD-sized: chdman needs createdvd for their .iso.
CHD_DVD_SYSTEMS = frozenset({'ps2', 'psp'})
# Systems whose emulators cannot read a CHD (Dolphin, Cemu, xemu, Xenia,
# RPCS3, shadPS4 and the like): converting, then deleting the source, would
# lose the game, so these discs are not offered.
CHD_UNREADABLE_SYSTEMS = frozenset({
    'gc', 'wii', 'wiiu', 'xbox', 'xbox360', 'xboxone', 'xboxseriesx',
    'ps3', 'ps4', 'ps5'})
# Source types chdman 0.289 createcd/createdvd reads. It does not read .mds
# (it never finishes on one), so a .mds is reported, not converted.
CHD_SOURCE_SUFFIXES = ('.iso', '.cue', '.gdi')
CHD_SCAN_SUFFIXES = CHD_SOURCE_SUFFIXES + ('.mds',)


def _canonical_system_id(folder: str) -> str:
    """The catalog id for a folder name, through the platform names the
    library scan uses ('GameCube' and 'Wii U' folders -> 'gc' and 'wiiu').
    A folder that is already an id, or that no table knows, comes back as is."""
    from services.game_utils import PLATFORM_NAME_MAP
    from services.system_catalog import SYSTEM_NAME_MAP
    if folder in SYSTEM_NAME_MAP:
        return folder
    platform = PLATFORM_NAME_MAP.get(folder)
    for system_id in SYSTEM_NAME_MAP:
        if platform and PLATFORM_NAME_MAP.get(system_id) == platform:
            return system_id
    return folder


def chd_system_of(path: str, rom_root: str) -> str:
    """The system a disc image belongs to: the catalog id of the first folder
    under the ROM root. '' when the file sits in the root or outside it."""
    try:
        rel = os.path.relpath(os.path.realpath(path), os.path.realpath(rom_root))
    except ValueError:
        return ''
    parts = rel.split(os.sep)
    if len(parts) > 1 and parts[0] != '..':
        return _canonical_system_id(parts[0].lower())
    return ''


def chd_skip_reason(path: str, system: str) -> str | None:
    """Why a disc image is not converted: 'no_chd_support' (its emulator
    cannot read CHD), 'mds_unsupported' (chdman cannot read .mds),
    'sheet_track' (a .cue or .gdi names it, so it is part of that disc), or
    None."""
    if system in CHD_UNREADABLE_SYSTEMS:
        return 'no_chd_support'
    if os.path.splitext(path)[1].lower() == '.mds':
        return 'mds_unsupported'
    if _is_sheet_track(path):
        return 'sheet_track'
    return None


def _is_sheet_track(path: str) -> bool:
    """Whether a .cue or .gdi in the file's folder names it. A sheet is never
    counted as a track, even when a malformed one names it."""
    return (os.path.splitext(path)[1].lower() not in SHEETS
            and bool(sheets_naming(path)))


def chd_command(path: str, system: str) -> list[str]:
    """The chdman command and its options for a source: createdvd for a DVD
    system's .iso, createcd for everything else. A PSP image takes 2048-byte
    hunks, as PPSSPP's docs give the command."""
    if system in CHD_DVD_SYSTEMS and os.path.splitext(path)[1].lower() == '.iso':
        return ['createdvd', '-hs', '2048'] if system == 'psp' else ['createdvd']
    return ['createcd']


def _disc_size(src: Path) -> int:
    """Bytes of a disc: the file, plus every track file a .cue or .gdi names
    (each counted once, the sheet itself never twice)."""
    try:
        total = src.stat().st_size
    except OSError:
        return 0
    seen = {os.path.realpath(src)}
    for track in sheet_tracks(str(src)):
        real = os.path.realpath(track)
        if real in seen or not os.path.isfile(real):
            continue
        seen.add(real)
        total += os.path.getsize(real)
    return total


def _failure_reason(text: str, src: Path, limit: int = 200) -> str:
    """The last line of a tool's message, trimmed, with the source's folder
    removed so only the file's own name shows."""
    lines = [ln.strip() for ln in (text or '').splitlines() if ln.strip()]
    line = lines[-1] if lines else ''
    line = line.replace(str(src.parent) + os.sep, '').replace(str(src.parent), '')
    return line[:limit]


def chd_verify_failure(proc, src: Path) -> str | None:
    """None when `chdman verify` passed, else its reason ('' when it gave none).
    chdman 0.289 exits 0 on a wrong checksum, so its message is read too."""
    text = proc.stderr or ''
    if proc.returncode == 0 and 'SHA1 in header' not in text:
        return None
    lines = [ln for ln in text.replace('\r', '\n').splitlines()
             if ln.strip() and not ln.startswith('Fatal error occurred')]
    wrong_sum = [ln for ln in lines if 'SHA1 in header' in ln]
    return _failure_reason((wrong_sum or lines or [''])[-1], src)


# A conversion's .part file is written for at most an hour and verified for ten
# minutes, so one this old belongs to no running conversion.
_STALE_PART_SECONDS = 86400


def _remove_stale_parts(dst: Path) -> None:
    """Remove the part files a killed conversion of `dst` left behind."""
    own = re.compile(re.escape(dst.name) + r'\.[0-9a-f]{12}\.part')
    try:
        for entry in os.scandir(dst.parent):
            if (own.fullmatch(entry.name)
                    and time.time() - entry.stat().st_mtime > _STALE_PART_SECONDS):
                os.unlink(entry.path)
    except OSError as e:
        logger.warning(f"Old part files of {dst.name} not removed: {e}")


def convert_one_to_chd(
    src_path: str,
    chdman_path: str,
    *,
    system: str = '',
    do_verify: bool = True,
    delete_original: bool = False,
    skip_existing: bool = True,
    discard=None,
    convert_timeout: int = 3600,
    verify_timeout: int = 600,
) -> dict[str, Any]:
    """Convert a single disc image to CHD atomically.

    Pure per-file helper used by ``routes/tools.py:api_chd_converter_convert``.
    No task-state bookkeeping; the caller owns logs, progress, and registry
    updates. `discard(paths)` takes the converted source away (default: it
    is deleted at once).

    Pass 40.11 atomic-write contract: chdman writes to a sibling
    ``.chd.part`` tempfile, optional ``chdman verify`` runs against the
    tempfile, and only a successful verify promotes via ``os.replace``.
    On any failure or exception the tempfile is unlinked so a SIGKILL
    mid-conversion can never leave a corrupt ``.chd`` that
    ``skip_existing`` would treat as good on the next pass.

    Returns a result dict shaped:
        {
            'source':          str — input path,
            'destination':     str — output .chd path,
            'original_size':   int,
            'compressed_size': int (0 if not success),
            'status':          'success' | 'failed' | 'skipped',
            'error':           str (empty on skipped. On success it is empty
                               too, except "original kept: ..." or
                               "original-delete failed: ..." when
                               delete_original did not delete; the .chd is
                               good either way),
        }
    """
    src = Path(src_path)
    dst = src.with_suffix(".chd")
    # PASS-59-379 — a name of this run's own, so two runs on one disc never
    # write into one file. chdman refuses an output that exists, so the
    # name is not created ahead (mkstemp would).
    tmp = dst.with_name(f"{dst.name}.{uuid.uuid4().hex[:12]}.part")
    legacy_tmp = dst.with_suffix(".chd.part")

    result: dict[str, Any] = {
        "source": str(src),
        "destination": str(dst),
        "original_size": _disc_size(src),
        "compressed_size": 0,
        "status": "pending",
        "error": "",
    }

    skip_reason = chd_skip_reason(src_path, system)
    if skip_reason:
        result["status"] = "skipped"
        result["skip_reason"] = skip_reason
        return result
    if dst.exists() and skip_existing:
        result["status"] = "skipped"
        return result
    # PASS-59-370 — a .chd source would be its own output, and deleting the
    # "original" would then delete the new CHD.
    if src.suffix.lower() == ".chd":
        result["status"] = "failed"
        result["error"] = "Already a CHD"
        return result

    try:
        # Pass 40.11 — clean the fixed-name tempfile a run before
        # PASS-59-379 may have left behind.
        if legacy_tmp.exists():
            try:
                legacy_tmp.unlink()
            except OSError:
                pass

        _remove_stale_parts(dst)

        cmd = [chdman_path, *chd_command(src_path, system), "-i", str(src), "-o", str(tmp)]
        proc = subprocess.run(cmd, capture_output=True, encoding='utf-8', errors='replace', timeout=convert_timeout, env=host_env())

        if proc.returncode != 0 or not tmp.exists():
            result["status"] = "failed"
            result["error"] = _failure_reason(proc.stderr, src) or "Unknown error"
            return result

        if do_verify:
            verify = subprocess.run(
                [chdman_path, "verify", "-i", str(tmp)],
                capture_output=True, encoding='utf-8', errors='replace', timeout=verify_timeout, env=host_env(),
            )
            reason = chd_verify_failure(verify, src)
            if reason is not None:
                result["status"] = "failed"
                result["verify_failed"] = True  # PASS-59-616: callers read this, not the text
                result["error"] = reason or "Verify failed"
                return result

        # PASS-59-836 — on disk before it takes the name, so a power cut
        # cannot leave an empty .chd where the source used to be.
        flush_to_disk(str(tmp))
        os.replace(str(tmp), str(dst))
        result["status"] = "success"
        result["compressed_size"] = dst.stat().st_size

        # Delete original only after the verified .chd is in place.
        # PASS-59-119 — an unverified .chd never costs the source.
        if delete_original and not do_verify:
            result["error"] = "original kept: conversion was not verified"
            result["original_kept"] = True
        elif delete_original:
            try:
                flush_to_disk(str(dst.parent))  # the rename itself
                _delete_converted_source(src, dst, discard)
            except OSError as e:
                # Conversion succeeded; surface the delete failure but
                # don't flip status — the .chd is good.
                result["error"] = f"original-delete failed: {_failure_reason(str(e), src)}"
        return result

    except subprocess.TimeoutExpired:
        result["status"] = "failed"
        result["error"] = "Conversion timed out"
        return result
    except Exception as e:
        result["status"] = "failed"
        result["error"] = _failure_reason(str(e), src) or "Unknown error"
        return result
    finally:
        if result["status"] != "success" and tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


_NOT_TRACKS = ('.cue', '.gdi', '.m3u', '.chd')


def _remove_all(paths):
    for path in paths:
        os.remove(path)


def _same_name(a, b):
    """Whether two paths are one name in one folder, links not followed."""
    return (os.path.basename(a) == os.path.basename(b)
            and os.path.realpath(os.path.dirname(a)) == os.path.realpath(os.path.dirname(b)))


def _delete_converted_source(src: Path, chd: Path, discard=None) -> None:
    """PASS-59-237 — a .cue or .gdi is the whole disc with its tracks, so
    they go too, except a track another sheet in the folder still names.
    A playlist that listed the source lists the .chd instead. A sheet that
    names a sheet, a playlist or a CHD as a track is malformed: that file
    stays (PASS-59-370). A source that is itself a track of a sheet is never
    deleted (PASS-59-840)."""
    if _is_sheet_track(str(src)):
        raise OSError(f"{src.name} is a track of a .cue or .gdi file")
    tracks = sheet_tracks(str(src))
    going = [str(src)]
    for track in tracks:
        if (os.path.splitext(track)[1].lower() not in _NOT_TRACKS and os.path.isfile(track)
                and all(_same_name(sheet, str(src)) for sheet in sheets_naming(track))):
            going.append(track)
    for path in going:
        repoint_playlists(path, str(chd))
    (discard or _remove_all)(going)


# PASS-59-119 — the Temporary Path default before it became empty.
_OLD_DEFAULT_TEMP_PATH = os.path.join(tempfile.gettempdir(), 'retrodb_romtools')


# "Disk 1", "_Disk 2", "Disc 1 of 3", "Side A", "Tape 2" in a ROM file name.
_DISK_MARKER = re.compile(
    r'(?i)[\s_-]*(?<![a-z])(?:disk|disc|side|tape)[\s_-]*(?:\d+|[a-z])\b(?:\s*of\s*\d+)?')


def _first_release(rom_files: list[str]) -> tuple[list[str], list[str]]:
    """PASS-59-138 — split an archive's disks by release and keep the first.

    The release is the name up to the disk number's closing bracket, minus
    the number, so "Game [Bonzai_Disk 1]" and "Game [X-Ray_Disk 1]" are two
    releases while "Game (Disc 2) (Juice)" is one game's subtitled disk.
    Returns (kept, skipped). Every file is kept unless each file has a disk
    number and each release has two or more disks: otherwise the names
    cannot say which disks belong together."""
    releases: dict[str, list[str]] = {}
    for name in rom_files:
        marks = list(_DISK_MARKER.finditer(name))  # "Tape 1 - Side 2" has two
        if not marks:
            return rom_files, []
        key = (name[:marks[0].start()]
               + re.match(r'[^\])]*', name[marks[-1].end():]).group())
        releases.setdefault(key.lower(), []).append(name)
    if len(releases) < 2 or min(len(v) for v in releases.values()) < 2:
        return rom_files, []
    first = releases[min(releases)]
    return first, [f for f in rom_files if f not in first]


def _safe_under_root(path: Path, root_resolved: Path) -> bool:
    """Pass 41.14.C — guard rglob() against symlinks escaping ROM root.

    `Path.rglob()` follows symlinks on Python 3.12 (default behavior
    changed in 3.13). A symlink to `/` placed inside ROM_PATH would let
    rom_tools' archive/CHD scanners enumerate the entire filesystem.
    Resolve the candidate and confirm it sits under the resolved root
    before processing.
    """
    try:
        return path.resolve().is_relative_to(root_resolved)
    except (OSError, ValueError):
        return False


def _zip_member_name(info) -> str:
    """A zip member's name. Without the zip's UTF-8 flag zipfile reads the
    bytes as cp437; a name that is valid UTF-8 is read as UTF-8, so it matches
    what `zip` and `unzip` write."""
    if not info.flag_bits & 0x800:
        try:
            return info.filename.encode('cp437').decode('utf-8')
        except UnicodeError:
            pass
    return info.filename


def _parse_7z_listing(text: str, archive_path: Path) -> list[dict[str, Any]]:
    """The files in `7z l -slt` output."""
    archive_name = archive_path.name
    entries, current = [], None
    for line in text.splitlines():
        line = line.strip()
        key, sep, value = line.partition(" = ")
        if line.startswith("Path = "):
            current = None
            # The first block is the archive itself.
            if value and value != str(archive_path) and not value.endswith(archive_name):
                current = {"name": value, "size": 0}
                entries.append(current)
        elif current is None or not sep:
            continue
        elif key in ("Size", "Packed Size"):
            if value.isdigit():
                current["size" if key == "Size" else "compressed"] = int(value)
        elif (key == "Folder" and value == "+") or (key == "Attributes" and value.startswith("D")):
            current["folder"] = True
    return [e for e in entries if not e.pop("folder", False)]


def _parse_rar_listing(text: str) -> list[dict[str, Any]]:
    """The files in `unrar lt` output."""
    entries, current = [], None
    for line in text.splitlines():
        key, sep, value = line.strip().partition(": ")
        if not sep:
            continue
        if key == "Name":
            current = {"name": value, "size": 0}
            entries.append(current)
        elif current is None:
            continue
        elif key in ("Size", "Packed size"):
            if value.isdigit():
                current["size" if key == "Size" else "compressed"] = int(value)
        elif key == "Type" and value in ("Directory", "Service"):  # Service: RAR's own record
            current["skip"] = True
    return [e for e in entries if not e.pop("skip", False)]


# =============================================================================
# CONFIGURATION
# =============================================================================

def find_files_by_suffix(root, suffixes, recursive=True) -> list[Path]:
    """Files under `root` whose names end in one of `suffixes` (any case),
    sorted, in one walk of the tree (PASS-59-380: it walked once per
    suffix). No glob pattern is built from `root`, so a folder named like
    "[Redump]" is read literally (PASS-59-405). A match that resolves
    outside `root` through a symlink is dropped."""
    root = Path(root)
    root_resolved = root.resolve()
    wanted = tuple({s.lower() for s in suffixes})
    found = root.rglob('*') if recursive else root.glob('*')
    return sorted(p for p in found
                  if p.name.lower().endswith(wanted) and BIN_NAME not in p.parts
                  and _safe_under_root(p, root_resolved) and p.is_file())


# The biggest .cue or .gdi read to learn its tracks; a real one is a few KB.
_SHEET_MAX_BYTES = 1024 * 1024


def _drop_sheet_tracks(names: list[str], read_text) -> list[str]:
    """PASS-59-379 — `names` less every track a .cue or .gdi among them
    names: the sheet stands for its whole disc, so a playlist lists the
    sheet and a multi-file count counts one disc. `read_text(name)` returns
    a sheet's text, or None when it cannot be read (its tracks then stay).
    Names are archive paths with / or \\; the match ignores case. A .mdf
    with its .mds beside it is that disc's data, so it goes too."""
    def key(name):
        return posixpath.normpath(name.replace('\\', '/')).lower()
    named = set()
    for name in names:
        ext = os.path.splitext(name)[1].lower()
        if ext not in SHEETS:
            continue
        text = read_text(name)
        if text is None:
            continue
        folder = posixpath.dirname(name.replace('\\', '/'))
        named.update(key(posixpath.join(folder, t.replace('\\', '/')))
                     for t in track_names(text, ext))
    named.update(key(os.path.splitext(n)[0] + '.mdf') for n in names
                 if n.lower().endswith('.mds'))
    return [n for n in names
            if os.path.splitext(n)[1].lower() in SHEETS or key(n) not in named]


# The unwanted-file list a new user gets and a scan given no patterns uses.
# An extension stands for every file that ends in it. No name patterns such as
# "release.*": they could take a game's own file.
DEFAULT_UNWANTED_PATTERNS = (
    ".txt", ".nfo", ".diz", ".url", ".html", ".htm",
    ".sfv", ".png", ".jpg", ".jpeg", ".gif", ".scr",
)

# The file types an emulator loads from an archive: more than one of them
# makes an archive "multi-file", and they are what an M3U lists.
ARCHIVE_ROM_EXTENSIONS = (
    '.bin', '.iso', '.cue', '.gdi', '.chd', '.cso', '.mds', '.mdf',
    '.nes', '.sfc', '.smc', '.gb', '.gbc', '.gba',
    '.n64', '.z64', '.v64', '.nds', '.3ds', '.cia',
    '.md', '.gen', '.smd', '.32x', '.gg', '.sms',
    '.pce', '.tg16', '.cdi', '.d64', '.t64', '.tap',
    '.prg', '.crt', '.tzx', '.z80', '.sna', '.dsk', '.adf',
)


def _is_rom_member(name: str) -> bool:
    """True when an archive member's name ends in an ARCHIVE_ROM_EXTENSIONS
    type and is no `._` file, which macOS adds beside each real one."""
    base = name.replace('\\', '/').rsplit('/', 1)[-1]
    return name.lower().endswith(ARCHIVE_ROM_EXTENSIONS) and not base.startswith('._')


# The hidden folder unpack_game works in, beside the archive.
_UNPACK_PREFIX = ".retrodb-unpack-"


def _is_side_file(name: str, extensions) -> bool:
    """A readme, picture or save beside a game, or a macOS `._` file. A type
    the system lists is a game first: `.md` is also a Mega Drive ROM."""
    base = name.replace('\\', '/').rsplit('/', 1)[-1]
    ext = os.path.splitext(base)[1].lower()
    return base.startswith('.') or (ext in NOT_GAMES and ext not in extensions)


@dataclass
class ROMToolsConfig:
    """Configuration for ROM Tools"""
    # Paths
    # Only temp_path is read in this module. The other fields are saved settings that
    # routes/tools.py reads from the settings file, so changing a default
    # here does not change what runs.
    roms_path: str = ""
    temp_path: str = ""  # Empty means RetroDB's own data folder (PASS-59-119)
    
    # Archive Scanner settings
    recursive_scan: bool = True
    unwanted_patterns: list[str] = field(default_factory=lambda: list(DEFAULT_UNWANTED_PATTERNS))
    
    # CHD settings
    chdman_path: str = "chdman"  # Assumes in PATH
    chd_verify_after_convert: bool = True
    chd_delete_originals: bool = False
    chd_skip_existing: bool = True
    
    # Duplicate Finder settings
    duplicate_method: str = "hash"  # hash, name, both
    ignore_region_tags: bool = True
    include_archives: bool = False
    
    def to_dict(self) -> dict:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: dict) -> 'ROMToolsConfig':
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


# =============================================================================
# TASK STATUS TRACKING
# =============================================================================

@dataclass
class TaskStatus:
    """Status tracking for running tasks"""
    task_id: str
    task_type: str  # scan, convert, verify, duplicates
    status: str = "pending"  # pending, running, paused, completed, error, cancelled
    progress: int = 0
    total: int = 0
    current_file: str = ""
    start_time: float = 0
    end_time: float = 0
    results: dict[str, Any] = field(default_factory=dict)
    logs: list[str] = field(default_factory=list)
    error: str = ""
    started_by: int | None = None  # user id; that user or an admin may pause or cancel
    
    def to_dict(self) -> dict:
        result = {
            'task_id': self.task_id,
            'task_type': self.task_type,
            'status': self.status,
            'progress': self.progress,
            'total': self.total,
            'current_file': self.current_file,
            'percent': round((self.progress / self.total * 100) if self.total > 0 else 0, 1),
            'elapsed': round(time.time() - self.start_time, 1) if self.start_time else 0,
            'results': self.results,
            'logs': self.logs[-50:],  # Last 50 log entries
            'error': self.error
        }
        # Include issues for archive scanner
        if 'issues' in self.results:
            result['issues'] = self.results['issues']
        return result


# Global task storage
_tasks: dict[str, TaskStatus] = {}
_task_lock = threading.Lock()


def get_task(task_id: str) -> TaskStatus | None:
    with _task_lock:
        return _tasks.get(task_id)


_TASK_RETENTION_SECONDS = 1800  # as routes/tools.py's registry


def create_task(task_type: str, started_by: int | None = None) -> TaskStatus:
    """PASS-59-119 — a full UUID, as routes/tools.py's registry uses; and
    finished tasks older than the retention window are dropped here, the one
    point every new task passes through."""
    import uuid
    task_id = str(uuid.uuid4())
    task = TaskStatus(task_id=task_id, task_type=task_type, started_by=started_by)
    cutoff = time.time() - _TASK_RETENTION_SECONDS
    with _task_lock:
        for old_id in [tid for tid, t in _tasks.items()
                       if t.status in ("completed", "error", "cancelled")
                       and t.end_time and t.end_time < cutoff]:
            del _tasks[old_id]
        _tasks[task_id] = task
    return task


def update_task(task: TaskStatus):
    with _task_lock:
        _tasks[task.task_id] = task


def cancel_task(task_id: str) -> bool:
    task = get_task(task_id)
    if task and task.status in ("running", "paused"):
        task.status = "cancelled"
        update_task(task)
        return True
    return False


# =============================================================================
# ARCHIVE SCANNER
# =============================================================================

class ArchiveScanner:
    """Scans directories for ROM archives and can extract/process them"""
    
    # The archive types handled here, each with the command that tests it.
    # Listing, extracting and deleting spell their commands out where they run.
    ARCHIVE_TEST_COMMANDS = {
        # Each with an empty password, so a protected archive fails at once
        # instead of waiting at a prompt until the time limit.
        ".zip": ["unzip", "-tqq", "-P", ""],
        ".7z": ["7z", "t", "-p"],
        ".rar": ["unrar", "t", "-p-"],
    }
    # RAR has no command to delete a member.
    DELETABLE_TYPES = (".zip", ".7z")

    UNWANTED_PATTERNS = DEFAULT_UNWANTED_PATTERNS
    
    def __init__(self, config: ROMToolsConfig):
        self.config = config
        self.task: TaskStatus | None = None
        # The patterns of the running scan; None means UNWANTED_PATTERNS.
        self._custom_unwanted_patterns: list[str] | None = None
        # One reason for each archive the running scan could not test.
        self._unchecked: list[str] = []
    
    def _staging_folder(self) -> str:
        """Where Create M3U moves original archives: under the saved
        Temporary Path (Pass 59.49), else RetroDB's data folder.

        PASS-59-119 — never the system temp dir by default: it can be cleared
        at boot, and a moved archive has no other copy. The old default
        (`<tmp>/retrodb_romtools`) is still in saved configs; it counts as
        unset."""
        base = self.config.temp_path
        if not base or base == _OLD_DEFAULT_TEMP_PATH:
            import config
            base = os.path.join(config.BASE_DIR, 'data')
        return os.path.join(base, 'm3u_staging')

    def scan_for_issues(self, path: str, task: TaskStatus, 
                        excluded_paths: list[str] = None,
                        types: list[str] = None,
                        modes: dict[str, bool] = None,
                        unwanted_patterns: list[str] = None) -> dict[str, Any]:
        """Scan directory for archives with issues (corrupted, multi-file, unwanted)"""
        self.task = task
        task.status = "running"
        task.start_time = time.time()
        task.results = {
            "archives_scanned": 0,
            "issues": []
        }
        
        # Default values
        if excluded_paths is None:
            excluded_paths = []
        if types is None:
            types = [".zip", ".7z", ".rar"]
        if modes is None:
            modes = {"corrupted": True, "multiFile": True, "unwanted": True}
        
        # Use custom unwanted patterns if provided, otherwise use class default
        # PASS-59-63 — an empty list means "delete nothing", not "use defaults".
        self._custom_unwanted_patterns = unwanted_patterns
        self._unchecked = []
        if unwanted_patterns is not None:
            logger.info(f"Using custom unwanted patterns: {unwanted_patterns}")
        
        try:
            root = Path(path)
            if not root.exists():
                raise ValueError(f"Path does not exist: {path}")
            
            # Find all archives, excluding specified paths
            archives = self._find_archives_filtered(root, excluded_paths, types)
            task.total = len(archives)
            task.logs.append(f"[{_timestamp()}] Found {len(archives)} archives to scan")
            
            for i, archive_path in enumerate(archives):
                if task.status == "cancelled":
                    task.logs.append(f"[{_timestamp()}] Scan cancelled by user")
                    break
                
                while task.status == "paused":
                    time.sleep(0.5)
                if task.status == "cancelled":  # PASS-59-119 — cancelled while paused
                    break
                
                task.progress = i + 1
                # Show relative folder being scanned
                rel_folder = archive_path.parent.name
                task.current_file = rel_folder
                update_task(task)
                
                # Check for issues
                issues = self._check_archive_issues(archive_path, root, modes)
                for issue in issues:
                    task.results["issues"].append(issue)
                    update_task(task)  # the polled status carries results["issues"]
                
                task.results["archives_scanned"] += 1
            
            if self._unchecked:
                note = (f"{len(self._unchecked)} archives not checked for corruption; "
                        f"first: {self._unchecked[0]}")
                logger.warning(note)
                task.logs.append(f"[{_timestamp()}] {note}")
            
            task.status = "completed" if task.status != "cancelled" else "cancelled"
            task.end_time = time.time()
            task.logs.append(f"[{_timestamp()}] Scan completed. Found {len(task.results['issues'])} issues in {task.results['archives_scanned']} archives")
            
        except Exception as e:
            task.status = "error"
            task.error = str(e)
            # PASS-59-405 — create_task reaps only a task with an end time.
            task.end_time = time.time()
            task.logs.append(f"[{_timestamp()}] ERROR: {e!s}")
            logger.error(f"Archive scan error: {e}")
        
        update_task(task)
        return task.results
    
    def _find_archives_filtered(self, root: Path, excluded_paths: list[str], types: list[str]) -> list[Path]:
        """Find all archive files, excluding specified folders"""
        excluded_lower = [p.lower() for p in excluded_paths]
        archives = []
        # Pass 41.14.C — find_files_by_suffix drops a match that leaves the
        # root through a symlink.
        for archive_path in find_files_by_suffix(root, types):
            # Check if any parent folder is in excluded list
            path_parts = [p.lower() for p in archive_path.relative_to(root).parts]
            if not any(excluded in path_parts for excluded in excluded_lower):
                archives.append(archive_path)
        return archives
    
    def _check_archive_issues(self, archive_path: Path, root: Path, modes: dict[str, bool]) -> list[dict]:
        """Check an archive for various issues"""
        issues = []
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        rel_path = str(archive_path.relative_to(root))
        
        try:
            # Get archive contents
            contents = self._list_archive_contents(archive_path) or []

            # Check for corruption
            if modes.get("corrupted", True):
                if self._verify_archive(archive_path) is False:
                    issues.append({
                        "type": "corrupted",
                        "path": str(archive_path),
                        "relative_path": rel_path,
                        "file_count": None,
                        "timestamp": timestamp
                    })
                    return issues  # If corrupted, don't check other issues
            
            # Check for multi-file (more than 1 ROM file)
            if modes.get("multiFile", True):
                rom_files = [f for f in contents if _is_rom_member(f)]
                rom_files = _drop_sheet_tracks(
                    rom_files, lambda name: self._read_member_text(archive_path, name))

                if len(rom_files) > 1:
                    issues.append({
                        "type": "multi-file",
                        "path": str(archive_path),
                        "relative_path": rel_path,
                        "file_count": len(rom_files),
                        "total_files": len(contents),
                        "timestamp": timestamp
                    })
            
            # Check for unwanted files
            if modes.get("unwanted", True):
                unwanted_files = self._find_unwanted_files(contents)
                if unwanted_files:
                    logger.debug(f"Found {len(unwanted_files)} unwanted files in {rel_path}: {unwanted_files}")
                    issues.append({
                        "type": "unwanted",
                        "path": str(archive_path),
                        "relative_path": rel_path,
                        "file_count": len(unwanted_files),
                        "timestamp": timestamp
                    })
        
        except Exception as e:
            logger.warning(f"Error checking archive {archive_path}: {e}")
        
        return issues
    
    @staticmethod
    def _as_globs(patterns: list[str]) -> list[str]:
        """Saved patterns may be bare extensions: ".png" becomes "*.png"."""
        return [f"*{p}" if p.startswith('.') and '*' not in p else p for p in patterns]

    def _find_unwanted_files(self, contents: list[str], custom_patterns: list[str] = None) -> list[str]:
        """Find unwanted files in archive contents
        
        Args:
            contents: List of file paths within the archive
            custom_patterns: Optional list of patterns to use (overrides instance patterns)
        """
        unwanted = []
        
        # Priority: 1. Method parameter, 2. Instance custom patterns, 3. Class default
        # PASS-59-63 — `is not None`: an empty list means "delete nothing".
        if custom_patterns is not None:
            patterns = self._as_globs(custom_patterns)
            logger.debug(f"Using provided custom patterns: {patterns}")
        elif self._custom_unwanted_patterns is not None:
            patterns = self._as_globs(self._custom_unwanted_patterns)
            logger.debug(f"Using instance custom patterns: {patterns}")
        else:
            patterns = self._as_globs(self.UNWANTED_PATTERNS)
            logger.debug(f"Using default patterns: {patterns}")
        
        for filepath in contents:
            # Use basename for pattern matching to handle files in subdirectories
            # e.g., "info/readme.nfo" should match "*.nfo" by checking just "readme.nfo"
            basename = os.path.basename(filepath)
            basename_lower = basename.lower()
            for pattern in patterns:
                if fnmatch.fnmatch(basename_lower, pattern.lower()):
                    unwanted.append(filepath)  # Keep full path for deletion
                    logger.debug(f"  Matched '{filepath}' (basename: '{basename}') with pattern '{pattern}'")
                    break
        
        logger.debug(f"Total unwanted files found: {len(unwanted)}")
        return unwanted
    
    def get_archive_contents_detailed(self, archive_path: str) -> dict[str, Any]:
        """Get detailed contents of an archive with file sizes"""
        path = Path(archive_path)
        ext = self._get_extension(path)

        if ext not in self.ARCHIVE_TEST_COMMANDS:
            return {"success": False, "error": _("Unsupported archive type: %(type)s", type=ext)}

        files = self._list_members(path)
        if files is None:
            return {"success": False, "error": self._unlisted_reason(path)}
        return {"success": True, "files": files}

    def _unlisted_reason(self, archive_path: Path, damaged: str | None = None) -> str:
        """Why _list_members gave None: the program that lists this type is not
        installed (Python itself lists a .zip), or the archive is damaged,
        which `damaged` words when it is given."""
        ext = self._get_extension(archive_path)
        program = self.ARCHIVE_TEST_COMMANDS[ext][0]
        if ext != ".zip" and shutil.which(program) is None:
            return _missing_program(program)
        return damaged or _("The archive could not be read")

    def _list_members(self, archive_path: Path) -> list[dict[str, Any]] | None:
        """The files in an archive (no folders), each {name, size} and
        `compressed` when the tool gives it, or None when it could not be
        listed (PASS-59-405: an unreadable archive is not an empty one)."""
        ext = self._get_extension(archive_path)
        try:
            if ext == ".zip":
                import zipfile
                with zipfile.ZipFile(archive_path) as zf:
                    return [{"name": _zip_member_name(info), "size": info.file_size,
                             "compressed": info.compress_size}
                            for info in zf.infolist() if not info.is_dir()]
            # "lt" and "-slt" print one "Key: value" or "Key = value" block per member.
            cmd = (["7z", "l", "-slt", str(archive_path)] if ext == ".7z"
                   else ["unrar", "lt", str(archive_path)])
            result = subprocess.run(cmd, capture_output=True, encoding='utf-8', errors='replace', timeout=60, env=host_env())
            if result.returncode != 0:
                return None
            if ext == ".7z":
                return _parse_7z_listing(result.stdout, archive_path)
            return _parse_rar_listing(result.stdout)
        except Exception as e:
            logger.error(f"Error listing archive contents: {e}")
            return None

    def remove_files_from_archive(self, archive_path: str, files_to_remove: list[str],
                                  keep_copy=None) -> dict[str, Any]:
        """Remove specific files from an archive. `keep_copy(path)` keeps the
        archive as it was, and returns what to call when the change is over."""
        path = Path(archive_path)
        ext = self._get_extension(path)
        
        logger.info(f"Attempting to remove {len(files_to_remove)} files from {archive_path}")
        for f in files_to_remove:
            logger.info(f"  File to remove: '{f}'")
        
        if ext not in self.ARCHIVE_TEST_COMMANDS:
            return {"success": False, "error": _("Unsupported archive type: %(type)s", type=ext)}
        
        if ext not in self.DELETABLE_TYPES:
            return {"success": False, "error": _("Archive type %(type)s doesn't support file deletion", type=ext)}
        
        # PASS-59-237 — 7z reads * and ? as wildcards even after -i!.
        if ext == ".7z" and any(c in f for f in files_to_remove for c in "*?"):
            return {"success": False,
                    "error": _("A name with * or ? cannot be removed from a .7z safely")}

        # Get current contents before deletion for verification
        listed = self._list_archive_contents(path)
        if listed is None:
            return {"success": False, "error": self._unlisted_reason(
                path, _("The archive could not be read; nothing removed"))}
        contents_before = set(listed)
        logger.debug(f"Archive contains {len(contents_before)} files before deletion")
        
        try:
            settle = keep_copy(str(path)) if keep_copy else (lambda: None)
        except OSError as e:
            logger.error(f"No copy of {archive_path} for the recycle bin: {e}")
            return {"success": False,
                    "error": _("The archive could not be copied to the recycle bin, "
                               "so nothing was removed. Check the free disk space.")}

        work = None
        try:
            # The tool builds the new archive here, so one stopped at the time
            # limit leaves nothing in the ROM folder.
            work = tempfile.mkdtemp(prefix=".retrodb-work-", dir=path.parent)
            if ext == ".zip":
                # Use "--" to indicate end of options, preventing filenames starting with "-" from being interpreted as switches
                # -nw: names are literal, so "Game [!].sfc" is not a pattern.
                cmd = ["zip", "-d", "-nw", "-b", work, str(path), "--"] + files_to_remove
            elif ext == ".7z":
                # 7z has no "--" for these names, so each goes in as an exact
                # include (-i!). It still reads * and ? as wildcards, which
                # is why such names are refused above.
                cmd = ["7z", "d", f"-w{work}", str(path)]
                for f in files_to_remove:
                    cmd.extend(["-i!" + f])
            else:
                return {"success": False, "error": _("File deletion not supported for this archive type")}
            
            logger.info(f"Executing command: {cmd[0]} {cmd[1]} ... ({len(files_to_remove)} files)")
            logger.debug(f"Full command: {cmd}")
            try:
                result = subprocess.run(cmd, capture_output=True, encoding='utf-8', errors='replace',
                                        timeout=120, env=host_env())
            except FileNotFoundError:
                return {"success": False, "error": _missing_program(cmd[0])}

            logger.info(f"Command return code: {result.returncode}")
            if result.stdout:
                logger.debug(f"Command stdout: {result.stdout[:500]}")
            if result.stderr:
                logger.debug(f"Command stderr: {result.stderr[:500]}")
            
            # Verify deletion by checking contents after
            listed = self._list_archive_contents(path)
            if listed is None:
                # PASS-59-405 — an unreadable archive is not an empty one.
                return {"success": False,
                        "error": _("The archive could not be read again to check what was removed")}
            contents_after = set(listed)
            actually_removed = contents_before - contents_after
            logger.info(f"Verification: {len(actually_removed)} files were actually removed")
            
            if actually_removed:
                for f in actually_removed:
                    logger.info(f"  Removed: '{f}'")
            
            extra = actually_removed - set(files_to_remove)
            if extra:
                logger.error(f"Removed files nobody asked for: {sorted(extra)}")
                return {"success": False,
                        "error": _("Also removed: %(files)s", files=", ".join(sorted(extra)))}
            if result.returncode == 0 and actually_removed:
                logger.info(f"Successfully removed {len(actually_removed)} files from {archive_path}")
                reply = {"success": True, "removed_count": len(actually_removed)}
                if not contents_after:
                    # The archive file is kept, empty; deleting it is the user's call.
                    reply["archive_emptied"] = True
                return reply
            elif result.returncode == 0 and not actually_removed:
                # Command succeeded but no files were removed - likely filename mismatch
                logger.warning("Command succeeded but no files were actually removed. Possible filename mismatch.")
                logger.warning(f"Requested files: {files_to_remove}")
                logger.warning(f"Files in archive: {list(contents_before)[:10]}...")
                return {"success": False, "error": _("No files were removed. The filenames may not match exactly.")}
            else:
                # Every non-zero exit is a failure; no partial success is handled.
                error_msg = result.stderr or result.stdout or "Failed to remove files"
                logger.error(f"Failed to remove files: {error_msg}")
                return {"success": False,
                        "error": _("The %(tool)s tool could not remove the files from the archive "
                                   "(exit code %(code)s). Nothing was confirmed removed.")
                        % {"tool": cmd[0], "code": result.returncode}}
                
        except subprocess.TimeoutExpired:
            logger.error(f"Timeout removing files from {archive_path}")
            return {"success": False, "error": _("Operation timed out after 120 seconds")}
        except Exception as e:
            logger.error(f"Exception removing files: {e}")
            return {"success": False, "error": str(e)}
        finally:
            settle()
            if work:
                shutil.rmtree(work, ignore_errors=True)
    
    def clean_archive(self, archive_path: str, unwanted_patterns: list[str] = None,
                      keep_copy=None) -> dict[str, Any]:
        """Remove unwanted files from an archive
        
        Args:
            archive_path: Path to the archive file
            unwanted_patterns: Optional list of patterns to identify unwanted files
        """
        # Get contents
        contents_result = self.get_archive_contents_detailed(archive_path)
        if not contents_result.get("success"):
            return contents_result
        
        # Find unwanted files using provided patterns or defaults
        file_names = [f["name"] for f in contents_result.get("files", [])]
        unwanted = self._find_unwanted_files(file_names, unwanted_patterns)
        
        if not unwanted:
            return {"success": True, "removed_count": 0, "message": _("No unwanted files found")}

        # PASS-59-119 — patterns that match every member would empty the
        # archive, ROMs included; refuse rather than trust the saved list.
        if len(unwanted) == len(file_names):
            return {"success": False,
                    "error": _("Unwanted patterns match every file in the archive; nothing removed")}

        logger.info(f"Found {len(unwanted)} unwanted files to remove from {archive_path}")
        for f in unwanted:
            logger.debug(f"  - {f}")
        
        # Remove them
        return self.remove_files_from_archive(archive_path, unwanted, keep_copy=keep_copy)
    
    def create_m3u_playlist(self, archive_path: str, move_to_staging: bool = True,
                              staging_folder: str = None) -> dict[str, Any]:
        """Create M3U playlist for multi-file archive (ES-DE compatible)
        
        This extracts the archive to a subfolder, adds noload.txt, and creates
        an M3U file in the parent directory pointing to the extracted files.
        
        Args:
            archive_path: Path to the archive file
            move_to_staging: If True, move original archive to staging folder after success
            staging_folder: Folder to move archives to (default: _staging_folder())

        ES-DE M3U structure:
        parent_folder/
        ├── GameName.m3u           # M3U file with relative paths
        └── GameName/              # Extracted game folder
            ├── noload.txt         # Prevents ES-DE from scanning this folder
            ├── Game Disc 1.bin
            └── Game Disc 2.bin
        """
        path = Path(archive_path)

        if not path.exists():
            return {"success": False, "error": _("Archive not found: %(path)s", path=archive_path)}

        ext = self._get_extension(path)
        if ext not in self.ARCHIVE_TEST_COMMANDS:
            return {"success": False, "error": _("Unsupported archive type: %(type)s", type=ext)}

        # Default staging folder
        if not staging_folder:
            staging_folder = self._staging_folder()
        
        # List the members; one ROM file is enough, more than one makes a playlist of discs
        contents = self._list_archive_contents(path)
        if contents is None:
            return {"success": False, "error": self._unlisted_reason(path)}
        
        # Find ROM files in the archive
        rom_files = sorted([f for f in contents if _is_rom_member(f)])
        
        rom_files = _drop_sheet_tracks(rom_files, lambda name: self._read_member_text(path, name))
        if len(rom_files) < 1:
            return {"success": False, "error": _("No ROM files found in archive")}
        rom_files, skipped_files = _first_release(rom_files)

        # Create folder name from archive name (without extension)
        folder_name = path.stem
        extract_folder = path.parent / folder_name
        
        # Create M3U file path
        m3u_path = path.parent / f"{folder_name}.m3u"

        # PASS-59-63 — never overwrite an existing playlist or game folder;
        # they may carry hand edits (ROM_NAMING_STANDARD.md, Renaming M3U Games).
        for existing in (m3u_path, extract_folder):
            if existing.exists():
                return {"success": False,
                        "error": _("%(name)s already exists; move or rename it first",
                                   name=existing.name)}

        # The folder did not exist (checked above), so it is this call's: any
        # failure before the playlist is written removes it again, or every
        # retry would be refused as "already exists" (PASS-59-249).
        # PASS-59-379 — made with exist_ok=False before the clean-up can run:
        # a second run that loses the race stops here, and never removes the
        # folder the first run is filling.
        try:
            extract_folder.parent.mkdir(parents=True, exist_ok=True)
            extract_folder.mkdir()
        except FileExistsError:
            return {"success": False,
                    "error": _("%(name)s already exists; move or rename it first",
                               name=extract_folder.name)}
        except OSError as e:
            return {"success": False, "error": str(e)}
        playlist_written = False
        try:

            # Extract the archive
            cmd = _extract_command(ext, path, extract_folder)
            if cmd is None:
                return {"success": False, "error": _("Extraction not supported for %(type)s", type=ext)}
            
            logger.info(f"Extracting archive to {extract_folder}")
            result = _run_extract(cmd, extract_folder)
            
            if not _tool_succeeded(cmd, result.returncode):
                error_msg = result.stderr or result.stdout or _("Unknown extraction error")
                logger.error(f"Extraction failed: {error_msg}")
                return {"success": False, "error": _("Extraction failed: %(reason)s", reason=error_msg[:200])}
            
            # Create noload.txt to prevent ES-DE from scanning this folder
            noload_path = extract_folder / "noload.txt"
            noload_path.touch()
            logger.info(f"Created {noload_path}")
            
            # Build list of extracted ROM files for the M3U
            # Files in the M3U should use relative paths from the M3U's location
            m3u_entries = []
            
            # Check if files are extracted directly to folder or in subdirectories
            for rom_file in rom_files:
                # The rom_file path from archive might include subdirectories
                extracted_file = extract_folder / rom_file
                if extracted_file.exists():
                    # Create relative path: FolderName/filename
                    relative_path = f"{folder_name}/{rom_file}"
                    m3u_entries.append(relative_path)
                    logger.debug(f"  M3U entry: {relative_path}")
            
            if len(m3u_entries) < len(rom_files):
                # Files might be in a nested folder inside the archive
                # Try to find them
                # PASS-59-51 — the archive may carry symlink members.
                found = [str(f.relative_to(extract_folder))
                         for f in find_files_by_suffix(extract_folder, ARCHIVE_ROM_EXTENSIONS)
                         if _is_rom_member(f.name)]

                def read_extracted(name):
                    try:
                        if (extract_folder / name).stat().st_size > _SHEET_MAX_BYTES:
                            return None
                        return (extract_folder / name).read_text(
                            encoding='utf-8', errors='surrogateescape')
                    except OSError:
                        return None
                # PASS-59-616 — the first-release filter applies here too.
                # The walk replaces the listing, so its skipped list does too.
                found, skipped_files = _first_release(
                    _drop_sheet_tracks(found, read_extracted))
                m3u_entries = []
                for name in found:
                    relative_path = Path(folder_name) / name
                    m3u_entries.append(relative_path.as_posix())
                    logger.debug(f"  M3U entry (searched): {relative_path}")
            
            if not m3u_entries:
                return {"success": False, "error": _("Extraction succeeded but no ROM files found in extracted folder")}
            if len(m3u_entries) < len(rom_files):
                return {"success": False,
                        "error": _("Not every disc listed in the archive was found after unpacking")}

            # Sort entries for consistent ordering (Disc 1, Disc 2, etc.)
            m3u_entries = sorted(m3u_entries, key=disc_order)
            
            # Write M3U file
            write_new_playlist(m3u_path, ''.join(f"{entry}\n" for entry in m3u_entries))
            
            playlist_written = True
            logger.info(f"Created M3U: {m3u_path} with {len(m3u_entries)} entries")
            
            # Move original archive to staging folder after successful extraction
            archive_moved = False
            moved_to = None
            move_error = None
            if move_to_staging:
                try:
                    staging_path = Path(staging_folder)
                    staging_path.mkdir(parents=True, exist_ok=True)
                    
                    dest_path = _reserve_name(staging_path, path.stem, ext)
                    try:
                        shutil.move(str(path), str(dest_path))
                    except OSError:
                        if path.exists():  # the archive is still in place
                            dest_path.unlink(missing_ok=True)
                        raise
                    archive_moved = True
                    moved_to = str(dest_path)
                    logger.info(f"Moved original archive to {dest_path}")
                except Exception as e:
                    move_error = str(e)
                    logger.warning(f"Failed to move archive to staging: {e}")
            
            return {
                "success": True, 
                "m3u_path": str(m3u_path),
                "folder_path": str(extract_folder),
                "file_count": len(m3u_entries),
                "files": m3u_entries,
                "archive_moved": archive_moved,
                "moved_to": moved_to,
                "move_error": move_error,
                "skipped_files": skipped_files,
            }
            
        except subprocess.TimeoutExpired:
            logger.error(f"Extraction timed out for {archive_path}")
            return {"success": False, "error": _("Extraction timed out after 5 minutes")}
        except Exception as e:
            logger.error(f"M3U creation error: {e}")
            return {"success": False, "error": str(e)}
        finally:
            if not playlist_written and extract_folder.is_dir() and not extract_folder.is_symlink():
                shutil.rmtree(extract_folder, ignore_errors=True)
    
    def unpack_game(self, archive_path: str, extensions, discard) -> dict[str, Any]:
        """Unpack the one game in an archive its system cannot read, beside
        the archive and under the archive's name, then `discard([archive])`
        (PASS-59-849). A file already there is kept: when it is the same game
        only the archive goes, and otherwise nothing changes."""
        path = Path(archive_path)
        members = self._list_members(path)
        if members is None:
            return {"success": False, "error": self._unlisted_reason(path)}
        games = [m["name"] for m in members if not _is_side_file(m["name"], extensions)]
        suffix = os.path.splitext(games[0])[1].lower() if len(games) == 1 else None
        if suffix not in extensions:
            return {"success": False,
                    "error": _("This archive does not hold exactly one game file that its system reads")}
        target = path.with_name(path.stem + suffix)
        folder = None
        for old in path.parent.glob(_UNPACK_PREFIX + "*"):  # a restart cut it short
            if time.time() - old.stat().st_mtime > 86400:
                shutil.rmtree(old, ignore_errors=True)
        try:
            # Hidden, so a scan that runs meanwhile passes it over.
            folder = Path(tempfile.mkdtemp(prefix=_UNPACK_PREFIX, dir=path.parent))
            cmd = _extract_command(self._get_extension(path), path, folder)
            result = _run_extract(cmd, folder)
            if not _tool_succeeded(cmd, result.returncode):
                reason = result.stderr or result.stdout or _("Unknown extraction error")
                return {"success": False, "error": _("Extraction failed: %(reason)s", reason=reason[:200])}
            found = [f for f in find_files_by_suffix(folder, [suffix])
                     if not f.is_symlink() and not _is_side_file(f.name, extensions)]
            if len(found) != 1:
                return {"success": False, "error": _("The archive could not be read")}
            if target.exists():
                if not filecmp.cmp(found[0], target, shallow=False):
                    return {"success": False,
                            "error": _("%(name)s already exists; move or rename it first",
                                       name=target.name)}
            else:
                flush_to_disk(str(found[0]))
                os.rename(found[0], target)
        except OSError as e:
            logger.error(f"Unpacking {archive_path} failed: {e}")
            return {"success": False, "error": _("Extraction failed: %(reason)s", reason=str(e)[:200])}
        finally:
            if folder is not None:
                shutil.rmtree(folder, ignore_errors=True)
        try:
            discard([str(path)])
        except OSError as e:
            logger.warning(f"Unpacked, but {archive_path} stays: {e}")
            return {"success": True, "filename": target.name, "archive_kept": True}
        return {"success": True, "filename": target.name, "archive_kept": False}

    def batch_create_m3u(self, archive_paths: list[str], delete_archives: bool = False, 
                          staging_folder: str = None,
                          on_created=None) -> dict[str, Any]:
        """Create M3U playlists for multiple multi-file archives
        
        Args:
            archive_paths: List of archive file paths to process
            delete_archives: If True, move original archives to staging folder after successful extraction
            staging_folder: Folder to move archives to instead of deleting (default: _staging_folder())
            on_created: Called with (archive path, playlist path) as soon as
                each playlist is made, before the next archive is touched

        Returns:
            Dictionary with success/failure counts and details
        """
        results = {
            "success": True,
            "processed": 0,
            "succeeded": 0,
            "failed": 0,
            "moved_archives": 0,
            "details": []
        }

        # Default staging folder
        if delete_archives and not staging_folder:
            staging_folder = self._staging_folder()
        
        # Create staging folder if moving files
        if delete_archives and staging_folder:
            try:
                Path(staging_folder).mkdir(parents=True, exist_ok=True)
                logger.info(f"Using staging folder: {staging_folder}")
            except Exception as e:
                logger.error(f"Failed to create staging folder: {e}")
                return {"success": False, "error": _("Failed to create staging folder: %(reason)s", reason=e)}
        
        for archive_path in archive_paths:
            results["processed"] += 1
            
            try:
                # Create M3U for this archive
                result = self.create_m3u_playlist(
                    archive_path,
                    move_to_staging=delete_archives,
                    staging_folder=staging_folder,
                )
                
                detail = {
                    "path": archive_path,
                    "name": Path(archive_path).name,
                    "success": result.get("success", False),
                    "m3u_path": result.get("m3u_path"),
                    "file_count": result.get("file_count", 0),
                    "error": result.get("error")
                }
                
                if result.get("success"):
                    if on_created:
                        on_created(archive_path, result.get("m3u_path"))
                    results["succeeded"] += 1
                    
                    # create_m3u_playlist moves the archive itself when asked
                    # and reports it back; move nothing again here.
                    if result.get("archive_moved"):
                        results["moved_archives"] += 1
                        detail["moved"] = True
                        detail["moved_to"] = result.get("moved_to")
                    elif delete_archives:
                        detail["moved"] = False
                else:
                    results["failed"] += 1
                
                results["details"].append(detail)
                
            except Exception as e:
                results["failed"] += 1
                results["details"].append({
                    "path": archive_path,
                    "name": Path(archive_path).name,
                    "success": False,
                    "error": str(e)
                })
                logger.error(f"Batch M3U error for {archive_path}: {e}")
        
        # Set overall success based on any failures
        results["success"] = results["failed"] == 0
        
        logger.info(f"Batch M3U complete: {results['succeeded']}/{results['processed']} succeeded, {results['moved_archives']} moved to staging")
        return results
    
    def _get_extension(self, path: Path) -> str:
        """Get archive extension"""
        name = path.name.lower()
        for ext in [".tar.gz", ".7z", ".zip", ".rar"]:
            if name.endswith(ext):
                return ext
        return path.suffix.lower()
    
    def _verify_archive(self, archive_path: Path) -> bool | None:
        """Test an archive: True if sound, False if damaged, None if it could
        not be tested (no test program, or it did not finish)."""
        ext = self._get_extension(archive_path)
        if ext not in self.ARCHIVE_TEST_COMMANDS:
            return True
        
        try:
            cmd = self.ARCHIVE_TEST_COMMANDS[ext] + [str(archive_path)]
            result = subprocess.run(cmd, capture_output=True, timeout=300, env=host_env(),
                                    stdin=subprocess.DEVNULL)
            if _tool_succeeded(cmd, result.returncode):
                return True
            if _is_locked(cmd, result):
                self._unchecked.append(f"{archive_path.name}: password-protected")
                return None
            return False
        except FileNotFoundError:
            if ext == ".zip":
                return self._test_zip(archive_path)
            self._unchecked.append(f"{archive_path.name}: {_missing_program(cmd[0])}")
        except Exception as e:
            self._unchecked.append(f"{archive_path.name}: {e}")
        return None

    def _test_zip(self, archive_path: Path) -> bool | None:
        """_verify_archive for a .zip when unzip is not installed."""
        import zipfile
        import zlib
        try:
            with zipfile.ZipFile(archive_path) as zf:
                return zf.testzip() is None
        except (zipfile.BadZipFile, zlib.error, EOFError):
            return False
        except Exception as e:
            # Encrypted, or packed by a method zipfile cannot read.
            self._unchecked.append(f"{archive_path.name}: {e}")
            return None
    
    def _list_archive_contents(self, archive_path: Path) -> list[str] | None:
        """The member names of an archive, or None when it could not be listed."""
        if self._get_extension(archive_path) not in self.ARCHIVE_TEST_COMMANDS:
            return []
        members = self._list_members(archive_path)
        return None if members is None else [m["name"] for m in members]

    def _read_member_text(self, archive_path: Path, member: str) -> str | None:
        """The text of one small member (a .cue or .gdi), or None when it
        cannot be read or is over _SHEET_MAX_BYTES (PASS-59-379)."""
        ext = self._get_extension(Path(archive_path))
        try:
            if ext == ".zip":
                import zipfile
                with zipfile.ZipFile(archive_path) as zf:
                    info = next(i for i in zf.infolist() if _zip_member_name(i) == member)
                    if info.file_size > _SHEET_MAX_BYTES:
                        return None
                    data = zf.read(info)
            elif ext in (".7z", ".rar"):
                # "--" ends the switches, so a name starting "-" is a name.
                cmd = (["7z", "e", "-so", "--", str(archive_path), member] if ext == ".7z"
                       else ["unrar", "p", "-inul", "--", str(archive_path), member])
                data = _read_small_output(cmd, _SHEET_MAX_BYTES)
                if data is None:
                    return None
            else:
                return None
        except Exception as e:
            logger.debug(f"Could not read {member} in {archive_path}: {e}")
            return None
        return data.decode('utf-8', errors='surrogateescape')


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def _timestamp() -> str:
    """Clock time that prefixes each task log line."""
    return datetime.now().strftime("%H:%M:%S")


def format_size(size: int) -> str:
    """Format bytes to human readable size"""
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if size < 1024:
            return f"{size:.2f} {unit}"
        size /= 1024
    return f"{size:.2f} PB"


def check_tool_availability() -> dict[str, bool]:
    """Check which tools are available"""
    return {
        "unzip": True,  # _unzip stands in where it is not installed
        "7z": shutil.which("7z") is not None,
        "unrar": shutil.which("unrar") is not None or shutil.which("rar") is not None,
        "chdman": shutil.which("chdman") is not None
    }
