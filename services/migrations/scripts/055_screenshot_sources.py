# =============================================================================
# Migration 055 — screenshot addresses already fetched for a game (PASS-59-412)
# =============================================================================
# Each screenshot address a scrape downloaded or judged for a game, with what
# became of it: kept (and its file name), a duplicate, or refused. A later
# scrape skips the address before downloading it, where it used to download
# the same pictures again and delete them as duplicates. The address is kept
# without account parameters (scraper.image_dedup.screenshot_url_key). The
# rows go with their game (foreign key, as removed_screenshots in 035).
# =============================================================================


def apply(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS screenshot_sources (
            game_id INTEGER NOT NULL REFERENCES games(id) ON DELETE CASCADE,
            url TEXT NOT NULL,
            outcome TEXT NOT NULL CHECK (outcome IN ('kept', 'duplicate', 'refused')),
            filename TEXT,
            judged_at TEXT NOT NULL DEFAULT (datetime('now')),
            PRIMARY KEY (game_id, url)
        )
    """)
