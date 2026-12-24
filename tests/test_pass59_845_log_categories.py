"""PASS-59-845 (medium finding): each log category names loggers that exist, and CHD
conversion reaches the rom_tools log."""

import re
from pathlib import Path

import pytest

from log_manager import CATEGORY_LOGGERS, category_of

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize('logger_name, category', [
    ('routes.tools', 'rom_tools'),
    ('services.rom_rename', 'rom_tools'),
    ('services.ai_fill', 'scraping'),
])
def test_the_logger_has_a_category(logger_name, category):
    assert category_of(logger_name) == category


def test_every_listed_logger_exists():
    named = set()
    for path in ROOT.rglob('*.py'):
        rel = path.relative_to(ROOT)
        if rel.parts[0] in ('tests', '.venv', 'venv', 'log_manager.py'):
            continue
        named.update(re.findall(r"getLogger\(['\"]([\w.]+)['\"]\)",
                                path.read_text(encoding='utf-8', errors='ignore')))
        parts = rel.with_suffix('').parts
        named.add('.'.join(parts[:-1] if parts[-1] == '__init__' else parts))
    listed = {name for names in CATEGORY_LOGGERS.values() for name in names}
    assert not listed - named


def test_a_chd_conversion_logs_each_result():
    src = (ROOT / 'routes' / 'tools.py').read_text(encoding='utf-8')
    assert 'logger.info(f"CHD conversion {status}: {file_path}")' in src
