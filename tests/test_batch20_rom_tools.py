"""Batch 20 (2026-12-10) — ROM tools: whole discs, safe repeat runs, speed,
odd folder names, honest errors (PASS-59-379, 380, 405, 432).

Archives are real zips (zipfile); no chdman runs: subprocess calls are stubbed.
"""
import os
import time
import zipfile
from pathlib import Path

import pytest

from tests.test_pass59_rom_tools import rom_client  # noqa: F401
from tests.test_pass59_237_disc_files import _cue, dup_scan  # noqa: F401


def _zip(path, members):
    with zipfile.ZipFile(path, 'w') as zf:
        for name, data in members.items():
            zf.writestr(name, data)
    return path


def _cue_text(*tracks):
    return ''.join(f'FILE "{t}" BINARY\n  TRACK 01 MODE2/2352\n' for t in tracks)


def _scanner():
    from scraper.rom_tools import ArchiveScanner, ROMToolsConfig
    return ArchiveScanner(ROMToolsConfig())


# --- PASS-59-379: a playlist lists whole discs -----------------------------

def _two_disc_zip(tmp_path):
    return _zip(tmp_path / 'Game.zip', {
        'Game (Disc 1).cue': _cue_text('Game (Disc 1) (Track 1).bin', 'Game (Disc 1) (Track 2).bin'),
        'Game (Disc 1) (Track 1).bin': b'd1t1',
        'Game (Disc 1) (Track 2).bin': b'd1t2',
        'Game (Disc 2).cue': _cue_text('Game (Disc 2) (Track 1).bin'),
        'Game (Disc 2) (Track 1).bin': b'd2t1',
    })


def test_m3u_lists_sheets_not_their_tracks(tmp_path):
    archive = _two_disc_zip(tmp_path)
    result = _scanner().create_m3u_playlist(str(archive), move_to_staging=False)
    assert result['success'], result
    lines = (tmp_path / 'Game.m3u').read_text().splitlines()
    assert lines == ['Game/Game (Disc 1).cue', 'Game/Game (Disc 2).cue']


def test_one_cue_disc_is_not_a_multi_file_archive(tmp_path):
    archive = _zip(tmp_path / 'One.zip', {
        'One.cue': _cue_text('One (Track 1).bin', 'One (Track 2).bin'),
        'One (Track 1).bin': b'a', 'One (Track 2).bin': b'b'})
    issues = _scanner()._check_archive_issues(
        archive, tmp_path, {'corrupted': False, 'multiFile': True, 'unwanted': False})
    assert issues == []
    two = _two_disc_zip(tmp_path)
    issues = _scanner()._check_archive_issues(
        two, tmp_path, {'corrupted': False, 'multiFile': True, 'unwanted': False})
    assert [i['file_count'] for i in issues] == [2]


def test_m3u_never_fills_or_removes_a_folder_made_meanwhile(tmp_path, monkeypatch):
    """Another run made the game folder after this run's existence check."""
    archive = _two_disc_zip(tmp_path)
    folder = tmp_path / 'Game'
    folder.mkdir()
    (folder / 'mine.txt').write_text('first run')
    real_exists = Path.exists
    monkeypatch.setattr(Path, 'exists',
                        lambda self, *a, **k: False if self == folder else real_exists(self, *a, **k))
    result = _scanner().create_m3u_playlist(str(archive), move_to_staging=False)
    monkeypatch.undo()
    assert result['success'] is False
    assert sorted(os.listdir(folder)) == ['mine.txt']


def test_two_chd_runs_write_different_temp_files(tmp_path, monkeypatch):
    import scraper.rom_tools as rt
    src = tmp_path / 'Game.cue'
    src.write_text(_cue_text('Game.bin'))
    outs = []

    def fake_run(cmd, **_k):
        outs.append(cmd[cmd.index('-o') + 1])
        return type('R', (), {'returncode': 1, 'stdout': '', 'stderr': 'stub'})()
    monkeypatch.setattr(rt.subprocess, 'run', fake_run)
    for _ in range(2):
        rt.convert_one_to_chd(str(src), 'chdman', skip_existing=False)
    assert len(set(outs)) == 2
    assert all(o.endswith('.part') and not o.endswith('.chd.part') for o in outs)


