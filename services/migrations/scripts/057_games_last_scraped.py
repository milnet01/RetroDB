# =============================================================================
# Migration 057 — games.last_scraped, kept by triggers (PASS-59-377)
# =============================================================================
# The dashboard's "Recently scraped" list needs each game's newest scrape.
# Reading it out of every game's scrape_history JSON on each visit grows with
# the library, so the time is stored here and indexed. Triggers keep it in
# step with scrape_history, so no code that writes a scrape has to remember.
# A hand edit's 'manual' entry is not a scrape (PASS-59-249); non-object
# entries and malformed JSON give NULL instead of aborting the write.
# =============================================================================

from services.migrations._helpers import _add_column_if_missing, _table_exists


def _newest_scrape(col):
    """SQL for the newest non-manual scrape time in the JSON column `col`."""
    return f"""
        CASE WHEN json_valid({col}) THEN
          CASE WHEN json_type({col}) = 'array' THEN
            (SELECT MAX(COALESCE(json_extract(h.value, '$.timestamp'),
                                 json_extract(h.value, '$.date')))
             FROM json_each({col}) h
             WHERE h.type = 'object'
               AND COALESCE(json_extract(h.value, '$.primary_source'), '') != 'manual')
          END
        END"""


def apply(conn):
    cursor = conn.cursor()
    if not _table_exists(cursor, 'games'):
        return
    _add_column_if_missing(cursor, 'games', 'last_scraped', 'TEXT')

    cursor.execute(f"""
        UPDATE games SET last_scraped = {_newest_scrape('scrape_history')}
        WHERE last_scraped IS NULL AND scrape_history IS NOT NULL
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_games_last_scraped
        ON games(last_scraped) WHERE last_scraped IS NOT NULL
    """)
    cursor.execute(f"""
        CREATE TRIGGER IF NOT EXISTS games_last_scraped_on_insert
        AFTER INSERT ON games
        FOR EACH ROW WHEN NEW.scrape_history IS NOT NULL
        BEGIN
          UPDATE games SET last_scraped = {_newest_scrape('NEW.scrape_history')}
          WHERE id = NEW.id;
        END
    """)
    cursor.execute(f"""
        CREATE TRIGGER IF NOT EXISTS games_last_scraped_on_update
        AFTER UPDATE OF scrape_history ON games
        FOR EACH ROW
        BEGIN
          UPDATE games SET last_scraped = {_newest_scrape('NEW.scrape_history')}
          WHERE id = NEW.id;
        END
    """)
