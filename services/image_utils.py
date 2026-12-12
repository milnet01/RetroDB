# =============================================================================
# RETRODB - Image Standardization Utilities
# =============================================================================
# Standardizes images to consistent sizes using Real-ESRGAN (ONNX Runtime)
# for upscaling and Pillow Lanczos for downscaling. Applied on scraper
# download and via bulk tool for existing images.
# =============================================================================

import contextvars
import hashlib
import os
import logging
import queue
import tempfile
import threading
import time

from services import apply_progress

logger = logging.getLogger(__name__)

# PASS-59-130 — set by services/upscale_queue.upscale_later() around a scrape:
# standardize_image then leaves a small image as downloaded, and the queue's
# background worker upscales it once the game is saved. A ContextVar, so only
# the scrape's own thread (and pools started with copy_context) defers.
defer_upscale = contextvars.ContextVar('defer_upscale', default=False)

# PASS-59-394 — set around saving a museum photo whose background was just
# removed: a small image is enlarged with Lanczos, not Real-ESRGAN, so the
# upscale helper is not loaded while the background-removal helper (about
# 9 GB) may still be resident. A cut-out is at most 1024 px, so it needs
# only about 1.25x to reach the 1280 px target.
plain_upscale = contextvars.ContextVar('plain_upscale', default=False)


# Pass 45.6 — Pillow decompression-bomb cap. A 1 MB malicious PNG can
# advertise dimensions that decode to 4+ GB of pixel data, OOM-killing
# the worker. Pillow has a built-in cap (`Image.MAX_IMAGE_PIXELS`,
# default ~89 megapixels): above it Pillow emits a
# `DecompressionBombWarning`, and above twice it raises
# `DecompressionBombError`. We set a lower cap once at module import so every
# `Image.open` call site below inherits it. Pass 41.14.A applied this
# only to `compute_dhash` in `image_dedup`; here we cover the rest of
# the image stack (`_validate_image_bytes`, `_atomic_save`,
# `standardize_image`, `finalize_downloaded_image`, `_OnnxUpscaler`).
try:
    from PIL import Image as _PIL_Image
    import config as _config
    _PIL_Image.MAX_IMAGE_PIXELS = getattr(_config, 'IMAGE_MAX_PIXELS', None) or 64_000_000
    del _PIL_Image, _config
except ImportError:
    # Pillow is a hard runtime dependency; if it really is missing,
    # individual call sites below will raise on their own `from PIL
    # import Image` and the cap is moot.
    pass


# ---------------------------------------------------------------------------
# Lazy-loaded Real-ESRGAN ONNX singleton
# ---------------------------------------------------------------------------
_upscaler = None
_upscaler_checked = False
_gpu_failed = False
_upscaler_lock = threading.Lock()

# ---------------------------------------------------------------------------
# Dedicated GPU inference thread
# ---------------------------------------------------------------------------
# MIOpen's compiled kernel invokers are stored in a per-handle in-memory
# cache, and ORT creates a separate MIOpen handle per thread (thread_local).
# If a different thread runs inference, it gets a new handle with an empty
# invoker cache → "No invoker was registered for convolution forward".
# Solution: funnel ALL GPU session.run() calls through a single dedicated
# thread so the same MIOpen handle (with its warm invoker cache) is reused.
# ---------------------------------------------------------------------------
_gpu_queue = None   # queue.Queue — items: (session, input_dict, Event, result_dict) or None to stop
_gpu_thread = None
# PASS-59-63 — upper bound on one GPU call (a 256px tile, or the warm-up run
# with MIOpen benchmarking). A wedged ROCm session otherwise blocks the
# calling thread forever; the TimeoutError trips the circuit breaker in
# `_enhance_local` (or the warm-up fallback), which moves to CPU.
_GPU_RUN_TIMEOUT = 120
# PASS-59-156 — set when a GPU call times out. The stuck call keeps the
# card, and nothing in-process can cancel it, so the upscale helper exits
# when it sees this (services/upscale_worker.py).
_gpu_hung = False


def _gpu_inference_worker():
    """Process GPU inference requests on a single thread to keep MIOpen's
    per-thread invoker cache alive."""
    while True:
        item = _gpu_queue.get()
        if item is None:
            break
        session, input_dict, event, result = item
        try:
            result['output'] = session.run(None, input_dict)
        except Exception as e:
            result['error'] = e
        event.set()


def _gpu_run(session, input_dict):
    """Submit an inference request to the dedicated GPU thread and block
    until the result is ready, or raise TimeoutError after _GPU_RUN_TIMEOUT.

    Raises RuntimeError when the GPU thread is gone, or stops while this call
    waits (the circuit breaker tripped in another thread), so the caller falls
    back to Lanczos at once instead of waiting out the timeout. A timeout
    also sets `_gpu_hung`."""
    global _gpu_hung
    gpu_queue = _gpu_queue
    if gpu_queue is None:
        raise RuntimeError("GPU inference thread has stopped")
    result = {}
    event = threading.Event()
    gpu_queue.put((session, input_dict, event, result))
    deadline = time.monotonic() + _GPU_RUN_TIMEOUT
    while not event.wait(min(0.1, max(0.0, deadline - time.monotonic()))):
        if _gpu_queue is not gpu_queue:
            raise RuntimeError("GPU inference thread stopped during the call")
        if time.monotonic() >= deadline:
            _gpu_hung = True
            raise TimeoutError(f"GPU inference gave no result in {_GPU_RUN_TIMEOUT}s")
    if 'error' in result:
        raise result['error']
    return result['output']


_MODEL_URLS = [
    'https://huggingface.co/AXERA-TECH/Real-ESRGAN/resolve/main/onnx/realesrgan-x4.onnx',
]
# (sha256, size) of each default model file, from Hugging Face's own file
# record (its Git LFS pointer). A model at an address set in config is not
# checked: nobody here knows its hash.
_MODEL_DIGESTS = {
    _MODEL_URLS[0]: ('10a7a075719220ee6627124473ce57c74b7ef336b57bed4508d9353eaa8f17ef', 66991363),
}


