# =============================================================================
# RETRODB - The museum shipped with the app (PASS-59-181)
# =============================================================================
# data/museum_seed.json carries the museum for every console RetroDB knows:
# history, summary, top games and facts, plus the controllers, whose photos
# ship in static/images/controllers/. A new install shows a full museum with
# no download and no AI. scripts/export_museum_seed.py writes the file.
#
# Fill-only for the consoles: stored text and an editor's corrected facts
# (facts_manual = 1) are never replaced. Controllers and peripherals are kept
# up to date (PASS-59-350): each shipped one has a catalog_id, and a release
# corrects any that nobody edited (controllers.edited = 0). An edited one is
# left alone, and one an editor deleted (controllers_removed) stays deleted.
# Runs at startup (app.py) and after a scan adds systems.
# =============================================================================

import filecmp
import json
import logging
import os
import shutil
import sqlite3

import config
from services.atomic_io import atomic_copy

logger = logging.getLogger(__name__)

SEED_PATH = os.path.join(config.BASE_DIR, 'data', 'museum_seed.json')
SEEDED_BY = 'retrodb'
FACTS = ('discontinued', 'units_sold', 'launch_price', 'rival')

_FILL_FACTS = ',\n'.join(
    f"{k} = CASE WHEN facts_manual = 1 THEN {k} ELSE COALESCE({k}, excluded.{k}) END"
    for k in FACTS)
_COLUMNS = ('system_id', 'history', 'summary', 'top_games', 'generated_by', *FACTS)
_UPSERT = f"""
    INSERT INTO system_museum ({', '.join(_COLUMNS)})
    VALUES ({', '.join('?' * len(_COLUMNS))})
    ON CONFLICT(system_id) DO UPDATE SET
        history = COALESCE(NULLIF(history, ''), excluded.history),
        summary = COALESCE(NULLIF(summary, ''), excluded.summary),
        top_games = COALESCE(NULLIF(NULLIF(top_games, ''), '[]'), excluded.top_games),
        {_FILL_FACTS}
"""


def load_seed(path=SEED_PATH):
    """The shipped museum, or None when the file is missing or unreadable."""
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        logger.warning("Museum seed not loaded from %s: %s", path, e)
        return None


def _seed_systems(conn, systems, folder_ids):
    for folder, item in systems.items():
        system_id = folder_ids.get(folder)
        if system_id is None:
            continue
        top_games = json.dumps(item.get('top_games') or [], ensure_ascii=False)
        conn.execute(_UPSERT, (system_id, item.get('history'), item.get('summary'),
                               top_games, SEEDED_BY, *(item.get(k) for k in FACTS)))


# What a release may correct on a controller nobody edited.
CONTROLLER_FIELDS = ('name', 'kind', 'manufacturer', 'release_year', 'description',
                     'button_layout', 'photo_credit')
# What a person could have changed before catalog ids existed (kind and
# photo_credit came with them), so what adoption compares.
EDITABLE_FIELDS = ('name', 'manufacturer', 'release_year', 'description', 'button_layout')


def _shipped_photo(name):
    return bool(name) and os.path.isfile(os.path.join(config.STATIC_PATH, 'images', 'controllers', name))


def _photo_for(controller_id, item):
    """The photo name for a stored controller. Stored under its shipped id, it
    uses the shipped photo as it is; under another id it gets a copy named for
    that id in the user's folder, which is searched first."""
    name = item.get('image')
    if not _shipped_photo(name):
        return None
    # Under its shipped id, or a catalogue photo whose name is not an id at
    # all (PASS-59-350), the shipped file is used as it is.
    if item.get('key') is None or controller_id == item['key']:
        return name
    own = f"{controller_id}{os.path.splitext(name)[1]}"
    folder = os.path.join(config.IMAGE_PATH, 'controllers')
    source = os.path.join(config.STATIC_PATH, 'images', 'controllers', name)
    target = os.path.join(folder, own)
    try:
        # A file already there is someone's photo, or in a source install a
        # shipped one: never written over (PASS-59-372).
        if os.path.exists(target):
            if filecmp.cmp(source, target, shallow=False):
                return own
            logger.warning("Museum seed: photo for controller %s not copied: %s exists",
                           controller_id, target)
            return None
        os.makedirs(folder, exist_ok=True)
        atomic_copy(source, target)
    except OSError as e:
        logger.warning("Museum seed: photo for controller %s not copied: %s", controller_id, e)
        return None
    return own


