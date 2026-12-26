"""Batch 12 A — scrape downloads (PASS-59-412, PASS-59-414).

PF03b#2  ScreenScraper's other media download together, capped by maxthreads.
PF03b#3  One request per file: the streamed GET walks the redirects itself,
         checking and pinning every hop.
PF03b#8  A screenshot address already kept, found a duplicate or refused for a
         game is not downloaded again.
PF03b#14 / PF03a#7  Existing screenshots are hashed only when there is a
         candidate, and a file is hashed once per version.
PF03a#6  ES-DE checks sequel numbers only for rows that score.
"""
import collections
import contextlib
import io
import os
import random
import socket
import threading
import time

import pytest
from PIL import Image

import scraper.image_dedup as dedup
import scraper.metadata_merger as mod
from services import ssrf
from services.database import execute, query


def _png(seed):
    rng = random.Random(seed)
    img = Image.new('L', (9, 8))
    img.putdata([rng.randrange(256) for _ in range(72)])
    buf = io.BytesIO()
    img.resize((90, 80), Image.NEAREST).save(buf, 'PNG')
    return buf.getvalue()


def _picture(path, seed):
    with open(path, 'wb') as f:
        f.write(_png(seed))


class _Reply:
    def __init__(self, status=200, body=b'', location=None):
        self.status_code = status
        self.headers = {'Location': location} if location else {}
        self._body = body
        self.closed = False

    def iter_content(self, chunk_size=8192):
        yield self._body

    def close(self):
        self.closed = True

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False


class _Session:
    """Answers each GET from `replies` (url -> _Reply); counts every call."""

    def __init__(self, replies):
        self.replies = replies
        self.gets = []
        self.heads = []
        self.resolved = []

    def get(self, url, **kw):
        assert kw.get('allow_redirects') is False
        from urllib.parse import urlparse
        host = urlparse(url).hostname
        # What a connection made now would reach.
        self.resolved.append(socket.getaddrinfo(host, 443)[0][4][0])
        self.gets.append(url)
        return self.replies[url]

    def head(self, url, **kw):
        self.heads.append(url)
        return self.replies[url]


# --- PF03b#3: one request per file -------------------------------------------

def test_pinned_get_walks_redirects_with_the_get_and_pins_each_hop(monkeypatch):
    ips = {'a.example': '198.51.100.1', 'b.example': '198.51.100.2'}
    monkeypatch.setattr(ssrf, 'validate_outbound_url',
                        lambda url, **k: (True, url, [ips[url.split('/')[2]]]))
    session = _Session({
        'https://a.example/x': _Reply(302, location='https://b.example/y'),
        'https://b.example/y': _Reply(200, b'body'),
    })
    with ssrf.pinned_get(session, 'https://a.example/x') as r:
        assert b''.join(r.iter_content()) == b'body'
    assert session.gets == ['https://a.example/x', 'https://b.example/y']
    assert session.heads == []
    assert session.resolved == ['198.51.100.1', '198.51.100.2']


def test_pinned_get_refuses_a_redirect_to_a_private_address():
    # Real validate_outbound_url; IP literals need no DNS.
    session = _Session({
        'http://93.184.216.34/a.png': _Reply(302, location='http://127.0.0.1/secret'),
    })
    with pytest.raises(ssrf.BlockedURL, match='disallowed IP range'):
        with ssrf.pinned_get(session, 'http://93.184.216.34/a.png'):
            pass
    assert session.gets == ['http://93.184.216.34/a.png']


def test_pinned_get_refuses_too_many_redirects():
    hops = [f'http://93.184.216.34/{i}' for i in range(6)]
    session = _Session({hops[i]: _Reply(302, location=hops[i + 1]) for i in range(5)})
    with pytest.raises(ssrf.BlockedURL, match='exceeded 3 redirects'):
        with ssrf.pinned_get(session, hops[0], max_redirects=3):
            pass
    assert session.gets == hops[:4]


