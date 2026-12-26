"""Which files a disc sheet or a playlist names (PASS-59-237).

A .cue or .gdi names the track files of one disc, and a .m3u names the
discs of one game. The ROM tools ask here before they delete, move or
rename a file, so they never break the sheet or playlist that needs it.
"""
import os
import re
import shutil

SHEETS = ('.cue', '.gdi')

# A quoted name and its type, or else the rest of the line: an unquoted name
# runs up to the final type word and may hold spaces
# ("FILE Game Name.bin BINARY"). _unquoted_file splits that in code, as one
# pattern doing it backtracks for minutes on a long run of blanks.
_CUE_TYPES = ('BINARY', 'MOTOROLA', 'AIFF', 'WAVE', 'MP3')
_CUE_FILE = re.compile(
    r'^[ \t]*FILE[ \t]+(?:"([^"]+)"[ \t]*(\w*)|(.+))',
    re.IGNORECASE | re.MULTILINE)
# A .gdi track line: number, start sector, type, sector size, file name, offset.
_GDI_TRACK = re.compile(r'^\s*\d+\s+\d+\s+\d+\s+\d+\s+(?:"([^"]+)"|(\S+))')


def _read(path):
    try:
        # surrogateescape keeps bytes that are not UTF-8, so a name read here
        # still opens and is written back unchanged (PASS-59-280).
        # utf-8-sig drops the mark a Windows editor may put before the first line.
        with open(path, encoding='utf-8-sig', errors='surrogateescape', newline='') as f:
            return f.read()
    except OSError:
        return None


def _unquoted_file(rest):
    """(name, type) of an unquoted FILE line's text after the word FILE."""
    rest = rest.rstrip(' \t\r')
    words = rest.rsplit(None, 1)
    if len(words) == 2 and words[1].upper() in _CUE_TYPES:
        return words[0], words[1]
    return rest, ''


def cue_files(text):
    """(name, type) of each FILE line of a .cue's text, in sheet order; the
    type is upper case, or '' when the line has none."""
    found = []
    for m in _CUE_FILE.finditer(text):
        name, kind = (m.group(1), m.group(2)) if m.group(1) else _unquoted_file(m.group(3))
        found.append((name.strip(), kind.upper()))
    return found


def track_names(text, ext):
    """The track file names a sheet's text names, as written, in sheet order.
    `ext` is the sheet's extension (.cue or .gdi)."""
    if ext == '.cue':
        return [name for name, _type in cue_files(text)]
    if ext == '.gdi':
        matches = filter(None, (_GDI_TRACK.match(line) for line in text.splitlines()[1:]))
    else:
        return []
    return [m.group(1) or m.group(2) for m in matches]


def sheet_tracks(sheet):
    """Paths of the track files a .cue or .gdi names, in sheet order."""
    text = _read(sheet)
    ext = os.path.splitext(sheet)[1].lower()
    if text is None or ext not in SHEETS:
        return []
    folder = os.path.dirname(sheet)
    tracks = (os.path.join(folder, name) for name in track_names(text, ext))
    return [t for t in tracks if _inside(t, folder)]


def named_tracks(sheet):
    """The track file names a .cue or .gdi holds, as written."""
    return track_names(_read(sheet) or '', os.path.splitext(sheet)[1].lower())


def complete_tracks(sheet):
    """A sheet's track files when it names at least one and every named one is
    a file inside its folder; else []. Only then does it hold a whole disc."""
    text = _read(sheet)
    named = track_names(text or '', os.path.splitext(sheet)[1].lower())
    tracks = sheet_tracks(sheet)
    if len(tracks) != len(named) or not all(os.path.isfile(t) for t in tracks):
        return []
    return tracks


def _inside(path, folder):
    """True when `path` resolves inside `folder`. CHD conversion deletes a
    sheet's tracks, so a ../ or absolute name must not reach past the disc
    (PASS-59-280)."""
    root = os.path.realpath(folder)
    try:
        return os.path.commonpath([root, os.path.realpath(path)]) == root
    except ValueError:  # another drive on Windows
        return False


