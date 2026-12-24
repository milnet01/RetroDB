"""PASS-59-845: one missing screenshot file costs only its own link."""
import sqlite3


def test_a_missing_screenshot_leaves_the_others_stored(tmp_path, monkeypatch):
    from scraper import hybrid_scraper as hs
    shots = tmp_path / 'screenshots'
    shots.mkdir()
    (shots / 'a.png').write_bytes(b'x')
    (shots / 'c.png').write_bytes(b'x')
    monkeypatch.setattr(hs, 'IMAGE_PATH', str(tmp_path))
    conn = sqlite3.connect(':memory:')
    conn.execute("CREATE TABLE games (id INTEGER PRIMARY KEY, screenshots TEXT)")
    conn.execute("INSERT INTO games VALUES (7, 'a.png,b.png,c.png')")
    metadata = {'screenshots': 'a.png,b.png,c.png'}
    own_clears = {}
    hs._clear_stale_media_refs(conn.cursor(), conn, 7, metadata, own_clears)
    assert conn.execute("SELECT screenshots FROM games").fetchone()[0] == 'a.png,c.png'
    assert own_clears == {'screenshots': 'a.png,c.png'}
