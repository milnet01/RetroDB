"""PASS-59-391 / PASS-59-395 — bulk scrape bookkeeping and image jobs cost less.

Each test fails on the code before the fix and passes after.
"""
import json
import os
import sqlite3

import numpy as np
import pytest
from PIL import Image

import config
from services import box_scans, image_utils, upscale_queue, upscale_worker
from services.jobs import bulk_scrape as bs
from services.jobs import image_resize


def _png(path, width, height, mode='RGB'):
    Image.new(mode, (width, height), (90, 120, 200) if mode == 'RGB' else (90, 120, 200, 255)).save(path)


@pytest.fixture
def no_decode(monkeypatch):
    """Counts full decodes: Image.load runs only when pixels are read."""
    calls = []
    real = Image.Image.load

    def counting(self, *a, **k):
        if getattr(self, 'filename', None):    # a file that was opened, not one just made
            calls.append(self.filename)
        return real(self, *a, **k)
    monkeypatch.setattr(Image.Image, 'load', counting)
    return calls


# --- PF02#2: the status poll opens no connection ---------------------------------

@pytest.fixture
def empty_list():
    import app  # noqa: F401 — builds the throwaway schema
    bs.clear_outcomes()
    yield
    bs.clear_outcomes()


def test_status_poll_reuses_the_counts_until_the_list_changes(empty_list, monkeypatch):
    bs.record_outcome('j', 1, 'A', 'failed', 'no_match')
    opened = []
    real = bs._get_conn
    monkeypatch.setattr(bs, '_get_conn', lambda: opened.append(1) or real())
    first = bs.outcome_summary()
    n = len(opened)
    assert bs.outcome_summary() == first
    assert bs.outcome_summary() == first
    assert len(opened) == n                      # polls two and three opened nothing
    bs.record_outcome('j', 2, 'B', 'skipped', 'cooldown')
    assert bs.outcome_summary() == {'job_id': 'j', 'failed': 1, 'skipped': 1}
    bs.clear_outcomes()
    assert bs.outcome_summary() == {'job_id': None, 'failed': 0, 'skipped': 0}



def test_a_change_made_elsewhere_shows_within_the_cache_age(empty_list, monkeypatch):
    # A game merge or delete changes the table without record_outcome: the
    # cached counts must not outlive SUMMARY_MAX_AGE.
    clock = [1000.0]
    monkeypatch.setattr(bs.time, 'monotonic', lambda: clock[0])
    bs.record_outcome('j', 1, 'A', 'failed', 'no_match')
    assert bs.outcome_summary()['failed'] == 1
    conn = bs._get_conn()
    conn.execute("DELETE FROM bulk_scrape_outcomes")
    conn.commit()
    conn.close()
    clock[0] += 31
    assert bs.outcome_summary()['failed'] == 0


# --- PF02#8: a skipped game costs no new connection -------------------------------

def test_stamp_and_outcome_use_the_connection_they_are_given(empty_list, monkeypatch):
    import app  # noqa: F401
    conn = bs._get_conn()
    try:
        conn.execute("INSERT INTO systems (id, name, folder) VALUES (9901, 'S', 's9901')")
        conn.execute("INSERT INTO games (id, title, system_id, rom_path) VALUES (9901, 'T', 9901, 'x.rom')")
        conn.commit()
        monkeypatch.setattr(bs, '_get_conn', lambda: pytest.fail('opened a new connection'))
        bs.BulkScrapeJob._stamp_bulk_scraped(9901, conn)
        bs.record_outcome('j', 9901, 'T', 'skipped', 'all_filled', conn=conn)
        assert conn.execute("SELECT last_bulk_scraped FROM games WHERE id = 9901").fetchone()[0]
        assert conn.execute("SELECT COUNT(*) FROM bulk_scrape_outcomes WHERE game_id = 9901").fetchone()[0] == 1
    finally:
        monkeypatch.undo()
        conn.execute("DELETE FROM games WHERE id = 9901")
        conn.execute("DELETE FROM systems WHERE id = 9901")
        conn.commit()
        conn.close()


# --- PF04#1: a picture already the right size is not decoded ----------------------

def test_standardize_image_skips_an_in_band_picture_without_decoding(tmp_path, no_decode):
    path = tmp_path / 'a.png'
    _png(path, 600, config.IMAGE_TARGET_HEIGHT)
    image_utils.standardize_image(str(path), 'boxart', config.IMAGE_TARGET_HEIGHT)
    assert no_decode == []


