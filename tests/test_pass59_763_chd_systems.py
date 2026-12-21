"""PASS-59-763 and 779: CHD Converter picks chdman's command by system, does
not offer discs a system cannot use as CHD, and reports what happened.

No chdman runs: subprocess calls are stubbed.
"""
import pytest

from tests.test_pass59_119_rom_tools import _inline_threads, _wait
from tests.test_pass59_rom_tools import _InlineThread, pages, rom_client  # noqa: F401


def _record_chdman(monkeypatch, calls, stderr='', returncode=0, write=True):
    import scraper.rom_tools as rt

    def run(cmd, **_k):
        calls.append(cmd[1])
        if cmd[1].startswith('create') and write:
            with open(cmd[cmd.index('-o') + 1], 'wb') as f:
                f.write(b'CHD')
        return type('R', (), {'returncode': returncode, 'stderr': stderr})()
    monkeypatch.setattr(rt.subprocess, 'run', run)


@pytest.mark.parametrize('system,name,command', [
    ('ps2', 'Game.iso', 'createdvd'),
    ('psp', 'Game.iso', 'createdvd'),
    ('ps2', 'Game.cue', 'createcd'),
    ('psx', 'Game.iso', 'createcd'),
    ('', 'Game.iso', 'createcd'),
])
def test_command_follows_the_system(tmp_path, monkeypatch, system, name, command):
    from scraper.rom_tools import convert_one_to_chd
    calls = []
    _record_chdman(monkeypatch, calls)
    src = tmp_path / name
    src.write_bytes(b'x')
    result = convert_one_to_chd(str(src), 'chdman', system=system, do_verify=False)
    assert result['status'] == 'success'
    assert calls == [command]


@pytest.mark.parametrize('system', ['gc', 'wii', 'wiiu', 'xbox', 'xbox360', 'ps3'])
def test_helper_skips_systems_without_chd_support(tmp_path, monkeypatch, system):
    from scraper.rom_tools import convert_one_to_chd
    calls = []
    _record_chdman(monkeypatch, calls)
    src = tmp_path / 'Game.iso'
    src.write_bytes(b'x')
    result = convert_one_to_chd(str(src), 'chdman', system=system, delete_original=True)
    assert result['status'] == 'skipped' and result['skip_reason'] == 'no_chd_support'
    assert calls == [] and src.exists()


def test_scan_lists_skipped_discs_with_a_reason(rom_client):  # noqa: F811
    post, roms = rom_client
    for folder, name in (('wii', 'Wii Game.iso'), ('psx', 'Disc.cue'), ('psx', 'Disc.mds'),
                         ('ps2', 'Two.iso')):
        (roms / folder).mkdir(exist_ok=True)
        (roms / folder / name).write_bytes(b'x')
    body = post('/api/rom-tools/chd-converter/scan', {'path': str(roms)}).get_json()
    offered = sorted(f['name'] for f in body['files'])
    assert offered == ['Disc.cue', 'Two.iso']
    skipped = {s['name']: s['reason'] for s in body['skipped']}
    assert set(skipped) == {'Wii Game.iso', 'Disc.mds'}
    assert 'emulator' in skipped['Wii Game.iso'] and '.mds' in skipped['Disc.mds']


def test_convert_route_uses_createdvd_for_ps2(rom_client, monkeypatch):  # noqa: F811
    import routes.tools as tools
    post, roms = rom_client
    monkeypatch.setattr(tools.shutil, 'which', lambda _p: '/usr/bin/chdman')
    _inline_threads(monkeypatch)
    calls = []
    _record_chdman(monkeypatch, calls)
    (roms / 'ps2').mkdir()
    (roms / 'ps2' / 'Game.iso').write_bytes(b'x')
    post('/api/rom-tools/chd-converter/convert',
         {'files': [str(roms / 'ps2' / 'Game.iso')], 'verify': False})
    assert calls == ['createdvd']


def _run_convert(rom_client, monkeypatch, files, **options):  # noqa: F811
    import routes.tools as tools
    post, _roms = rom_client
    monkeypatch.setattr(tools.shutil, 'which', lambda _p: '/usr/bin/chdman')
    _inline_threads(monkeypatch)
    body = post('/api/rom-tools/chd-converter/convert',
                {'files': [str(f) for f in files], **options}).get_json()
    return tools._rom_tool_tasks[body['task_id']]


