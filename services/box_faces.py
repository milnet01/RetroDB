"""Slipcase box faces for a game (PASS-59-142).

An editor imports a Slipcase box file (`S.box.json`, format
`slipcase-box` version 1, Slipcase `docs/specs/SLIP-0104-turnable-3d-box.md`
§ 4.1) with its face pictures, and the case's shape when the file gives one
(SLIP-0125 § 4.1, PASS-59-231). The faces are stored as WebP in
`<IMAGE_PATH>/box_faces/` and described by the JSON in `games.box_faces`.
`boxart_3d` is never touched. Contract: `docs/specs/PASS-59-142-box-file-import.md`.

RetroDB also builds a record itself from a game's scans (PASS-59-326,
`services/box3d/build.py`), marked `source: auto`. An import replaces a built
record without asking, and Clear removes one; an imported record is never
written over by a build.
"""

import io
import json
import logging
import math
import os
import re
import secrets

import config
from services.box3d import FACE_HEIGHT
from services.database import execute, query
from services.game_media_service import MAX_IMAGE_SIZE, _validate_image_bytes
from services.security import safe_file_path

logger = logging.getLogger(__name__)

FACES = ('front', 'spine', 'back', 'edge', 'top', 'bottom')
REQUIRED_FACES = ('front', 'spine')
COLOURS = ('top', 'bottom', 'edge')
SIZES = ('width_mm', 'height_mm', 'depth_mm')
# The case's shape (Slipcase SLIP-0125 § 4.1): the first two keys are
# required; a missing lip, seam or recess key means 0, but a missing
# recess_end_radius_mm means half the recess's height: half-round ends.
# lip_side_width_mm is RetroDB's (PASS-59-329): 0 means lip_width_mm.
SHAPE_KEYS = ('corner_radius_mm', 'edge_radius_mm', 'lip_width_mm', 'lip_height_mm',
              'lip_side_width_mm',
              'seam_width_mm', 'seam_depth_mm', 'recess_length_mm',
              'recess_height_mm', 'recess_depth_mm', 'recess_end_radius_mm',
              'recess_offset_mm')
SHAPE_REQUIRED = ('corner_radius_mm', 'edge_radius_mm')
# The one key that may be below 0: a recess below the side's middle.
SHAPE_SIGNED = ('recess_offset_mm',)

MAX_BOX_FILE_SIZE = 64 * 1024
TARGET_HEIGHT = FACE_HEIGHT   # the front's height after import; never enlarged
WEBP_QUALITY = 85             # services/image_utils.py stores WebP at 85
RECORD_VERSION = 1            # this record's own version, not the box file's
BUILT_SOURCE = 'auto'         # `source` of a record RetroDB built (PASS-59-326)

_COLOUR_RE = re.compile(r'^#[0-9A-Fa-f]{6}$')


class BoxImportError(Exception):
    """An import refused before anything was written. `code` is the stable
    reason the route and the page switch on; `detail` says which rule."""

    def __init__(self, code, detail=''):
        super().__init__(f'{code}: {detail}' if detail else code)
        self.code = code
        self.detail = detail


def is_built(record):
    """Whether a stored record was built by RetroDB from scans (PASS-59-326),
    not imported from Slipcase. A record without `source` is an import."""
    return isinstance(record, dict) and record.get('source') == BUILT_SOURCE


def faces_dir():
    return os.path.join(config.IMAGE_PATH, 'box_faces')


# ---------------------------------------------------------------------------
# Reading the stored record
# ---------------------------------------------------------------------------

def stored_record(value):
    """The parsed games.box_faces value, or None when NULL or unreadable."""
    if not value:
        return None
    try:
        record = json.loads(value)
    except (TypeError, ValueError):
        return None
    if not isinstance(record, dict) or not isinstance(record.get('faces'), dict):
        return None
    return record


def _face_path(name):
    """Absolute path of a stored face, or None when the name would leave the
    faces folder or is a symlink (INV-5)."""
    return safe_file_path(faces_dir(), name)


