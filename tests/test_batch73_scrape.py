"""Batch 73, the scrape lane: PASS-59-695, 696, 704, 737, 740, 742, 746, 747."""

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest


# --- PASS-59-695: pinned downloads have a connection pool of their own --------

@pytest.fixture
def local_server():
    """A keep-alive server that notes the client port of each request's path."""
    ports = {}

    class Handler(BaseHTTPRequestHandler):
        protocol_version = 'HTTP/1.1'

        def _reply(self, body):
            ports.setdefault(self.path, []).append(self.client_address[1])
            self.send_response(200)
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            if self.command != 'HEAD':
                self.wfile.write(body)

        def do_GET(self):
            self._reply(b'x' * 8)

        do_HEAD = do_GET

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f'http://127.0.0.1:{server.server_address[1]}', ports
    server.shutdown()
    server.server_close()


@pytest.mark.parametrize('downloader', ['download_image', '_fetch_atomic'])
def test_a_pinned_download_never_reuses_an_unpinned_connection(
        downloader, local_server, tmp_path, monkeypatch):
    from scraper import base_scraper, metadata_merger
    from services import ssrf
    base, ports = local_server
    monkeypatch.setenv('NO_PROXY', '*')
    monkeypatch.setattr(ssrf, '_ip_is_public', lambda ip: True)
    monkeypatch.setattr(base_scraper, 'downloaded_media_ok', lambda *a: True)

    assert base_scraper.http_get(f'{base}/api').content  # read, so it is pooled
    dest = str(tmp_path / 'manuals' / 'm.pdf')
    if downloader == 'download_image':
        assert base_scraper.download_image(f'{base}/media', dest)
    else:
        assert metadata_merger._fetch_atomic(f'{base}/media', dest, timeout=5)

    assert not set(ports['/media']) & set(ports['/api'])


# --- PASS-59-696: downloads and API calls share the account's thread limit ----

def test_screenscraper_downloads_and_calls_share_the_thread_limit(tmp_path, monkeypatch):
    import time

    from scraper import base_scraper, metadata_merger, scrape_screenscraper as ss
    from services import ssrf

    active, peak, seen, lock = [0], [0], [], threading.Lock()

    def request():
        with lock:
            active[0] += 1
            peak[0] = max(peak[0], active[0])
        time.sleep(0.05)
        with lock:
            active[0] -= 1
            seen.append(1)

    class Reply:
        status_code = 404
        headers = {}

        def __enter__(self):
            request()
            return self

        def __exit__(self, *args):
            return False

    def api_reply(url, params, timeout, retries):
        request()

    monkeypatch.setattr(ss, 'account_max_threads', 1)
    monkeypatch.setattr(ss, '_ss_request', api_reply)
    monkeypatch.setattr(ssrf, 'validate_outbound_url', lambda url, **k: (True, url, ['93.184.216.34']))
    monkeypatch.setattr(ssrf, 'validate_and_pin_url', lambda s, url, **k: (url, '93.184.216.34', None))
    monkeypatch.setattr(base_scraper._download_session, 'get', lambda *a, **k: Reply())

    url = 'https://neoclone.screenscraper.fr/api2/mediaJeu.php'
    jobs = [
        lambda: base_scraper.download_image(url, str(tmp_path / 'a.png')),
        lambda: metadata_merger._fetch_atomic(url, str(tmp_path / 'b.pdf'), timeout=5),
        lambda: ss._ss_request_with_retry(url, []),
    ]
    threads = [threading.Thread(target=job) for job in jobs]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(5)

    assert (len(seen), peak[0]) == (3, 1)


# --- PASS-59-704: a reply too large to read is not an outage -------------------

def test_an_oversized_screenscraper_reply_is_not_the_service_being_down(monkeypatch):
    import config
    from scraper import scrape_screenscraper as ss, service_limits

    class Huge:
        status_code = 200
        headers = {'Content-Length': '999999'}

        def close(self):
            pass

    monkeypatch.setattr(config, 'MAX_API_RESPONSE_BYTES', 100, raising=False)
    monkeypatch.setattr(service_limits, 'wait_for_turn', lambda name: True)
    monkeypatch.setattr(service_limits, 'stopped', lambda name: None)
    monkeypatch.setattr(ss._http_session, 'get', lambda *a, **k: Huge())

    assert ss.search_game('Sonic', 'megadrive', 'u', 'p') is None
    assert ss.get_game_by_id(1, 'u', 'p', raise_on_outage=True) is None