def test_kept_original_is_said_in_the_log(rom_client, monkeypatch):  # noqa: F811
    _post, roms = rom_client
    _record_chdman(monkeypatch, [])
    (roms / 'Game.cue').write_bytes(b'cue')
    task = _run_convert(rom_client, monkeypatch, [roms / 'Game.cue'],
                        verify=False, delete_originals=True)
    log = '\n'.join(task['logs'])
    assert 'original was kept' in log and 'not verified' in log


def test_failure_log_gives_the_reason_without_the_folder(rom_client, monkeypatch):  # noqa: F811
    _post, roms = rom_client
    _record_chdman(monkeypatch, [], returncode=1,
                   stderr=f"noise\nError opening input file '{roms}/Game.cue': bad sheet\n",
                   write=False)
    (roms / 'Game.cue').write_bytes(b'cue')
    task = _run_convert(rom_client, monkeypatch, [roms / 'Game.cue'], verify=False)
    failed = [ln for ln in task['logs'] if '✗' in ln][0]
    assert 'bad sheet' in failed and 'Game.cue' in failed
    assert str(roms) not in failed and 'Error processing file' not in failed


def test_size_counts_the_cue_and_its_tracks(tmp_path, monkeypatch):
    from scraper.rom_tools import convert_one_to_chd
    _record_chdman(monkeypatch, [])
    cue = tmp_path / 'Game.cue'
    cue.write_text('FILE "Game (Track 1).bin" BINARY\nFILE "Game (Track 2).bin" BINARY\n')
    (tmp_path / 'Game (Track 1).bin').write_bytes(b'a' * 1000)
    (tmp_path / 'Game (Track 2).bin').write_bytes(b'b' * 500)
    result = convert_one_to_chd(str(cue), 'chdman', do_verify=False)
    assert result['original_size'] == cue.stat().st_size + 1500


def test_files_finished_before_cancel_keep_their_status(rom_client, monkeypatch):  # noqa: F811
    import routes.tools as tools
    post, roms = rom_client
    monkeypatch.setattr(tools.shutil, 'which', lambda _p: '/usr/bin/chdman')
    _inline_threads(monkeypatch)
    names = ['a.cue', 'b.cue']
    for n in names:
        (roms / n).write_bytes(b'cue')
    import scraper.rom_tools as rt
    holder = {}

    def run(cmd, **_k):
        if cmd[1] == 'createcd':
            with open(cmd[cmd.index('-o') + 1], 'wb') as f:
                f.write(b'CHD')
            holder['task']['status'] = 'cancelled'   # Cancel pressed mid-file
        return type('R', (), {'returncode': 0, 'stderr': ''})()
    monkeypatch.setattr(rt.subprocess, 'run', run)
    real_start = tools._start_task

    def start(*a, **k):
        holder['task'] = real_start(*a, **k)
        return holder['task']
    monkeypatch.setattr(tools, '_start_task', start)
    post('/api/rom-tools/chd-converter/convert',
         {'files': [str(roms / n) for n in names], 'verify': False})
    task = holder['task']
    assert task['status'] == 'cancelled' and task['end_time']
    assert [(f['source'], f['status']) for f in task['results']['files']] == [
        (str(roms / 'a.cue'), 'success')]


@pytest.mark.parametrize('folder,system', [
    ('GameCube', 'gc'), ('Wii U', 'wiiu'), ('gc', 'gc'), ('PS2', 'ps2'),
    ('Playstation 3', 'ps3'), ('snes', 'snes'), ('Unknown Box', 'unknown box'),
])
def test_alias_folders_map_to_the_catalog_id(tmp_path, folder, system):
    from scraper.rom_tools import chd_system_of
    disc = tmp_path / folder / 'Game.iso'
    disc.parent.mkdir()
    disc.write_bytes(b'x')
    assert chd_system_of(str(disc), str(tmp_path)) == system


def test_gamecube_alias_folder_is_not_offered(tmp_path):
    from scraper.rom_tools import chd_skip_reason, chd_system_of
    disc = tmp_path / 'GameCube' / 'Game.iso'
    disc.parent.mkdir()
    disc.write_bytes(b'x')
    assert chd_skip_reason(str(disc), chd_system_of(str(disc), str(tmp_path))) == 'no_chd_support'
