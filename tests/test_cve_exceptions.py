"""A CVE skipped in scripts/ci_local.sh stays skipped only while its reason
holds (docs/DEPENDENCY_POLICY.md §9)."""
import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def test_the_pillow_imagemath_exception_still_holds():
    lock = (REPO / 'requirements.lock').read_text(encoding='utf-8')
    version = re.search(r'^pillow==(\S+)', lock, re.M).group(1)
    assert version == '13.0.0', (
        'Pillow moved: if this version fixes CVE-2026-137940, remove its '
        '--ignore-vuln, its policy row and this test')
    tracked = subprocess.run(['git', 'ls-files', '*.py'], cwd=REPO, check=True,
                             capture_output=True, text=True).stdout.split('\n')
    users = [f for f in tracked if f and f != 'tests/test_cve_exceptions.py'
             and (REPO / f).is_file()
             and 'ImageMath' in (REPO / f).read_text(encoding='utf-8')]
    assert users == [], 'ImageMath makes CVE-2026-137940 reachable'