@pytest.fixture
def merger_network(tmp_path, monkeypatch):
    """The merger's download helpers on a fake session; real SSRF checks."""
    from scraper import base_scraper
    for m in (mod, dedup):
        monkeypatch.setattr(m, 'IMAGE_PATH', str(tmp_path))
    monkeypatch.setattr(mod, 'finalize_downloaded_image', lambda *a: None)
    session = _Session({})
    monkeypatch.setattr(base_scraper._download_session, 'get', session.get)
    monkeypatch.setattr(base_scraper._download_session, 'head', session.head)
    os.makedirs(tmp_path / 'screenshots', exist_ok=True)
    return session, tmp_path


def test_a_download_costs_one_request(merger_network):
    session, folder = merger_network
    url = 'http://93.184.216.34/shot.png'
    session.replies[url] = _Reply(200, _png(1))
    assert mod._download_and_finalize(url, str(folder / 'boxart' / 'b.png'), 'boxart')
    assert (session.heads, session.gets) == ([], [url])


def test_a_download_redirected_to_a_private_address_is_refused(merger_network):
    session, folder = merger_network
    url = 'http://93.184.216.34/shot.png'
    session.replies[url] = _Reply(302, location='http://10.0.0.5/shot.png')
    assert mod._download_and_finalize(url, str(folder / 'boxart' / 'b.png'), 'boxart') is False
    assert mod.download_ss_media(url, str(folder / 'manuals' / 'm.pdf')) is False
    assert session.gets == [url, url]
    assert sorted(os.listdir(folder / 'boxart')) == []


def test_a_download_with_too_many_redirects_is_refused(merger_network):
    session, folder = merger_network
    hops = [f'http://93.184.216.34/{i}' for i in range(6)]
    session.replies.update({hops[i]: _Reply(302, location=hops[i + 1]) for i in range(5)})
    assert mod._download_and_finalize(hops[0], str(folder / 'boxart' / 'b.png'), 'boxart') is False
    assert session.gets == hops[:4]


# --- PF03b#2: ScreenScraper's other media together ---------------------------

def _ss_media_run(monkeypatch, fail=()):
    active, peak, lock = [0], [0], threading.Lock()

    def fake(url, path, timeout=15, image_type=None, screenshot_of=None):
        with lock:
            active[0] += 1
            peak[0] = max(peak[0], active[0])
        time.sleep(0.05)
        with lock:
            active[0] -= 1
        return url not in fail
    monkeypatch.setattr(mod, 'download_ss_media', fake)
    metadata = collections.defaultdict(lambda: None)
    metadata['boxart_back'] = None
    metadata['game_logo'] = None
    ss = {
        'medias': [{'type': 'box-2D', 'url': 'https://x/b.png', 'format': 'png'},
                   {'type': 'box-3D', 'url': 'https://x/3.png', 'format': 'png'},
                   {'type': 'box-2D-back', 'url': 'https://x/k.png', 'format': 'png'},
                   {'type': 'fanart', 'url': 'https://x/f.jpg', 'format': 'jpg'},
                   {'type': 'manuel', 'url': 'https://x/m.pdf', 'format': 'pdf'},
                   {'type': 'wheel-hd', 'url': 'https://x/whd.png', 'format': 'png'},
                   {'type': 'wheel', 'url': 'https://x/w.jpg', 'format': 'jpg'},
                   {'type': 'video-normalized', 'url': 'https://x/vn.mp4', 'format': 'mp4'},
                   {'type': 'video', 'url': 'https://x/v.mkv', 'format': 'mkv'}],
    }
    result = {'filled_fields': []}
    mod.apply_screenscraper_to_metadata(metadata, ss, 7, result)
    return metadata, result['filled_fields'], peak[0]


def test_screenscraper_media_download_together_up_to_maxthreads(monkeypatch):
    from scraper import scrape_screenscraper
    monkeypatch.setattr(scrape_screenscraper, 'account_max_threads', 5, raising=False)
    metadata, filled, peak = _ss_media_run(monkeypatch)
    assert peak == 3
    assert filled == ['boxart (ScreenScraper)', 'boxart_3d (ScreenScraper)',
                      'boxart_back (ScreenScraper)', 'fanart (ScreenScraper)',
                      'game_logo (ScreenScraper)', 'video (ScreenScraper)',
                      'manual (ScreenScraper)']
    assert metadata['video'] == '7_ss_video.mp4'


