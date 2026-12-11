"""PASS-59-394: picture upscaling and background removal stay within memory.

A05#2 / PF04#3: the 4x canvas is uint8 and an output-pixel budget sends
over-large pictures to Lanczos. A05#3: the background-removal helper uses
the server's pixel cap. PF04#4: a museum cut-out is enlarged with Lanczos,
so the upscale helper is not loaded beside the background-removal one.
"""
import io
import types

import numpy as np
from PIL import Image

import config
from services import image_utils, rembg_worker, upscale_worker


def _upscaler(ran):
    """A CPU upscaler whose fake model repeats each pixel 4x4, in [0, 1]."""
    def run(_outputs, feeds):
        tile = next(iter(feeds.values()))          # NCHW float32 in [0, 1]
        ran.append(tile.shape)
        return [np.kron(tile, np.ones((1, 1, 4, 4), dtype=np.float32))]
    session = types.SimpleNamespace(
        get_inputs=lambda: [types.SimpleNamespace(name='x', shape=[1, 3, 'h', 'w'])],
        run=run)
    up = image_utils._OnnxUpscaler(session, tile_size=8, tile_pad=0, gpu=False)
    up.max_tiles = 10_000
    return up


def test_the_upscaled_picture_is_uint8_and_matches_the_model():
    ran = []
    src = (np.arange(12 * 20 * 3) % 256).astype(np.uint8).reshape(12, 20, 3)
    out, _ = _upscaler(ran).enhance(src)
    assert out.dtype == np.uint8
    assert out.shape == (48, 80, 3)
    assert np.array_equal(out, np.kron(src, np.ones((4, 4, 1), dtype=np.uint8)))


def test_a_picture_past_the_pixel_budget_uses_lanczos_without_running_the_model(monkeypatch):
    ran = []
    up = _upscaler(ran)
    monkeypatch.setattr(up, 'MAX_OUTPUT_PIXELS', 16 * 16 * 16 - 1)
    out, _ = up.enhance(np.zeros((16, 16, 3), dtype=np.uint8))
    assert out is None
    assert ran == []


def test_a_plain_upscale_never_asks_for_the_upscaler(monkeypatch):
    asked = []
    monkeypatch.setattr(image_utils, '_get_upscaler', lambda: asked.append(1))
    token = image_utils.plain_upscale.set(True)
    try:
        result = image_utils._upscale_image(Image.new('RGBA', (40, 20)), 'controllers', 100, True)
    finally:
        image_utils.plain_upscale.reset(token)
    assert asked == []
    assert result.size == (100, 50)


def test_a_museum_cut_out_is_standardized_as_a_plain_upscale(tmp_path, monkeypatch):
    from routes import museum
    monkeypatch.setattr(config, 'IMAGE_PATH', str(tmp_path))
    seen = []
    monkeypatch.setattr(image_utils, 'standardize_downloaded_image',
                        lambda _p, _t: seen.append(image_utils.plain_upscale.get()))
    buf = io.BytesIO()
    Image.new('RGBA', (300, 200), (200, 10, 10, 255)).save(buf, 'PNG')
    assert museum._persist_controller_image(7, buf.getvalue(), cut_out=True)
    assert museum._persist_controller_image(8, buf.getvalue())
    assert seen == [True, False]
    assert image_utils.plain_upscale.get() is False


def test_the_background_removal_helper_uses_the_servers_pixel_cap(monkeypatch):
    monkeypatch.setattr(Image, 'MAX_IMAGE_PIXELS', 999)
    monkeypatch.setattr(upscale_worker, 'serve', lambda *_a, **_k: None)
    rembg_worker.child_main([])
    assert Image.MAX_IMAGE_PIXELS == config.IMAGE_MAX_PIXELS
