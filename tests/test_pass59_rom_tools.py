"""Pass 59.49: saved ROM Tools settings are the tool pages' defaults.

Decision (2026-09-26, user): each tool page opens with its tick-boxes preset
from the saved settings, a run may change them, and the server uses the
run's value, falling back to the saved one.

Before this, `ROMToolsConfig.from_dict` had no callers, the Duplicate Finder
and CHD pages ignored the saved settings, the CHD page's three tick-boxes were
never sent (the server always used the saved values, so unticking "Delete
original files" did not stop a delete), and `temp_path` had no reader.
"""
import re

import pytest

from tests._util import read_source

_CSRF = 'tok'


@pytest.fixture
def pages(monkeypatch):
    import app as app_module
    user = {'id': 1, 'username': 'admin', 'role': 'admin'}
    monkeypatch.setattr('app.get_current_user', lambda: user)
    monkeypatch.setattr('app.get_user_settings', lambda _uid: {})
    monkeypatch.setattr('app.settings_manager.load_settings',
                        lambda: {'setup_completed': True, 'rom_path': '/tmp'})

    import routes.tools
    original = routes.tools.load_rom_tools_config

    def get(path, saved):
        import routes.tools as tools
        base = original()
        monkeypatch.setattr(tools, 'load_rom_tools_config', lambda: {**base, **saved})
        resp = app_module.app.test_client().get(path)
        assert resp.status_code == 200, resp.status_code
        return resp.get_data(as_text=True)
    return get


def _checked(html, element_id):
    tag = re.search(rf'<input[^>]*id="{element_id}"[^>]*>', html)
    assert tag, element_id
    return re.search(r'\schecked(\s|>|=)', tag.group(0)) is not None


def test_run_option_prefers_the_request_then_the_setting():
    from routes.tools import _run_option
    saved = {'chd_delete_originals': True}
    assert _run_option({'delete_originals': False}, 'delete_originals',
                       saved, 'chd_delete_originals', False) is False
    assert _run_option({}, 'delete_originals', saved, 'chd_delete_originals', False) is True
    assert _run_option({}, 'delete_originals', {}, 'chd_delete_originals', False) is False
    # A non-boolean from the request is not trusted as a choice.
    assert _run_option({'delete_originals': 'yes'}, 'delete_originals',
                       {}, 'chd_delete_originals', False) is False


def test_duplicate_finder_page_presets_from_settings(pages):
    html = pages('/tools/duplicate-finder', {'ignore_region_tags': False, 'include_archives': True})
    assert not _checked(html, 'optIgnoreRegion')
    assert _checked(html, 'optArchives')


def test_chd_page_presets_from_settings(pages):
    html = pages('/tools/chd-converter', {'chd_verify_after_convert': False,
                                          'chd_delete_originals': True,
                                          'chd_skip_existing': False})
    assert not _checked(html, 'optVerify')
    assert _checked(html, 'optDelete')
    assert not _checked(html, 'optSkip')


def _request_body(src, endpoint):
    """The text of the fetch() call to `endpoint`, up to its closing `});`."""
    start = src.index(f"fetch('{endpoint}'")
    return src[start:src.index('});', start)]


@pytest.mark.parametrize('endpoint,keys', [
    ('/api/rom-tools/chd-converter/scan', ('skip_existing',)),
    ('/api/rom-tools/chd-converter/convert',
     ('skip_existing', 'verify', 'delete_originals')),
])
def test_chd_page_sends_its_tick_boxes(endpoint, keys):
    body = _request_body(read_source('templates/chd_converter.html'), endpoint)
    for key in keys:
        assert re.search(rf'\b{key}\s*:', body), f"{endpoint} request never sends {key}"