def test_resize_job_skips_an_in_band_picture_without_decoding(tmp_path, no_decode):
    path = tmp_path / 'a.png'
    _png(path, 600, config.IMAGE_TARGET_HEIGHT)
    result = image_resize._standardize_with_tracking(
        str(path), 'boxart', config.IMAGE_TARGET_HEIGHT, False)
    assert result == 'skipped'
    assert no_decode == []


def test_a_controller_is_still_decoded_for_its_transparent_crop(tmp_path, no_decode):
    path = tmp_path / 'pad.png'
    image = Image.new('RGBA', (2000, 2000), (0, 0, 0, 0))
    image.paste((200, 0, 0, 255), (800, 800, 1200, 1200))      # 400 px of picture in a 2000 px sheet
    image.save(path)
    image_resize._standardize_with_tracking(str(path), 'controllers',
                                            config.IMAGE_TARGET_LONGEST_EDGE, True)
    assert no_decode != []


def test_a_picture_turned_by_exif_is_judged_by_its_upright_height(tmp_path, no_decode):
    path = tmp_path / 'r.jpg'
    image = Image.new('RGB', (config.IMAGE_TARGET_HEIGHT, 600), (1, 2, 3))   # stored wide, shown tall
    exif = Image.Exif()
    exif[0x0112] = 6
    image.save(path, exif=exif)
    assert image_utils.header_height_ratio(str(path), 'boxart', config.IMAGE_TARGET_HEIGHT) \
        == pytest.approx(config.IMAGE_TARGET_HEIGHT / config.IMAGE_TARGET_HEIGHT)


# --- PF04#2: a mismatched download is encoded once --------------------------------

def test_a_downloaded_picture_to_be_resized_is_encoded_once(tmp_path, monkeypatch):
    path = tmp_path / 'big.webp'
    Image.new('RGB', (800, config.IMAGE_TARGET_HEIGHT * 2), (5, 5, 5)).save(path, 'JPEG')  # JPEG bytes, .webp name
    monkeypatch.setattr(image_utils, '_get_upscaler', lambda: None)
    saves = []
    real = image_utils._save_image
    monkeypatch.setattr(image_utils, '_save_image', lambda *a, **k: saves.append(a[1]) or real(*a, **k))
    image_utils.finalize_downloaded_image(str(path), 'screenshots')
    assert saves == [str(path)]
    with Image.open(path) as out:
        assert out.format == 'WEBP' and out.height == config.IMAGE_TARGET_HEIGHT


def test_a_mismatched_picture_that_stays_as_it_is_is_still_fixed(tmp_path, monkeypatch):
    path = tmp_path / 'ok.webp'
    Image.new('RGB', (600, config.IMAGE_TARGET_HEIGHT), (5, 5, 5)).save(path, 'JPEG')
    monkeypatch.setattr(image_utils, '_get_upscaler', lambda: None)
    image_utils.finalize_downloaded_image(str(path), 'screenshots')
    with Image.open(path) as out:
        assert out.format == 'WEBP'


# --- PF04#5: the upscaler is capped and runs at low priority ----------------------

