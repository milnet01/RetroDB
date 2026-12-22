#!/usr/bin/env python3
"""Write data/museum_seed.json, the museum RetroDB ships (PASS-59-181).

Reads a library database read-only: each console's history, summary, top
games and facts, and every controller and peripheral with the consoles it
belongs to, its catalog id, kind and photo credit (PASS-59-350). The photos
it names must be in static/images/controllers/, which ships.

Usage:
    python3 scripts/export_museum_seed.py [--db PATH] [--facts FILE ...]

A console's facts come from, first to last: an editor's correction in the
database, a --facts file (JSON keyed by folder: discontinued, units_sold,
launch_price, rival; other keys ignored), the seed file already written, then
the database's AI-written facts.
"""

import argparse
import json
import os
import re
import sqlite3
import sys
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import config  # noqa: E402
from services.jobs.museum import clean_museum_facts  # noqa: E402
from services.museum_seed import FACTS, SEED_PATH, load_seed  # noqa: E402

PHOTOS = os.path.join(ROOT, 'static', 'images', 'controllers')


def _has(conn, table, column):
    return any(row[1] == column for row in conn.execute(f"PRAGMA table_info({table})"))


def _facts(row, manual, given, shipped):
    # An older database may lack the fact columns or facts_manual: it then has
    # no facts or corrections of its own to add.
    if manual:
        return {k: row[k] for k in FACTS}
    stored = {k: row[k] for k in FACTS} if 'rival' in row.keys() else {}
    merged = {}
    for source in (stored, shipped, clean_museum_facts(given)):
        merged.update({k: v for k, v in source.items() if k in FACTS and v is not None})
    return {k: merged.get(k) for k in FACTS}


def export_systems(conn, given, old):
    rows = conn.execute("""SELECT s.folder, m.* FROM system_museum m
                           JOIN systems s ON s.id = m.system_id
                           WHERE m.history IS NOT NULL AND m.history != ''
                           ORDER BY s.folder""").fetchall()
    systems = {}
    for row in rows:
        folder = row['folder']
        manual = 'facts_manual' in row.keys() and row['facts_manual'] == 1
        systems[folder] = {
            'history': row['history'],
            'summary': row['summary'] or '',
            'top_games': json.loads(row['top_games'] or '[]'),
            **_facts(row, manual, given.get(folder, {}), old.get(folder, {})),
        }
    return systems


def export_controllers(conn):
    links = {}
    for row in conn.execute("""SELECT sc.controller_id, s.folder, sc.is_default
                               FROM system_controllers sc JOIN systems s ON s.id = sc.system_id
                               ORDER BY s.folder"""):
        links.setdefault(row['controller_id'], []).append(
            {'folder': row['folder'], 'is_default': bool(row['is_default'])})
    rows = [dict(row) for row in conn.execute(
        """SELECT c.*, s.folder AS system FROM controllers c
           LEFT JOIN systems s ON s.id = c.system_id ORDER BY c.id""")]
    # Every stored id is taken before any is made up, so a made-up one never
    # repeats a later row's (PASS-59-373).
    controllers, missing = [], 0
    used = {row['catalog_id'] for row in rows if row.get('catalog_id')}
    for row in rows:
        image = row['image']
        if image and not os.path.isfile(os.path.join(PHOTOS, image)):
            image, missing = None, missing + 1
        item_links = links.get(row['id'], [])
        catalog_key = row.get('catalog_id') or catalog_id(
            row['system'] or (item_links[0]['folder'] if item_links else 'any'), row['name'], used)
        used.add(catalog_key)
        credit = row.get('photo_credit')
        controllers.append({
            'key': row['id'], 'catalog_id': catalog_key, 'name': row['name'], 'system': row['system'],
            'kind': row.get('kind') or 'controller',
            'sort_order': row['sort_order'], 'manufacturer': row['manufacturer'],
            'release_year': row['release_year'], 'description': row['description'],
            'button_layout': row['button_layout'], 'image': image,
            'photo_credit': json.loads(credit) if credit and image else None,
            'links': item_links,
        })
    return controllers, missing


def catalog_id(folder, name, used=()):
    """A stable key for a shipped controller (PASS-59-350): its console and
    name as lowercase ASCII, numbered where two would match."""
    slug = re.sub(r'[^a-z0-9]+', '-', unicodedata.normalize('NFKD', name).encode('ascii', 'ignore')
                  .decode().lower()).strip('-') or 'item'
    key, n = f"{folder}/{slug}", 2
    while key in used:
        key, n = f"{folder}/{slug}-{n}", n + 1
    return key


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--db', default=config.DB_PATH)
    parser.add_argument('--facts', nargs='*', default=[])
    args = parser.parse_args()

    given = {}
    for path in args.facts:
        with open(path, encoding='utf-8') as f:
            given.update(json.load(f))
    old = (load_seed() or {}).get('systems', {})

    conn = sqlite3.connect(f"file:{args.db}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    systems = export_systems(conn, given, old)
    controllers, missing = export_controllers(conn)
    conn.close()

    with open(SEED_PATH, 'w', encoding='utf-8') as f:
        json.dump({'systems': systems, 'controllers': controllers}, f,
                  ensure_ascii=False, indent=1, sort_keys=True)
        f.write('\n')
    with_facts = sum(1 for s in systems.values() if any(s[k] is not None for k in FACTS))
    print(f"{len(systems)} consoles ({with_facts} with facts), {len(controllers)} controllers "
          f"({missing} photos named but not on disk) -> {os.path.relpath(SEED_PATH, ROOT)}")


if __name__ == '__main__':
    main()