# --- PASS-59-405: honest errors, literal folder names ------------------------

def test_failed_listing_is_not_an_empty_archive(tmp_path):
    bad = tmp_path / 'Bad.zip'
    bad.write_bytes(b'not a zip')
    assert _scanner()._list_archive_contents(bad) is None


def test_removal_whose_recheck_fails_is_not_reported_as_done(tmp_path, monkeypatch):
    import scraper.rom_tools as rt
    lists = iter([['Game.sfc', 'readme.txt'], None])
    monkeypatch.setattr(rt.ArchiveScanner, '_list_archive_contents', lambda self, _p: next(lists))
    monkeypatch.setattr(rt.subprocess, 'run', lambda cmd, **_k:
                        type('R', (), {'returncode': 0, 'stdout': '', 'stderr': ''})())
    result = _scanner().remove_files_from_archive(str(tmp_path / 'Game.zip'), ['readme.txt'])
    assert result['success'] is False
    assert 'could not be read' in result['error']


def test_failed_archive_scan_gets_an_end_time(tmp_path):
    from scraper.rom_tools import create_task
    task = create_task('archive_scan')
    _scanner().scan_for_issues(str(tmp_path / 'missing'), task)
    assert task.status == 'error' and task.end_time > 0


def test_bracketed_folder_is_read_literally(tmp_path):
    from scraper.rom_tools import find_files_by_suffix
    folder = tmp_path / '[Redump] PSX'
    folder.mkdir()
    (folder / 'Game.chd').write_bytes(b'x')
    (folder / 'Game.ISO').write_bytes(b'x')
    found = find_files_by_suffix(folder, ['.chd', '.iso'])
    assert [p.name for p in found] == ['Game.ISO', 'Game.chd']


def test_chd_verify_scan_finds_files_in_a_bracketed_folder(rom_client):  # noqa: F811
    import app as app_module
    app_module.limiter.reset()
    post, roms = rom_client
    folder = roms / '[Redump]'
    folder.mkdir()
    (folder / 'Game.chd').write_bytes(b'x')
    resp = post('/api/rom-tools/chd-verify/scan', {'path': str(folder)})
    assert [f['name'] for f in resp.get_json()['files']] == ['Game.chd']


def test_saved_settings_are_checked_again(tmp_path, monkeypatch, rom_client):  # noqa: F811
    import json
    import routes.tools as tools
    _post, roms = rom_client
    saved = tmp_path / 'rom_tools_config.json'
    modes = {'corrupted': True, 'multiFile': False, 'unwanted': True}
    saved.write_text(json.dumps({'chdman_path': '/tmp/evil/chdman', 'roms_path': '/old/roms',
                                 'duplicate_method': 'name', 'scanner_modes': modes}))
    monkeypatch.setattr(tools, '_rom_tools_config_path', lambda: str(saved))
    cfg = tools.load_rom_tools_config()
    assert cfg['chdman_path'] == 'chdman'
    assert cfg['duplicate_method'] == 'name'
    assert cfg['scanner_modes'] == modes  # the scanner page's own choices stay
    assert cfg['roms_path'] == str(roms)


def test_scan_reports_a_system_folder_it_could_not_finish(tmp_path, monkeypatch):
    import sqlite3
    import scraper.scan_roms as scan_mod
    # A database of its own: the scan adds systems, and other tests own theirs.
    db = str(tmp_path / 'scan.db')
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE systems (id INTEGER PRIMARY KEY, name TEXT, folder TEXT UNIQUE, logo TEXT)")
    conn.execute("CREATE TABLE games (id INTEGER PRIMARY KEY, system_id INTEGER, title TEXT, "
                 "rom_path TEXT UNIQUE, scraped INTEGER, created_at TEXT)")
    conn.commit()
    conn.close()
    monkeypatch.setattr(scan_mod, 'get_scraper_conn', lambda: sqlite3.connect(db))
    monkeypatch.setattr(scan_mod.config, 'STATIC_PATH', str(tmp_path))
    roms = tmp_path / 'roms'
    for system in ('nes', 'snes'):
        (roms / system).mkdir(parents=True)
        (roms / system / 'systeminfo.txt').write_text('Supported file extensions:\n.nes .sfc\n')
    monkeypatch.setattr(scan_mod.settings_manager, 'get_effective_path', lambda *_a, **_k: str(roms))
    real_listdir = os.listdir

    def listdir(path):
        if str(path).endswith('snes'):
            raise PermissionError('denied')
        return real_listdir(path)
    monkeypatch.setattr(scan_mod.os, 'listdir', listdir)
    monkeypatch.setattr('services.museum_seed.apply_museum_seed_at', lambda _p: None)
    failed = []
    scan_mod.scan_roms(failed=failed)
    assert [f['folder'] for f in failed] == ['snes']