def _values(item):
    """The item's stored form of CONTROLLER_FIELDS."""
    credit = item.get('photo_credit')
    return {
        'name': item['name'], 'kind': item.get('kind') or 'controller',
        'manufacturer': item.get('manufacturer'), 'release_year': item.get('release_year'),
        'description': item.get('description'), 'button_layout': item.get('button_layout'),
        'photo_credit': json.dumps(credit, ensure_ascii=False, sort_keys=True) if credit else None,
    }


def _add_controller(conn, item, folder_ids):
    values = _values(item)
    columns = ['system_id', 'sort_order', 'catalog_id', *values]
    fields = [folder_ids.get(item.get('system')), item.get('sort_order') or 0,
              item.get('catalog_id'), *values.values()]
    key = item.get('key')
    if key is not None and not conn.execute("SELECT 1 FROM controllers WHERE id = ?", (key,)).fetchone():
        columns.insert(0, 'id')
        fields.insert(0, key)
    controller_id = conn.execute(
        f"INSERT INTO controllers ({', '.join(columns)}) VALUES ({', '.join('?' * len(fields))})",
        fields).lastrowid
    photo = _photo_for(controller_id, item)
    if photo:
        conn.execute("UPDATE controllers SET image = ? WHERE id = ?", (photo, controller_id))
    if not _shows_shipped(photo, item):
        conn.execute("UPDATE controllers SET photo_credit = NULL WHERE id = ?", (controller_id,))
    return controller_id


def _differs(row, values, fields=CONTROLLER_FIELDS):
    return any(row[k] != values[k] for k in fields)


def _seed_photo(row, item, shipped):
    """Whether the row's photo is one the seed gave it: a name the seed ships.
    A name that is the row's own id is a photo saved for it (a fetch or an
    upload), since in a source install the user's photos and the shipped ones
    share a folder, unless the row is stored under that shipped key."""
    name = row['image']
    return name in shipped and (os.path.splitext(name)[0] != str(row['id'])
                                or item.get('key') == row['id'])


def _shows_shipped(name, item):
    """Whether the picture `name` is the item's shipped photo, which its credit
    belongs to: the same picture as the shipped file, user folder first. The
    image tools may have saved it again at another size or quality."""
    shipped = item.get('image')
    if not name or not _shipped_photo(shipped):
        return False
    folder = os.path.join(config.STATIC_PATH, 'images', 'controllers')
    for root in (os.path.join(config.IMAGE_PATH, 'controllers'), folder):
        path = os.path.join(root, name)
        if os.path.isfile(path):
            ours = os.path.join(folder, shipped)
            if filecmp.cmp(ours, path, shallow=False):
                return True
            from scraper.image_dedup import compute_dhash, is_visual_duplicate
            known = compute_dhash(ours)
            return known is not None and is_visual_duplicate(path, [(shipped, known)])[0]
    return False


def _correct(conn, row, item, shipped):
    """Bring a controller nobody edited up to the release. True when it changed."""
    changed = False
    in_use = row['image']
    image = item.get('image')
    # A shipped photo replaces nothing but another shipped photo, or none.
    if image and image != in_use and (not in_use or _seed_photo(row, item, shipped)):
        photo = _photo_for(row['id'], item)
        if photo:
            conn.execute("UPDATE controllers SET image = ? WHERE id = ?", (photo, row['id']))
            in_use = photo
            changed = True
    values = _values(item)
    if not _shows_shipped(in_use, item):
        values['photo_credit'] = None
    if _differs(row, values):
        conn.execute(f"UPDATE controllers SET {', '.join(f'{k} = ?' for k in values)} WHERE id = ?",
                     (*values.values(), row['id']))
        changed = True
    return changed