def test_screenscraper_media_keep_to_one_without_a_known_maxthreads(monkeypatch):
    from scraper import scrape_screenscraper
    monkeypatch.delattr(scrape_screenscraper, 'account_max_threads', raising=False)
    _metadata, _filled, peak = _ss_media_run(monkeypatch)
    assert peak == 1


def test_screenscraper_media_failures_fall_back_as_before(monkeypatch):
    from scraper import scrape_screenscraper
    monkeypatch.setattr(scrape_screenscraper, 'account_max_threads', 3, raising=False)
    metadata, filled, _peak = _ss_media_run(
        monkeypatch, fail={'https://x/f.jpg', 'https://x/whd.png', 'https://x/vn.mp4'})
    assert metadata['fanart'] is None
    assert 'fanart (ScreenScraper)' not in filled
    assert metadata['game_logo'].startswith('7_ss_logo')
    assert metadata['video'] == '7_ss_video.mkv'


# --- PF03b#8: an address already judged is not downloaded again ---------------

@pytest.fixture
def game(tmp_path, monkeypatch, setup_complete):
    import config
    os.makedirs(tmp_path / 'screenshots')
    for m in (mod, dedup, config):
        monkeypatch.setattr(m, 'IMAGE_PATH', str(tmp_path))
    system_id = execute("INSERT INTO systems (name, folder) VALUES ('Batch12AProbe', 'batch12aprobe')")
    gid = execute("INSERT INTO games (title, system_id, rom_path) "
                  "VALUES ('Batch 12 A Probe', ?, 'probe.bin')", (system_id,))
    name = f'{gid}_ss1.png'
    _picture(tmp_path / 'screenshots' / name, seed=100)
    yield gid, name, tmp_path
    execute("DELETE FROM games WHERE id = ?", (gid,))
    execute("DELETE FROM systems WHERE id = ?", (system_id,))


def _rawg(monkeypatch, gid, listed, seeds):
    """Run the RAWG merger over `seeds` (url -> picture seed); the URLs fetched."""
    fetched = []

    def fake(url, path, *a, **k):
        fetched.append(url)
        _picture(path, seed=seeds[url])
        return True
    monkeypatch.setattr(mod, '_download_and_finalize', fake)
    monkeypatch.setattr(mod, 'per_game_screenshots_fit', lambda *a: True)
    metadata = collections.defaultdict(lambda: None)
    metadata['screenshots'] = ','.join(listed)
    mod.apply_rawg_to_metadata(metadata, {'screenshot_urls': list(seeds), 'platforms': [{'id': 26}]},
                               gid, {'filled_fields': []})
    return fetched, [s for s in (metadata['screenshots'] or '').split(',') if s]


def test_a_rescrape_skips_addresses_already_kept_or_found_duplicate(game, monkeypatch):
    gid, name, _dir = game
    seeds = {'https://img/new.jpg': 2, 'https://img/same.jpg': 100}
    fetched, listed = _rawg(monkeypatch, gid, [name], seeds)
    assert fetched == list(seeds)
    assert len(listed) == 2
    stored = dedup.judged_screenshot_urls(gid)
    assert stored['https://img/new.jpg'] == ('kept', listed[1])
    assert stored['https://img/same.jpg'] == ('duplicate', None)

    fetched, again = _rawg(monkeypatch, gid, listed, seeds)
    assert fetched == []
    assert again == listed


def test_a_kept_shot_off_the_list_goes_back_on_without_a_download(game, monkeypatch):
    gid, name, _dir = game
    seeds = {'https://img/new.jpg': 2}
    _fetched, listed = _rawg(monkeypatch, gid, [name], seeds)
    # Full Re-scrape: another source filled the list first.
    fetched, again = _rawg(monkeypatch, gid, [name], seeds)
    assert fetched == []
    assert again == listed


def test_a_cleared_list_fetches_again(game, monkeypatch):
    gid, name, image_dir = game
    seeds = {'https://img/new.jpg': 2}
    _fetched, listed = _rawg(monkeypatch, gid, [name], seeds)
    os.remove(image_dir / 'screenshots' / listed[1])
    fetched, _again = _rawg(monkeypatch, gid, [], seeds)
    assert fetched == ['https://img/new.jpg']


