"""PASS-59-845 (medium finding): a whole drive as the library does not refuse every file
in it. "/" stands for a Windows drive root: both already end with a separator."""

import os

from services.security import safe_path


def test_a_file_under_a_drive_root_is_inside_it(tmp_path):
    root = os.path.abspath(os.sep)
    assert safe_path(str(tmp_path), root) == os.path.realpath(tmp_path)


def test_a_sibling_of_the_library_is_still_outside(tmp_path):
    assert safe_path(str(tmp_path / 'roms_other'), str(tmp_path / 'roms')) is None
