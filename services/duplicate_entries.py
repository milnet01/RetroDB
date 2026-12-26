# =============================================================================
# RETRODB - Duplicate library entries (PASS-59-354)
# =============================================================================
# Finds games listed twice on one system — once from an import (CLZ, Steam,
# Xbox, PSN) and again from that or another source, or from a ROM file — and
# merges a pair into one game. ROM Tools > Duplicate Entries is the page.
#
# Merge rules: the kept game keeps every value it has. It takes from the
# removed game each field it lacks, the removed game's file when it has none,
# its rows in the tables that point at a game (trophies, play time, status,
# lists, store links), and its title as an alternate title. Where both hold a
# row that may exist once (one status per person), the kept game's stays.
# Two games that both have a real ROM file are two copies, not one entry: the
# ROM Duplicate Finder and Regional Versions handle those, and merge refuses,
# unless a ROM tool deleted or replaced one copy (`copies`, PASS-59-370).
# =============================================================================

import json
import logging
import os

from services.achievement_linking import normalize_title_for_dedup
from services.database import get_db, query, execute
from services.game_cleanup import VIRTUAL_ROM_PREFIXES
from services.game_utils import IMPORT_SOURCES

logger = logging.getLogger(__name__)

# Columns a merge never copies across: the row's identity, and the title the
# editor sees (the removed title becomes an alternate title instead).
# Whether the kept game is a bonus disc is its own, never taken over.
_NOT_FILLED = {'id', 'rom_path', 'system_id', 'title', 'sort_title', 'title_locked',
               'alternate_titles', 'version_group_id', 'is_bonus_disc'}

# Flags stored as 0, so never "empty": each follows the value it describes.
_FLAG_WITH_VALUE = (('has_retroachievements', 'ra_game_id'),
                    ('hltb_match_reviewed', 'playtime_estimate'))

# Columns that name a game without a foreign key.
_PLAIN_GAME_COLUMNS = (('bulk_scrape_outcomes', 'game_id'), ('pending_upscales', 'game_id'),
                       ('title_proposals', 'game_id'))

# Pair tables: a "not duplicates" answer about the removed game says nothing
# about the kept one. "Not versions" answers are copied to the kept game first
# (_move_version_answers) and the originals dropped here.
_PAIR_TABLES = {'duplicate_rejections', 'version_link_rejections'}

class MergeError(Exception):
    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


def _is_import(rom_path):
    return (rom_path or '').startswith(VIRTUAL_ROM_PREFIXES)


def _source(rom_path):
    for prefix, name in IMPORT_SOURCES.items():
        if (rom_path or '').startswith(prefix):
            return name
    return 'file'


def _rejected_pairs():
    return {(r['game_a'], r['game_b']) for r in query(
        "SELECT game_a, game_b FROM duplicate_rejections")}


def find_groups(system_id=None):
    """Groups of games on one system whose titles match once case, accents,
    punctuation and trademark signs are set aside. A group shows only when
    one of its games came from an import and some pair in it has not been
    marked "not duplicates". Each game: id, title, source, file name."""
    where, args = '', ()
    if system_id:
        where, args = 'WHERE g.system_id = ?', (system_id,)
    rows = query(f"""SELECT g.id, g.title, g.system_id, g.rom_path, s.name AS system_name
                     FROM games g LEFT JOIN systems s ON s.id = g.system_id {where}
                     ORDER BY g.id""", args)
    by_key = {}
    for row in rows:
        key = normalize_title_for_dedup(row['title'])
        if key and row['system_id']:
            by_key.setdefault((key, row['system_id']), []).append(row)
    rejected = _rejected_pairs()
    groups = []
    for members in by_key.values():
        if len(members) < 2 or not any(_is_import(m['rom_path']) for m in members):
            continue
        ids = [m['id'] for m in members]
        if all((a, b) in rejected for i, a in enumerate(ids) for b in ids[i + 1:]):
            continue
        keep = next((m for m in members if not _is_import(m['rom_path'])), members[0])
        groups.append({
            'system': members[0]['system_name'],
            'suggested_keep': keep['id'],
            'games': [{'id': m['id'], 'title': m['title'], 'source': _source(m['rom_path']),
                       'file': os.path.basename(m['rom_path'] or '')} for m in members],
        })
    groups.sort(key=lambda g: ((g['system'] or '').lower(), g['games'][0]['title'].lower()))
    return groups


def reject(game_ids):
    """Mark the games as not duplicates of each other."""
    ids = _clean_ids(game_ids)
    found = query(f"SELECT COUNT(*) AS n FROM games WHERE id IN ({','.join('?' * len(ids))})",
                  tuple(ids), one=True)['n']
    if found != len(ids):
        raise MergeError('not_found')
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            execute("INSERT OR IGNORE INTO duplicate_rejections (game_a, game_b) VALUES (?, ?)",
                    (a, b))


def _clean_ids(game_ids):
    try:
        ids = sorted({int(i) for i in game_ids})
    except (TypeError, ValueError):
        raise MergeError('not_found') from None
    if len(ids) < 2:
        raise MergeError('too_few')
    return ids


