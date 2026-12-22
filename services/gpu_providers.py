# =============================================================================
# RETRODB - onnxruntime provider choice
# =============================================================================
# Which providers a model session asks for, for the upscaler (image_utils) and
# background removal (rembg_worker). Both run in helper processes, so this
# module imports nothing heavy.
# =============================================================================

import logging
import os

logger = logging.getLogger(__name__)

GPU_PROVIDERS = ('ROCMExecutionProvider', 'CUDAExecutionProvider')


def choose_providers(ort, *, allow_gpu=True, coreml=False):
    """The providers to ask `ort` (onnxruntime) for, best first, CPU last.

    ROCm only when /dev/kfd is readable and writable: onnxruntime-rocm aborts
    the process otherwise (docs/specs/image-pipeline.md, Dispatch).

    coreml: also offer Apple's CoreML. Only background removal asks for it;
    the upscaler has not been checked on it.
    """
    providers = []
    if allow_gpu:
        available = set(ort.get_available_providers())
        if 'CUDAExecutionProvider' in available:
            providers.append('CUDAExecutionProvider')
        if 'ROCMExecutionProvider' in available:
            if os.access('/dev/kfd', os.R_OK | os.W_OK):
                providers.append('ROCMExecutionProvider')
            else:
                logger.warning("ROCm provider available but /dev/kfd not accessible "
                               "(add user to 'render' group)")
        if coreml and 'CoreMLExecutionProvider' in available:
            providers.append('CoreMLExecutionProvider')
    providers.append('CPUExecutionProvider')
    return providers