def faces_for(game_row):
    """The game's stored box record with a `urls` map added, or None when it
    has none, it does not parse, or its front or spine file is missing."""
    try:
        value = game_row['box_faces']
    except (KeyError, IndexError):  # a dict / sqlite3.Row without the column
        value = None
    record = stored_record(value)
    if record is None:
        return None
    faces = record['faces']
    for face in REQUIRED_FACES:
        path = _face_path(faces.get(face))
        if path is None or not os.path.isfile(path):
            return None
    record['urls'] = {
        face: f'images/box_faces/{faces[face]}' if faces.get(face) else None
        for face in FACES
    }
    # The shop's hanging tab, for the viewer to draw: looked up by case name
    # as the page loads, so boxes built or imported before have it too.
    from services.box3d.cases import CASE_TYPES
    case = record.get('case')
    known = CASE_TYPES.get(case.get('name')) if isinstance(case, dict) else None
    record['hanging_tab'] = bool(known and known.hanging_tab)
    # Whether its bare plastic is clear (a PS3 Greatest Hits case is not);
    # None for a case type RetroDB does not know.
    record['clear_case'] = known.clear if known else None
    # 'disc' or 'cartridge', for what the viewer draws inside; None for a
    # case type RetroDB does not know, which the viewer then guesses by name.
    record['holds'] = known.holds if known else None
    # 'jewel', 'carton' or 'keep': how it opens. None the same way.
    record['opens'] = known.opens if known else None
    # How many discs the open case holds (a GameCube's flap, PASS-59-329),
    # read from the game's .m3u playlist as the page loads.
    from services.box3d.build import disc_count
    try:
        rom_path = game_row['rom_path']
    except (KeyError, IndexError):
        rom_path = None
    record['discs'] = disc_count(rom_path)
    return record


# ---------------------------------------------------------------------------
# Checking the box file (SLIP-0104 § 4.1's reading rules)
# ---------------------------------------------------------------------------

def _read(upload, limit):
    """The bytes of one upload, read only up to `limit` + 1 so an oversized
    file is detected without loading it whole. `upload` is bytes or a file
    object (a werkzeug FileStorage)."""
    if isinstance(upload, (bytes, bytearray)):
        return bytes(upload)
    stream = getattr(upload, 'stream', upload)
    return stream.read(limit + 1)


def _plain_name(name):
    return (isinstance(name, str) and name not in ('', '.', '..')
            and '/' not in name and '\\' not in name and not name.startswith('.'))


def _size(case, key):
    value = case.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 < value <= 1000:
        raise BoxImportError('bad_box_file', f'case.{key} is not a size above 0 and at most 1000')
    return value


def _section(data, key):
    value = data.get(key)
    if not isinstance(value, dict):
        raise BoxImportError('bad_box_file', f'{key} is missing')
    return value


