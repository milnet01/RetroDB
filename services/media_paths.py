# =============================================================================
# RETRODB - Where videos are kept
# =============================================================================
# The one answer to "which folder holds the videos", for everything that
# reads, writes, serves or sweeps them.
# =============================================================================

import os

import config


def video_dir():
    """The folder game videos live in: config.VIDEO_PATH, or for a config.py
    written before it existed, the same folder worked out here.

    Never inside the standalone's bundle, which an update replaces whole
    (PASS-59-834). Read at call time, so it follows the live config.
    """
    configured = getattr(config, 'VIDEO_PATH', None)
    if configured:
        return configured
    static = config.STATIC_PATH
    if static == os.path.join(config.BUNDLE_DIR, 'static'):
        static = os.path.join(config.BASE_DIR, 'static')
    return os.path.join(static, 'videos')
