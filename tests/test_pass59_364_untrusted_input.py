"""PASS-59-364: untrusted input and downloaded files are checked before use.

One test per finding. Nothing here reaches the network, the real library or
the real emulator files: downloads, scrapers and subprocess calls are stubbed.
"""
import io
import logging
import math
import os
import sqlite3
import sys
import time
from types import SimpleNamespace

import pytest

_CSRF = 'tok'


@pytest.fixture
def api(tmp_path, monkeypatch):
    """An admin client with a tmp ROM root. Returns (post, roms, client)."""
    import app as app_module
    import settings_manager
    roms = tmp_path / 'roms'
    roms.mkdir()
    user = {'id': 1, 'username': 'admin', 'role': 'admin'}
    monkeypatch.setattr(app_module, 'get_current_user', lambda: user)
    monkeypatch.setattr(app_module, 'get_user_settings', lambda _uid: None)
    monkeypatch.setattr(settings_manager, 'load_settings', lambda: {'setup_completed': True})
    monkeypatch.setattr(settings_manager, 'get_effective_path', lambda key, fallback='': str(roms))
    monkeypatch.setitem(app_module.app.config, 'TESTING', True)
    monkeypatch.setitem(app_module.app.config, 'PROPAGATE_EXCEPTIONS', False)
    client = app_module.app.test_client()
    with client.session_transaction() as sess:
        sess['_csrf_token'] = _CSRF

    def post(route, body):
        if isinstance(body, str):  # a raw JSON text, e.g. 'null'
            return client.post(route, data=body, content_type='application/json',
                               headers={'X-CSRF-Token': _CSRF})
        return client.post(route, json=body, headers={'X-CSRF-Token': _CSRF})
    return post, roms, client


# --- A03#2: PSN image downloads go through the SSRF gate and a size cap -----

class _FakeResp:
    status_code = 200

    def __init__(self, chunks, declared=None):
        self._chunks = chunks
        self.headers = {'Content-Length': str(declared)} if declared else {}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def iter_content(self, chunk_size=8192):
        yield from self._chunks


@pytest.fixture
def psn_net(tmp_path, monkeypatch):
    import config
    import requests
    import services.ssrf as ssrf
    monkeypatch.setattr(config, 'IMAGE_PATH', str(tmp_path / 'images'))
    monkeypatch.setattr(config, 'MAX_MEDIA_DOWNLOAD_BYTES', 1000, raising=False)
    calls = []
    state = SimpleNamespace(resp=_FakeResp([b'x' * 10]), calls=calls)

    def fake_get(url, **kw):
        calls.append((url, kw))
        return state.resp
    monkeypatch.setattr(requests, 'get', fake_get)
    # Stand-in for DNS: any host except an internal one is "public".
    monkeypatch.setattr(ssrf.socket, 'getaddrinfo', lambda host, *a, **k: (
        [(2, 1, 6, '', ('127.0.0.1', 0))] if host in ('localhost', '127.0.0.1')
        else [(2, 1, 6, '', ('93.184.216.34', 0))]))
    monkeypatch.setattr(requests, 'head', lambda *a, **k: SimpleNamespace(status_code=200, headers={}))
    return state


def test_trophy_image_refuses_a_lan_address(psn_net, tmp_path):
    from services.jobs.base import _download_psn_trophy_image
    assert _download_psn_trophy_image('NPWR1_00', 'http://127.0.0.1:8080/a.png') is None
    assert psn_net.calls == []


def test_avatar_refuses_a_lan_address(psn_net):
    from services.jobs.base import _download_psn_avatar
    assert _download_psn_avatar('bob', 'http://127.0.0.1/a.png') is None
    assert psn_net.calls == []


def test_trophy_image_stops_at_the_size_cap(psn_net, tmp_path):
    from services.jobs.base import _download_psn_trophy_image
    psn_net.resp = _FakeResp([b'x' * 600, b'x' * 600])
    assert _download_psn_trophy_image('NPWR1_00', 'https://cdn.example/a.png') is None
    assert not list((tmp_path / 'images').rglob('*.PNG'))
    assert not list((tmp_path / 'images').rglob('*.part'))


def test_avatar_stops_at_the_size_cap(psn_net, tmp_path):
    from services.jobs.base import _download_psn_avatar
    psn_net.resp = _FakeResp([b'x' * 600, b'x' * 600])
    assert _download_psn_avatar('bob', 'https://cdn.example/a.png') is None
    assert not list((tmp_path / 'images').rglob('psn_bob*'))