def _shape(data, case):
    """The `shape` section by SLIP-0125 § 4.1's rules, every key in mm, or
    None for a flat box. A shape breaking any rule is dropped whole; it
    never refuses the file."""
    shape = data.get('shape')
    if not isinstance(shape, dict) or any(key not in shape for key in SHAPE_REQUIRED):
        return None
    s = {}
    for key in SHAPE_KEYS:
        if key == 'recess_end_radius_mm' and key not in shape:
            continue    # filled in below, once the shape is known not to be flat
        value = shape.get(key, 0)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None
        try:
            finite = math.isfinite(value)   # OverflowError on a huge int
        except OverflowError:
            return None
        if not finite or (value < 0 and key not in SHAPE_SIGNED):
            return None
        s[key] = value
    if not any(s.values()):
        return None
    s.setdefault('recess_end_radius_mm', s['recess_height_mm'] / 2)
    width, height, depth = case['width_mm'], case['height_mm'], case['depth_mm']
    side = min(width, height) / 4
    corner, edge = s['corner_radius_mm'], s['edge_radius_mm']
    lip_w, lip_h = s['lip_width_mm'], s['lip_height_mm']
    lip_side = s['lip_side_width_mm'] or lip_w
    if (corner > side or lip_w > side or lip_side > side or edge > depth / 4
            or lip_h > depth / 8 or s['seam_width_mm'] > depth / 8
            or s['seam_depth_mm'] > s['seam_width_mm']
            or (lip_h > 0 and (lip_w == 0 or lip_w < edge or lip_side < edge))
            or (s['recess_length_mm'] + 2 * abs(s['recess_offset_mm'])
                >= height - 2 * max(corner, lip_w))
            or s['recess_end_radius_mm'] > s['recess_height_mm'] / 2
            or s['recess_depth_mm'] > side
            or (s['recess_height_mm'] > 0
                and (s['recess_length_mm'] <= s['recess_height_mm']
                     or s['recess_height_mm'] <= s['seam_width_mm']))
            or s['recess_height_mm'] / 2 >= depth / 2 - lip_h - edge):
        return None
    return s


def _parse_box_file(raw):
    """Check the description and return (case, colours, face names, shape)."""
    if len(raw) > MAX_BOX_FILE_SIZE:
        raise BoxImportError('bad_json', 'the box file is larger than 64 KB')
    try:
        data = json.loads(raw.decode('utf-8'))
    except (UnicodeDecodeError, ValueError, RecursionError) as e:
        # RecursionError: a deeply nested file within the 64 KB limit
        raise BoxImportError('bad_json', str(e) or 'too deeply nested') from e
    if not isinstance(data, dict):
        raise BoxImportError('bad_json', 'the box file is not a JSON object')
    if data.get('format') != 'slipcase-box':
        raise BoxImportError('bad_box_file', 'format is not slipcase-box')
    version = data.get('version')
    if type(version) is not int or version != 1:
        raise BoxImportError('bad_box_file', f'unsupported version {version!r}')

    case_in = _section(data, 'case')
    name = case_in.get('name')
    if not isinstance(name, str) or not name:
        raise BoxImportError('bad_box_file', 'case.name is not text')
    case = {'name': name, **{key: _size(case_in, key) for key in SIZES}}

    colours_in = _section(data, 'colours')
    colours = {}
    for key in COLOURS:
        value = colours_in.get(key)
        if not isinstance(value, str) or not _COLOUR_RE.fullmatch(value):
            raise BoxImportError('bad_box_file', f'colours.{key} is not #RRGGBB')
        colours[key] = value.upper()

    faces_in = _section(data, 'faces')
    for face in REQUIRED_FACES:
        if faces_in.get(face) is None:
            raise BoxImportError('bad_box_file', f'faces.{face} is null')
    names = {face: faces_in.get(face) for face in FACES}
    bad = [face for face, value in names.items() if value is not None and not _plain_name(value)]
    if bad:
        raise BoxImportError('bad_face_name', ', '.join(bad))
    return case, colours, names, _shape(data, case)


# ---------------------------------------------------------------------------
# Converting the pictures
# ---------------------------------------------------------------------------

def _open_face(raw, face, edge_colour):
    """Decode one picture as RGB, flattening any transparency onto the edge
    colour as Slipcase does."""
    from PIL import Image
    if len(raw) > MAX_IMAGE_SIZE:
        raise BoxImportError('face_too_large', face)
    if not _validate_image_bytes(raw):
        raise BoxImportError('bad_image', face)
    try:
        with Image.open(io.BytesIO(raw)) as im:
            im.load()
            if im.mode in ('RGBA', 'LA') or (im.mode == 'P' and 'transparency' in im.info):
                rgba = im.convert('RGBA')
                flat = Image.new('RGB', rgba.size, edge_colour)
                flat.paste(rgba, mask=rgba.getchannel('A'))
                return flat
            return im.convert('RGB')
    except BoxImportError:
        raise
    except Exception as e:  # Pillow raises many types on a broken file
        raise BoxImportError('bad_image', face) from e


