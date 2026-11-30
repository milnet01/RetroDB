# =============================================================================
# RETRODB - The museum shipped with the app (PASS-59-181)
# =============================================================================
# data/museum_seed.json carries the museum for every console RetroDB knows:
# history, summary, top games and facts, plus the controllers, whose photos
# ship in static/images/controllers/. A new install shows a full museum with
# no download and no AI. scripts/export_museum_seed.py writes the file.
#
# Fill-only: stored text, an editor's corrected facts (facts_manual = 1) and a
# controller that already exists (matched by name) are never replaced.
# Runs at startup (app.py) and after a scan adds systems.
# =============================================================================

import json
import logging
import os
import shutil

import config

logger = logging.getLogger(__name__)

SEED_PATH = os.path.join(config.BASE_DIR, 'data', 'museum_seed.json')
SEEDED_BY = 'retrodb'
FACTS = ('discontinued', 'units_sold', 'launch_price', 'rival')

_FILL_FACTS = ',\n'.join(
    f"{k} = CASE WHEN facts_manual = 1 THEN {k} ELSE COALESCE({k}, excluded.{k}) END"
    for k in FACTS)
_UPSERT = f"""
    INSERT INTO system_museum (system_id, history, summary, top_games,
                               generated_by, {', '.join(FACTS)})
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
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


def _photo_for(controller_id, item):
    """The photo name for a newly stored controller. Stored under its shipped
    id, it uses the shipped photo as it is; under another id it gets a copy
    named for that id in the user's folder, which is searched first."""
    name = item.get('image')
    shipped = os.path.join(config.STATIC_PATH, 'images', 'controllers', name or '')
    if not name or not os.path.isfile(shipped):
        return None
    if controller_id == item['key']:
        return name
    own = f"{controller_id}{os.path.splitext(name)[1]}"
    folder = os.path.join(config.IMAGE_PATH, 'controllers')
    try:
        os.makedirs(folder, exist_ok=True)
        shutil.copyfile(shipped, os.path.join(folder, own))
    except OSError as e:
        logger.warning("Museum seed: photo for controller %s not copied: %s", controller_id, e)
        return None
    return own


def _add_controller(conn, item, folder_ids):
    fields = (folder_ids.get(item.get('system')), item['name'], item.get('sort_order') or 0,
              item.get('manufacturer'), item.get('release_year'), item.get('description'),
              item.get('button_layout'))
    columns = "system_id, name, sort_order, manufacturer, release_year, description, button_layout"
    if conn.execute("SELECT 1 FROM controllers WHERE id = ?", (item['key'],)).fetchone():
        controller_id = conn.execute(
            f"INSERT INTO controllers ({columns}) VALUES (?, ?, ?, ?, ?, ?, ?)", fields).lastrowid
    else:
        conn.execute(f"INSERT INTO controllers (id, {columns}) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                     (item['key'], *fields))
        controller_id = item['key']
    photo = _photo_for(controller_id, item)
    if photo:
        conn.execute("UPDATE controllers SET image = ? WHERE id = ?", (photo, controller_id))
    return controller_id


def _seed_controllers(conn, controllers, folder_ids):
    known = {name: cid for name, cid in conn.execute("SELECT name, id FROM controllers")}
    added = 0
    for item in controllers:
        controller_id = known.get(item['name'])
        if controller_id is None:
            controller_id = known[item['name']] = _add_controller(conn, item, folder_ids)
            added += 1
        for link in item.get('links') or []:
            system_id = folder_ids.get(link['folder'])
            if system_id is not None:
                conn.execute("INSERT OR IGNORE INTO system_controllers "
                             "(system_id, controller_id, is_default) VALUES (?, ?, ?)",
                             (system_id, controller_id, 1 if link.get('is_default') else 0))
    return added


def apply_museum_seed(conn, seed=None):
    """Fill the museum from the shipped file and commit. Returns (consoles the
    file covers that are in the library, controllers added)."""
    seed = load_seed() if seed is None else seed
    if not seed:
        return 0, 0
    folder_ids = {folder: sid for folder, sid in conn.execute("SELECT folder, id FROM systems")}
    systems = seed.get('systems') or {}
    _seed_systems(conn, systems, folder_ids)
    added = _seed_controllers(conn, seed.get('controllers') or [], folder_ids)
    conn.commit()
    return sum(1 for f in systems if f in folder_ids), added


def apply_museum_seed_at(db_path):
    """apply_museum_seed on its own connection; never raises (startup, scans)."""
    import sqlite3
    try:
        conn = sqlite3.connect(db_path)
        try:
            return apply_museum_seed(conn)
        finally:
            conn.close()
    except Exception as e:  # a museum fill must never stop the app or a scan
        logger.error("Museum seed failed: %s", e, exc_info=True)
        return 0, 0
