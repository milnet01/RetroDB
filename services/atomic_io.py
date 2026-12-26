# =============================================================================
# RETRODB - Atomic File Write Helpers
# =============================================================================
# Crash-safe replacements for the plain `open('w') + json.dump` pattern.
# A power loss or kernel panic mid-write would otherwise truncate the target
# file, wiping configuration that lives in user-editable JSON (settings.json,
# scraper_settings.json, etc.).
# =============================================================================

import errno
import functools
import json
import os
import shutil
import tempfile

# What fsync raises on a filesystem that cannot sync (some FUSE and network
# mounts). Only these are ignored.
_NO_FSYNC_ERRNOS = frozenset({errno.EINVAL, errno.ENOTSUP, errno.EOPNOTSUPP})


__all__ = [
    'atomic_write_json',
    'atomic_write_bytes',
    'atomic_write_text',
    'atomic_copy',
    'holding',
    'fsync_path',
    'flush_to_disk',
]


def fsync_path(path):
    """Open `path` read-only and fsync its file descriptor.

    Works for both regular files and directories — on POSIX, fsyncing a
    directory flushes the directory's own metadata (i.e. the rename/create
    entries under it) so a crash after os.replace can't lose the new name.
    """
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def flush_to_disk(path):
    """fsync a file or a folder, raising only when the disk fails the write.

    A filesystem with no fsync is let through (_NO_FSYNC_ERRNOS), and Windows
    has no folder to sync. A file is opened for writing, which Windows needs.
    """
    is_folder = os.path.isdir(path)
    if is_folder and os.name == 'nt':
        return
    fd = os.open(path, os.O_RDONLY if is_folder else os.O_RDWR)
    try:
        os.fsync(fd)
    except OSError as exc:
        if exc.errno not in _NO_FSYNC_ERRNOS:
            raise
    finally:
        os.close(fd)


def atomic_write_bytes(path, data, *, mode=0o644, fsync_dir=True):
    """Atomically write `data` (bytes) to `path` (Pass 45.5).

    Sequence: ``mkstemp`` in the same directory → write → ``flush`` →
    ``fsync(fd)`` → ``chmod`` the tmpfile → ``os.replace`` → fsync the
    parent directory. The chmod fires on the tmpfile *before* the rename,
    so the final path never exists at the umask default — important when
    ``mode=0o600`` (secret key, DB backup) and the umask is the typical
    0o022.

    Replaces four ad-hoc copies of this dance that had drifted: some
    skipped fsync (power-loss exposure), some chmod'd after re-opening for
    a verify pass (0o644 window while the file held secrets), some used a
    static ``.tmp`` suffix (race-prone with concurrent processes).

    Args:
        path: Destination path.
        data: Bytes to write.
        mode: File mode after the rename (default 0o644).
        fsync_dir: If True, fsync the parent directory after the rename so
            the directory entry survives a power loss.
    """
    if isinstance(data, str):
        raise TypeError(
            "atomic_write_bytes requires bytes; use atomic_write_text"
        )
    directory = os.path.dirname(path) or '.'
    os.makedirs(directory, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(prefix='.atomic_', dir=directory)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(data)
            f.flush()
            try:
                os.fsync(f.fileno())
            except OSError as exc:
                # A filesystem with no fsync says so with EINVAL or ENOTSUP;
                # any other error is the disk failing the write, and renaming
                # over the good file would report a save that may not survive
                # a power cut (PASS-59-439).
                if exc.errno not in _NO_FSYNC_ERRNOS:
                    raise
        try:
            os.chmod(tmp_path, mode)
        except OSError:
            pass
        os.replace(tmp_path, path)
        tmp_path = None
        if fsync_dir:
            try:
                fsync_path(directory)
            except OSError:
                pass
    finally:
        if tmp_path is not None and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def atomic_write_text(path, text, *, encoding='utf-8', mode=0o644, fsync_dir=True):
    """UTF-8 wrapper over :func:`atomic_write_bytes`."""
    if not isinstance(text, str):
        raise TypeError(
            "atomic_write_text requires str; use atomic_write_bytes"
        )
    atomic_write_bytes(
        path, text.encode(encoding), mode=mode, fsync_dir=fsync_dir,
    )


def atomic_copy(src, dest):
    """Copy `src` to `dest` in one step: a failed or interrupted copy leaves
    `dest` as it was, never a truncated file."""
    fd, tmp_path = tempfile.mkstemp(prefix='.atomic_', dir=os.path.dirname(dest) or '.')
    os.close(fd)
    try:
        shutil.copy2(src, tmp_path)
        os.replace(tmp_path, dest)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


def holding(lock):
    """Decorator: run the function under `lock`. An atomic write does not stop
    two read-change-write saves of one file losing each other's change."""
    def decorate(func):
        @functools.wraps(func)
        def held(*args, **kwargs):
            with lock:
                return func(*args, **kwargs)
        return held
    return decorate


def atomic_write_json(path, data, indent=2, *, mode=0o600):
    """Write `data` as JSON to `path` atomically.

    Writes to a sibling tempfile, fsyncs, then `os.replace()` swaps it into
    place — `os.replace` is atomic on POSIX and Windows, so any reader sees
    either the old file or the new file, never a half-written one.

    Args:
        path: Destination file path.
        data: JSON-serializable object.
        indent: `json.dump` indent (default 2 to match existing style).

    Raises:
        OSError: if the directory is unwritable or the swap fails.
        TypeError: if `data` cannot be serialized.
    """
    # Delegate to atomic_write_text so JSON config writes get the same
    # mkstemp-based unique tempfile + fsync + dir-fsync as every other atomic
    # write. The previous body used a STATIC `f"{path}.tmp"` suffix — the exact
    # race atomic_write_bytes' own docstring (§ "static .tmp suffix") was added
    # to kill: two concurrent writers (multi-worker Waitress, two admins POSTing
    # scraper settings) computed the same tmp path, interleaved their writes,
    # and os.replace could publish a torn JSON blob. mkstemp gives each writer a
    # distinct tempfile, so the loser's partial write can never surface.
    # json.dumps (not json.dump) so a serialization TypeError fires before any
    # file is touched — preserves the documented Raises contract.
    # Owner-only by default (PASS-59-362): these files hold API keys and the
    # ScreenScraper password, and a 0644 rewrite undid an owner's chmod 600.
    atomic_write_text(path, json.dumps(data, indent=indent), mode=mode)
