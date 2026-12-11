"""PASS-59-625: picture and 3D box edge cases.

L16-C01 a fixed-input upscaler model with tiles over 64 px upscales.
L16-C02 a controller picture's transparent margin is cropped even at the
        right size.
L16-C04 a custom model address that fails is not swapped for the default.
L17-C02 a PAL PS1 game with two discs and a year-only date of 1997 is not
        put in a Multiway case.
L17-C03 a long unknown platform name or one-part serial stays inside its
        zone on the spine.
"""
import numpy as np
import pytest
from PIL import Image

from services import image_utils
from services.box3d import build, spine


class _Input:
    name = 'x'
    shape = [1, 3, 128, 128]


class _FixedSession:
    def get_inputs(self):
        return [_Input()]

    def run(self, _outputs, feed):
        x = feed['x']
        assert x.shape == (1, 3, 128, 128)
        return [np.repeat(np.repeat(x, 4, axis=2), 4, axis=3)]


def test_l16_c01_fixed_input_model_with_big_tiles_upscales():
    up = image_utils._OnnxUpscaler(_FixedSession(), tile_size=128, tile_pad=10)
    img = np.full((256, 256, 3), 200, dtype=np.uint8)
    out, _ = up.enhance(img)
    assert out.shape == (1024, 1024, 3)
    assert int(out.min()) >= 199


def test_l16_c02_margin_is_cropped_when_size_is_already_right(tmp_path):
    path = tmp_path / 'pad.png'
    img = Image.new('RGBA', (600, 600), (0, 0, 0, 0))
    img.paste(Image.new('RGBA', (400, 400), (255, 0, 0, 255)), (100, 100))
    img.save(path)
    image_utils.standardize_image(str(path), 'controllers', 400, preserve_rgba=True)
    with Image.open(path) as saved:
        assert saved.size == (400, 400)


def test_l16_c04_custom_model_address_does_not_fall_back(tmp_path, monkeypatch):
    import services.ssrf as ssrf
    tried = []

    def refuse(url, **_kwargs):
        tried.append(url)
        return False, 'refused in test', None
    monkeypatch.setattr(ssrf, 'validate_outbound_url', refuse)
    custom = 'https://example.invalid/custom.onnx'
    with pytest.raises(RuntimeError):
        image_utils._download_model(custom, str(tmp_path / 'custom.onnx'))
    assert tried == [custom]


def test_l16_c04_default_address_still_tries_its_mirrors(tmp_path, monkeypatch):
    import services.ssrf as ssrf
    tried = []

    def refuse(url, **_kwargs):
        tried.append(url)
        return False, 'refused in test', None
    monkeypatch.setattr(ssrf, 'validate_outbound_url', refuse)
    with pytest.raises(RuntimeError):
        image_utils._download_model(image_utils._MODEL_URLS[0], str(tmp_path / 'm.onnx'))
    assert tried == list(image_utils._MODEL_URLS)


@pytest.mark.parametrize('released, multiway', [
    ('1997', False), ('1997-10', True), ('1996', True), ('1998-01', False),
])
def test_l17_c02_year_only_date_and_two_discs(released, multiway):
    case = build.case_for_game('psx', 'PAL', released=released, discs=2)
    assert (case.name == build._MULTIWAY) is multiway


def _text_rows(img, color):
    px = np.asarray(img.convert('RGBA'))
    # Any pixel leaning to the text colour: the letters' edges are smoothed.
    near = np.abs(px[:, :, :3].astype(int) - color).max(axis=2) < 128
    hit = near & (px[:, :, 3] > 0)
    return np.flatnonzero(hit.any(axis=1))


def test_l17_c03_unknown_platform_name_stays_in_its_strip():
    strip = spine._render_brand_strip(
        'UnknownPlatformNameThatIsVeryLong', 30, 40, (0, 0, 0), (255, 255, 255, 255))
    rows = _text_rows(strip, (255, 255, 255))
    assert rows.size
    assert rows.min() > 0 and rows.max() < 39


def test_l17_c03_one_part_serial_stays_in_its_zone():
    args = dict(title='X', spine_width=30, spine_height=200,
                bg_color=(0, 0, 0), text_color=(255, 255, 255))
    plain = np.asarray(spine.generate_spine(**args))
    with_serial = np.asarray(spine.generate_spine(serial='ABCDEFGHIJKLMNOPQRSTUVWX', **args))
    zone_top = 200 - int(200 * 0.08)
    assert (plain[:zone_top] == with_serial[:zone_top]).all()
