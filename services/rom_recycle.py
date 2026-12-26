"""The ROM Tools recycle bin (PASS-59-765): a file a tool deletes waits in a
hidden folder of the ROM folder, and can be put back until its days are up.

The bin is on the ROM drive, so filing a file away is a rename, not a copy.
Each deletion is one folder, <time>-<random>, holding the files under numbered
folders and an entry.json that says where they were.
"""
import json
import logging
import os
import re
import secrets
import shutil
import time

from services.atomic_io import atomic_write_json
from services.security import safe_path

logger = logging.getLogger(__name__)

BIN_NAME = '.retrodb-recycle-bin'
DEFAULT_DAYS = 30
_ENTRY_ID = re.compile(r'\d{14}-[0-9a-f]{8}')
_DAY = 86400


class RecycleError(Exception):
    """Why a deletion could not be put back: 'gone', 'exists' or 'changed'."""


def bin_path(rom_root):
    return os.path.join(rom_root, BIN_NAME)


def _stamp(path):
    st = os.stat(path)
    return [st.st_size, st.st_mtime_ns]


def _new_entry(rom_root, tool, paths, **extra):
    """An entry folder that already says what it will hold, so one cut short
    by a crash can still be put back."""
    now = time.time()
    entry = os.path.join(bin_path(rom_root), '%s-%s' % (
        time.strftime('%Y%m%d%H%M%S', time.localtime(now)), secrets.token_hex(4)))
    os.makedirs(entry)
    files = []
    for i, path in enumerate(paths):
        os.mkdir(os.path.join(entry, str(i)))
        files.append({'path': os.path.relpath(path, rom_root),
                      'kept': '%d/%s' % (i, os.path.basename(path)),
                      'size': os.path.getsize(path)})
    data = {'deleted_at': now, 'tool': tool, 'files': files, **extra}
    atomic_write_json(os.path.join(entry, 'entry.json'), data)
    return entry, data


def discard(paths, tool, rom_root, days):
    """Take `paths` out of the library as one deletion: into the bin, or gone
    at once when `days` is 0. A move that fails puts the others back."""
    if not days:
        for path in paths:
            os.remove(path)
        return
    entry, data = _new_entry(rom_root, tool, paths)
    moved = []
    try:
        for path, kept in zip(paths, data['files'], strict=True):
            target = os.path.join(entry, kept['kept'])
            shutil.move(path, target)
            moved.append((target, path))
    except OSError:
        for target, path in reversed(moved):
            shutil.move(target, path)
        shutil.rmtree(entry, ignore_errors=True)
        raise


def keep_copy(path, tool, rom_root, days):
    """Copy a file that is about to be changed into the bin. Returns settle(),
    to call after the change: a file left as it was needs no copy."""
    if not days:
        return lambda: None
    before = _stamp(path)
    entry, data = _new_entry(rom_root, tool, [path], changed=None)
    try:
        shutil.copy2(path, os.path.join(entry, data['files'][0]['kept']))
    except OSError:
        shutil.rmtree(entry, ignore_errors=True)
        raise

    def settle():
        after = _stamp(path) if os.path.exists(path) else None
        if after == before:
            shutil.rmtree(entry, ignore_errors=True)
            return
        # Restore replaces the changed file only while it is still this one.
        data['changed'] = after
        try:
            atomic_write_json(os.path.join(entry, 'entry.json'), data)
        except OSError as e:
            logger.warning("Recycle bin: the copy of %s stays, but cannot be restored "
                           "over the changed file: %s", path, e)
    return settle


def _read(entry):
    try:
        with open(os.path.join(entry, 'entry.json'), encoding='utf-8') as f:
            data = json.load(f)
        float(data['deleted_at'])
        for item in data['files']:
            if not (isinstance(item['path'], str) and re.fullmatch(r'\d+/[^/]+', item['kept'])):
                return None
        return data
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _entry_folder(rom_root, entry_id):
    """The folder of an entry id a page sent, or None."""
    if not isinstance(entry_id, str) or not _ENTRY_ID.fullmatch(entry_id):
        return None
    folder = os.path.join(bin_path(rom_root), entry_id)
    return folder if os.path.isdir(folder) and not os.path.islink(folder) else None


def _entries(rom_root):
    try:
        names = os.listdir(bin_path(rom_root))
    except OSError:
        return
    for name in sorted(names, reverse=True):
        folder = _entry_folder(rom_root, name)
        data = _read(folder) if folder else None
        if data:
            yield name, folder, data


def listing(rom_root, days):
    """What the bin holds, newest first."""
    now = time.time()
    return [{
        'id': name, 'tool': data.get('tool', ''), 'deleted_at': data['deleted_at'],
        'days_left': max(0, round(days - (now - data['deleted_at']) / _DAY)),
        'changed': 'changed' in data,
        'files': [item['path'] for item in data['files']],
        'size': sum(int(item.get('size') or 0) for item in data['files']),
    } for name, _folder, data in _entries(rom_root)]


def restore(rom_root, entry_id):
    """Put one deletion back where it was, all of it or nothing. Returns the
    paths. Raises RecycleError, or OSError when a file cannot be moved."""
    folder = _entry_folder(rom_root, entry_id)
    data = _read(folder) if folder else None
    if not data:
        raise RecycleError('gone')
    moves = []
    for item in data['files']:
        kept = os.path.join(folder, item['kept'])
        path = os.path.join(rom_root, item['path'])
        if safe_path(path, rom_root) is None:
            raise RecycleError('gone')
        if not os.path.lexists(kept):
            # A crash part way through the deletion left this one in place.
            if os.path.lexists(path):
                continue
            raise RecycleError('gone')
        if os.path.lexists(path):
            if 'changed' not in data:
                raise RecycleError('exists')
            if data['changed'] != _stamp(path):
                raise RecycleError('changed')
        moves.append((kept, path))
    done = []
    try:
        for kept, path in moves:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            if 'changed' in data and os.path.lexists(path):
                os.replace(kept, path)
            else:
                shutil.move(kept, path)
            done.append((kept, path))
    except OSError:
        for kept, path in reversed(done):
            shutil.move(path, kept)
        raise
    shutil.rmtree(folder, ignore_errors=True)
    return [path for _kept, path in moves]


def delete(rom_root, entry_id):
    """Delete one entry for good. False when there is none."""
    folder = _entry_folder(rom_root, entry_id)
    if folder is None:
        return False
    shutil.rmtree(folder)
    return True


def empty(rom_root):
    """Delete every entry for good. Returns how many."""
    return sum(delete(rom_root, name) for name, _folder, _data in list(_entries(rom_root)))


def purge(rom_root, days):
    """Delete for good what has been in the bin longer than `days`. With the
    bin switched off, what it still holds keeps the usual time."""
    limit = time.time() - (days or DEFAULT_DAYS) * _DAY
    for name, folder, data in list(_entries(rom_root)):
        if data['deleted_at'] < limit:
            try:
                shutil.rmtree(folder)
                logger.info("Recycle bin: %s deleted after its time", name)
            except OSError as e:
                logger.warning("Recycle bin: %s not deleted: %s", name, e)