def _download_model(url, dest):
    """Download the ONNX model file from a URL to dest path.

    Tries the given URL first; a default model falls back to the other
    default mirrors. A custom model address never falls back: a model chosen
    by hand is not swapped for another (PASS-59-625), so the caller resizes
    plainly until that address works.
    Uses a browser-like User-Agent since some hosts block default urllib.

    Pass 41.14.B — every URL is run through `services.ssrf.validate_
    outbound_url(require_https=True)` before dereference. `_MODEL_URLS` is
    a hardcoded HuggingFace allowlist today, so the gate currently never
    rejects anything; it's defensive against any future code path that
    surfaces the URL via settings (a primitive that landed for `ROM_PATH`
    in Pass 32.1) and bypasses outbound-URL hygiene.

    Pass 45.2 — switched from urllib (which auto-follows redirects through
    real DNS) to requests + validate_and_pin_url + pin_host_ip so the GET
    connects to the same IP that the SSRF gate just verified, defeating
    DNS rebinding between validate and dereference.
    """
    import requests
    from services.ssrf import validate_outbound_url, validate_and_pin_url, pin_host_ip
    from urllib.parse import urlparse as _urlparse
    os.makedirs(os.path.dirname(dest), exist_ok=True)

    urls_to_try = [url] + ([u for u in _MODEL_URLS if u != url] if url in _MODEL_URLS else [])
    last_err = None
    dest_dir = os.path.dirname(dest) or '.'

    for try_url in urls_to_try:
        ok, reason, _ = validate_outbound_url(try_url, require_https=True)
        if not ok:
            last_err = RuntimeError(f"SSRF guard rejected {try_url}: {reason}")
            logger.warning(f"Skipping model URL (SSRF): {try_url} — {reason}")
            continue
        safe_url, pinned_ip, err = validate_and_pin_url(
            requests, try_url, max_redirects=3, timeout=10, require_https=True,
        )
        if err:
            last_err = RuntimeError(f"SSRF guard rejected redirect chain for {try_url}: {err}")
            logger.warning(f"Skipping model URL (SSRF redirect): {try_url} — {err}")
            continue
        pinned_host = _urlparse(safe_url).hostname
        # Pass 45.5 — mkstemp gives every download attempt its own tmp
        # path; the previous static suffix raced with concurrent
        # processes and could clobber an in-flight download from another
        # worker.
        tmp_fd, tmp = tempfile.mkstemp(prefix='.model_', suffix='.tmp', dir=dest_dir)
        os.close(tmp_fd)
        try:
            logger.info(f"Downloading Real-ESRGAN ONNX model from {safe_url} …")
            headers = {'User-Agent': 'RetroDB/1.0 (ONNX model downloader)'}
            with pin_host_ip(pinned_host, pinned_ip), requests.get(
                safe_url, headers=headers, timeout=120,
                stream=True, allow_redirects=False,
            ) as resp:
                resp.raise_for_status()
                digest = hashlib.sha256()
                with open(tmp, 'wb') as f:
                    for chunk in resp.iter_content(chunk_size=1024 * 256):
                        if chunk:
                            f.write(chunk)
                            digest.update(chunk)
                    f.flush()
                    try:
                        os.fsync(f.fileno())
                    except OSError:
                        pass
            expected = _MODEL_DIGESTS.get(try_url)
            if expected and digest.hexdigest() != expected[0]:
                raise RuntimeError("downloaded file does not match the model's published SHA-256")
            os.replace(tmp, dest)
            logger.info("Model download complete")
            return
        except Exception as e:
            last_err = e
            logger.warning(f"Failed to download from {try_url}: {e}")
            if os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except OSError:
                    pass

    raise RuntimeError(f"All model download URLs failed. Last error: {last_err}")