def test_a_small_trophy_image_is_saved_without_following_redirects(psn_net, tmp_path):
    from services.jobs.base import _download_psn_trophy_image
    assert _download_psn_trophy_image('NPWR1_00', 'https://cdn.example/a.png') == 'ICON0.PNG'
    assert (tmp_path / 'images' / 'trophies' / 'NPWR1_00' / 'ICON0.PNG').read_bytes() == b'x' * 10
    assert psn_net.calls[0][1].get('allow_redirects') is False


# --- A03#12: npwr_id is checked before it names a folder -------------------

@pytest.mark.parametrize('bad', ['../evil', 'a/b', '..', 'NPWR1.00', '', 'x y'])
def test_trophy_image_refuses_a_path_like_npwr_id(psn_net, tmp_path, bad):
    from services.jobs.base import _download_psn_trophy_image
    assert _download_psn_trophy_image(bad, 'https://cdn.example/a.png') is None
    assert psn_net.calls == []


def test_the_single_game_sync_route_refuses_a_bad_npwr_id(api):
    post, _roms, _c = api
    resp = post('/api/psn/sync/bad.id', {})
    assert resp.status_code == 400
    assert 'Invalid' in resp.get_json()['error']


# --- A03#11 / VD-L20: an unknown scrape mode is refused ---------------------

def test_bulk_route_refuses_an_unknown_mode(api, monkeypatch):
    import routes.bulk_scrape as rb
    post, _r, _c = api
    seen = []
    monkeypatch.setattr(rb.bulk_scrape_job, 'start', lambda *a, **k: seen.append(a) or {'success': True})
    resp = post('/api/bulk-scrape-job/start', {'game_ids': [1], 'scrape_mode': 'everything'})
    assert resp.status_code == 400 and seen == []
    resp = post('/api/bulk-scrape-job/start', {'game_ids': [1], 'scrape_mode': 'full_rescrape'})
    assert resp.status_code == 200 and len(seen) == 1


def test_bulk_route_answers_400_to_a_null_body(api):
    post, _r, _c = api
    assert post('/api/bulk-scrape-job/start', 'null').status_code == 400


def test_bulk_start_refuses_an_unknown_mode():
    from services.jobs import bulk_scrape_job
    reply = bulk_scrape_job.start([1], None, None, 'everything')
    assert reply['success'] is False
    assert not bulk_scrape_job.running


# --- A05#1: only the image types we accept reach the decoder ----------------

_EPS = b'%!PS-Adobe-3.0 EPSF-3.0\n%%BoundingBox: 0 0 10 10\n%%EndComments\n'


def _bmp_bytes():
    from PIL import Image
    buf = io.BytesIO()
    Image.new('RGB', (4, 4), 'red').save(buf, 'BMP')
    return buf.getvalue()


def test_an_eps_upload_is_not_a_valid_image():
    from services.game_media_service import _validate_image_bytes
    assert _validate_image_bytes(_EPS) is False


def test_a_bmp_is_still_a_valid_image():
    from services.game_media_service import _validate_image_bytes
    assert _validate_image_bytes(_bmp_bytes()) is True


def test_format_fix_never_hands_an_eps_to_ghostscript(tmp_path, monkeypatch):
    from PIL import EpsImagePlugin
    from services import image_utils
    called = []
    monkeypatch.setattr(EpsImagePlugin.EpsImageFile, 'load',
                        lambda self, *a, **k: called.append(1))
    path = tmp_path / 'x.png'
    path.write_bytes(_EPS)
    image_utils._ensure_format_matches_extension(str(path))
    assert called == []


def test_dhash_does_not_decode_an_eps(tmp_path, monkeypatch):
    from PIL import EpsImagePlugin
    from scraper.image_dedup import compute_dhash
    called = []
    monkeypatch.setattr(EpsImagePlugin.EpsImageFile, 'load',
                        lambda self, *a, **k: called.append(1))
    path = tmp_path / 'x.png'
    path.write_bytes(_EPS)
    assert compute_dhash(str(path)) is None
    assert called == []


# --- A05#8: the cleanup window guard cannot be switched off -----------------

