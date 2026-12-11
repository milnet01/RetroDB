"""Museum background removal in its own process (PASS-59-273).

rembg's birefnet-general model is a 973 MB file. Measured 2026-11-09 on the
CPU path, loading it takes a process to about 2.1 GB and one removal to about
9 GB, and Python does not give that memory back while the process lives. So
the server never loads it. The first photo that needs its background removed
starts a helper (`app.py --rembg-worker`, or the standalone binary with that
flag), on the same machinery as the upscale helper (`upscale_worker`): one
photo at a time over its pipes, and it exits after `IDLE_SECONDS` without
work. A separate process from the upscaler, so the two models are never
loaded together.

Inside the helper a GPU session that fails at run time is replaced by a CPU
one; a file that is not a picture is refused before it reaches the session,
so it cannot cost the GPU. A helper that crashes outright is followed by a
CPU-only helper; one that crashes on CPU turns background removal off until
the server restarts.
The caller then keeps the photo as it was.
"""
from __future__ import annotations

import importlib.util
import io
from contextlib import nullcontext
import logging
import os

from services import upscale_worker

logger = logging.getLogger(__name__)

FLAG = '--rembg-worker'
MODEL = 'birefnet-general'
_LOG_NAME = 'rembg_worker.log'


class _RembgRemote(upscale_worker._Remote):
    FLAG = FLAG
    NAME = 'Background-removal'

    def remove(self, image_bytes):
        """The photo as PNG bytes with its background removed, or None when
        rembg cannot load. Raises RuntimeError when the helper fails."""
        import numpy as np
        with self._lock:
            if self.disabled:
                return None
            kind, out, text = self._call(np.frombuffer(image_bytes, dtype=np.uint8))
            if kind == 'ok':
                return out.tobytes()
            if kind == 'unavailable':
                self.disabled = True
                logger.warning("rembg could not load in its helper; see logs/%s. "
                               "Background removal is off.", _LOG_NAME)
                return None
            raise RuntimeError(text)


_remote = _RembgRemote()
_installed = None


def get():
    """The background-removal stand-in, or None when rembg is not installed
    or removal has been turned off."""
    global _installed
    if _installed is None:
        _installed = importlib.util.find_spec('rembg') is not None
    return _remote if _installed and not _remote.disabled else None


# -----------------------------------------------------------------------------
# Helper side
# -----------------------------------------------------------------------------

def _providers(cpu_only):
    """GPU providers first when onnxruntime offers one, else CPU. ROCm only
    when /dev/kfd is readable and writable: onnxruntime-rocm aborts the
    process otherwise (docs/specs/image-pipeline.md, Dispatch)."""
    if cpu_only:
        return ['CPUExecutionProvider']
    import onnxruntime as ort
    available = set(ort.get_available_providers())
    if 'ROCMExecutionProvider' in available and not os.access('/dev/kfd', os.R_OK | os.W_OK):
        logger.warning("ROCm provider available but /dev/kfd not accessible "
                       "(add user to 'render' group); using CPU")
        available.discard('ROCMExecutionProvider')
    preferred = ['CUDAExecutionProvider', 'ROCMExecutionProvider',
                 'CoreMLExecutionProvider', 'CPUExecutionProvider']
    return [p for p in preferred if p in available] or None


def _model_missing():
    """True when rembg would download the model on its first session."""
    from rembg.sessions.base import BaseSession
    return not os.path.exists(os.path.join(BaseSession.u2net_home(), f'{MODEL}.onnx'))


def _check_picture(data):
    """Raise ValueError unless `data` is a picture Pillow can read."""
    from PIL import Image
    try:
        with Image.open(io.BytesIO(data)) as img:
            img.verify()
    except Exception as e:
        raise ValueError(f"not a picture: {e}") from e


def child_main(argv):
    """Remove backgrounds until stdin closes or IDLE_SECONDS pass without one."""
    import numpy as np
    from PIL import Image
    # The server's decompression-bomb cap (config.IMAGE_MAX_PIXELS, set in
    # services/image_utils), not Pillow's looser default (PASS-59-394).
    try:
        import config
        Image.MAX_IMAGE_PIXELS = getattr(config, 'IMAGE_MAX_PIXELS', None) or 64_000_000
    except ImportError:
        Image.MAX_IMAGE_PIXELS = 64_000_000
    state = {'session': None, 'cpu': upscale_worker.CPU_FLAG in argv}

    def _remove(arr):
        try:
            from rembg import remove, new_session
        except ImportError:
            return 'unavailable', None, ''
        data = arr.tobytes()
        _check_picture(data)
        if state['session'] is None:
            providers = _providers(state['cpu'])
            logger.info("rembg %s using %s", MODEL, providers)
            # The first session downloads the model (about 1 GB).
            with upscale_worker.still_working() if _model_missing() else nullcontext():
                state['session'] = new_session(MODEL, providers=providers)
        try:
            out = remove(data, session=state['session'], post_process_mask=True)
        except Exception as e:
            if state['cpu']:
                raise
            # A GPU session that fails at run time: carry on with CPU.
            logger.warning("rembg GPU failed (%s); switching to CPU", e)
            state['cpu'] = True
            state['session'] = new_session(MODEL, providers=['CPUExecutionProvider'])
            out = remove(data, session=state['session'], post_process_mask=True)
        return 'ok', np.frombuffer(out, dtype=np.uint8), ''

    upscale_worker.serve(_remove, _LOG_NAME)
