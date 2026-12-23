"""PASS-59-554: rules the background jobs share have one home."""
import os
from unittest.mock import patch


class _Job:
    def __init__(self):
        import threading
        self._lock = threading.Lock()
        self.success_count, self.failed_count, self.skipped_count = 3, 2, 1
        self.current_game_title = 'Zelda'


def test_a_checkpoint_counts_finished_items_every_tenth():
    from services.jobs.checkpoint import sync_checkpoint
    with patch('services.jobs.checkpoint.time.time', return_value=100.0):
        assert sync_checkpoint(_Job(), 10, 42, 99.0) == ({
            'current': 10, 'total': 42, 'success': 3, 'failed': 2,
            'skipped': 1, 'current_item': 'Zelda'}, 100.0)


def test_no_checkpoint_between_tenths_until_thirty_seconds_or_at_the_start():
    from services.jobs.checkpoint import sync_checkpoint
    with patch('services.jobs.checkpoint.time.time', return_value=100.0):
        assert sync_checkpoint(_Job(), 11, 42, 71.0) == (None, 71.0)
        assert sync_checkpoint(_Job(), 0, 42, 0.0) == (None, 0.0)
        assert sync_checkpoint(_Job(), 11, 42, 70.0)[0]['current'] == 11


def test_resume_rows_keep_their_places(tmp_path):
    import sqlite3
    from services.jobs.checkpoint import resume_rows
    conn = sqlite3.connect(tmp_path / 'r.db')
    conn.row_factory = sqlite3.Row
    conn.execute('CREATE TABLE games (id INTEGER PRIMARY KEY, title TEXT)')
    conn.executemany('INSERT INTO games VALUES (?, ?)', [(1, 'a'), (2, 'b')])
    sql = 'SELECT id, title FROM games WHERE id IN ({ids})'
    assert resume_rows(conn, sql, [None, 2, 9, 1]) == [
        None, {'id': 2, 'title': 'b'}, None, {'id': 1, 'title': 'a'}]
    assert resume_rows(conn, sql, [None]) == [None]
    conn.close()


def test_migration_drops_every_listed_variant(tmp_path, monkeypatch):
    """A new size in the variant table is cleared too."""
    import config
    from PIL import Image
    from services import image_utils
    from services.jobs import webp_migrate as mod
    boxart = tmp_path / 'boxart'
    boxart.mkdir()
    Image.new('RGB', (40, 40)).save(boxart / 'g.png')
    Image.new('RGB', (10, 10)).save(boxart / 'g-xl.png')
    monkeypatch.setattr(config, 'IMAGE_PATH', str(tmp_path))
    monkeypatch.setitem(image_utils._RESPONSIVE_VARIANTS, 'boxart', [('xl', 640)])
    monkeypatch.setattr(mod, '_update_db_filename', lambda *_a: True)
    monkeypatch.setattr(mod, '_row_entries', lambda _item: ['g.png'])
    monkeypatch.setattr(mod, '_named_elsewhere', lambda _item: False)
    item = {'filename': 'g.png', 'image_type': 'boxart', 'full_path': str(boxart / 'g.png')}
    assert mod._migrate_one(item)[0] == 'converted'
    assert not os.path.exists(boxart / 'g-xl.png')