@pytest.mark.parametrize('override', [math.inf, math.nan])
def test_a_non_finite_override_does_not_disable_the_guard(tmp_path, monkeypatch, override):
    import config
    from services import media_cleanup
    monkeypatch.setattr(config, 'IMAGE_PATH', str(tmp_path / 'images'))
    monkeypatch.setattr(config, 'STATIC_PATH', str(tmp_path / 'static'))
    monkeypatch.setattr(config, 'VIDEO_PATH', str(tmp_path / 'static' / 'videos'), raising=False)
    for sub in ('boxart', 'boxart_3d', 'screenshots', 'fanart', 'game_logos', 'boxart_back', 'manuals'):
        (tmp_path / 'images' / sub).mkdir(parents=True)
    (tmp_path / 'static' / 'videos').mkdir(parents=True)
    fresh = tmp_path / 'images' / 'boxart' / '11_fresh.png'
    fresh.write_bytes(b'fresh')
    games = [{'id': 1, 'boxart': '', 'boxart_3d': '', 'screenshots': '', 'fanart': '',
              'game_logo': '', 'boxart_back': '', 'video': '', 'manual': ''}]
    orphaned, _ = media_cleanup.find_orphaned_media(games)
    assert [o['filename'] for o in orphaned] == ['11_fresh.png']
    orphaned[0]['scan_started_at'] = time.time() - 500   # file is newer than the scan
    deleted, _errors, _freed = media_cleanup.clean_orphaned_files(
        orphaned, scan_started_override=override)
    assert deleted == 0 and fresh.exists()


def test_a_late_override_cannot_lift_the_scan_guard(tmp_path, monkeypatch):
    import config
    from services import media_cleanup
    monkeypatch.setattr(config, 'IMAGE_PATH', str(tmp_path / 'images'))
    monkeypatch.setattr(config, 'STATIC_PATH', str(tmp_path / 'static'))
    monkeypatch.setattr(config, 'VIDEO_PATH', str(tmp_path / 'static' / 'videos'), raising=False)
    for sub in ('boxart', 'boxart_3d', 'screenshots', 'fanart', 'game_logos', 'boxart_back', 'manuals'):
        (tmp_path / 'images' / sub).mkdir(parents=True)
    (tmp_path / 'static' / 'videos').mkdir(parents=True)
    fresh = tmp_path / 'images' / 'boxart' / '11_fresh.png'
    fresh.write_bytes(b'fresh')
    games = [{'id': 1, 'boxart': '', 'boxart_3d': '', 'screenshots': '', 'fanart': '',
              'game_logo': '', 'boxart_back': '', 'video': '', 'manual': ''}]
    orphaned, _ = media_cleanup.find_orphaned_media(games)
    orphaned[0]['scan_started_at'] = time.time() - 500
    deleted, _e, _f = media_cleanup.clean_orphaned_files(
        orphaned, scan_started_override=time.time() + 10_000)
    assert deleted == 0 and fresh.exists()


@pytest.mark.parametrize('sent', ['inf', 'nan', '-inf'])
def test_clean_route_ignores_a_non_finite_start_time(api, monkeypatch, sent):
    import routes.maintenance as maintenance
    post, _r, _c = api
    seen = []
    monkeypatch.setattr(maintenance, '_scan_orphaned_media', lambda: ([], None))
    monkeypatch.setattr(maintenance, 'clean_orphaned_files',
                        lambda files, scan_started_override=None: seen.append(scan_started_override) or (0, 0, 0))
    assert post('/api/orphaned-media/clean', {'scan_started_at': sent}).status_code == 200
    assert seen == [None]


# --- A08#8: a remote format string is checked before it names a file --------

@pytest.mark.parametrize('fmt', ['../../etc/x', 'php?x=1', 'exe', ''])
def test_pick_media_falls_back_when_the_format_is_odd(fmt):
    from scraper.metadata_merger import _pick_media
    medias = [{'type': 'video', 'url': 'https://x/v', 'format': fmt}]
    assert _pick_media(medias, ('video',), 'mp4', None) == ('https://x/v', 'mp4')


def test_pick_media_keeps_a_known_format():
    from scraper.metadata_merger import _pick_media
    medias = [{'type': 'video', 'url': 'https://x/v', 'format': 'WEBM'}]
    assert _pick_media(medias, ('video',), 'mp4', None) == ('https://x/v', 'webm')


# --- A09a#3: ES-DE media copy keeps only the types a folder serves ----------