def _encode_faces(pictures, colours):
    """Scale every face by the one factor that brings the front to
    TARGET_HEIGHT (never enlarging), and encode each to WebP bytes."""
    from PIL import Image
    edge = colours['edge']
    images = {face: _open_face(raw, face, edge) for face, raw in pictures.items()}
    scale = min(1.0, TARGET_HEIGHT / images['front'].height)
    encoded = {}
    for face, im in images.items():
        if scale < 1.0:
            size = (max(1, round(im.width * scale)), max(1, round(im.height * scale)))
            im = im.resize(size, Image.LANCZOS)
        try:
            encoded[face] = to_webp(im)
        except (OSError, ValueError) as e:   # e.g. a side past WebP's 16383 px
            raise BoxImportError('bad_image', face) from e
    return encoded


def to_webp(im):
    """One face picture as stored WebP bytes."""
    buf = io.BytesIO()
    im.save(buf, 'WEBP', quality=WEBP_QUALITY)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Import and removal
# ---------------------------------------------------------------------------

def _delete_faces(record):
    """Delete the files a record names. Names outside the faces folder and
    symlinks are skipped and logged, never followed (INV-5)."""
    if not record:
        return
    for face in FACES:
        name = record.get('faces', {}).get(face)
        if not name:
            continue
        path = _face_path(name)
        if path is None:
            logger.warning(f'Box face {name!r} not deleted: outside {faces_dir()} or a symlink')
            continue
        try:
            os.remove(path)
        except FileNotFoundError:
            pass
        except OSError as e:
            logger.warning(f'Could not delete box face {path}: {e}')


def import_box_file(game_id, uploads, replace=False):
    """Store the faces of the one `.box.json` among `uploads` (base name →
    bytes or file object) for `game_id`. Only the box file and the pictures
    it names are read, so the editor may pick a whole folder. Every check runs before anything is written; a
    failure raises BoxImportError and leaves disk and row unchanged.
    Returns the stored record as faces_for gives it."""
    box_files = [name for name in uploads if name.lower().endswith('.box.json')]
    if not box_files:
        raise BoxImportError('no_box_file')
    if len(box_files) > 1:
        raise BoxImportError('two_box_files', ', '.join(sorted(box_files)))
    case, colours, names, shape = _parse_box_file(_read(uploads[box_files[0]], MAX_BOX_FILE_SIZE))

    missing = [names[face] for face in FACES if names[face] and names[face] not in uploads]
    if missing:
        raise BoxImportError('missing_face', ', '.join(missing))
    # Each upload is read once: two faces may name the same picture, and a
    # file object read twice gives nothing the second time.
    read = {name: _read(uploads[name], MAX_IMAGE_SIZE)
            for name in {names[face] for face in FACES if names[face]}}
    pictures = {face: read[names[face]] for face in FACES if names[face]}
    encoded = _encode_faces(pictures, colours)

    game = query('SELECT id, box_faces FROM games WHERE id = ?', (game_id,), one=True)
    if not game:
        raise BoxImportError('not_found')
    old = stored_record(game['box_faces'])
    # A box RetroDB built from scans is replaced without asking (PASS-59-326 §4.6).
    if faces_for(game) is not None and not replace and not is_built(old):
        raise BoxImportError('exists')

    record = {'version': RECORD_VERSION, 'case': case, 'colours': colours}
    if shape is not None:
        record['shape'] = shape
    record = store_faces(game_id, encoded, record, old)
    logger.info(f'Imported box faces for game {game_id}: '
                f'{", ".join(f for f in FACES if record["faces"][f])}')
    return faces_for({'box_faces': json.dumps(record)})


_ANY = object()


