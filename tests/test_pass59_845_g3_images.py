"""PASS-59-845 batch G3: image and upscaling fixes from the December review."""
import tracemalloc

import pytest


@pytest.fixture
def db():
    import app  # noqa: F401 — builds the throwaway schema
    from services.jobs.base import _get_conn
    conn = _get_conn()
    conn.execute("DELETE FROM job_queue")
    conn.commit()
    yield conn
    conn.execute("DELETE FROM job_queue")
    conn.commit()
    conn.close()


def test_a_failed_upscaler_start_is_not_taken_for_a_crash(monkeypatch):
    from services import upscale_worker

    def no_memory(*_a, **_k):
        raise OSError(12, 'Cannot allocate memory')

    monkeypatch.setattr(upscale_worker.subprocess, 'Popen', no_memory)
    remote = upscale_worker._Remote()
    with pytest.raises(RuntimeError):
        remote._call(None)
    assert not remote.cpu_only and not remote.disabled


@pytest.fixture
def listed(db, tmp_path, monkeypatch):
    """A game listed for upscaling, with its cover on disk."""
    import config
    from PIL import Image
    monkeypatch.setattr(config, 'IMAGE_PATH', str(tmp_path))
    (tmp_path / 'boxart').mkdir()
    Image.new('RGB', (40, 1600), 'red').save(tmp_path / 'boxart' / 'a.png')
    db.execute("INSERT OR IGNORE INTO systems (id, name, folder) VALUES (9845, 'G3', 'g3')")
    db.execute("INSERT INTO games (id, system_id, title, rom_path, boxart) "
               "VALUES (9845, 9845, 'G3', 'g3/a', 'a.png')")
    db.execute("DELETE FROM pending_upscales")
    db.execute("INSERT INTO pending_upscales (game_id, queued_at) VALUES (9845, 'x')")
    db.commit()
    yield tmp_path
    db.execute("DELETE FROM pending_upscales")
    db.execute("DELETE FROM games WHERE id = 9845")
    db.execute("DELETE FROM systems WHERE id = 9845")
    db.commit()


def _still_listed(db):
    return db.execute("SELECT COUNT(*) FROM pending_upscales").fetchone()[0]


def test_an_image_renamed_during_the_pass_stays_listed(db, listed, monkeypatch):
    from services import upscale_queue

    def rename(path, *_a, **_k):
        (listed / 'boxart' / 'a.png').rename(listed / 'boxart' / 'a.webp')
        db.execute("UPDATE games SET boxart = 'a.webp' WHERE id = 9845")
        db.commit()

    monkeypatch.setattr(upscale_queue, 'standardize_downloaded_image', rename)
    upscale_queue.process_game(9845, 'x')
    assert _still_listed(db) == 1


def test_a_failed_save_keeps_the_game_listed_without_looping(db, listed, monkeypatch):
    from services import image_utils, upscale_queue
    monkeypatch.setattr(image_utils, '_save_image', lambda *a, **k: False)
    calls = []
    real = upscale_queue.process_game

    def once(*args):
        calls.append(args)
        assert len(calls) == 1, 'the failed game was taken up again at once'
        return real(*args)

    monkeypatch.setattr(upscale_queue, 'process_game', once)
    upscale_queue.run_pending()
    assert _still_listed(db) == 1


def test_a_museum_photo_already_set_counts_as_skipped(monkeypatch, tmp_path):
    import app  # noqa: F401
    from routes import museum
    from services.jobs import museum_images

    class Rows:
        def __init__(self, rows):
            self.rows = rows

        def fetchall(self):
            return self.rows

        def fetchone(self):
            return None

    conn = type('C', (), {
        'execute': lambda self, sql, args: Rows(
            [{'id': 1, 'name': 'Pad', 'manufacturer': '', 'image': None}]),
        'close': lambda self: None})()
    monkeypatch.setattr(museum_images, '_get_conn', lambda: conn)
    monkeypatch.setattr(museum, '_fetch_and_process_image', lambda *a: 'none.webp')
    monkeypatch.setattr(museum, '_controller_dirs', lambda: (str(tmp_path),))
    monkeypatch.setattr(museum, '_get_removebg_key', lambda: '')
    monkeypatch.setattr(museum, '_store_controller_photo', lambda *a, **k: False)
    monkeypatch.setattr(museum_images.shutdown_requested, 'wait', lambda _t: False)
    job = museum_images.MuseumImageFetchJob()
    job._worker(1)
    assert (job.success_count, job.skipped_count) == (0, 1)


def test_finding_a_backdrop_stays_within_a_modest_memory_peak():
    import numpy as np
    from services import box_scans
    rgba = np.full((1000, 1000, 4), 255, np.uint8)
    rgba[200:800, 200:800, :3] = 0
    tracemalloc.start()
    try:
        reached, light = box_scans._backdrop(rgba)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert light and reached.sum() == 1000 * 1000 - 600 * 600
    assert peak < 30 * 1000 * 1000


def test_a_face_colour_with_a_trailing_newline_is_refused():
    from services import box_faces
    assert not box_faces._COLOUR_RE.fullmatch('#1C1C1C\n')
    import inspect
    assert '_COLOUR_RE.match(' not in inspect.getsource(box_faces)