class _OnnxUpscaler:
    """Real-ESRGAN x4 upscaler backed by ONNX Runtime with tiled inference."""

    # Max tiles before falling back to Lanczos.
    # CPU: ~0.4s/tile so 100 tiles = 40s max. GPU: ~0.05s/tile so 1024 tiles = 51s max.
    MAX_TILES_CPU = 100
    MAX_TILES_GPU = 1024
    # Max output pixels: the tile cap bounds time, this bounds memory. The
    # 4x canvas is uint8, 3 bytes a pixel, so 64 MP is about 192 MB
    # (PASS-59-394). Inputs over 4 MP use Lanczos.
    MAX_OUTPUT_PIXELS = 64_000_000

    def __init__(self, session, tile_size=256, tile_pad=10, gpu=False):
        self._session = session
        self._tile_size = tile_size
        self._tile_pad = tile_pad
        self._scale = 4
        self._gpu = gpu
        self.max_tiles = self.MAX_TILES_GPU if gpu else self.MAX_TILES_CPU
        # Detect whether model requires exact fixed-size input
        model_input = session.get_inputs()[0]
        shape = model_input.shape
        self._fixed_input = (len(shape) == 4
                             and isinstance(shape[2], int)
                             and isinstance(shape[3], int))
        # A fixed-input model takes exactly tile x tile, so overlap padding
        # would make a tile too big for it (PASS-59-625).
        if self._fixed_input:
            self._tile_pad = 0

    def enhance(self, img_np, outscale=4):
        """Upscale a numpy RGB uint8 image by 4x using tiled inference.

        Args:
            img_np: HxWx3 numpy array, dtype uint8, RGB order.
            outscale: Kept for API compatibility (always 4x internally).

        Returns:
            (output_np, None) — output is HxWx3 uint8 RGB, or (None, None)
            if the image requires too many tiles (caller should fall back to Lanczos).
        """
        import numpy as np

        h, w = img_np.shape[:2]

        # Pad image so dimensions are multiples of tile_size
        tile = self._tile_size
        pad_h = (tile - h % tile) % tile
        pad_w = (tile - w % tile) % tile
        if pad_h or pad_w:
            img_np = np.pad(img_np, ((0, pad_h), (0, pad_w), (0, 0)), mode='reflect')

        ph, pw = img_np.shape[:2]
        scale = self._scale

        if ph * pw * scale * scale > self.MAX_OUTPUT_PIXELS:
            logger.info(f"Image {w}x{h} would upscale past {self.MAX_OUTPUT_PIXELS} pixels, using Lanczos instead")
            return None, None

        pad = self._tile_pad

        # Calculate tile grid
        tiles_y = max(1, ph // tile)
        tiles_x = max(1, pw // tile)
        total_tiles = tiles_y * tiles_x

        # Skip Real-ESRGAN if too many tiles (would stall bulk operations on CPU)
        if total_tiles > self.max_tiles:
            logger.info(f"Image {w}x{h} needs {total_tiles} tiles (limit {self.max_tiles}), using Lanczos instead")
            return None, None

        if total_tiles > 10:
            logger.debug(f"Real-ESRGAN: upscaling {w}x{h} image ({total_tiles} tiles)")

        # uint8, each tile converted as it lands: a float32 canvas and its
        # scaled and clipped copies cost about 12x as much (PASS-59-394).
        out = np.zeros((ph * scale, pw * scale, 3), dtype=np.uint8)

        input_name = self._session.get_inputs()[0].name

        for ty in range(tiles_y):
            for tx in range(tiles_x):
                # Input tile bounds
                y0 = ty * tile
                x0 = tx * tile
                y1 = y0 + tile
                x1 = x0 + tile

                # Add overlap padding (clamped to image bounds)
                y0p = max(y0 - pad, 0)
                x0p = max(x0 - pad, 0)
                y1p = min(y1 + pad, ph)
                x1p = min(x1 + pad, pw)

                # Extract tile and convert to float32 NCHW [0,1]
                tile_img = img_np[y0p:y1p, x0p:x1p, :]

                # For fixed-input models, ensure tile is exactly tile_size x tile_size
                if self._fixed_input:
                    th, tw = tile_img.shape[:2]
                    if th != tile or tw != tile:
                        padded = np.zeros((tile, tile, 3), dtype=tile_img.dtype)
                        padded[:th, :tw, :] = tile_img
                        tile_img = padded

                tile_f = tile_img.astype(np.float32) / 255.0
                tile_f = np.transpose(tile_f, (2, 0, 1))  # HWC → CHW
                tile_f = np.expand_dims(tile_f, 0)         # CHW → NCHW

                # Run inference (GPU: dispatch to dedicated thread to keep
                # MIOpen's invoker cache on the same handle)
                # A GPU session runs only on the GPU thread; once that has
                # stopped, _gpu_run raises and the caller uses Lanczos.
                if self._gpu:
                    result = _gpu_run(self._session, {input_name: tile_f})[0]
                else:
                    result = self._session.run(None, {input_name: tile_f})[0]

                # result is NCHW float32 [0,1] — convert to HWC
                result = np.squeeze(result, 0)              # NCHW → CHW
                result = np.transpose(result, (1, 2, 0))    # CHW → HWC

                # Calculate output region (strip overlap padding)
                oy0 = (y0 - y0p) * scale
                ox0 = (x0 - x0p) * scale
                oy1 = oy0 + tile * scale
                ox1 = ox0 + tile * scale

                # For fixed-input models with padding, crop result to actual tile area
                if self._fixed_input:
                    result = result[:tile * scale, :tile * scale, :]

                # Place into output
                out_y0 = y0 * scale
                out_x0 = x0 * scale
                out_y1 = y1 * scale
                out_x1 = x1 * scale
                region = result[oy0:oy1, ox0:ox1, :] * 255.0
                np.clip(region, 0, 255, out=region)
                out[out_y0:out_y1, out_x0:out_x1, :] = region

        # Crop away padding added for tile alignment; a copy, so the padded
        # canvas is freed
        out = np.ascontiguousarray(out[:h * scale, :w * scale, :])
        return out, None


def _get_upscaler():
    """The upscaler the server uses: a stand-in that sends each image to the
    upscale helper process (PASS-59-269), or None when onnxruntime is not
    installed. Tests replace this to keep the helper from starting."""
    from services import upscale_worker
    return upscale_worker.get()


def _get_local_upscaler():
    """Return the Real-ESRGAN ONNX upscaler singleton, or None if unavailable.
    Only the upscale helper process loads it (services/upscale_worker.py)."""
    global _upscaler, _upscaler_checked
    if _upscaler_checked:
        return _upscaler

    with _upscaler_lock:
        # Double-check after acquiring lock
        if _upscaler_checked:
            return _upscaler
        _init_upscaler(allow_gpu=not _gpu_failed)
        _upscaler_checked = True
    return _upscaler


def _enhance_local(img_np):
    """Upscale one RGB array 4x with the local upscaler: the upscale helper's
    side. Returns None when the image is over the tile cap. A GPU failure
    trips the one-way breaker (rebuild on CPU) and re-raises, so this image
    uses Lanczos."""
    global _gpu_failed, _upscaler, _upscaler_checked, _gpu_queue, _gpu_thread
    upscaler = _get_local_upscaler()
    try:
        return upscaler.enhance(img_np, outscale=4)[0]
    except Exception as e:
        if upscaler._gpu and not _gpu_failed:
            with _upscaler_lock:
                if not _gpu_failed:  # Double-check under lock
                    # Circuit breaker: GPU failed, rebuild session with CPU-only
                    _gpu_failed = True
                    _upscaler_checked = False
                    _upscaler = None
                    # Stop the dedicated GPU thread
                    if _gpu_queue is not None:
                        _gpu_queue.put(None)
                        _gpu_queue = None
                        _gpu_thread = None
                    logger.warning(f"Real-ESRGAN GPU inference failed — switching to CPU for all future upscales: {e}")
                    _init_upscaler(allow_gpu=False)
                    _upscaler_checked = True
        elif _gpu_failed:
            logger.info(f"Real-ESRGAN upscale ended by the switch to CPU: {e}")
        raise


# Repair script surfaced when a GPU provider was requested but silently fell
# back to CPU (usually a missing ROCm system library after a ROCm upgrade).
_ROCM_REPAIR_SCRIPT = 'scripts/fix_onnxruntime_rocm_rocsolver.sh'
_GPU_PROVIDERS = ('ROCMExecutionProvider', 'CUDAExecutionProvider')


def _gpu_fallback_warning(requested, active):
    """Return an actionable warning when a GPU provider was requested but none
    activated (so inference silently fell back to CPU), else None.

    The usual cause on the AMD box is a missing ROCm system library
    (e.g. librocsolver.so.0) after a ROCm upgrade: onnxruntime logs a cryptic
    provider-load error and drops to CPU. This turns that into a clear pointer
    at the repair script.
    """
    requested_gpu = [p for p in requested if p in _GPU_PROVIDERS]
    if not requested_gpu or any(p in active for p in _GPU_PROVIDERS):
        return None
    return (
        f"Real-ESRGAN: GPU provider(s) {requested_gpu} requested but none "
        f"activated — running on CPU. This usually means a ROCm/CUDA system "
        f"library failed to load (often after a ROCm upgrade); see the "
        f"onnxruntime error logged above for the exact library. To repair, run "
        f"`{_ROCM_REPAIR_SCRIPT}` then restart."
    )


# The upscaler uses at most this many CPU threads, so a game being played
# beside a big scrape keeps its cores (PASS-59-395). Half the machine.
UPSCALE_MAX_THREADS = max(1, (os.cpu_count() or 2) // 2)


def _session_options(ort):
    """onnxruntime options with the thread count capped."""
    if not hasattr(ort, 'SessionOptions'):
        return None
    options = ort.SessionOptions()
    options.intra_op_num_threads = UPSCALE_MAX_THREADS
    options.inter_op_num_threads = 1
    return options


def _init_upscaler(allow_gpu=True):
    """Initialize the ONNX upscaler session with the specified provider strategy."""
    global _upscaler
    try:
        import config
        import numpy as np
        # ROCm env vars (HSA_OVERRIDE_GFX_VERSION, MIOPEN_FIND_MODE, etc.)
        # are set at app startup in app.py before any ROCm libraries load.
        import onnxruntime as ort

        # Resolve model path — download from Hugging Face if not cached
        model_name = getattr(config, 'REALESRGAN_MODEL_NAME', 'RealESRGAN_x4plus')
        model_path = os.path.join(
            os.path.expanduser('~'), '.cache', 'realesrgan', f'{model_name}.onnx'
        )
        model_url = getattr(config, 'REALESRGAN_MODEL_URL', _MODEL_URLS[0])
        # A cached default model of the wrong size (an error page saved by an
        # older download) is fetched again rather than kept for good.
        expected = _MODEL_DIGESTS.get(model_url)
        if expected and os.path.exists(model_path) and os.path.getsize(model_path) != expected[1]:
            logger.warning(f"Real-ESRGAN model at {model_path} is not the published file; downloading it again")
            os.remove(model_path)
        if not os.path.exists(model_path):
            from services.upscale_worker import still_working
            with still_working():
                _download_model(model_url, model_path)

        # Prefer GPU providers, fall back to CPU
        # CUDA = NVIDIA, ROCm = AMD (prefer ROCm EP over MIGraphX — MIGraphX
        # does slow ahead-of-time compilation on first load)
        # Note: onnxruntime-rocm will abort() if GPU isn't accessible (e.g. user
        # not in render group). Pre-check /dev/kfd access before requesting GPU.
        available = set(ort.get_available_providers())
        providers = []
        if allow_gpu:
            _rocm_accessible = os.access('/dev/kfd', os.R_OK | os.W_OK)
            if 'CUDAExecutionProvider' in available:
                providers.append('CUDAExecutionProvider')
            if 'ROCMExecutionProvider' in available and _rocm_accessible:
                providers.append('ROCMExecutionProvider')
            elif 'ROCMExecutionProvider' in available:
                logger.warning("ROCm provider available but /dev/kfd not accessible (add user to 'render' group)")
        providers.append('CPUExecutionProvider')

        session = ort.InferenceSession(model_path, sess_options=_session_options(ort),
                                       providers=providers)
        active = session.get_providers()

        # Surface a silent GPU->CPU fallback with a pointer to the repair script.
        _fallback_msg = _gpu_fallback_warning(providers, active)
        if _fallback_msg:
            logger.warning(_fallback_msg)

        # Auto-detect tile size from the model's expected input shape
        # Some ONNX models have fixed input dims (e.g. 64x64)
        model_input = session.get_inputs()[0]
        input_shape = model_input.shape  # e.g. [1, 3, 64, 64] or [1, 3, 'h', 'w']
        if (len(input_shape) == 4
                and isinstance(input_shape[2], int)
                and isinstance(input_shape[3], int)):
            tile_size = min(input_shape[2], input_shape[3])
            logger.info(f"Real-ESRGAN model expects fixed {input_shape[2]}x{input_shape[3]} tiles")
        else:
            tile_size = getattr(config, 'REALESRGAN_TILE_SIZE', 256)
        is_gpu = any(p in active for p in ('CUDAExecutionProvider', 'ROCMExecutionProvider'))
        _upscaler = _OnnxUpscaler(session, tile_size=tile_size, tile_pad=0 if tile_size <= 64 else 10, gpu=is_gpu)

        if 'CUDAExecutionProvider' in active:
            backend = 'CUDA'
        elif 'ROCMExecutionProvider' in active:
            backend = 'ROCm (AMD GPU)'
        else:
            backend = 'CPU'
        logger.info(f"Real-ESRGAN ONNX loaded ({backend} mode, tile={tile_size}px, max_tiles={_upscaler.max_tiles})")

        # GPU warm-up: spin up a dedicated inference thread, then run a dummy
        # inference through it so MIOpen benchmarks convolution algorithms and
        # populates the invoker cache ON THAT THREAD.  All future GPU inference
        # is funnelled through the same thread (via _gpu_queue) so the per-
        # handle invoker cache is always warm.
        if is_gpu:
            global _gpu_queue, _gpu_thread
            import time as _time

            # Start the dedicated GPU inference thread (daemon so it dies with the process)
            _gpu_queue = queue.Queue()
            _gpu_thread = threading.Thread(target=_gpu_inference_worker, daemon=True,
                                           name='gpu-inference')
            _gpu_thread.start()

            logger.info("Running GPU warm-up inference (MIOpen algorithm benchmarking)...")
            t0 = _time.monotonic()
            try:
                dummy = np.zeros((1, 3, tile_size, tile_size), dtype=np.float32)
                # Run warm-up THROUGH the dedicated thread so the MIOpen
                # invoker cache is populated on the thread that will serve
                # all future inference requests.
                _gpu_run(session, {model_input.name: dummy})
                elapsed = (_time.monotonic() - t0) * 1000
                logger.info(f"GPU warm-up complete ({elapsed:.0f}ms)")
            except Exception as warmup_err:
                elapsed = (_time.monotonic() - t0) * 1000
                logger.warning(f"GPU warm-up failed ({elapsed:.0f}ms): {warmup_err}")
                logger.warning("Falling back to CPU-only mode")
                # Stop the GPU thread — not needed for CPU mode
                _gpu_queue.put(None)
                _gpu_queue = None
                _gpu_thread = None
                # Rebuild session without GPU
                session = ort.InferenceSession(model_path, sess_options=_session_options(ort),
                                           providers=['CPUExecutionProvider'])
                _upscaler = _OnnxUpscaler(session, tile_size=tile_size, tile_pad=0 if tile_size <= 64 else 10, gpu=False)
                backend = 'CPU'
                logger.info(f"Real-ESRGAN ONNX reloaded ({backend} mode, tile={tile_size}px, max_tiles={_upscaler.max_tiles})")

    except Exception as e:
        logger.warning(f"Real-ESRGAN unavailable — upscaling disabled: {e}")
        _upscaler = None


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

# Image types where the pipeline may convert format on ingest. Videos and
# manuals keep their original extension; GIFs preserve animation.
_CONVERTIBLE_TYPES = frozenset({
    'boxart', 'boxart_3d', 'screenshots', 'fanart', 'controllers', 'hardware',
    'game_logo', 'boxart_back',
})

# Image types whose folder under IMAGE_PATH has another name. `game_logo`'s
# folder is plural so it cannot be confused with `systems.logo` (PASS-59-224).
_MEDIA_FOLDERS = {'game_logo': 'game_logos'}


def media_folder(image_type):
    """The folder under IMAGE_PATH that holds pictures of `image_type`."""
    return _MEDIA_FOLDERS.get(image_type, image_type)


# The only formats an image may be decoded as. Without this Pillow picks the
# decoder from the bytes, so an EPS named .png reaches Ghostscript (PASS-59-364).
ALLOWED_IMAGE_FORMATS = ('JPEG', 'PNG', 'WEBP', 'GIF', 'BMP')

_PIL_FORMAT_FOR_EXT = {
    '.webp': 'WEBP',
    '.jpg':  'JPEG',
    '.jpeg': 'JPEG',
    '.png':  'PNG',
    '.gif':  'GIF',
}


def preferred_image_extension(image_type, original_ext='.jpg'):
    """Return the on-disk extension new downloads of `image_type` should use.

    Driven by `config.IMAGE_FORMAT`. GIFs pass through unchanged so animations
    survive. Non-convertible types (video, manual) keep their original ext.
    """
    import config

    if not original_ext.startswith('.'):
        original_ext = '.' + original_ext
    original_ext = original_ext.lower()

    if image_type not in _CONVERTIBLE_TYPES:
        return original_ext
    if original_ext == '.gif':
        return '.gif'

    fmt = getattr(config, 'IMAGE_FORMAT', 'webp').lower()
    if fmt == 'webp':
        return '.webp'
    if image_type == 'game_logo':
        return '.png'  # a logo keeps its clear background; JPEG has no alpha
    # jpeg mode: keep original if already JPEG-ish, else downgrade to jpg
    return original_ext if original_ext in ('.jpg', '.jpeg') else '.jpg'


def _orientation(img):
    """The EXIF orientation tag, 1 (upright) when there is none."""
    try:
        return img.getexif().get(0x0112, 1) or 1
    except Exception:
        return 1


def _upright(img):
    """img turned the way its EXIF orientation says. A re-encode drops EXIF,
    so a photo saved without this would show on its side (A05#5)."""
    if _orientation(img) == 1:
        return img
    from PIL import ImageOps
    try:
        return ImageOps.exif_transpose(img)
    except Exception:
        return img


def header_height_ratio(path, image_type, target):
    """The picture's height over `target`, read from the file header without
    decoding it, or None when it cannot say. None for a controller or hardware
    picture too: its size is judged after the transparent-area crop, which
    needs the pixels (PASS-59-395)."""
    if image_type in ('controllers', 'hardware') or not target:
        return None
    from PIL import Image
    try:
        with Image.open(path, formats=ALLOWED_IMAGE_FORMATS) as src:
            w, h = src.size
            # PNG keeps its EXIF after the pixels, so reading it there means a
            # full decode; a PNG with an orientation tag is rare enough to skip.
            if src.format in ('JPEG', 'WEBP') and _orientation(src) in (5, 6, 7, 8):
                h = w   # turned on its side: the upright height is the stored width
    except Image.DecompressionBombError:
        return None   # the full open names and rejects it
    except Exception:
        return None
    return h / target


def _will_be_resaved(path, image_type):
    """True when standardize_downloaded_image is certain to re-encode this
    file at its own extension, so a separate format fix first would encode it
    twice (PASS-59-395). Only the plain case: a height-judged type whose size
    is outside the keep band and whose upscale is not deferred."""
    import config
    if (image_type in config.IMAGE_SKIP_TYPES
            or image_type in ('game_logo', 'box_scans', 'controllers', 'hardware')
            or os.path.splitext(path)[1].lower() == '.gif'):
        return False
    ratio = header_height_ratio(path, image_type, config.IMAGE_TARGET_HEIGHT)
    if ratio is None:
        return False
    if config.IMAGE_UPSCALE_THRESHOLD <= ratio <= config.IMAGE_DOWNSCALE_THRESHOLD:
        return False
    return not (ratio < config.IMAGE_UPSCALE_THRESHOLD and defer_upscale.get())


def _ensure_format_matches_extension(path):
    """If the on-disk bytes at `path` don't match the filename extension
    (e.g. JPEG bytes written to a `.webp` filename because the caller chose
    the target format up-front), re-encode in place. No-op when the format
    already matches or Pillow can't decode the file.
    """
    from PIL import Image

    ext = os.path.splitext(path)[1].lower()
    target = _PIL_FORMAT_FOR_EXT.get(ext)
    if not target:
        return

    try:
        with Image.open(path, formats=ALLOWED_IMAGE_FORMATS) as img:
            current = (img.format or '').upper()
            if current == target and _orientation(img) == 1:
                return
            # Copy the decoded pixels so we can close the source handle
            # before overwriting it (Windows file-lock safety).
            img.load()
            buffer = _upright(img)
            if buffer is img:
                buffer = img.copy()
        _save_image(buffer, path)
        buffer.close()
    except Image.DecompressionBombError as e:
        # Pass 45.6 — log decompression bombs distinctly so the security
        # log shows the rejected filename (a normal "format normalize
        # failed" line could otherwise hide a bomb attempt).
        logger.warning(f"Image format normalize: decompression bomb rejected for {path} ({e})")
    except Exception as e:
        logger.warning(f"Image format normalize failed for {path}: {e}")


def finalize_downloaded_image(path, image_type):
    """Post-download pipeline.

    1. Re-encode bytes to match the filename extension (so callers can declare
       the target format via the path alone — e.g. `foo.webp` will be WebP on
       disk even if the source URL served JPEG).
    2. Run the existing size standardization pass (Real-ESRGAN / Lanczos).
    3. Generate responsive `-sm` / `-md` variants for boxart.

    Safe to call from any scraper call site — each step is best-effort and
    swallows its own errors so the caller never fails a download on
    post-processing trouble.
    """
    if not path or not os.path.exists(path):
        return

    # PASS-59-108 — its own gauge step: upscaling can outlast the download.
    with apply_progress.step('process'):
        # A file the next step re-saves anyway is encoded once, there.
        if not _will_be_resaved(path, image_type):
            _ensure_format_matches_extension(path)
        standardize_downloaded_image(path, image_type)
        _make_responsive_variants(path, image_type)


# Responsive boxart variants: keep cards light without touching the original.
# Sizes chosen to match the actual render widths: ~150 px for grid cards,
# ~300 px for modals / detail views. The HTMLImageElement picks the smallest
# candidate that satisfies its layout width, so serving two variants cuts
# payload 60-80% on list pages.
_RESPONSIVE_VARIANTS = {
    'boxart':    [('sm', 160), ('md', 320)],
    'boxart_3d': [('sm', 160), ('md', 320)],
}


def _variant_path(original_path, suffix):
    """Return the sibling path for a `-sm` / `-md` variant of `original_path`."""
    stem, ext = os.path.splitext(original_path)
    return f"{stem}-{suffix}{ext}"


def _make_responsive_variants(path, image_type):
    """Write `-sm` and `-md` sibling files for boxart-family images.

    Variants are Lanczos-downscaled and saved in the same format as the
    original. Missing / unreadable inputs silently no-op. Variants are
    regenerated unconditionally on each call (matches what happens during a
    full re-scrape) so they stay in sync with the primary image.
    """
    from PIL import Image

    sizes = _RESPONSIVE_VARIANTS.get(image_type)
    if not sizes or not os.path.exists(path):
        return

    try:
        with Image.open(path, formats=ALLOWED_IMAGE_FORMATS) as opened:
            opened.load()
            img = _upright(opened)
            src_w, src_h = img.size
            for suffix, target_w in sizes:
                variant_file = _variant_path(path, suffix)
                if src_w <= target_w:
                    # Source is already smaller than the variant target —
                    # skip to avoid upscaling the variant unnecessarily.
                    # Pass 48.3 — but if a larger original previously produced
                    # this variant and the primary has since shrunk (e.g. a
                    # re-scrape at lower resolution), the stale sibling would
                    # still be picked up by boxart_srcset. Prune it so srcset
                    # never serves a variant wider than the current primary.
                    if os.path.exists(variant_file):
                        try:
                            os.remove(variant_file)
                        except OSError as e:
                            logger.warning(f"Could not prune stale variant {variant_file}: {e}")
                    continue
                ratio = target_w / src_w
                new_h = max(1, int(src_h * ratio))
                variant = img.resize((target_w, new_h), Image.LANCZOS)
                _save_image(variant, variant_file)
                variant.close()
    except Image.DecompressionBombError as e:
        logger.warning(f"Responsive variants: decompression bomb rejected for {path} ({e})")
    except Exception as e:
        logger.warning(f"Responsive variant generation failed for {path}: {e}")


def boxart_srcset(filename, sizes=None, image_type='boxart', existing=None):
    """Return a `srcset` string for a boxart filename, skipping missing variants.

    `filename` is the bare filename stored in the DB (e.g. `12_tgdb.webp`).
    `image_type` is the subdirectory under `static/images/` — `boxart` (default)
    or `boxart_3d`. The original plus each existing `-sm` / `-md` sibling is
    included so the browser can pick the smallest candidate that satisfies the
    rendered width. Returns an empty string when the original is missing.

    `existing` is an optional pre-computed set of filenames in the target
    directory (see `boxart_dir_listing()`). Supplying it lets the caller batch
    existence checks across many filenames — the function then skips the
    per-file `os.path.exists` calls and the PIL `Image.open` width read, using
    a conservative fallback (760 w) for the original's width descriptor.
    Without it, the function falls back to the per-file path used by the
    detail-page hero `<img>`.
    """
    import config

    if not filename:
        return ''

    boxart_dir = os.path.join(config.IMAGE_PATH, image_type)

    if existing is not None:
        if filename not in existing:
            return ''
        candidates = []
        for suffix, target_w in (sizes or _RESPONSIVE_VARIANTS.get(image_type, _RESPONSIVE_VARIANTS['boxart'])):
            variant_filename = os.path.basename(_variant_path(filename, suffix))
            if variant_filename in existing:
                candidates.append(f"/static/images/{image_type}/{variant_filename} {target_w}w")
        # Skip PIL open in batch mode — 500 PIL reads per request defeats the
        # whole point of grid-card srcset. The 760 fallback is a 7:10 boxart
        # ratio at the standardized 1080 height; the browser only picks the
        # original when DPR demands it.
        candidates.append(f"/static/images/{image_type}/{filename} 760w")
        return ', '.join(candidates) if candidates else ''

    original_path = os.path.join(boxart_dir, filename)
    if not os.path.exists(original_path):
        return ''

    candidates = []
    for suffix, target_w in (sizes or _RESPONSIVE_VARIANTS.get(image_type, _RESPONSIVE_VARIANTS['boxart'])):
        variant_filename = os.path.basename(_variant_path(filename, suffix))
        if os.path.exists(os.path.join(boxart_dir, variant_filename)):
            candidates.append(f"/static/images/{image_type}/{variant_filename} {target_w}w")

    # Width descriptor for the original: use actual pixel width when cheap to
    # read; otherwise fall back to a conservative upper bound (the
    # standardized target height of 1080 implies ~760 w for a 7:10 ratio).
    try:
        from PIL import Image
        with Image.open(original_path, formats=ALLOWED_IMAGE_FORMATS) as img:
            orig_w = img.size[0]
    except Image.DecompressionBombError as e:
        logger.warning(f"boxart_srcset: decompression bomb rejected for {original_path} ({e})")
        orig_w = 760
    except Exception:
        orig_w = 760
    candidates.append(f"/static/images/{image_type}/{filename} {orig_w}w")

    return ', '.join(candidates)


# PASS-59-376: a folder's listing is kept until the folder changes, so a
# library page does not list every box image on disk. Adding, removing or
# renaming a file changes the folder's mtime. A listing taken within two
# seconds of that mtime is not trusted: the filesystem clock is coarse
# enough that a second change in the same tick keeps the same mtime. Some
# filesystems (FAT, some network shares) never change a folder's mtime, so
# a listing is also taken again after a minute.
_LISTING_CACHE = {}
_LISTING_SETTLE_NS = 2_000_000_000
_LISTING_MAX_AGE_NS = 60_000_000_000


def _listing_until_folder_changes(directory):
    try:
        mtime = os.stat(directory).st_mtime_ns
    except OSError:
        _LISTING_CACHE.pop(directory, None)
        return set()
    now = time.time_ns()
    cached = _LISTING_CACHE.get(directory)
    if cached and cached[0] == mtime and now - cached[2] < _LISTING_MAX_AGE_NS:
        return cached[1]
    try:
        listing = frozenset(entry.name for entry in os.scandir(directory) if entry.is_file())
    except OSError:
        return set()
    if now - mtime > _LISTING_SETTLE_NS:
        _LISTING_CACHE[directory] = (mtime, listing, now)
    return listing


def boxart_dir_listing(image_type='boxart'):
    """Return the set of filenames in `static/images/<image_type>/`.

    Used by `build_game_card()` to batch-check boxart existence across many
    cards per request (one `os.scandir` instead of N `os.path.exists` + N
    `PIL.Image.open` calls). The listing is kept until the folder changes
    (`_listing_until_folder_changes`), and cached on `flask.g` for the
    lifetime of the request — call this once before a card-rendering loop and
    pass the returned set to `boxart_srcset(filename, existing=...)`.

    Returns an empty set if the directory is missing or unreadable, so callers
    can pass the result through unconditionally — `'' in empty_set` is `False`
    and `boxart_srcset` correctly returns `''` when the file is unknown.
    """
    import config

    cache_attr = f'_boxart_listing_{image_type}'
    try:
        from flask import g, has_request_context
        if has_request_context():
            cached = getattr(g, cache_attr, None)
            if cached is not None:
                return cached
    except Exception:
        has_request_context = lambda: False  # noqa: E731

    directory = os.path.join(config.IMAGE_PATH, image_type)
    listing = _listing_until_folder_changes(directory)

    try:
        from flask import g, has_request_context
        if has_request_context():
            setattr(g, cache_attr, listing)
    except Exception:
        pass

    return listing


def standardize_downloaded_image(path, image_type, still_wanted=None):
    """Convenience wrapper — standardize a freshly-downloaded image.

    Args:
        path: Absolute path to the image file.
        image_type: One of 'boxart', 'screenshots', 'boxart_3d', 'controllers', 'fanart',
            'game_logo' (left as it is).
        still_wanted: See standardize_image().
    """
    import config

    if not path or not os.path.exists(path):
        return

    if image_type in config.IMAGE_SKIP_TYPES:
        return
    if image_type == 'game_logo':
        return  # PASS-59-224: a logo is shown at its own size, never resized
    if image_type == 'box_scans':
        # PASS-59-183: a scan is a texture for the 3D box, kept as scanned,
        # but a disc or cartridge comes off its backdrop for the open box.
        from services import box_scans
        if box_scans.is_media_name(path):
            box_scans.cut_out(path)
        return

    if image_type in ('controllers', 'hardware'):
        target = config.IMAGE_TARGET_LONGEST_EDGE
        preserve_rgba = True
    else:
        target = config.IMAGE_TARGET_HEIGHT
        preserve_rgba = image_type == 'boxart_3d'  # 3D boxart often has transparency

    standardize_image(path, image_type, target, preserve_rgba, still_wanted)


def standardize_image(path, image_type, target, preserve_rgba=False, still_wanted=None):
    """Standardize a single image to the target size.

    For height-based types (boxart, screenshots, boxart_3d): target is the
    desired height; width scales proportionally.
    For longest-edge types (controllers): target is the desired longest edge.

    Images within the 80%-120% threshold band are skipped.
    Small images are upscaled with Real-ESRGAN then resized.
    Large images are downscaled with Pillow Lanczos.

    Args:
        path: Absolute path to the image file.
        image_type: 'boxart', 'screenshots', 'boxart_3d', or 'controllers'.
        target: Target size in pixels.
        preserve_rgba: If True, handle alpha channel during upscale.
        still_wanted: Optional callable, asked before the encode and again
            just before the new file replaces the old. False skips the save:
            the file was cleared while it was being resized, and saving would
            recreate it as an orphan (PASS-59-163), or a newer one was written
            over it, which must win (PASS-59-373).
    """
    import config
    from PIL import Image

    # A GIF is never re-saved (_save_image), so resizing one is wasted work.
    if os.path.splitext(path)[1].lower() == '.gif':
        return

    # Already the right size: say so from the header, without decoding
    # (PASS-59-395). Controllers and hardware need the pixels for the crop.
    ratio = header_height_ratio(path, image_type, target)
    if ratio is not None and config.IMAGE_UPSCALE_THRESHOLD <= ratio <= config.IMAGE_DOWNSCALE_THRESHOLD:
        return

    # Pass 32.9: decode inside a context manager and copy pixels off the
    # source handle before the upscale / downscale branches. A raising
    # upscale path otherwise leaks the file descriptor — exhausts the FD
    # table on bulk jobs of 10k boxart. Also sidesteps the Windows file
    # lock when _save_image() rewrites the same path.
    try:
        with Image.open(path, formats=ALLOWED_IMAGE_FORMATS) as src:
            src.load()
            img = _upright(src)
            if img is src:
                img = src.copy()
    except Image.DecompressionBombError as e:
        logger.warning(f"Image standardize: decompression bomb rejected for {path} ({e})")
        return
    except Exception as e:
        logger.warning(f"Image standardize: cannot open {path}: {e}")
        return

    try:
        # For controllers/hardware, crop excess transparent space first.
        # crop() returns a NEW image; close the source copy so a bulk job of
        # 10k boxart doesn't leak one file descriptor per cropped/resized image
        # (the Pass 32.9 FD-exhaustion regression — only the final img was
        # closed in `finally`, every intermediate reassignment leaked).
        cropped_margins = False
        if image_type in ('controllers', 'hardware') and img.mode == 'RGBA':
            bbox = img.getbbox()
            if bbox and bbox != (0, 0, *img.size):
                cropped_margins = True
                cropped = img.crop(bbox)
                img.close()
                img = cropped

        # Determine current relevant dimension
        w, h = img.size
        if image_type in ('controllers', 'hardware'):
            current = max(w, h)
        else:
            current = h

        # Check threshold band
        ratio = current / target
        if config.IMAGE_UPSCALE_THRESHOLD <= ratio <= config.IMAGE_DOWNSCALE_THRESHOLD:
            # Already the right size, but a cropped margin is still saved
            # (PASS-59-625).
            if cropped_margins and (still_wanted is None or still_wanted()):
                _save_image(img, path, still_wanted)
            return

        # _upscale_image / _downscale_image always return a NEW PIL image and
        # never close their input, so close the source copy after reassigning.
        if ratio < config.IMAGE_UPSCALE_THRESHOLD:
            if defer_upscale.get():
                return
            resized = _upscale_image(img, image_type, target, preserve_rgba)
        else:
            resized = _downscale_image(img, image_type, target)
        if resized is not img:
            img.close()
        img = resized

        if img is not None:
            if still_wanted is not None and not still_wanted():
                return
            _save_image(img, path, still_wanted)
    finally:
        try:
            if img is not None:
                img.close()
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _upscale_image(img, image_type, target, preserve_rgba):
    """Upscale image using Real-ESRGAN, then Lanczos resize to exact target.

    For RGBA images: separate alpha, upscale RGB, resize alpha, reattach.

    Returns:
        PIL.Image at exact target size, or original if upscaler unavailable.
    """
    import numpy as np
    from PIL import Image

    upscaler = None if plain_upscale.get() else _get_upscaler()

    if upscaler is None:
        # Fallback: Lanczos upscale (lower quality but still standardized)
        logger.debug(f"Real-ESRGAN unavailable, using Lanczos upscale for {os.path.basename(img.filename) if hasattr(img, 'filename') else 'image'}")
        return _downscale_image(img, image_type, target)

    has_alpha = preserve_rgba and (
        img.mode in ('RGBA', 'LA', 'PA', 'RGBa', 'La')
        or (img.mode == 'P' and 'transparency' in img.info))

    try:
        if has_alpha:
            if img.mode != 'RGBA':
                img = img.convert('RGBA')
            # Separate alpha channel
            r, g, b, a = img.split()
            rgb_img = Image.merge('RGB', (r, g, b))
            alpha_img = a

            # Upscale RGB
            rgb_np = np.array(rgb_img)
            output, _ = upscaler.enhance(rgb_np, outscale=4)
            if output is None:
                # Too many tiles — fall back to Lanczos
                return _downscale_image(img, image_type, target)
            upscaled_rgb = Image.fromarray(output)

            # Resize alpha to match upscaled size
            alpha_resized = alpha_img.resize(upscaled_rgb.size, Image.LANCZOS)

            # Reattach alpha
            img = Image.merge('RGBA', (*upscaled_rgb.split(), alpha_resized))
        else:
            # Convert to RGB for upscaling
            if img.mode != 'RGB':
                img = img.convert('RGB')
            img_np = np.array(img)
            output, _ = upscaler.enhance(img_np, outscale=4)
            if output is None:
                # Too many tiles — fall back to Lanczos
                return _downscale_image(img, image_type, target)
            img = Image.fromarray(output)

    except Exception as e:
        logger.warning(f"Real-ESRGAN upscale failed, falling back to Lanczos: {e}")
        # img is still the original or partially processed — Lanczos resize anyway

    # Now resize to exact target
    return _downscale_image(img, image_type, target)


def _downscale_image(img, image_type, target):
    """Resize image to exact target using Lanczos.

    Returns:
        PIL.Image at target size.
    """
    from PIL import Image

    w, h = img.size

    if image_type in ('controllers', 'hardware'):
        # Longest edge
        if w >= h:
            new_w = target
            new_h = int(h * (target / w))
        else:
            new_h = target
            new_w = int(w * (target / h))
    else:
        # Height-based
        new_h = target
        new_w = int(w * (target / h))

    if new_w < 1:
        new_w = 1
    if new_h < 1:
        new_h = 1

    return img.resize((new_w, new_h), Image.LANCZOS)


def _atomic_save(img, path, fmt, still_wanted=None, **save_kwargs):
    """Pass 32.9 / 45.5 — save `img` to `path` atomically.

    Writes to a temp file in the same directory, fsyncs the file *and* the
    parent directory, and swaps into place with os.replace. A mid-write
    OOM / I/O error / client-disconnect can no longer leave a truncated
    file at `path`; a power loss after the rename can no longer lose the
    directory entry on XFS or `nobarrier` mounts.

    A `still_wanted` callable that answers False just before the swap
    leaves `path` as it is: a newer file written there meanwhile wins.
    """
    dirname = os.path.dirname(path) or '.'
    os.makedirs(dirname, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(prefix='.save_', dir=dirname)
    os.close(fd)
    try:
        img.save(tmp_path, fmt, **save_kwargs)
        # Pass 45.5 — the docstring claimed fsync but the previous version
        # never actually called it. PIL's img.save closes the underlying
        # file but doesn't fsync; without the explicit fsync below, a
        # power loss between PIL's close and os.replace lands a 0-byte or
        # partially-flushed file at the final path on next mount.
        sync_fd = os.open(tmp_path, os.O_RDONLY)
        try:
            os.fsync(sync_fd)
        except OSError:
            pass
        finally:
            os.close(sync_fd)
        # PASS-59-238 — mkstemp makes the file 0600; an image must stay
        # readable by a web server or another account, as a plain save is.
        os.chmod(tmp_path, 0o644)
        if still_wanted is not None and not still_wanted():
            os.remove(tmp_path)
            return
        os.replace(tmp_path, path)
        tmp_path = None
        # Fsync the directory so the rename is durable on next mount.
        try:
            from services.atomic_io import fsync_path
            fsync_path(dirname)
        except OSError:
            pass
    except Exception:
        if tmp_path is not None and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        raise


def _save_image(img, path, still_wanted=None):
    """Save image preserving format with appropriate quality settings.

    Returns False when the save failed (logged), True otherwise. A GIF is
    left as it is on disk and counts as True. `still_wanted`: see
    _atomic_save.
    """
    ext = os.path.splitext(path)[1].lower()

    # GIFs: never re-encode. PIL's `img.save(path, 'GIF')` without save_all
    # flattens animated GIFs to first frame, and any prior resize step has
    # already discarded subsequent frames. The original file on disk still
    # has the animation intact, so the safe path is to leave it untouched.
    if ext == '.gif':
        return True

    try:
        if ext == '.webp':
            if img.mode == 'RGBA':
                _atomic_save(img, path, 'WEBP', still_wanted, quality=85, lossless=False)
            else:
                _atomic_save(img, path, 'WEBP', still_wanted, quality=85)
        elif ext in ('.jpg', '.jpeg'):
            # JPEG holds only RGB / L / CMYK; a palette or alpha PNG (P, LA,
            # PA, RGBA...) otherwise raises "cannot write mode P as JPEG".
            if img.mode not in ('RGB', 'L', 'CMYK'):
                img = img.convert('RGB')
            _atomic_save(img, path, 'JPEG', still_wanted, quality=90)
        elif ext == '.png':
            _atomic_save(img, path, 'PNG', still_wanted)
        else:
            # Unknown format — save as PNG
            _atomic_save(img, path, 'PNG', still_wanted)
    except Exception as e:
        logger.error(f"Image standardize: failed to save {path}: {e}")
        return False
    return True