def store_faces(game_id, encoded, record, old, expected=_ANY):
    """Write `encoded` (face -> WebP bytes) under a new token, store `record`
    with their names as the game's row, then delete the files of `old`, the
    record it replaces. A failed write deletes what it wrote, leaves the row
    unchanged and raises BoxImportError('write_failed'). Returns the record.

    With `expected`, the row is written only while its box_faces still holds
    that value; otherwise what was written is deleted and None returned."""
    from services.atomic_io import atomic_write_bytes
    token = secrets.token_hex(4)
    stored = {face: None for face in FACES}
    written = []
    try:
        for face, data in encoded.items():
            filename = f'{game_id}_{face}_{token}.webp'
            path = os.path.join(faces_dir(), filename)
            os.makedirs(faces_dir(), exist_ok=True)
            atomic_write_bytes(path, data)
            written.append(path)
            stored[face] = filename
        record = {**record, 'faces': stored}
        value = json.dumps(record)
        if expected is _ANY:
            execute('UPDATE games SET box_faces = ? WHERE id = ?', (value, game_id))
        else:
            execute('UPDATE games SET box_faces = ? WHERE id = ? AND box_faces IS ?',
                    (value, game_id, expected))
    except Exception as e:
        for path in written:
            try:
                os.remove(path)
            except OSError:
                pass
        logger.error(f'Box faces for game {game_id} failed while writing: {e}')
        raise BoxImportError('write_failed', str(e)) from e

    # The new names carry a fresh token, so the row holds this value only
    # when this write landed.
    if expected is not _ANY:
        now = query('SELECT box_faces FROM games WHERE id = ?', (game_id,), one=True)
        if now is None or now['box_faces'] != value:
            _delete_faces(record)
            return None

    # Only now, with the row pointing at the new files, drop the old ones.
    # A failed delete leaks a file under a live game's prefix; it never
    # leaves the row naming a missing face.
    _delete_faces(old)
    return record


def remove_box_faces(game_id):
    """Clear the game's faces: the column first, then the files. Returns
    whether there was a record to remove."""
    game = query('SELECT id, box_faces FROM games WHERE id = ?', (game_id,), one=True)
    if not game:
        raise BoxImportError('not_found')
    if game['box_faces'] is None:
        return False
    execute('UPDATE games SET box_faces = NULL WHERE id = ?', (game_id,))
    # An unreadable record names no files, but its faces still carry this
    # game's id, so the orphan sweep would never remove them.
    delete_faces_of(game)
    return True


def remove_if_built(row):
    """Clear (PASS-59-326 §4.6): remove the box RetroDB built for a games row,
    its column then its files, and leave an imported one. The UPDATE matches
    the value read, so a box imported since is kept."""
    value = row['box_faces'] if 'box_faces' in row.keys() else None
    record = stored_record(value)
    if not is_built(record):
        return False
    execute('UPDATE games SET box_faces = NULL WHERE id = ? AND box_faces = ?', (row['id'], value))
    _delete_faces(record)
    return True


def file_names(value):
    """Every file name a stored box record names."""
    record = stored_record(value)
    return [name for name in record['faces'].values() if name] if record else []


def delete_faces_of(row):
    """Delete the face files `row`, a games row read earlier, names. Its game
    has just been deleted, or lives on with its box_faces cleared
    (remove_box_faces). The orphan sweep cannot do this: a live game's id, or
    a new game given the same one, protects every file with that prefix."""
    if 'box_faces' not in row.keys() or row['box_faces'] is None:
        return
    old = stored_record(row['box_faces'])
    if old is None:
        for name in _faces_of_game(row['id']):
            _delete_faces({'faces': {name.split('_')[1]: name}})
    else:
        _delete_faces(old)


def _faces_of_game(game_id):
    """The face files in faces_dir() written for `game_id`
    (`<id>_<face>_<token>.webp`)."""
    try:
        names = os.listdir(faces_dir())
    except OSError:
        return []
    return [name for name in names
            if name.endswith('.webp') and name.split('_')[0] == str(game_id)
            and len(name.split('_')) == 3 and name.split('_')[1] in FACES]