@pytest.mark.parametrize('route,body', [
    ('/api/rom-tools/archive-scanner/scan', {}),
    ('/api/rom-tools/archive-scanner/contents', {'path': 'FILE'}),
    ('/api/rom-tools/archive-scanner/remove-files', {'archive_path': 'FILE', 'files': ['a']}),
    ('/api/rom-tools/archive-scanner/clean', {'path': 'FILE'}),
    ('/api/rom-tools/archive-scanner/create-m3u', {'path': 'FILE'}),
    ('/api/rom-tools/archive-scanner/batch-create-m3u', {'paths': ['FILE']}),
])
def test_routes_build_the_scanner_config_from_saved_settings(
        rom_client, monkeypatch, route, body):  # noqa: F811
    import routes.tools as tools
    import scraper.rom_tools as rom_tools
    from tests.test_pass59_119_rom_tools import _inline_threads
    post, roms = rom_client
    _inline_threads(monkeypatch)
    (roms / 'Game.zip').write_bytes(b'x')
    body = {k: (str(roms / 'Game.zip') if v == 'FILE' else [str(roms / 'Game.zip')]
                if v == ['FILE'] else v) for k, v in body.items()}
    saved = {**tools.rom_tools_defaults(), 'chdman_path': 'saved-chdman'}
    monkeypatch.setattr(tools, 'load_rom_tools_config', lambda: saved)
    seen = []
    real = rom_tools.ArchiveScanner

    class Recording(real):
        def __init__(self, config):
            seen.append(config.chdman_path)
            super().__init__(config)

        def scan_for_issues(self, *_a, **_k):
            return None

        def get_archive_contents_detailed(self, *_a, **_k):
            return {'success': True, 'files': []}

        def remove_files_from_archive(self, *_a, **_k):
            return {'success': True}

        def clean_archive(self, *_a, **_k):
            return {'success': True}

        def create_m3u_playlist(self, *_a, **_k):
            return {'success': False, 'error': 'stub'}

        def batch_create_m3u(self, *_a, **_k):
            return {'details': [], 'processed': 0, 'failed': 0}
    monkeypatch.setattr(rom_tools, 'ArchiveScanner', Recording)
    resp = post(route, body)
    assert resp.status_code == 200, resp.get_data(as_text=True)[:300]
    assert seen == ['saved-chdman'], seen


def test_m3u_staging_follows_temp_path(tmp_path):
    from scraper.rom_tools import ArchiveScanner, ROMToolsConfig
    scanner = ArchiveScanner(ROMToolsConfig(temp_path=str(tmp_path)))
    assert scanner._staging_folder().startswith(str(tmp_path))


# --- PASS-59-51: the live scan endpoints refuse symlinks out of the ROM root ---

@pytest.fixture
def rom_client(tmp_path, monkeypatch):
    """An admin test client whose ROM root is an empty tmp folder.

    Returns (post, roms): post(route, body) sends a CSRF-valid JSON POST.
    """
    import app as app_module
    import settings_manager as _settings_manager
    roms = tmp_path / 'roms'
    roms.mkdir()
    user = {'id': 1, 'username': 'admin', 'role': 'admin'}
    monkeypatch.setattr(app_module, 'get_current_user', lambda: user)
    monkeypatch.setattr(app_module, 'get_user_settings', lambda _uid: None)
    monkeypatch.setattr(_settings_manager, 'load_settings',
                        lambda: {'setup_completed': True})
    monkeypatch.setattr(_settings_manager, 'get_effective_path',
                        lambda key, fallback='': str(roms))
    monkeypatch.setitem(app_module.app.config, 'TESTING', True)
    client = app_module.app.test_client()
    with client.session_transaction() as sess:
        sess['_csrf_token'] = _CSRF

    def post(route, body):
        return client.post(route, json=body, headers={'X-CSRF-Token': _CSRF})
    return post, roms


@pytest.fixture
def escaping_rom_root(rom_client, tmp_path):
    """A ROM root holding one real image and a symlink to a folder outside it."""
    post, roms = rom_client
    outside = tmp_path / 'outside'
    outside.mkdir()
    for name in ('inside.chd', 'disc.iso'):
        (roms / name).write_bytes(b'x')
    for name in ('escaped.chd', 'escaped_disc.iso'):
        (outside / name).write_bytes(b'x')
    (roms / 'link').symlink_to(outside, target_is_directory=True)

    def scan(route):
        resp = post(route, {'path': str(roms)})
        assert resp.status_code == 200, resp.get_data(as_text=True)[:200]
        return {f['name'] for f in resp.get_json()['files']}
    return scan