def test_a_refused_address_is_remembered(game, merger_network, monkeypatch):
    gid, _name, image_dir = game
    session, _folder = merger_network
    monkeypatch.setattr(mod, 'IMAGE_PATH', str(image_dir))
    monkeypatch.setattr(mod, 'screenshot_impossible_for_game', lambda *a: True)
    url = 'http://93.184.216.34/wrong.png'
    session.replies[url] = _Reply(200, _png(5))
    path = str(image_dir / 'screenshots' / f'{gid}_x.png')
    job = lambda: 'x' if mod._download_and_finalize(url, path, 'screenshots', screenshot_of=gid) else None  # noqa: E731
    assert mod._download_screenshots_parallel([job], [], 'Test', urls=[url], game_id=gid) == []
    assert dedup.judged_screenshot_urls(gid) == {url: ('refused', None)}


def test_the_addresses_go_with_the_game(game):
    gid, _name, _dir = game
    dedup.remember_screenshot_urls(gid, [('https://img/a.jpg', 'kept', 'a.jpg')])
    assert dedup.judged_screenshot_urls(gid)
    # duplicate_entries.merge moves every row found by foreign key to games.
    fks = query("PRAGMA foreign_key_list('screenshot_sources')")
    assert [(r['table'], r['from']) for r in fks] == [('games', 'game_id')]
    execute("DELETE FROM games WHERE id = ?", (gid,))
    assert query("SELECT 1 FROM screenshot_sources WHERE game_id = ?", (gid,)) == []


def test_no_account_detail_is_stored(game):
    gid, _name, _dir = game
    url = ('https://api.screenscraper.fr/api2/mediaJeu.php?devid=dev&devpassword=dpw'
           '&softname=RetroDB&ssid=me&sspassword=secret&systemeid=1&jeuid=2&media=ss')
    dedup.remember_screenshot_urls(gid, [(url, 'duplicate', None)])
    stored = list(dedup.judged_screenshot_urls(gid))
    assert stored == ['https://api.screenscraper.fr/api2/mediaJeu.php?systemeid=1&jeuid=2&media=ss']


def test_a_wishlist_record_keeps_nothing():
    dedup.remember_screenshot_urls('w5', [('https://img/a.jpg', 'kept', 'a.jpg')])
    assert dedup.judged_screenshot_urls('w5') == {}


# --- PF03b#14 / PF03a#7: hashes only when needed, once per file --------------

def test_no_candidate_hashes_nothing(tmp_path, monkeypatch):
    for m in (mod, dedup):
        monkeypatch.setattr(m, 'IMAGE_PATH', str(tmp_path))
    os.makedirs(tmp_path / 'screenshots')
    monkeypatch.setattr(mod, 'per_game_screenshots_fit', lambda *a: True)
    calls = []
    monkeypatch.setattr(mod, 'get_existing_screenshot_hashes', lambda *a: calls.append(a) or [])
    ext = mod.preferred_image_extension('screenshots', '.jpg')
    _picture(tmp_path / 'screenshots' / f'9001_rawg_ss2{ext}', seed=3)  # already on disk
    metadata = collections.defaultdict(lambda: None)
    metadata['screenshots'] = '9001_ss1.png'
    mod.apply_rawg_to_metadata(metadata, {'screenshot_urls': ['https://img/a.jpg'], 'platforms': []},
                               9001, {'filled_fields': []})
    assert calls == []
    assert metadata['screenshots'] == f'9001_ss1.png,9001_rawg_ss2{ext}'


def test_one_file_is_hashed_once_per_version(tmp_path, monkeypatch):
    monkeypatch.setattr(dedup, 'IMAGE_PATH', str(tmp_path))
    os.makedirs(tmp_path / 'screenshots')
    _picture(tmp_path / 'screenshots' / 'a.png', seed=1)
    real, calls = dedup.compute_dhash, []
    monkeypatch.setattr(dedup, 'compute_dhash', lambda p, *a: calls.append(p) or real(p, *a))
    first = dedup.get_existing_screenshot_hashes(['a.png'])
    assert dedup.get_existing_screenshot_hashes(['a.png']) == first
    assert len(calls) == 1
    time.sleep(0.01)
    _picture(tmp_path / 'screenshots' / 'a.png', seed=2)
    assert dedup.get_existing_screenshot_hashes(['a.png']) != first
    assert len(calls) == 2