def _files_with(folder, extensions):
    try:
        with os.scandir(folder) as entries:
            return [e.path for e in entries if e.is_file()
                    and os.path.splitext(e.name)[1].lower() in extensions]
    except OSError:
        return []


def tracks_in(folder):
    """Real paths of every track a sheet in `folder` names."""
    return {os.path.realpath(t) for sheet in _files_with(folder, SHEETS)
            for t in sheet_tracks(sheet)}


def sheets_naming(path):
    """The sheets in the file's folder or the one above that name it as a
    track."""
    target = os.path.realpath(path)
    here = os.path.dirname(os.path.abspath(path))
    return [sheet for folder in dict.fromkeys((here, os.path.dirname(here)))
            for sheet in _files_with(folder, SHEETS)
            if target in {os.path.realpath(t) for t in sheet_tracks(sheet)}]


def disc_order(name):
    """Sort key that compares the numbers in a name as numbers, so Disk 2
    comes before Disk 10 (PASS-59-845)."""
    return [int(part) if i % 2 else part
            for i, part in enumerate(re.split(r'(\d+)', name))]


def write_new_playlist(m3u_path, text):
    """Write a .m3u that does not exist yet. A failed write leaves no part of
    it, which would block the next try (PASS-59-845)."""
    f = open(m3u_path, 'x', encoding='utf-8', errors='surrogateescape')
    try:
        with f:
            f.write(text)
    except Exception:
        os.remove(m3u_path)
        raise


def playlist_entry(line):
    """The path one .m3u line names, relative to the playlist; '' for a blank
    or comment line, or one naming a `._` file, which macOS writes beside a
    real one and is never a disc (PASS-59-847). Every reader of a playlist line asks here: a first line
    may carry a byte-order mark, and a playlist made on Windows uses
    backslashes (PASS-59-845)."""
    entry = line.lstrip(chr(0xfeff)).strip()
    if not entry or entry.startswith('#'):
        return ''
    entry = os.path.normpath(entry.replace('\\', '/'))
    return '' if os.path.basename(entry).startswith('._') else entry


def _playlist_entries(m3u):
    """(line, entry path) for each disc line of a .m3u."""
    text = _read(m3u) or ''
    folder = os.path.dirname(m3u)
    for line in text.splitlines(keepends=True):
        entry = playlist_entry(line)
        if entry:
            yield line, os.path.join(folder, entry)


def playlist_discs(m3u):
    """The disc paths a .m3u lists, in order, whether or not they exist."""
    return [path for _line, path in _playlist_entries(m3u)]


def playlist_reads_as(m3u, extensions):
    """Whether a .m3u is the game itself on a system whose list lacks .m3u:
    it names at least one file, and each is there and of a listed type, as
    with the tape sides of a ZX Spectrum game (PASS-59-847)."""
    discs = playlist_discs(m3u)
    return bool(discs) and all(
        os.path.splitext(d)[1].lower() in extensions and os.path.isfile(d) for d in discs)


def _listed_in(folder):
    """{m3u: set of real paths it lists} for each playlist in `folder`."""
    return {m3u: {os.path.realpath(p) for _l, p in _playlist_entries(m3u)}
            for m3u in sorted(_files_with(folder, ('.m3u',)))}


def playlists_naming(path, cache=None):
    """The .m3u files in the file's folder or the one above that list it.
    Pass one dict as `cache` across calls to read each folder's playlists
    once (PASS-59-380: deleting many files)."""
    target = os.path.realpath(path)
    here = os.path.dirname(os.path.abspath(path))
    found = []
    for folder in dict.fromkeys((here, os.path.dirname(here))):
        if cache is None:
            listed = _listed_in(folder)
        else:
            if folder not in cache:
                cache[folder] = _listed_in(folder)
            listed = cache[folder]
        found.extend(m3u for m3u, paths in listed.items() if target in paths)
    return found


