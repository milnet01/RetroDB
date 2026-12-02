# =============================================================================
# Migration 053 — duplicate library entries (PASS-59-354)
# =============================================================================
# duplicate_rejections holds the pairs an editor marked "not duplicates" on
# ROM Tools > Duplicate Entries, smaller id first, so the page stops showing
# them. And the ™ ® © ℠ signs a store put in a title come out of the stored
# titles, as the imports now do for new games; a locked title is the
# editor's own and is left alone.
# =============================================================================

_SIGNS = ('™', '®', '©', '℠')


def _strip(value):
    for sign in _SIGNS:
        value = value.replace(sign, '')
    return ' '.join(value.split())


def apply(conn):
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS duplicate_rejections (
                     game_a INTEGER NOT NULL REFERENCES games(id) ON DELETE CASCADE,
                     game_b INTEGER NOT NULL REFERENCES games(id) ON DELETE CASCADE,
                     created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                     UNIQUE (game_a, game_b),
                     CHECK (game_a < game_b))""")
    if not c.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'games'").fetchone():
        return
    has_lock = any(col[1] == 'title_locked' for col in c.execute("PRAGMA table_info(games)"))
    signed = ' OR '.join(f"{col} LIKE ?" for col in ('title', 'sort_title') for _ in _SIGNS)
    lock = 'COALESCE(title_locked, 0) = 0 AND ' if has_lock else ''
    rows = c.execute(f"SELECT id, title, sort_title FROM games WHERE {lock}({signed})",
                     tuple(f'%{s}%' for s in _SIGNS) * 2).fetchall()
    for game_id, title, sort_title in rows:
        new_title = _strip(title or '') or title
        new_sort = _strip(sort_title) if sort_title else sort_title
        c.execute("UPDATE games SET title = ?, sort_title = ? WHERE id = ?",
                  (new_title, new_sort, game_id))
