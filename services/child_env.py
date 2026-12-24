"""The environment for programs of the computer's own (PASS-59-845).

The frozen Linux build's bootloader points LD_LIBRARY_PATH at the bundled
libraries and keeps the user's value in LD_LIBRARY_PATH_ORIG. An emulator,
flatpak, 7-Zip or chdman started with that loads the bundle's libraries and
can fail to start.
"""
import os
import sys


def host_env(env=None):
    """`env` (None: this process's own) without the bundle's library path.
    Returned unchanged outside a frozen Linux build."""
    if not (getattr(sys, 'frozen', False) and sys.platform.startswith('linux')):
        return env
    env = dict(os.environ if env is None else env)
    original = env.pop('LD_LIBRARY_PATH_ORIG', None)
    if original is None:
        env.pop('LD_LIBRARY_PATH', None)
    else:
        env['LD_LIBRARY_PATH'] = original
    return env
