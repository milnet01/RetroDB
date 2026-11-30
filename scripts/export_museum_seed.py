#!/usr/bin/env python3
"""Write data/museum_seed.json, the museum RetroDB ships (PASS-59-181).

Reads a library database read-only: each console's history, summary, top
games and facts, and every controller with the consoles it belongs to. The
controller photos it names must be in static/images/controllers/, which ships.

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
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import config  # noqa: E402
from services.jobs.museum import clean_museum_facts  # noqa: E402
from services.museum_seed import FACTS, SEED_PATH, load_seed  # noqa: E402

PHOTOS = os.path.join(ROOT, 'static', 'images', 'controllers')


def _has(conn, table, column):
    return any(row[1] == column for row in conn.execute(f"PRAGMA table_info({table})"))


def _facts(row, manual, given, shipped):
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
    controllers, missing = [], 0
    for row in conn.execute("""SELECT c.*, s.folder AS system FROM controllers c
                               LEFT JOIN systems s ON s.id = c.system_id ORDER BY c.id"""):
        image = row['image']
        if image and not os.path.isfile(os.path.join(PHOTOS, image)):
            image, missing = None, missing + 1
        controllers.append({
            'key': row['id'], 'name': row['name'], 'system': row['system'],
            'sort_order': row['sort_order'], 'manufacturer': row['manufacturer'],
            'release_year': row['release_year'], 'description': row['description'],
            'button_layout': row['button_layout'], 'image': image,
            'links': links.get(row['id'], []),
        })
    return controllers, missing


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