def _match(conn, item, by_key, by_name):
    """The stored row for a shipped item: by its key, else by its name. A row
    stored before catalog ids existed is adopted as the shipped item, counted
    as edited where it differs, since someone may have changed it."""
    key = item.get('catalog_id')
    if key and key in by_key:
        return by_key[key]
    row = by_name.get(item['name'])
    if row is not None and key and not row['catalog_id']:
        row['catalog_id'] = key
        row['edited'] = max(row['edited'], int(_differs(row, _values(item), EDITABLE_FIELDS)))
        conn.execute("UPDATE controllers SET catalog_id = ?, edited = ? WHERE id = ?",
                     (key, row['edited'], row['id']))
        by_key[key] = row
    return row


def _seed_controllers(conn, controllers, folder_ids):
    """Returns (added, corrected)."""
    cur = conn.cursor()
    cur.row_factory = sqlite3.Row
    rows = [dict(r) for r in cur.execute(
        f"SELECT id, image, catalog_id, edited, {', '.join(CONTROLLER_FIELDS)} FROM controllers")]
    by_key = {r['catalog_id']: r for r in rows if r['catalog_id']}
    by_name = {r['name']: r for r in rows}
    removed = {k for (k,) in conn.execute("SELECT catalog_id FROM controllers_removed")}
    shipped = {item['image'] for item in controllers if item.get('image')}
    added = corrected = 0
    for item in controllers:
        key = item.get('catalog_id')
        if key in removed:
            continue
        row = _match(conn, item, by_key, by_name)
        if row is None:
            row = {'id': _add_controller(conn, item, folder_ids), 'catalog_id': key,
                   'edited': 0, 'name': item['name']}
            by_name[item['name']] = row
            if key:
                by_key[key] = row
            added += 1
        elif not key:
            pass                    # an item without a key fills only: linked, never changed
        elif row['catalog_id'] != key or row['edited']:
            continue                # another item has this name, or someone edited it
        else:
            corrected += _correct(conn, row, item, shipped)
        for link in item.get('links') or []:
            system_id = folder_ids.get(link['folder'])
            if system_id is not None:
                conn.execute("INSERT OR IGNORE INTO system_controllers "
                             "(system_id, controller_id, is_default) VALUES (?, ?, ?)",
                             (system_id, row['id'], 1 if link.get('is_default') else 0))
    return added, corrected


def apply_museum_seed(conn, seed=None):
    """Fill the museum from the shipped file and commit. Returns (consoles the
    file covers that are in the library, controllers added)."""
    seed = load_seed() if seed is None else seed
    if not seed:
        return 0, 0
    folder_ids = {folder: sid for folder, sid in conn.execute("SELECT folder, id FROM systems")}
    systems = seed.get('systems') or {}
    _seed_systems(conn, systems, folder_ids)
    added, corrected = _seed_controllers(conn, seed.get('controllers') or [], folder_ids)
    conn.commit()
    if corrected:
        logger.info("Museum seed: %d shipped controllers brought up to date", corrected)
    return sum(1 for f in systems if f in folder_ids), added


def apply_museum_seed_at(db_path):
    """apply_museum_seed on its own connection; never raises (startup, scans)."""
    try:
        conn = sqlite3.connect(db_path)
        try:
            return apply_museum_seed(conn)
        finally:
            conn.close()
    except Exception as e:  # a museum fill must never stop the app or a scan
        logger.error("Museum seed failed: %s", e, exc_info=True)
        return 0, 0