# --- PASS-59-747: only the raw ScreenScraper record shape is read -------------

def test_screenscraper_applier_reads_no_flat_keys():
    from scraper import metadata_merger as mm
    metadata = mm.empty_metadata()
    mm.apply_screenscraper_to_metadata(metadata, {
        'title': 'T', 'description': 'D', 'release_date': '1991-06-23', 'developer': 'Dev',
        'publisher': 'Pub', 'players': '1', 'franchise': 'F', 'user_score': 80,
        'esrb_rating': 'E', 'media': {'fanart': 'https://x/f.jpg'},
    }, 1, {'filled_fields': []})
    assert {k: v for k, v in metadata.items() if v} == {}


# --- PASS-59-737: the merger's board lists come from RATING_COLUMNS -----------

def test_the_merger_takes_a_new_rating_board_from_the_one_list(monkeypatch):
    from scraper import metadata_merger as mm
    monkeypatch.setattr(mm, 'RATING_COLUMNS', (*mm.RATING_COLUMNS, 'new_rating'), raising=False)
    metadata = mm.empty_metadata()
    assert 'new_rating' in metadata
    mm.apply_ai_to_metadata(metadata, {'new_rating': 'X'}, 1, {'filled_fields': []})
    assert metadata['new_rating'] == 'X'


# --- PASS-59-740: TheGamesDB screenshots use the shared loop ------------------

def test_a_tgdb_screenshot_already_on_disk_is_listed_without_a_download(tmp_path, monkeypatch):
    from scraper import image_dedup, metadata_merger as mm, scrape_thegamesdb as tgdb
    for module in (mm, tgdb, image_dedup):
        monkeypatch.setattr(module, 'IMAGE_PATH', str(tmp_path), raising=False)
    fetched = []
    monkeypatch.setattr(tgdb, 'download_image',
                        lambda url, path, **k: fetched.append(url) or True)
    from services.image_utils import preferred_image_extension
    name = f"w1_tgdb_ss1{preferred_image_extension('screenshots', '.jpg')}"
    (tmp_path / 'screenshots').mkdir()
    (tmp_path / 'screenshots' / name).write_bytes(b'x')

    metadata = mm.empty_metadata()
    mm.apply_tgdb_to_metadata(
        metadata, {'screenshot_urls': ['https://cdn.thegamesdb.net/screenshots/a.jpg']},
        'w1', {'filled_fields': []})

    assert (fetched, metadata['screenshots']) == ([], name)


@pytest.mark.parametrize('source', ['tgdb', 'igdb', 'rawg', 'mobygames', 'screenscraper', 'steam'])
@pytest.mark.parametrize('arrives', [True, False])
def test_full_rescrape_replaces_a_screenshot_of_the_same_name(
        source, arrives, tmp_path, monkeypatch):
    from scraper import image_dedup, metadata_merger as mm, scrape_thegamesdb as tgdb
    for module in (mm, tgdb, image_dedup):
        monkeypatch.setattr(module, 'IMAGE_PATH', str(tmp_path), raising=False)
    fetched = []

    def fetch(url, path, *a, **k):
        if 'screenshots' in str(path):
            fetched.append(url)
        return arrives

    monkeypatch.setattr(tgdb, 'download_image', fetch)
    monkeypatch.setattr(mm, '_download_and_finalize', fetch)
    monkeypatch.setattr(mm, 'per_game_screenshots_fit', lambda *a: True)
    monkeypatch.setattr(mm, 'keep_screenshot_if_unique', lambda *a: True)
    url = 'https://cdn.thegamesdb.net/a.jpg'
    stem, ext, call = {
        'tgdb': ('w1_tgdb_ss1', '.jpg', lambda m, r, **k: mm.apply_tgdb_to_metadata(
            m, {'screenshot_urls': [url]}, 'w1', r, **k)),
        'igdb': ('w1_igdb_ss1', '.jpg', lambda m, r, **k: mm.apply_igdb_to_metadata(
            m, {'screenshots': [{'url': url}]}, 'w1', r, **k)),
        'rawg': ('w1_rawg_ss1', '.jpg', lambda m, r, **k: mm.apply_rawg_to_metadata(
            m, {'screenshot_urls': [url]}, 'w1', r, **k)),
        'mobygames': ('w1_moby_ss1', '.jpg', lambda m, r, **k: mm.apply_mobygames_to_metadata(
            m, {'screenshots': [{'platform_id': 9, 'images': [{'image_url': url}]}]},
            'w1', r, platform_id=9, **k)),
        'screenscraper': ('w1_ss_screenshot_0', '.jpg',
                          lambda m, r, **k: mm.apply_screenscraper_to_metadata(
                              m, {'medias': [{'type': 'ss', 'url': url, 'format': 'jpg'}]},
                              'w1', r, **k)),
        'steam': ('w1_steam_ss1', '.jpg', lambda m, r, **k: mm.apply_steam_to_metadata(
            m, {'screenshots': [{'path_full': url}]}, '10', 'w1', r, **k)),
    }[source]
    name = f"{stem}{mm.preferred_image_extension('screenshots', ext)}"
    (tmp_path / 'screenshots').mkdir()
    (tmp_path / 'screenshots' / name).write_bytes(b'old picture')

    metadata = mm.empty_metadata()
    call(metadata, {'filled_fields': []}, media_force=True)

    # A picture that does not arrive leaves the old one on the game.
    assert (fetched, metadata['screenshots']) == ([url], name)