@pytest.mark.parametrize('folder, ext, ok', [
    ('boxart', '.png', True), ('boxart', '.svg', False), ('boxart', '.html', False),
    ('screenshots', '.jpg', True), ('videos', '.mp4', True), ('videos', '.png', False),
    ('manuals', '.pdf', True), ('manuals', '.html', False), ('fanart', '.js', False),
])
def test_esde_copy_allows_only_the_folders_own_types(folder, ext, ok):
    from scraper.scrape_esde import _esde_ext_allowed
    assert _esde_ext_allowed(folder, ext) is ok


# --- A09a#6 / A09b#7: scraper ids are checked before they join a URL --------

def test_rawg_refuses_a_path_like_id(monkeypatch):
    import scraper.scrape_rawg as rawg
    sent = []
    monkeypatch.setattr(rawg, '_make_request', lambda path, *a, **k: sent.append(path) or None)
    assert rawg.get_game_details('1/../../x?key=1') is None
    assert sent == []
    rawg.get_game_details('super-mario-bros')
    rawg.get_game_details(3498)
    assert sent == ['games/super-mario-bros', 'games/3498']


@pytest.mark.parametrize('xuid, title', [('1; x', '123'), ('123', '../x'), ('123', '1/2')])
def test_xbox_refuses_a_path_like_id(monkeypatch, xuid, title):
    import scraper.scrape_xbox as xbox
    sent = []
    monkeypatch.setattr(xbox, '_get', lambda key, path, *a, **k: sent.append(path))
    assert xbox.get_achievements('key', xuid, title) is None
    assert sent == []


# --- A10#9: archive extraction has a size bound -----------------------------

def test_extraction_is_killed_past_the_size_cap(tmp_path):
    from scraper.rom_tools import _run_extract
    folder = tmp_path / 'out'
    folder.mkdir()
    cmd = ['sh', '-c', 'while :; do head -c 1000000 /dev/zero >> "$1/big.bin"; done', 'sh', str(folder)]
    start = time.time()
    result = _run_extract(cmd, folder, max_bytes=3_000_000, timeout=60)
    assert result.returncode != 0 and 'more than the limit of 2.86 MB' in result.stderr
    assert time.time() - start < 30


def test_extraction_within_the_cap_succeeds(tmp_path):
    from scraper.rom_tools import _run_extract
    folder = tmp_path / 'out'
    folder.mkdir()
    cmd = ['sh', '-c', 'echo hi > "$1/a.txt"', 'sh', str(folder)]
    result = _run_extract(cmd, folder, max_bytes=1_000_000, timeout=60)
    assert result.returncode == 0 and (folder / 'a.txt').exists()


def test_extraction_times_out(tmp_path):
    from scraper.rom_tools import _run_extract
    result = _run_extract(['sleep', '30'], tmp_path, max_bytes=10**9, timeout=1)
    assert result.returncode != 0 and 'nothing was unpacked for 1 seconds' in result.stderr


def test_a_slow_extraction_that_keeps_writing_is_not_stopped(tmp_path):
    """PASS-59-822: the time limit is for a stall, not for a big archive."""
    from scraper.rom_tools import _run_extract
    folder = tmp_path / 'out'
    folder.mkdir()
    cmd = ['sh', '-c', 'for i in 1 2 3 4 5 6; do head -c 50000 /dev/urandom >> "$1/big.bin"; sleep 0.5; done',
           'sh', str(folder)]
    result = _run_extract(cmd, folder, max_bytes=10**9, timeout=1.5)
    assert result.returncode == 0, result.stderr


# --- A10#15: browse-folders needs a ROM path --------------------------------

def test_browse_folders_refuses_when_the_rom_path_is_unset(api, monkeypatch):
    import settings_manager
    post, _r, _c = api
    monkeypatch.setattr(settings_manager, 'get_effective_path', lambda key, fallback='': '')
    resp = post('/api/rom-tools/browse-folders', {'path': 'data'})
    assert resp.status_code == 400
    assert 'folders' not in (resp.get_json() or {})


# --- A10#16: flags must be real booleans ------------------------------------

def test_create_m3u_refuses_a_string_flag(api):
    post, roms, _c = api
    (roms / 'g.zip').write_bytes(b'x')
    resp = post('/api/rom-tools/archive-scanner/create-m3u',
                {'path': str(roms / 'g.zip'), 'move_to_staging': 'false'})
    assert resp.status_code == 400


def test_batch_m3u_refuses_a_string_flag(api):
    post, roms, _c = api
    (roms / 'g.zip').write_bytes(b'x')
    resp = post('/api/rom-tools/archive-scanner/batch-create-m3u',
                {'paths': [str(roms / 'g.zip')], 'delete_archives': 'false'})
    assert resp.status_code == 400