def test_esde_with_no_screenshot_hashes_nothing(game, monkeypatch):
    import scraper.scrape_esde as esde
    gid, _name, image_dir = game
    media = image_dir / 'esde_media'
    media.mkdir()
    monkeypatch.setattr(esde, 'IMAGE_PATH', str(image_dir))
    monkeypatch.setattr(esde, '_get_esde_gamelists_path', lambda: None)
    monkeypatch.setattr(esde, '_find_esde_media_base', lambda *a: str(media))
    calls = []
    monkeypatch.setattr(esde, 'get_existing_screenshot_hashes', lambda *a: calls.append(a) or [])
    assert esde.copy_esde_media(gid, {}, existing={'screenshots': f'{gid}_ss1.png'}) == {}
    assert calls == []


# --- PF03a#6: sequel numbers only for rows that score ------------------------

def test_esde_checks_sequel_numbers_only_for_scoring_rows(monkeypatch):
    import scraper.scrape_esde as esde
    monkeypatch.setattr(esde, 'find_gamelist_xml', lambda folder: 'gamelist.xml')
    monkeypatch.setattr(esde, 'parse_gamelist_xml', lambda path: [
        {'name': 'Zelda', 'path': './zelda.zip'},
        {'name': 'Unrelated Thing', 'path': './other.zip'},
    ])
    checked = []

    def checker(title):
        return lambda name: checked.append(name) or True
    monkeypatch.setattr(esde, 'sequel_agreement_checker', checker)
    results = esde.search_esde_games('Zelda', 'snes')
    assert [r['name'] for r in results] == ['Zelda']
    assert checked == ['Zelda']


def test_screenscraper_reply_sets_the_download_limit(monkeypatch):
    from scraper import scrape_screenscraper as ss
    monkeypatch.setattr(ss, 'account_max_threads', 1, raising=False)
    ss._note_account_limits({'response': {'ssuser': {'maxthreads': '4'}}})
    assert ss.account_max_threads == 4
    ss._note_account_limits({'response': {'ssuser': {}}})
    assert ss.account_max_threads == 4  # a reply without the field keeps it


def test_kept_verdict_whose_file_is_gone_downloads_again(tmp_path, monkeypatch):
    from scraper import metadata_merger as mm
    from scraper.image_dedup import screenshot_url_key
    (tmp_path / 'screenshots').mkdir()
    (tmp_path / 'screenshots' / 'on_disk.jpg').write_bytes(b'x')
    monkeypatch.setattr(mm, 'IMAGE_PATH', str(tmp_path))
    judged = {screenshot_url_key('https://a/gone.jpg'): ('kept', 'gone.jpg'),
              screenshot_url_key('https://a/here.jpg'): ('kept', 'on_disk.jpg')}
    relisted = []
    assert mm._judged_before(judged, 'https://a/gone.jpg', ['other.jpg'], relisted) is False
    assert mm._judged_before(judged, 'https://a/here.jpg', ['other.jpg'], relisted) is True
    assert relisted == ['on_disk.jpg']


def test_full_rescrape_forgets_duplicate_verdicts(monkeypatch):
    from scraper import image_dedup
    calls = []
    monkeypatch.setattr('services.database.execute', lambda sql, args=(): calls.append((sql, args)))
    image_dedup.forget_duplicate_verdicts(7)
    image_dedup.forget_duplicate_verdicts('w7')
    assert len(calls) == 1 and "outcome = 'duplicate'" in calls[0][0] and calls[0][1] == (7,)
    import inspect
    from scraper import hybrid_scraper
    src = inspect.getsource(hybrid_scraper)
    assert 'forget_duplicate_verdicts(db_game_id)' in src


def test_pin_matches_the_xn_form_of_a_unicode_host():
    from services import ssrf
    with ssrf.pin_host_ip('bücher.example', '93.184.216.34'):
        assert ssrf._pinned_getaddrinfo('xn--bcher-kva.example', 443)[0][4][0] == '93.184.216.34'
