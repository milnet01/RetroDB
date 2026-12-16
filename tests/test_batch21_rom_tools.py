"""Batch 21 (2026-12-10) — ROM tools and scan edge cases, three background
jobs (PASS-59-616, 441).

No chdman runs and no AI is asked: subprocess and call_fn are stubbed.
"""
import sqlite3
from datetime import datetime

import pytest

from tests.test_batch20_rom_tools import _scanner, _zip


# --- PASS-59-616 ------------------------------------------------------------

def test_nested_playlist_keeps_only_the_first_release(tmp_path, monkeypatch):
    """L13-C02: the folder walk (members not found where the listing said)
    applies the first-release filter the listing path applies."""
    import scraper.rom_tools as rt
    names = ['Game [A_Disk 1].adf', 'Game [A_Disk 2].adf',
             'Game [B_Disk 1].adf', 'Game [B_Disk 2].adf']
    archive = _zip(tmp_path / 'Game.zip', {f'inner/{n}': b'x' for n in names})
    # The listing names them without the folder, so the walk is the path taken.
    monkeypatch.setattr(rt.ArchiveScanner, '_list_archive_contents', lambda self, p: names)
    result = _scanner().create_m3u_playlist(str(archive), move_to_staging=False)
    assert result['success'], result
    lines = (tmp_path / 'Game.m3u').read_text().splitlines()
    assert lines == ['Game/inner/Game [A_Disk 1].adf', 'Game/inner/Game [A_Disk 2].adf']


def test_failed_verify_with_stderr_is_marked_as_a_verify_failure(tmp_path, monkeypatch):
    """L13-C03: the caller reads a flag, not the error text."""
    import scraper.rom_tools as rt
    src = tmp_path / 'Game.iso'
    src.write_bytes(b'x')

    def fake_run(cmd, **_k):
        if cmd[1] == 'createcd':
            open(cmd[cmd.index('-o') + 1], 'wb').close()
            return type('R', (), {'returncode': 0, 'stdout': '', 'stderr': ''})()
        return type('R', (), {'returncode': 1, 'stdout': '', 'stderr': 'SHA1 mismatch'})()
    monkeypatch.setattr(rt.subprocess, 'run', fake_run)
    result = rt.convert_one_to_chd(str(src), 'chdman', skip_existing=False)
    assert result['status'] == 'failed' and result.get('verify_failed') is True


def test_ps3_iso_passes_the_rom_type_check_without_systeminfo(tmp_path):
    """L13-C04: the scan admits a PS3 .iso or .PS3 folder with no
    systeminfo.txt, so rename and launch do too."""
    from services.rom_scanner import rom_type_problem
    (tmp_path / 'ps3').mkdir()
    assert rom_type_problem(str(tmp_path / 'ps3' / 'Game.iso'), str(tmp_path)) is None
    assert rom_type_problem(str(tmp_path / 'ps3' / 'Game.PS3'), str(tmp_path)) is None
    assert rom_type_problem(str(tmp_path / 'ps3' / 'Game.bin'), str(tmp_path)) is not None


def test_scan_of_a_missing_rom_folder_is_an_error(tmp_path, monkeypatch):
    """L13-C05: not a scan that found nothing."""
    import scraper.scan_roms as scan_mod
    from services.rom_scanner import RomPathNotConfigured
    monkeypatch.setattr(scan_mod.settings_manager, 'get_effective_path',
                        lambda *_a, **_k: str(tmp_path / 'gone'))
    with pytest.raises(RomPathNotConfigured, match='gone'):
        scan_mod.scan_roms()


@pytest.mark.parametrize('filename, title', [
    ('Game (vol. 2) (USA).zip', 'Game (vol. 2)'),
    ('Revenge (Europe).zip', 'Revenge'),
    ('Space [hyper] (USA).zip', 'Space [hyper]'),
    ('Game (v1.1).zip', 'Game'),
    ('Game (Rev A).zip', 'Game'),
    ('Game (Rev 1) (USA).zip', 'Game'),
    ('Game [!].zip', 'Game'),
    ('Game [a].zip', 'Game'),
    ('Game [b1].zip', 'Game'),
    ('Game [h1C].zip', 'Game'),
    ('Game [a2] [o1] [p1] [t1] [f1].zip', 'Game'),
    ('Game [f].zip', 'Game'),
    ('Game [T+Eng].zip', 'Game [T+Eng]'),
])
def test_scan_title_cuts_only_at_whole_tags(filename, title):
    """L13-C06: "(v" and "[h" are tag starts only before a version or number.
    The scan names games with derive_title_from_filename (PASS-59-607)."""
    from services.game_utils import derive_title_from_filename
    assert derive_title_from_filename(filename) == title


# --- PASS-59-441 ------------------------------------------------------------

def test_first_scrape_of_an_ai_fill_entry_compares_with_local_time():
    """A05#7: an aware stamp (AI Fill writes UTC) is made naive local time."""
    from services.jobs.ss_region_repair import _first_scrape
    first = _first_scrape('[{"timestamp": "2026-01-01T12:00:00+00:00"}]')
    assert first.tzinfo is None
    assert first < datetime.now()
    mixed = _first_scrape('[{"timestamp": "2026-01-01T12:00:00+00:00"},'
                          ' {"timestamp": "2025-06-01T10:00:00"}]')
    assert mixed == datetime(2025, 6, 1, 10, 0)


def test_image_jobs_never_both_start(monkeypatch, tmp_path):
    """A05#9: each takes its own lock before checking the other's, so two
    starts at once cannot both pass the check."""
    import services.jobs.base as base
    import services.jobs.image_resize as ir
    import services.jobs.webp_migrate as wm
    monkeypatch.setattr(base, '_get_job_lock_dir', lambda: str(tmp_path))
    order = []
    real_acquire, real_held = base.acquire_job_singleton_lock, base.job_lock_held
    for mod in (ir, wm):
        monkeypatch.setattr(mod, 'acquire_job_singleton_lock',
                            lambda n, r=real_acquire: (order.append(('acquire', n)), r(n))[1])
        monkeypatch.setattr(mod, 'job_lock_held',
                            lambda n, r=real_held: (order.append(('held', n)), r(n))[1])
    monkeypatch.setattr(ir.threading, 'Thread', lambda *a, **k: type('T', (), {'start': lambda s: None})())
    job = ir.ImageResizeJob()
    try:
        job.start()
    finally:
        base.release_singleton_fd(job)
    assert order[:2] == [('acquire', 'image_resize'), ('held', 'webp_migrate')]


def _museum_db():
    conn = sqlite3.connect(':memory:')
    conn.row_factory = sqlite3.Row
    conn.execute("""CREATE TABLE system_museum (system_id INTEGER PRIMARY KEY, history TEXT,
        discontinued INTEGER, units_sold TEXT, launch_price TEXT, rival TEXT,
        facts_manual INTEGER DEFAULT 0)""")
    return conn


def test_facts_not_needed_and_facts_not_given_are_told_apart():
    """A15#14: a call that gave nothing is not the same as no call."""
    from services.jobs.museum import fill_missing_facts
    conn = _museum_db()
    conn.execute("INSERT INTO system_museum (system_id, history, rival) VALUES (1, 'H.', 'X')")
    conn.execute("INSERT INTO system_museum (system_id, history) VALUES (2, 'H.')")
    assert fill_missing_facts(conn, 1, 'A', {}, lambda *a, **k: '{}', 'k', 'm', {}) is None
    assert fill_missing_facts(conn, 2, 'B', {}, lambda *a, **k: 'not json', 'k', 'm', {}) is False
