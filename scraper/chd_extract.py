"""Turn one CHD back into the disc files it holds (PASS-59-766).

The files are written to a hidden folder beside the CHD and only then moved to
their own names. Nothing is overwritten, and the CHD stays.
"""
import logging
import os
import re
import shutil
import subprocess
import time
import uuid
from pathlib import Path

from scraper.rom_tools import _FREE_SPACE_RESERVE, _STALE_PART_SECONDS, _failure_reason
from services.atomic_io import flush_to_disk
from services.child_env import host_env

logger = logging.getLogger(__name__)

# The label `chdman info` prints for each kind of disc -> the chdman command
# and the main file it writes. The label has to be read first: chdman 0.289
# crashes when the command does not fit the CHD.
_KINDS = {
    'CHCD': ('extractcd', '.cue'), 'CHTR': ('extractcd', '.cue'), 'CHT2': ('extractcd', '.cue'),
    'CHGT': ('extractcd', '.gdi'), 'CHGD': ('extractcd', '.gdi'),
    'DVD ': ('extractdvd', '.iso'),
}


class ExtractError(Exception):
    """Why one CHD was not extracted, in words for the task log."""


def existing_output(chd_path):
    """The disc file already beside a CHD under its name, or None."""
    stem = os.path.splitext(chd_path)[0]
    for ext in ('.cue', '.gdi', '.iso', '.bin'):
        if os.path.exists(stem + ext):
            return stem + ext
    return None


def _run(cmd, src, timeout):
    proc = subprocess.run(cmd, capture_output=True, encoding='utf-8', errors='replace', timeout=timeout, env=host_env())
    if proc.returncode != 0:
        raise ExtractError(_failure_reason(proc.stderr, src) or 'chdman failed')
    return proc.stdout or ''


def _read_kind(src, chdman_path):
    """(chdman command, main file's extension, unpacked bytes) for a CHD."""
    info = _run([chdman_path, 'info', '-i', str(src)], src, 60)
    label = re.search(r"Tag='(.{4})'", info)
    if not label or label.group(1) not in _KINDS:
        raise ExtractError('This CHD does not hold a CD or DVD')
    size = re.search(r'Logical size:\s*([\d,.]+)', info)
    return (*_KINDS[label.group(1)], int(re.sub(r'\D', '', size.group(1))) if size else 0)


def _remove_stale_work(src):
    """Remove the work folders a killed extraction of `src` left behind."""
    own = re.compile(re.escape(f'.{src.name}.') + r'[0-9a-f]{12}\.part')
    for entry in os.scandir(src.parent):
        if (own.fullmatch(entry.name) and entry.is_dir(follow_symlinks=False)
                and time.time() - entry.stat().st_mtime > _STALE_PART_SECONDS):
            shutil.rmtree(entry.path, ignore_errors=True)


def _move_into_place(work, src, main):
    """Move the finished files beside the CHD, the .cue or .gdi last so it
    never names a track that is not there yet. All arrive or none do."""
    names = sorted(os.listdir(work), key=lambda name: (name == main, name))
    for name in names:
        if os.path.lexists(src.parent / name):
            raise ExtractError(f'{name} already exists')
    moved = []
    try:
        for name in names:
            flush_to_disk(str(work / name))
            os.rename(work / name, src.parent / name)
            moved.append(name)
    except OSError:
        for name in moved:
            os.rename(src.parent / name, work / name)
        raise


def extract_one_chd(chd_path, chdman_path, *, timeout=3600):
    """Extract one CHD beside itself. Returns convert_one_to_chd's result
    shape: `original_size` is the unpacked size and `compressed_size` the
    CHD's; status is 'success', 'failed' or 'skipped' (its files exist)."""
    src = Path(chd_path)
    result = {'source': str(src), 'destination': '', 'original_size': 0, 'compressed_size': 0,
              'status': 'failed', 'error': ''}
    if src.suffix.lower() != '.chd':
        result['error'] = 'Not a CHD file'
        return result
    there = existing_output(str(src))
    if there:
        result.update(status='skipped', error=f'{os.path.basename(there)} already exists')
        return result
    work = src.with_name(f'.{src.name}.{uuid.uuid4().hex[:12]}.part')
    try:
        command, ext, size = _read_kind(src, chdman_path)
        if shutil.disk_usage(src.parent).free < size + _FREE_SPACE_RESERVE:
            raise ExtractError('Not enough free disk space')
        _remove_stale_work(src)
        work.mkdir()
        main = src.stem + ext
        cmd = [chdman_path, command, '-i', str(src), '-o', str(work / main)]
        if ext == '.cue':
            cmd += ['-ob', str(work / (src.stem + '.bin'))]
        _run(cmd, src, timeout)
        if not (work / main).is_file():
            raise ExtractError('chdman wrote no disc file')
        written = sum(f.stat().st_size for f in work.iterdir())
        _move_into_place(work, src, main)
        result.update(status='success', destination=str(src.parent / main), original_size=written,
                      compressed_size=src.stat().st_size)
    except subprocess.TimeoutExpired:
        result['error'] = 'Extraction timed out'
    except ExtractError as e:
        result['error'] = str(e)
    except OSError as e:
        result['error'] = _failure_reason(str(e), src) or 'Unknown error'
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return result