def test_full_rescrape_fetches_again_a_shot_judged_kept(tmp_path, monkeypatch):
    from scraper import metadata_merger as mm
    monkeypatch.setattr(mm, 'IMAGE_PATH', str(tmp_path))
    url = 'https://x/a.jpg'
    monkeypatch.setattr(mm, '_judged_screenshots',
                        lambda *a: {mm.screenshot_url_key(url): ('kept', 'old.webp')})
    monkeypatch.setattr(mm, 'keep_screenshot_if_unique', lambda *a: True)
    monkeypatch.setattr(mm, 'get_existing_screenshot_hashes', lambda *a: [])
    (tmp_path / 'screenshots').mkdir()
    (tmp_path / 'screenshots' / 'old.webp').write_bytes(b'x')
    fetched = []

    got = mm._fetch_new_screenshots('w1', ['primary.webp'], [(url, 'new.webp')], 'X',
                                    lambda u, p: fetched.append(u) or True, overwrite=True)

    assert (fetched, got) == ([url], ['new.webp'])


# --- PASS-59-742: the RAWG merger hands its screenshot list to the shared loop

def test_rawg_passes_its_own_screenshot_list_to_the_shared_loop(monkeypatch):
    from scraper import metadata_merger as mm
    seen = []
    monkeypatch.setattr(mm, 'per_game_screenshots_fit', lambda *a: True)
    monkeypatch.setattr(mm, '_fetch_new_screenshots',
                        lambda game_id, existing, *a, **k: seen.append(list(existing)) or [])
    metadata = mm.empty_metadata()
    metadata['screenshots'] = 'a.webp, b.webp'
    mm.apply_rawg_to_metadata(metadata, {'screenshot_urls': ['https://x/1.jpg']}, 'w1',
                              {'filled_fields': []})
    assert seen == [['a.webp', 'b.webp']]


# --- PASS-59-746: a bad dump is not suggested as a version of the good copy ----

def test_a_bad_dump_is_not_suggested_as_a_version_of_the_good_copy(monkeypatch):
    from services import version_groups as vg
    rows = [{'id': i, 'system_id': 1, 'title': 'Game', 'rom_path': path, 'region': None,
             'igdb_id': 5, 'screenscraper_id': None, 'alternate_titles': None,
             'version_group_id': None}
            for i, path in enumerate(['Game (USA).zip', 'Game [b1].zip', 'Game (Europe).zip',
                                      'Other [a].zip', 'Other (USA).zip'], start=1)]
    for row in rows[3:]:
        row.update(title='Other', igdb_id=9)
    monkeypatch.setattr(vg, 'query',
                        lambda sql, *a, **k: [] if 'rejections' in sql else rows)

    suggested = [sorted(g['id'] for g in s['games']) for s in vg.suggest_groups()]

    assert sorted(suggested) == [[1, 3], [4, 5]]