@pytest.mark.parametrize('route,inside', [
    ('/api/rom-tools/chd-verify/scan', 'inside.chd'),
    ('/api/rom-tools/chd-converter/scan', 'disc.iso'),
])
def test_scan_skips_files_reached_through_an_escaping_symlink(
        escaping_rom_root, route, inside):
    names = escaping_rom_root(route)
    assert inside in names
    assert not any(n.startswith('escaped') for n in names), names


def test_find_files_by_suffix_drops_a_link_out_of_the_root(tmp_path):
    from scraper.rom_tools import find_files_by_suffix
    root = tmp_path / 'root'
    root.mkdir()
    outside = tmp_path / 'outside.sfc'
    outside.write_bytes(b'secret')
    (root / 'Real.sfc').write_bytes(b'x')
    (root / 'Evil.sfc').symlink_to(outside)
    for recursive in (True, False):
        found = find_files_by_suffix(root, ['.sfc'], recursive=recursive)
        assert [p.name for p in found] == ['Real.sfc'], recursive


def test_playlist_never_lists_a_symlink_from_the_archive(tmp_path, monkeypatch):
    """The archive names Game.sfc; it unpacks into a sub-folder (so the
    fallback walk runs), next to a member that links out of the folder."""
    import types
    import zipfile
    import scraper.rom_tools as rom_tools
    from scraper.rom_tools import ArchiveScanner, ROMToolsConfig
    archive = tmp_path / 'Game.zip'
    with zipfile.ZipFile(archive, 'w') as zf:
        zf.writestr('Game.sfc', b'x')
        zf.writestr('Other.sfc', b'y')
    outside = tmp_path / 'outside.sfc'
    outside.write_bytes(b'secret')

    def unpack(cmd, folder, *a, **k):
        (folder / 'inner').mkdir()
        (folder / 'inner' / 'Game.sfc').write_bytes(b'x')
        (folder / 'inner' / 'Other.sfc').write_bytes(b'y')
        (folder / 'inner' / 'Evil.sfc').symlink_to(outside)
        return types.SimpleNamespace(returncode=0, stderr='', stdout='')
    monkeypatch.setattr(rom_tools, '_run_extract', unpack)
    result = ArchiveScanner(ROMToolsConfig()).create_m3u_playlist(
        str(archive), move_to_staging=False)
    assert result['success'], result
    assert (tmp_path / 'Game.m3u').read_text().splitlines() == ['Game/inner/Game.sfc', 'Game/inner/Other.sfc']


# --- PASS-59-56: a worker that hits an error ends its task, never hangs it ---

class _InlineThread:
    """Runs the worker inside start(), so the test sees its end state."""
    def __init__(self, target):
        self._target = target
        self.daemon = True

    def start(self):
        self._target()


def test_verify_survives_a_file_deleted_before_its_turn(rom_client, monkeypatch):
    import routes.tools as tools
    post, roms = rom_client
    monkeypatch.setattr(tools.shutil, 'which', lambda _p: '/usr/bin/chdman')
    monkeypatch.setattr(tools.threading, 'Thread', _InlineThread)
    present = roms / 'present.chd'
    present.write_bytes(b'x')
    monkeypatch.setattr(tools.subprocess, 'run',
                        lambda *a, **k: type('R', (), {'returncode': 0, 'stderr': ''})())

    resp = post('/api/rom-tools/chd-verify/verify',
                {'files': [str(roms / 'gone.chd'), str(present)]})
    task = tools._rom_tool_tasks[resp.get_json()['task_id']]
    assert task['status'] == 'completed'
    assert task['results']['valid'] == 1
    assert task['results']['invalid'] == 1


def test_worker_crash_marks_the_task_failed():
    import routes.tools as tools
    task = {'status': 'running', 'logs': []}

    def body():
        raise RuntimeError('boom')
    tools._guarded_worker(task, body)()
    assert task['status'] == 'failed'
    assert task['end_time'] is not None
