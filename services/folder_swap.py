# =============================================================================
# RETRODB - Move a finished folder into place (PASS-59-609)
# =============================================================================
# An install builds its folder to one side, then swaps it for the old one.
# =============================================================================

import os
import shutil
import tempfile
from pathlib import Path


def swap_into_place(staging: Path, dest: Path) -> None:
    """Move the folder `staging` to `dest`, replacing any folder there. The old
    one is removed only after the move; if the move fails it is put back and
    the OSError is raised. `staging` must be on `dest`'s filesystem."""
    aside = None
    if dest.exists():
        # A name of its own: a shared one collides between two swaps, or with
        # what an earlier swap could not remove.
        aside = Path(tempfile.mkdtemp(prefix=f'.{dest.name}-old-', dir=dest.parent))
        try:
            os.replace(dest, aside / dest.name)
        except OSError:                 # the old folder is in use: it stays
            aside.rmdir()
            raise
    try:
        os.replace(staging, dest)
    except OSError:
        if aside:
            os.replace(aside / dest.name, dest)
            shutil.rmtree(aside, ignore_errors=True)
        raise
    if aside:
        shutil.rmtree(aside, ignore_errors=True)
