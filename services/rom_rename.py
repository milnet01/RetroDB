"""Rename a game's file on disk and keep the database pointing at it.

The Reports page and the game page both rename through here, so both move
a playlist's folder with its .m3u, and both undo every file change when a
later step fails (PASS-59-370, PASS-59-416). A game left naming a missing
file is deleted by Clean Missing ROMs, so a half-done rename is never kept.
"""
import logging
import os
import threading

from flask_babel import gettext as _

from services.database import get_db_with_context
from services.disc_files import playlist_entry, rename_disc

logger = logging.getLogger(__name__)

# One rename at a time: os.rename overwrites on Linux and macOS, so two renames
# to one name must not both pass the "is it taken?" check.
_renaming = threading.Lock()


class RenameRefused(Exception):
    """A rename that did not happen; every file is as it was."""

    def __init__(self, message, status=400):
        super().__init__(message)
        self.message = message
        self.status = status


def _undo(done):
    """Put back what `done` records: 'file' and 'folder' (old, new) pairs,
    and 'contents', the (path, text) of each playlist before its rewrite."""
    def write_back():
        for path, text in done['contents']:
            _replace_text(path, text)

    # Each step on its own, so one that fails does not stop the others.
    steps = (('file', lambda: rename_disc(done['file'][1], done['file'][0])),
             ('contents', write_back),
             ('folder', lambda: os.rename(done['folder'][1], done['folder'][0])))
    for key, step in steps:
        if key in done:
            try:
                step()
            except OSError as e:
                logger.error(f"Could not undo the {key} change of a rename: {done[key]}: {e}")


def _record(game_id, new_path, done):
    """Point the game, and the disc games inside a renamed playlist folder,
    at their new paths in one transaction. False when the database refused."""
    try:
        with get_db_with_context() as conn:
            if 'folder' in done:
                old, new = (p + os.sep for p in done['folder'])
                conn.execute("UPDATE games SET rom_path = ? || substr(rom_path, ?) "
                             "WHERE substr(rom_path, 1, ?) = ?",
                             (new, len(old) + 1, len(old), old))
            conn.execute("UPDATE games SET rom_path = ? WHERE id = ?", (new_path, game_id))
        return True
    except Exception as e:
        logger.error(f"Rename undone, the database refused it: {e}")
        return False


def _replace_text(path, text):
    """Write `text` to a temporary file that then replaces `path`, so a failed
    write leaves the old file whole. Bytes that are not UTF-8 are kept."""
    tmp = path + '.renaming'
    try:
        with open(tmp, 'w', encoding='utf-8', errors='surrogateescape', newline='') as f:
            f.write(text)
        os.replace(tmp, path)
    except OSError:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def _rewrite_playlist(m3u_path, old_base, new_base):
    """Point the playlist's lines at a renamed folder; returns the old text,
    or None when no line named it. A line names the folder when the path it
    names starts with it; only that name changes, so the line keeps its own
    form."""
    with open(m3u_path, encoding='utf-8', errors='surrogateescape', newline='') as f:
        text = f.read()
    lines = []
    for line in text.splitlines(keepends=True):
        if playlist_entry(line).startswith(old_base + os.sep):
            line = line.replace(old_base, new_base, 1)
        lines.append(line)
    new_text = ''.join(lines)
    if new_text == text:
        return None
    _replace_text(m3u_path, new_text)
    return text


def _repoint_folder(folder, old_base, new_base, rewritten):
    """Rewrite every playlist in `folder` that lists files in the renamed
    folder, adding (path, old text) to `rewritten` as each one changes."""
    for entry in sorted(os.listdir(folder)):
        path = os.path.join(folder, entry)
        if entry.lower().endswith('.m3u') and os.path.isfile(path):
            old_text = _rewrite_playlist(path, old_base, new_base)
            if old_text is not None:
                rewritten.append((path, old_text))


def rename_game_file(game_id, old_path, new_path):
    """Rename `old_path` to `new_path` in the same folder and record it.

    The caller has already checked the new name. A .m3u takes the folder of
    the same name with it, and its lines are rewritten to match. Raises
    RenameRefused, with every file put back, when any step fails.
    """
    with _renaming:
        _rename_game_file(game_id, old_path, new_path)


def _rename_game_file(game_id, old_path, new_path):
    if (new_path != old_path and os.path.exists(new_path)
            and not os.path.samefile(new_path, old_path)):
        raise RenameRefused(_('A file with that name already exists'))
    done = {}
    if old_path.lower().endswith('.m3u'):
        folder = os.path.dirname(old_path)
        old_base = os.path.splitext(os.path.basename(old_path))[0]
        new_base = os.path.splitext(os.path.basename(new_path))[0]
        old_folder = os.path.join(folder, old_base)
        new_folder = os.path.join(folder, new_base)
        if os.path.isdir(old_folder) and new_folder != old_folder:
            # samefile, not !=: on a case-insensitive filesystem (Windows,
            # macOS) a case-only rename finds its own source "existing".
            if os.path.exists(new_folder) and not os.path.samefile(new_folder, old_folder):
                raise RenameRefused(_('A folder with the new name already exists'))
            try:
                os.rename(old_folder, new_folder)
                done['folder'] = (old_folder, new_folder)
                done['contents'] = []
                _repoint_folder(folder, old_base, new_base, done['contents'])
            except OSError as e:
                logger.error(f"Playlist rename of {old_path} undone: {e}")
                _undo(done)
                raise RenameRefused(_('Failed to rename file'), 500) from e

    if new_path != old_path:
        try:
            rename_disc(old_path, new_path)
            done['file'] = (old_path, new_path)
        except OSError as e:
            # rename_disc moves the file, then repoints playlists naming
            # it; a failure in the second step leaves the file moved.
            if os.path.lexists(new_path) and not os.path.lexists(old_path):
                done['file'] = (old_path, new_path)
            logger.error(f"Rename of {old_path} failed: {e}")
            _undo(done)
            raise RenameRefused(_('Failed to rename file'), 500) from e

    if done and not _record(game_id, new_path, done):
        _undo(done)
        raise RenameRefused(_('Failed to rename file'), 500)
    logger.info(f"Renamed ROM: {old_path} -> {new_path}")