def repoint_playlists(old, new):
    """Make every playlist that lists `old` list `new` instead. Where that
    would list `new` twice in a row (a .cue and its track both become one
    .chd), it is listed once."""
    target = os.path.realpath(old)
    replacement = os.path.realpath(new)
    for m3u in playlists_naming(old):
        text = _read(m3u)
        if text is None:
            continue  # never write a playlist that could not be read
        folder = os.path.dirname(m3u)
        out = []
        previous = None  # the disc the last kept disc line names
        for line in text.splitlines(keepends=True):
            entry = playlist_entry(line)
            if entry:
                disc = os.path.realpath(os.path.join(folder, entry))
                if disc == target:
                    ending = line[len(line.rstrip('\r\n')):]
                    line = os.path.relpath(new, folder).replace(os.sep, '/') + ending
                    disc = replacement
                if disc == replacement == previous:
                    continue
                previous = disc
            out.append(line)
        _replace_playlist(m3u, ''.join(out))


def _replace_playlist(m3u, text):
    """Write beside it and swap, so a failed write leaves the old list."""
    tmp = m3u + '.retrodb-tmp'
    try:
        with open(tmp, 'w', encoding='utf-8', errors='surrogateescape',
                  newline='') as f:
            f.write(text)
        shutil.copymode(m3u, tmp)
        os.replace(tmp, m3u)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


# "(Disc 2)", or "(2 Install Disc)" as some sets name it.
_DISC_NUMBERS = (re.compile(r'\((?:dis[ck]|cd)\s*(\d+)', re.IGNORECASE),
                 re.compile(r'\((\d+)\s+[a-z]', re.IGNORECASE))


def _disc_number(path):
    name = os.path.basename(path)
    found = next(filter(None, (p.search(name) for p in _DISC_NUMBERS)), None)
    return int(found.group(1)) if found else None


def _pair_discs(missing, files):
    """{missing path: the file it must be now}, by name, else by disc number
    where both sides hold the same numbers once each; {} when unsure."""
    by_name = {os.path.basename(f).lower(): f for f in files}
    pairs = {m: by_name.get(os.path.basename(m).lower()) for m in missing}
    if all(pairs.values()):
        return pairs
    if len(missing) != len(files):
        return {}
    old = {_disc_number(m): m for m in missing}
    new = {_disc_number(f): f for f in files}
    if None in old or len(old) != len(missing) or old.keys() != new.keys():
        return {}
    return {old[n]: new[n] for n in old}


def playlist_repair(m3u):
    """{missing disc path: the file that holds it now} for a playlist whose
    files or folder were renamed, or {} when that is not certain
    (PASS-59-848). Looks in the folder that shares the playlist's name, then
    in the folders the playlist names."""
    discs = list(dict.fromkeys(playlist_discs(m3u)))
    missing = [d for d in discs if not os.path.exists(d)]
    if not missing:
        return {}
    home = os.path.dirname(m3u)
    listed = {os.path.realpath(d) for d in discs}
    types = {os.path.splitext(d)[1].lower() for d in missing}
    for folder in dict.fromkeys([os.path.splitext(m3u)[0], *map(os.path.dirname, missing)]):
        if os.path.realpath(folder) == os.path.realpath(home) or not _inside(folder, home):
            continue
        files = [f for f in _files_with(folder, types)
                 if os.path.realpath(f) not in listed and not os.path.basename(f).startswith('._')]
        pairs = _pair_discs(missing, files)
        if pairs:
            return pairs
    return {}


def repair_playlist(m3u, pairs):
    """Rewrite a playlist's lines for the discs in `pairs` (playlist_repair)."""
    text = _read(m3u)
    if text is None:
        raise OSError(f'{m3u} could not be read')
    folder = os.path.dirname(m3u)
    out = []
    for line in text.splitlines(keepends=True):
        entry = playlist_entry(line)
        new = pairs.get(os.path.join(folder, entry)) if entry else None
        if new:
            line = os.path.relpath(new, folder).replace(os.sep, '/') + line[len(line.rstrip('\r\n')):]
        out.append(line)
    _replace_playlist(m3u, ''.join(out))


def rename_disc(old, new):
    """Rename a ROM file; a playlist that listed it lists the new name."""
    os.rename(old, new)
    repoint_playlists(old, new)