def _rejected_in_group(conn, keep_id, group, merging):
    """Is the kept game marked "not a version" of a member of `group` that
    stays after this merge of the `merging` ids (PASS-59-797)?"""
    return conn.execute(
        f"""SELECT 1 FROM version_link_rejections r
            JOIN games m ON m.id IN (r.game_a, r.game_b)
            WHERE ? IN (r.game_a, r.game_b) AND m.version_group_id = ?
              AND m.id NOT IN ({','.join('?' * len(merging))})""",
        (keep_id, group, *merging)).fetchone() is not None


def _move_version_answers(conn, keep_id, gone_id, merging):
    """The removed game's "not versions" answers now hold for the kept game.
    Left to be dropped: one about another game of this merge (`merging` ids),
    and one about a member of the version group of either game, which the
    group overrules."""
    conn.execute(
        f"""INSERT OR IGNORE INTO version_link_rejections (game_a, game_b, created_at)
            SELECT MIN(other, ?), MAX(other, ?), created_at FROM (
                SELECT CASE WHEN game_a = ? THEN game_b ELSE game_a END AS other, created_at
                FROM version_link_rejections WHERE ? IN (game_a, game_b))
            WHERE other NOT IN ({','.join('?' * len(merging))})
              AND other NOT IN (
                  SELECT m.id FROM games m JOIN games k
                  ON k.version_group_id = m.version_group_id WHERE k.id IN (?, ?))""",
        (keep_id, keep_id, gone_id, gone_id, *merging, keep_id, gone_id))


def _move_setting_choices(conn, keep_id, gone_id):
    """A game's emulator settings name it by scope, not by a foreign key. The
    kept game's own choice wins; the delete trigger drops what is left."""
    if conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' "
                    "AND name = 'emulator_setting_choices'").fetchone():
        conn.execute("UPDATE OR IGNORE emulator_setting_choices SET scope_id = ? "
                     "WHERE scope = 'game' AND scope_id = ?", (keep_id, gone_id))


def _game_references(conn):
    """(table, column) for every column that names a game, games excluded."""
    refs = []
    tables = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name != 'games'")]
    for table in tables:
        for fk in conn.execute(f"PRAGMA foreign_key_list('{table}')"):
            if fk[2] == 'games':
                refs.append((table, fk[3]))
    for table, column in _PLAIN_GAME_COLUMNS:
        if table in tables and any(c[1] == column for c in conn.execute(f"PRAGMA table_info('{table}')")):
            refs.append((table, column))
    return refs


def _empty(value):
    return value is None or (isinstance(value, str) and not value.strip())


def _alternate_titles(keep, removed):
    from scraper.metadata_normalizer import alt_title_entry, merge_alt_titles
    extra = [alt_title_entry(removed['title'])]
    try:
        extra += [a for a in json.loads(removed['alternate_titles'] or '[]') if isinstance(a, dict)]
    except (TypeError, ValueError):
        pass
    alts = merge_alt_titles(keep['alternate_titles'], [e for e in extra if e],
                            primary_title=keep['title'])
    alts = [a for a in alts if a['title'].lower() != (keep['title'] or '').lower()]
    return json.dumps(alts) if alts else None