# --- PASS-59-405: a cue disc is compared by its tracks ----------------------

def test_two_discs_with_alike_sheets_are_not_copies(dup_scan):  # noqa: F811
    _post, roms, run = dup_scan
    for folder, data in (('a', b'disc one'), ('b', b'disc two')):
        (roms / folder).mkdir()
        _cue(roms / folder / 'Game.cue', 'Game.bin')
        (roms / folder / 'Game.bin').write_bytes(data)
    assert run('hash')[1] == []


def test_deleting_a_copied_disc_takes_its_tracks(dup_scan):  # noqa: F811
    post, roms, run = dup_scan
    for folder in ('a', 'b'):
        (roms / folder).mkdir()
        _cue(roms / folder / 'Game.cue', 'Game.bin')
    task_id, groups = run('hash')
    assert len(groups) == 1 and len(groups[0]['files']) == 2
    resp = post('/api/rom-tools/duplicate-finder/delete',
                {'task_id': task_id, 'files': [str(roms / 'a' / 'Game.cue')]})
    assert resp.get_json()['results']['deleted'] == 1
    assert not (roms / 'a' / 'Game.bin').exists()
    assert (roms / 'b' / 'Game.bin').exists()


# --- PASS-59-380: only files that could be copies are read ------------------

def test_hash_mode_reads_only_files_whose_size_matches(dup_scan, monkeypatch):  # noqa: F811
    import builtins
    _post, roms, run = dup_scan
    (roms / 'A.sfc').write_bytes(b'same')
    (roms / 'B.sfc').write_bytes(b'same')
    (roms / 'Lone.sfc').write_bytes(b'a different size')
    opened = []
    real_open = builtins.open

    def spy(path, *a, **k):
        opened.append(os.path.basename(str(path)))
        return real_open(path, *a, **k)
    monkeypatch.setattr(builtins, 'open', spy)
    groups = run('hash')[1]
    monkeypatch.undo()
    assert len(groups) == 1
    assert 'Lone.sfc' not in opened


def test_poll_sends_only_new_log_lines(rom_client):  # noqa: F811
    import app as app_module
    import routes.tools as tools
    task_id = 'poll-batch20'
    tools._rom_tool_tasks[task_id] = {'task_id': task_id, 'status': 'running',
                                      'logs': ['one', 'two', 'three']}
    try:
        client = app_module.app.test_client()
        body = client.get(f'/api/rom-tools/task/{task_id}?log_from=2').get_json()
        assert body['logs'] == ['three'] and body['log_total'] == 3
        assert client.get(f'/api/rom-tools/task/{task_id}').get_json()['logs'] == ['one', 'two', 'three']
    finally:
        tools._rom_tool_tasks.pop(task_id, None)


# --- PASS-59-432: the contents reply marks what the scan calls unwanted -----

def test_contents_marks_custom_pattern_matches(rom_client, monkeypatch):  # noqa: F811
    import routes.tools as tools
    post, roms = rom_client
    archive = _zip(roms / 'Game.zip', {'Game.sfc': b'rom', 'Game sample.wav': b'w', 'readme.txt': b't'})
    real = tools.load_rom_tools_config
    monkeypatch.setattr(tools, 'load_rom_tools_config',
                        lambda: {**real(), 'unwanted_patterns': ['*sample*', '.txt']})
    files = post('/api/rom-tools/archive-scanner/contents', {'path': str(archive)}).get_json()['files']
    assert {f['name']: f['unwanted'] for f in files} == {
        'Game.sfc': False, 'Game sample.wav': True, 'readme.txt': True}