# --- A11#9: a form title cannot forge a log line ----------------------------

def test_search_title_is_escaped_in_the_log(api, monkeypatch, caplog):
    import config
    import routes.games as games
    _post, _r, client = api
    conn = sqlite3.connect(config.DB_PATH)
    conn.execute("INSERT OR IGNORE INTO systems (id, name, folder) VALUES (9364, 'S364', 's364')")
    conn.execute("INSERT OR IGNORE INTO games (id, title, system_id, rom_path) VALUES (936401, 'G', 9364, '/roms/s364/G.zip')")
    conn.commit()
    conn.close()
    monkeypatch.setattr(games, 'search_games', lambda *a, **k: [])
    with caplog.at_level(logging.INFO):
        resp = client.post('/game/936401', data={'action': 'search', 'title': 'a\nINFO forged line',
                                                  'csrf_token': _CSRF},
                           headers={'X-CSRF-Token': _CSRF})
    assert resp.status_code == 200, (resp.status_code, resp.headers.get('Location'))
    assert any('Searching for' in r.getMessage() for r in caplog.records)
    assert not any('\n' in r.getMessage() for r in caplog.records
                   if 'Searching for' in r.getMessage())


# --- A12#10: PSN exception text stays in the log ----------------------------

def test_psn_connection_error_is_generic(monkeypatch):
    import services.psn_client as trophies

    class Boom:
        def __init__(self, *a, **k):
            raise RuntimeError('secret-detail-123')
    monkeypatch.setattr(trophies, 'PSNAWP', Boom)
    monkeypatch.setattr(trophies, 'PSNAWP_AVAILABLE', True)
    monkeypatch.setattr(trophies, 'load_psn_tokens', lambda uid=None: None)
    client, err = trophies.create_psn_client('npsso', user_id=1, use_cache=False)
    assert client is None and err and 'secret-detail-123' not in err


def test_psn_cached_token_error_is_generic(monkeypatch):
    import services.psn_client as trophies

    class Boom:
        def __init__(self, *a, **k):
            raise RuntimeError('secret-detail-456')
    monkeypatch.setattr(trophies, 'PSNAWP', Boom)
    monkeypatch.setattr(trophies, 'PSNAWP_AVAILABLE', True)
    monkeypatch.setattr(trophies, 'load_psn_tokens',
                        lambda uid=None: {'refresh_token_expires_at': time.time() + 999})
    monkeypatch.setattr(trophies, 'save_psn_tokens', lambda *a, **k: None)
    client, err = trophies.create_psn_client('npsso', user_id=1, allow_npsso_fallback=False)
    assert client is None and err and 'secret-detail-456' not in err


# --- A12#11: null or non-object bodies answer 400 ---------------------------

@pytest.mark.parametrize('route', [
    '/api/psn/link-game', '/api/psn/edit-group-name',
    '/api/psn/save-npsso', '/api/psn/bulk-refresh/start',
])
@pytest.mark.parametrize('body', ['null', '[1]', '"x"'])
def test_psn_post_routes_refuse_a_non_object_body(api, route, body):
    post, _r, _c = api
    assert post(route, body).status_code == 400


# --- B10b#1: release_year is a whole number ---------------------------------

@pytest.mark.parametrize('year', ['<img src=x onerror=alert(1)>', 'abc', 1.5, [1], True])
def test_controller_release_year_must_be_a_whole_number(api, year):
    post, _r, _c = api
    resp = post('/api/controllers', {'name': 'Pad 364', 'release_year': year})
    assert resp.status_code == 400


def test_controller_template_escapes_the_year():
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    text = open(os.path.join(here, 'templates', 'controllers.html'), encoding='utf-8').read()
    assert '(${c.release_year})' not in text
    assert 'escapeHtml(String(c.release_year))' in text


# --- L08-C01: a trailing slash does not hide a symlink ----------------------

def test_a_symlink_typed_with_a_trailing_slash_is_refused(tmp_path):
    from services.security import validate_settings_path
    real = tmp_path / 'real'
    real.mkdir()
    link = tmp_path / 'link'
    link.symlink_to(real, target_is_directory=True)
    assert validate_settings_path(str(link))[0] is False
    assert validate_settings_path(str(link) + '/')[0] is False
    assert validate_settings_path(str(real) + '/')[0] is True