def merge(keep_id, remove_ids, copies=False):
    """Merge each game of `remove_ids` into `keep_id`, then delete it.
    Returns the number merged. Raises MergeError before writing anything when
    a game is missing, on another system, or both games have a ROM file.
    `copies`: the removed games' files are copies of the kept game's file
    that a ROM tool deleted or replaced, so two ROM files are no reason to
    refuse (PASS-59-370)."""
    from services.media_cleanup import delete_unshared_media
    from services import upscale_queue
    from services.analytics import invalidate_analytics_cache
    from services.game_query import invalidate_filter_cache

    try:
        keep_id = int(keep_id)
    except (TypeError, ValueError):
        raise MergeError('not_found') from None
    ids = _clean_ids([keep_id, *remove_ids])
    remove = [i for i in ids if i != keep_id]

    conn = get_db()
    removed_rows = []
    try:
        conn.execute('BEGIN IMMEDIATE')
        rows = {r['id']: r for r in conn.execute(
            f"SELECT * FROM games WHERE id IN ({','.join('?' * len(ids))})", ids)}
        if len(rows) != len(ids):
            raise MergeError('not_found')
        if len({r['system_id'] for r in rows.values()}) != 1:
            raise MergeError('systems')
        if not copies and sum(1 for r in rows.values() if not _is_import(r['rom_path'])) > 1:
            raise MergeError('two_files')

        columns = [c[1] for c in conn.execute("PRAGMA table_info(games)")]
        refs = _game_references(conn)
        # The kept disc's own game goes first: once it is absorbed the kept
        # game is no bonus disc, which decides what it takes from the others.
        remove.sort(key=lambda i: i != rows[keep_id]['parent_game_id'])
        # Every answer moves before any merging, so whether the kept game
        # joins a group does not hang on the rows' ids (PASS-59-797).
        for gone_id in remove:
            _move_version_answers(conn, keep_id, gone_id, ids)
        for gone_id in remove:
            keep = dict(conn.execute("SELECT * FROM games WHERE id = ?", (keep_id,)).fetchone())
            gone = rows[gone_id]
            sets = {c: gone[c] for c in columns
                    if c not in _NOT_FILLED and _empty(keep.get(c)) and not _empty(gone[c])}
            for flag, value in _FLAG_WITH_VALUE:
                if value in sets and gone[flag]:
                    sets[flag] = gone[flag]
            if gone['scraped'] and not keep['scraped']:
                sets['scraped'] = gone['scraped']
            if (gone['title'] or '').lower() != (keep['title'] or '').lower() or gone['alternate_titles']:
                sets['alternate_titles'] = _alternate_titles(keep, gone)

            for table, column in refs:
                if table in _PAIR_TABLES:
                    conn.execute(f"DELETE FROM {table} WHERE {column} = ?", (gone_id,))
                    continue
                conn.execute(f"UPDATE OR IGNORE {table} SET {column} = ? WHERE {column} = ?",
                             (keep_id, gone_id))
                conn.execute(f"DELETE FROM {table} WHERE {column} = ?", (gone_id,))
            _move_setting_choices(conn, keep_id, gone_id)
            # A disc hangs off a game, never off another disc: with a bonus
            # disc kept, the removed game's discs go to that disc's parent.
            owner = keep.get('parent_game_id')
            if not keep.get('is_bonus_disc') or owner in (None, gone_id):
                owner = keep_id
            conn.execute("UPDATE games SET parent_game_id = ? WHERE parent_game_id = ? "
                         "AND id NOT IN (?, ?)", (owner, gone_id, keep_id, owner))
            if keep.get('parent_game_id') == gone_id:
                sets['parent_game_id'] = None
                # PASS-59-796 — the kept disc is now the game itself. Left a
                # bonus disc with no parent, no list shows it; not_bonus_disc
                # stops auto-link marking it again by its title.
                if keep.get('is_bonus_disc'):
                    sets.update(is_bonus_disc=0, not_bonus_disc=1)
                # Before the delete: the foreign key refuses to remove a game
                # that the kept row still names as its parent.
                conn.execute("UPDATE games SET parent_game_id = NULL WHERE id = ?",
                             (keep_id,))
            # PASS-59-370 — never the kept game itself, nor a game this merge
            # removes. PASS-59-813 — and only a bonus disc has a parent, which
            # must be a game that exists.
            parent = sets.get('parent_game_id')
            if parent is not None and (
                    parent in (keep_id, *remove)
                    or sets.get('is_bonus_disc', keep['is_bonus_disc']) != 1
                    or not conn.execute("SELECT 1 FROM games WHERE id = ?", (parent,)).fetchone()):
                del sets['parent_game_id']

            # Read now: an earlier removal may have dissolved the group. Given
            # before the delete, or 016's triggers dissolve a group left with
            # one game. A bonus disc is never a member, and a game is never
            # joined to one the user said it is not a version of.
            group = conn.execute("SELECT version_group_id FROM games WHERE id = ?",
                                 (gone_id,)).fetchone()[0]
            if (group and not keep['version_group_id']
                    and sets.get('is_bonus_disc', keep['is_bonus_disc']) != 1
                    and not _rejected_in_group(conn, keep_id, group, ids)):
                conn.execute("UPDATE games SET version_group_id = ? WHERE id = ?",
                             (group, keep_id))

            conn.execute("DELETE FROM games WHERE id = ?", (gone_id,))
            if _is_import(keep['rom_path']) and not _is_import(gone['rom_path']):
                sets['rom_path'] = gone['rom_path']
            if sets:
                assignments = ', '.join(f'{c} = ?' for c in sets)
                conn.execute(f"UPDATE games SET {assignments} WHERE id = ?",
                             (*sets.values(), keep_id))
            if gone['version_group_id']:
                from services.version_groups import _dissolve_if_small
                _dissolve_if_small(conn, gone['version_group_id'])
            # Pictures the kept game took over stay on disk.
            kept_over = {c for c in ('box_faces', 'box_scans') if c in sets}
            removed_rows.append({k: (None if k in kept_over else gone[k]) for k in gone.keys()})
        # No list shows a bonus disc with no parent. One left with none, and
        # merged with a game that is no bonus disc, is that game (PASS-59-796).
        if any(rows[i]['is_bonus_disc'] != 1 for i in remove):
            conn.execute("UPDATE games SET is_bonus_disc = 0, not_bonus_disc = 1 "
                         "WHERE id = ? AND is_bonus_disc = 1 AND parent_game_id IS NULL",
                         (keep_id,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    for row in removed_rows:
        try:
            delete_unshared_media(row)
        except Exception as exc:  # the orphan sweep reclaims what this leaves
            logger.warning(f"Duplicate merge: media of game {row['id']} not cleaned: {exc}")
        logger.info("game_merge kept=%s removed=%s title=%r", keep_id, row['id'], row['title'])
    upscale_queue.forget_cleared()
    invalidate_filter_cache()
    invalidate_analytics_cache()
    return len(removed_rows)
