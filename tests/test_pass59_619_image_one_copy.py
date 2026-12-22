# PASS-59-619: one copy each of the resize steps, the provider choice and the
# upscaler construction.
import os
import sys
import types

import pytest
from PIL import Image, UnidentifiedImageError

import config
from services import gpu_providers, image_utils
from services.jobs import image_resize


def test_single_and_bulk_resize_run_the_same_steps(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(image_utils, 'resize_to_standard',
                        lambda path, *a, **k: calls.append(path) or 'skipped')
    path = str(tmp_path / '1_a.png')
    Image.new('RGB', (10, 10)).save(path)
    image_utils.standardize_image(path, 'boxart', 1080)
    image_resize._standardize_with_tracking(path, 'boxart', 1080, False)
    assert calls == [path, path]


def test_bulk_resize_turns_a_picture_upright(tmp_path):
    # PASS-59-798: the re-encode drops the EXIF tag, so the pixels must turn.
    exif = Image.Exif()
    exif[0x0112] = 6        # shown turned 90 degrees
    path = str(tmp_path / 'photo.jpg')
    Image.new('RGB', (3000, 2000), (200, 10, 10)).save(path, exif=exif)
    assert image_resize._standardize_with_tracking(path, 'screenshots', 1080, False) == 'downscaled'
    with Image.open(path) as kept:
        assert kept.size == (720, 1080)


def test_bulk_resize_refuses_a_format_the_app_does_not_take(tmp_path):
    path = str(tmp_path / 'odd.png')
    Image.new('RGB', (40, 30)).save(path, 'TIFF')
    with pytest.raises(UnidentifiedImageError):
        image_resize._standardize_with_tracking(path, 'screenshots', 1080, False)


def _padded_controller(tmp_path):
    """A picture whose controller is the target size inside a clear margin."""
    target = config.IMAGE_TARGET_LONGEST_EDGE
    img = Image.new('RGBA', (target + 100, target + 100), (0, 0, 0, 0))
    img.paste((200, 10, 10, 255), (50, 50, 50 + target, 50 + target))
    path = str(tmp_path / 'pad.png')
    img.save(path)
    return path, target


def test_bulk_resize_raises_when_a_margin_save_fails(tmp_path, monkeypatch):
    path, target = _padded_controller(tmp_path)
    monkeypatch.setattr(image_utils, '_save_image', lambda *_a: False)
    with pytest.raises(OSError):
        image_resize._standardize_with_tracking(path, 'controllers', target, True)


def test_bulk_resize_saves_a_right_sized_picture_without_its_margin(tmp_path):
    path, target = _padded_controller(tmp_path)
    assert image_resize._standardize_with_tracking(path, 'controllers', target, True) == 'cropped'
    with Image.open(path) as kept:
        assert kept.size == (target, target)


def test_a_margin_save_never_flattens_transparency_into_a_jpeg(tmp_path):
    path, target = _padded_controller(tmp_path)
    odd = str(tmp_path / 'pad.jpg')       # PNG bytes under a .jpg name
    os.rename(path, odd)
    assert image_resize._standardize_with_tracking(odd, 'controllers', target, True) == 'skipped'
    with Image.open(odd) as kept:
        assert kept.mode == 'RGBA'


def test_the_job_counts_a_cropped_picture_as_processed(tmp_path, monkeypatch):
    (tmp_path / 'controllers').mkdir()
    _padded_controller(tmp_path / 'controllers')
    monkeypatch.setattr(config, 'IMAGE_PATH', str(tmp_path))
    monkeypatch.setattr(image_resize, '_media_owners', dict)
    for name in ('persist_job_start', 'persist_job_progress', 'persist_job_complete',
                 'release_singleton_fd'):
        monkeypatch.setattr(image_resize, name, lambda *_a, **_k: None)
    job = image_resize.ImageResizeJob()
    job._worker(['controllers'])
    assert (job.processed_count, job.skipped_count, job.failed_count) == (1, 0, 0)


@pytest.mark.parametrize('coreml', [False, True])
def test_provider_choice(monkeypatch, coreml):
    ort = types.SimpleNamespace(get_available_providers=lambda: [
        'CPUExecutionProvider', 'CoreMLExecutionProvider',
        'ROCMExecutionProvider', 'CUDAExecutionProvider'])
    monkeypatch.setattr(gpu_providers.os, 'access', lambda *_a: True)
    extra = ['CoreMLExecutionProvider'] if coreml else []
    assert gpu_providers.choose_providers(ort, coreml=coreml) == [
        'CUDAExecutionProvider', 'ROCMExecutionProvider', *extra, 'CPUExecutionProvider']
    monkeypatch.setattr(gpu_providers.os, 'access', lambda *_a: False)
    assert gpu_providers.choose_providers(ort, coreml=coreml) == [
        'CUDAExecutionProvider', *extra, 'CPUExecutionProvider']
    assert gpu_providers.choose_providers(ort, allow_gpu=False, coreml=coreml) == [
        'CPUExecutionProvider']


def test_a_failed_gpu_warm_up_rebuilds_the_upscaler_on_cpu(tmp_path, monkeypatch):
    class _Session:
        def __init__(self, path, sess_options=None, providers=()):
            self.providers = list(providers)

        def get_providers(self):
            return self.providers

        def get_inputs(self):
            return [types.SimpleNamespace(name='x', shape=[1, 3, 64, 64])]

        def run(self, *_a):
            raise RuntimeError('no kernel')

    monkeypatch.setitem(sys.modules, 'onnxruntime', types.SimpleNamespace(
        InferenceSession=_Session,
        get_available_providers=lambda: ['CUDAExecutionProvider', 'CPUExecutionProvider']))
    monkeypatch.setattr(os.path, 'expanduser', lambda p: str(tmp_path) if p == '~' else p)
    monkeypatch.setattr(config, 'REALESRGAN_MODEL_URL', 'https://example.invalid/m.onnx',
                        raising=False)
    monkeypatch.setattr(image_utils, '_download_model', lambda url, dest: None)
    monkeypatch.setattr(image_utils, '_upscaler', None)
    monkeypatch.setattr(image_utils, '_gpu_queue', None)
    image_utils._init_upscaler()
    upscaler = image_utils._upscaler
    assert upscaler._gpu is False and upscaler._tile_size == 64 and upscaler._tile_pad == 0
    assert upscaler._session.providers == ['CPUExecutionProvider']
    assert image_utils._gpu_queue is None