def test_the_onnx_session_has_a_thread_cap():
    class Options:
        pass

    class Ort:
        SessionOptions = Options
    options = image_utils._session_options(Ort)
    assert 1 <= options.intra_op_num_threads <= max(1, (os.cpu_count() or 2) // 2)
    assert options.inter_op_num_threads == 1


def test_the_upscale_helper_is_started_at_low_priority(monkeypatch):
    seen = []
    monkeypatch.setattr(os, 'setpriority', lambda which, pid, value: seen.append((pid, value)),
                        raising=False)
    upscale_worker._Remote()._lower_priority(4242)
    assert seen == [(4242, upscale_worker.LOW_PRIORITY_NICENESS)]
    assert upscale_worker.LOW_PRIORITY_NICENESS > 0


# --- PF04#6: a disc picture with no plain backdrop is tried once -------------------

def test_a_disc_picture_without_a_backdrop_is_not_cut_again(tmp_path, monkeypatch):
    monkeypatch.setattr(config, 'IMAGE_PATH', str(tmp_path))
    folder = tmp_path / 'box_scans'
    folder.mkdir()
    name = '1_media_0_ab.webp'
    noise = np.random.default_rng(1).integers(0, 255, (200, 200, 3), dtype=np.uint8)
    Image.fromarray(noise).save(folder / name, 'WEBP')
    value = json.dumps({'mobygames': {'items': [{'kind': 'media', 'file': name}]}})
    calls = []
    real = box_scans.cut_out
    monkeypatch.setattr(box_scans, 'cut_out', lambda p: calls.append(p) or real(p))
    assert box_scans.cut_out_stored(value) == 0
    assert box_scans.cut_out_stored(value) == 0
    assert len(calls) == 1                       # the second run passed it over
    # A new version of the file is tried again.
    Image.fromarray(noise[::-1].copy()).save(folder / name, 'WEBP')
    os.utime(folder / name, (1, 1))
    box_scans.cut_out_stored(value)
    assert len(calls) == 2


def test_deleting_a_scan_removes_its_tried_marker(tmp_path, monkeypatch):
    monkeypatch.setattr(config, 'IMAGE_PATH', str(tmp_path))
    folder = tmp_path / 'box_scans'
    (folder / 'cutout_tried').mkdir(parents=True)
    (folder / '1_media_0_ab.webp').write_bytes(b'x')
    (folder / 'cutout_tried' / '1_media_0_ab.webp').write_text('1:1')
    box_scans._delete_files(['1_media_0_ab.webp'])
    assert not (folder / 'cutout_tried' / '1_media_0_ab.webp').exists()


# --- PF04#8: variants are rebuilt only when needed --------------------------------

@pytest.fixture
def boxart_game(tmp_path, monkeypatch):
    db = tmp_path / 'roms.db'
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE games (id INTEGER PRIMARY KEY, boxart TEXT, "
                 "boxart_3d TEXT, boxart_back TEXT, screenshots TEXT)")
    conn.execute("INSERT INTO games (id, boxart) VALUES (7, 'a.png')")
    conn.execute("CREATE TABLE pending_upscales (game_id INTEGER, queued_at TEXT)")
    conn.commit()
    conn.close()

    def _connect():
        c = sqlite3.connect(db)
        c.row_factory = sqlite3.Row
        return c
    monkeypatch.setattr(upscale_queue, '_connect', _connect)
    monkeypatch.setattr(config, 'IMAGE_PATH', str(tmp_path))
    monkeypatch.setattr(image_utils, '_get_upscaler', lambda: None)
    (tmp_path / 'boxart').mkdir()
    path = tmp_path / 'boxart' / 'a.png'
    _png(path, 600, config.IMAGE_TARGET_HEIGHT)
    image_utils._make_responsive_variants(str(path), 'boxart')
    return path


def test_variants_are_not_rebuilt_when_nothing_changed(boxart_game, monkeypatch):
    built = []
    monkeypatch.setattr(upscale_queue, '_make_responsive_variants', lambda *a: built.append(a))
    upscale_queue.process_game(7, 'q')
    assert built == []


def test_a_missing_variant_is_rebuilt(boxart_game, monkeypatch):
    os.remove(image_utils._variant_path(str(boxart_game), 'sm'))
    built = []
    monkeypatch.setattr(upscale_queue, '_make_responsive_variants', lambda *a: built.append(a))
    upscale_queue.process_game(7, 'q')
    assert len(built) == 1


def test_an_image_the_disk_failed_to_write_never_replaces_the_original(tmp_path, monkeypatch):
    """PASS-59-845: a real disk error from fsync was ignored, and the unwritten
    copy then replaced the only original. A drive with no fsync still saves."""
    import errno
    from PIL import Image
    from services import image_utils
    path = tmp_path / 'art.png'
    path.write_bytes(b'original')

    def fsync(code):
        def fail(fd):
            raise OSError(code, 'fsync')
        monkeypatch.setattr(image_utils.os, 'fsync', fail)

    fsync(errno.EIO)
    with pytest.raises(OSError):
        image_utils._atomic_save(Image.new('RGB', (2, 2)), str(path), 'PNG')
    assert path.read_bytes() == b'original'
    assert [p.name for p in tmp_path.iterdir()] == ['art.png']

    fsync(errno.EINVAL)
    image_utils._atomic_save(Image.new('RGB', (2, 2)), str(path), 'PNG')
    assert path.read_bytes() != b'original'
