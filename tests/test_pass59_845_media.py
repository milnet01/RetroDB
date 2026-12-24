"""PASS-59-845: a picture or a game's stored values are not lost."""
import ast
import io
import os
import sqlite3
from pathlib import Path

import pytest
from PIL import Image

from services.jobs.webp_migrate import _build_work_list, _migrate_one
from tests.test_webp_migrate import webp_env  # noqa: F401 — fixture

ROOT = Path(__file__).resolve().parent.parent


def _convert():
    items, _ = _build_work_list()
    return [_migrate_one(item)[0] for item in items]


# --- WebP conversion ----------------------------------------------------------

def test_conversion_keeps_a_photo_upright(webp_env):  # noqa: F811
    path = webp_env['tmp'] / 'images' / 'fanart' / '1.jpg'
    exif = Image.Exif()
    exif[0x0112] = 6  # turned a quarter
    Image.new('RGB', (40, 20)).save(path, 'JPEG', exif=exif)
    webp_env['insert_game'](fanart='1.jpg')

    assert _convert() == ['converted']

    with Image.open(path.with_suffix('.webp')) as out:
        assert out.size == (20, 40)
