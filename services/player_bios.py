# =============================================================================
# RETRODB - BIOS files for the built-in RetroArch (PASS-59-352)
# =============================================================================
# With a BIOS folder set (Settings > Paths), the player gets a system folder of
# its own, <profile>/system: links to everything in the user's RetroArch system
# folder, plus each BIOS file the core's .info names, found by name anywhere
# under the BIOS folder, however that folder is laid out. Where a link cannot
# be made (Windows without the right to make links) the file is copied.
#
# Nothing is ever written into the user's folders: a link that would land
# inside a linked folder first turns that folder into one of ours, holding
# links to its contents. Zip files are never opened: one is linked only when
# a core names that zip itself (MAME-style BIOS sets). With no BIOS folder set,
# the player keeps using the user's RetroArch system folder as before.
# =============================================================================

import logging
import os
import shutil
from pathlib import Path
from typing import Optional

import settings_manager
from services.atomic_io import atomic_copy

logger = logging.getLogger(__name__)


def bios_folder() -> Optional[Path]:
    """The BIOS folder from Settings > Paths, or None when unset or gone."""
    value = (settings_manager.load_settings().get('bios_path') or '').strip()
    return Path(value) if value and os.path.isdir(value) else None


def firmware(info: dict, optional: bool = True) -> list:
    """The firmware paths a core's .info names, relative to the system
    folder; with optional=False only those the core cannot run without."""
    return [info[f'firmware{i}_path']
            for i in range(int(info.get('firmware_count') or 0))
            if info.get(f'firmware{i}_path')
            and (optional or info.get(f'firmware{i}_opt', 'false') == 'false')]


def index(folder: Path) -> dict:
    """{lower-case file name: [paths]} for every file under the folder."""
    found = {}
    for root, _dirs, files in os.walk(folder):
        for name in files:
            found.setdefault(name.lower(), []).append(Path(root) / name)
    return found


def find(found: dict, wanted: str) -> Optional[Path]:
    """The file for a firmware path such as "dc/dc_boot.bin": one whose
    folders end the same way first; else one named alike, when every such
    file is the same size (copies of one file). None when it is not there,
    or when two different files share the name."""
    parts = [p.lower() for p in Path(wanted).parts]
    # A dangling link has no file to read or size.
    candidates = sorted((p for p in found.get(parts[-1], []) if p.exists()),
                        key=lambda p: (len(p.parts), str(p)))
    if not candidates:
        return None
    if len(parts) > 1:
        for path in candidates:
            if [p.lower() for p in path.parts[-len(parts):]] == parts:
                return path
    if len({path.stat().st_size for path in candidates}) == 1:
        return candidates[0]
    logger.warning("BIOS: %d different files are named %s; none chosen", len(candidates), parts[-1])
    return None


def _place(target: Path, source: Path):
    """Make target a link to source, or a copy where links fail."""
    try:
        os.symlink(source, target, target_is_directory=source.is_dir())
    except OSError:
        if source.is_dir():
            logger.warning("BIOS: could not link folder %s; the player will not see it", source)
            return
        atomic_copy(source, target)


def _own_folder(path: Path):
    """Make path a real folder of ours. A link to one of the user's folders is
    replaced by a folder holding links to its contents."""
    if path.is_symlink():
        # Listed before the link goes: a dead link or a link to a file
        # raises here and is left as it is.
        children = list(Path(os.readlink(path)).iterdir())
        path.unlink()
        path.mkdir()
        for child in children:
            _place(path / child.name, child)
    else:
        path.mkdir(exist_ok=True)


def _mirror(ours: Path, theirs: Path):
    """Add to our folder a link for each entry of theirs it lacks, down into
    the folders we made our own, and drop dead links. A real file is never
    touched, and a linked folder is never written into."""
    for entry in ours.iterdir():
        if entry.is_symlink() and not entry.exists():
            entry.unlink()
    if not theirs.is_dir():
        return
    for child in theirs.iterdir():
        target = ours / child.name
        if not target.exists() and not target.is_symlink():
            _place(target, child)
        elif child.is_dir() and target.is_dir() and not target.is_symlink():
            try:
                _mirror(target, child)
            except OSError as e:
                logger.warning("BIOS: could not refresh folder %s: %s", target, e)


def prepare(system_dir: Path, user_system: str, wanted: list, folder: Path) -> str:
    """Fill the player's own system folder for one launch and return it.

    Links to the user's system folder's contents are added where missing and
    dead links removed; a file a core wrote there itself is kept. Each wanted
    firmware not already reachable is linked from the BIOS folder."""
    system_dir.mkdir(parents=True, exist_ok=True)
    _mirror(system_dir, Path(user_system))
    found = index(folder)
    for wanted_path in wanted:
        target = system_dir / wanted_path
        if target.exists():
            continue
        source = find(found, wanted_path)
        if source is None:
            continue
        parent = system_dir
        for part in Path(wanted_path).parts[:-1]:
            parent = parent / part
            _own_folder(parent)
        if target.is_symlink():          # a dead link left over
            target.unlink()
        _place(target, source)
    return str(system_dir)
