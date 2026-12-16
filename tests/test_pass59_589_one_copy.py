# =============================================================================
# PASS-59-589 — the scraper core keeps one copy of each repeated rule
# =============================================================================
# Pins for the pieces that were merged. The downloader pins run on both
# metadata_merger downloaders (L10-F04).
# =============================================================================

import contextlib
import io
import os

import pytest

from scraper import metadata_merger


class _Resp:
    status_code = 200

    def __init__(self, body):
        self._body = body
        self.headers = {'Content-Length': str(len(body))}

    def iter_content(self, chunk_size=8192):
        yield self._body


def _png_bytes():
    from PIL import Image
    buf = io.BytesIO()
    Image.new('RGB', (4, 4), (10, 20, 30)).save(buf, 'PNG')
    return buf.getvalue()


@pytest.fixture
def served(monkeypatch):
    """Serve one body from the SSRF-pinned GET and record the fsync calls."""
    from services import ssrf
    state = {'body': b'', 'fsyncs': 0, 'timeouts': []}

    @contextlib.contextmanager
    def fake_pinned_get(_session, url, *, max_redirects=3, timeout=5):
        state['timeouts'].append(timeout)
        yield _Resp(state['body'])

    real_fsync = os.fsync

    def counting_fsync(fd):
        state['fsyncs'] += 1
        return real_fsync(fd)

    monkeypatch.setattr(ssrf, 'pinned_get', fake_pinned_get)
    monkeypatch.setattr(os, 'fsync', counting_fsync)
    monkeypatch.setattr(metadata_merger, 'finalize_downloaded_image', lambda *a, **k: None)
    return state


def _mode(path):
    return os.stat(path).st_mode & 0o777


class TestOneDownloaderCore:
    def test_image_download_syncs_chmods_and_uses_the_timeout(self, served, tmp_path):
        served['body'] = _png_bytes()
        dest = str(tmp_path / 'boxart' / 'a.png')
        assert metadata_merger._download_and_finalize(
            'https://example.invalid/a.png', dest, 'boxart', timeout=7) is True
        assert served['fsyncs'] == 1
        assert served['timeouts'] == [7]
        assert _mode(dest) == 0o644

    def test_manual_download_syncs_chmods_and_uses_the_timeout(self, served, tmp_path):
        served['body'] = b'%PDF-1.4 body'
        dest = str(tmp_path / 'manuals' / 'm.pdf')
        assert metadata_merger.download_ss_media(
            'https://example.invalid/m.pdf', dest, timeout=9) is True
        assert served['fsyncs'] == 1
        assert served['timeouts'] == [9]
        assert _mode(dest) == 0o644
        assert open(dest, 'rb').read() == b'%PDF-1.4 body'

    def test_an_oversize_reply_leaves_nothing_behind(self, served, tmp_path, monkeypatch):
        import config
        monkeypatch.setattr(config, 'MAX_MEDIA_DOWNLOAD_BYTES', 4, raising=False)
        served['body'] = b'%PDF-1.4 body'
        dest = tmp_path / 'manuals' / 'm.pdf'
        assert metadata_merger.download_ss_media('https://example.invalid/m.pdf', str(dest)) is False
        assert not dest.exists()
        assert [p.name for p in dest.parent.iterdir()] == []

    def test_a_bad_image_is_refused_and_not_written(self, served, tmp_path):
        served['body'] = b'<html>error</html>'
        dest = tmp_path / 'boxart' / 'a.png'
        assert metadata_merger._download_and_finalize(
            'https://example.invalid/a.png', str(dest), 'boxart') is False
        assert not dest.exists()
        assert [p.name for p in dest.parent.iterdir()] == []


# --- L10-F05: one retry loop behind http_get and http_post ------------------

class _Reply:
    def __init__(self, status, headers=None, body=b'ok'):
        self.status_code = status
        self.headers = headers or {}
        self.content = body


@pytest.mark.parametrize('verb', ['get', 'post'])
class TestOneRetryLoop:
    def _run(self, monkeypatch, verb, replies):
        from scraper import base_scraper
        calls = []
        sleeps = []
        queue = list(replies)

        def fake(*a, **k):
            calls.append(1)
            item = queue.pop(0)
            if isinstance(item, Exception):
                raise item
            return item

        monkeypatch.setattr(base_scraper._http_session, verb, fake)
        monkeypatch.setattr(base_scraper.time, 'sleep', lambda s: sleeps.append(s))
        fn = base_scraper.http_get if verb == 'get' else base_scraper.http_post
        return fn('https://example.invalid/x'), len(calls), sleeps

    def test_429_waits_for_retry_after_then_succeeds(self, monkeypatch, verb):
        ok = _Reply(200)
        got, calls, sleeps = self._run(monkeypatch, verb, [_Reply(429, {'Retry-After': '7'}), ok])
        assert got is ok and calls == 2 and sleeps == [7]

    def test_retry_after_is_capped_at_a_minute(self, monkeypatch, verb):
        got, calls, sleeps = self._run(monkeypatch, verb, [_Reply(429, {'Retry-After': '900'}), _Reply(200)])
        assert sleeps == [60]

    def test_429_with_no_retries_left_returns_the_reply(self, monkeypatch, verb):
        last = _Reply(429)
        got, calls, _ = self._run(monkeypatch, verb, [_Reply(429), _Reply(429), last])
        assert got is last and calls == 3

    def test_5xx_retries_then_returns_the_last_reply(self, monkeypatch, verb):
        last = _Reply(503)
        got, calls, sleeps = self._run(monkeypatch, verb, [_Reply(503), _Reply(503), last])
        assert got is last and calls == 3 and len(sleeps) == 2

    def test_4xx_is_returned_at_once(self, monkeypatch, verb):
        bad = _Reply(404)
        got, calls, sleeps = self._run(monkeypatch, verb, [bad])
        assert got is bad and calls == 1 and sleeps == []

    def test_timeouts_retry_then_give_up_with_none(self, monkeypatch, verb):
        import requests
        t = requests.exceptions.Timeout('slow')
        got, calls, sleeps = self._run(monkeypatch, verb, [t, t, t])
        assert got is None and calls == 3 and len(sleeps) == 2

    def test_other_errors_return_none_without_retry(self, monkeypatch, verb):
        got, calls, sleeps = self._run(monkeypatch, verb, [ValueError('boom')])
        assert got is None and calls == 1 and sleeps == []

    def test_oversize_body_is_refused(self, monkeypatch, verb):
        from scraper import base_scraper
        monkeypatch.setattr(base_scraper._http_session, verb, lambda *a, **k: _Reply(200, body=b'x' * 50))
        fn = base_scraper.http_get if verb == 'get' else base_scraper.http_post
        assert fn('https://example.invalid/x', max_bytes=10) is None


# --- L10-F23: the date and platform bonus is one rule ----------------------

class TestListingBonus:
    """Each scorer adds the title score, +10 for a date, +150 for a platform
    match; ScreenScraper and TGDB add a region bonus on top."""

    @pytest.mark.parametrize('name,date_key', [
        ('calculate_ss_score', 'release_date'),
        ('calculate_tgdb_score', 'release_date'),
        ('calculate_igdb_score', 'first_release_date'),
        ('calculate_rawg_score', 'release_date'),
        ('calculate_mobygames_score', 'release_date'),
    ])
    def test_bonus_is_ten_for_a_date_and_150_for_the_platform(self, name, date_key):
        from scraper import match_scorer
        fn = getattr(match_scorer, name)
        base = fn({'name': 'Doom'}, 'Doom')
        assert fn({'name': 'Doom', date_key: '1993'}, 'Doom') == base + 10
        assert fn({'name': 'Doom', 'platform_match': True}, 'Doom') == base + 150
        assert fn({'name': 'Doom', date_key: '1993', 'platform_match': True}, 'Doom') == base + 160

    def test_only_igdb_reads_first_release_date(self):
        from scraper import match_scorer
        assert (match_scorer.calculate_igdb_score({'name': 'Doom', 'release_date': '1993'}, 'Doom')
                == match_scorer.calculate_igdb_score({'name': 'Doom'}, 'Doom'))


# --- L10-F13: one rule for the names a result goes by -----------------------

class TestResultNames:
    def test_parsed_record_counts_its_name_and_alternate_titles(self):
        from scraper.match_scorer import result_names
        assert result_names({'name': 'Rockman', 'alternate_titles': [{'title': 'Mega Man'}]}) \
            == ['Rockman', 'Mega Man']

    def test_raw_record_counts_each_regional_name(self):
        from scraper.match_scorer import result_names
        assert result_names({'noms': [{'text': 'Rockman'}, {'text': 'Mega Man'}, 'x', {}]}) \
            == ['Rockman', 'Mega Man']

    def test_game_title_stands_in_for_name_and_empty_gives_one_blank(self):
        from scraper.match_scorer import result_names
        assert result_names({'game_title': 'Doom'}) == ['Doom']
        assert result_names({'noms': []}) == ['']
        assert result_names({}) == ['']

    def test_ss_score_takes_the_best_alternate_title(self):
        from scraper.match_scorer import calculate_ss_score
        plain = calculate_ss_score({'name': 'Rockman'}, 'Mega Man')
        alt = calculate_ss_score({'name': 'Rockman', 'alternate_titles': [{'title': 'Mega Man'}]}, 'Mega Man')
        assert alt > plain


# --- L10-F12: fallback search titles use the matcher's tag stripper ----------

class TestSearchTitleFromFilename:
    @pytest.mark.parametrize('name,expected', [
        ('Sonic The Hedgehog (USA)', 'Sonic The Hedgehog'),
        ('Final Fantasy VII (Disc 1 of 3) (Europe)', 'Final Fantasy VII'),
        ('Zelda - Link to the Past (Rev 1) (v1.1)', 'Zelda: Link to the Past'),
        ('Mega Man (USA) (Beta)', 'Mega Man'),            # the old cleaner kept (Beta)
        ('Tekken 3 (Greatest Hits) [!]', 'Tekken 3'),     # nor did it strip editions or [!]
        ('Plain Title', 'Plain Title'),
    ])
    def test_tags_go_and_dash_becomes_colon(self, name, expected):
        from scraper.hybrid_scraper import _search_title_from_filename
        assert _search_title_from_filename(name) == expected


# --- L10-F24: ScreenScraper credentials come from one place -----------------

def test_ss_credentials_order_matches_the_scraper_calls():
    from scraper.hybrid_scraper import _ss_credentials
    keys = {'screenscraper_username': 'u', 'screenscraper_password': 'p',
            'screenscraper_devid': 'd', 'screenscraper_devpassword': 'dp'}
    assert _ss_credentials(keys) == ('u', 'p', 'd', 'dp')
    assert _ss_credentials({}) == ('', '', '', '')


def test_ss_record_by_file_passes_the_credentials_in_order(monkeypatch):
    from scraper import hybrid_scraper, scrape_screenscraper
    seen = {}
    monkeypatch.setattr(scrape_screenscraper, 'identify_by_file',
                        lambda *a, **k: seen.update(args=a, kw=k) or {'ok': 1})
    keys = {'screenscraper_username': 'u', 'screenscraper_password': 'p',
            'screenscraper_devid': 'd', 'screenscraper_devpassword': 'dp'}
    got = hybrid_scraper._ss_record_by_file(
        {'system_folder': 'snes', 'rom_path': '/r/a.sfc', 'game_id': 1}, keys)
    assert got == {'ok': 1}
    assert seen['args'] == ('/r/a.sfc', 'snes', None, 'u', 'p', 'd', 'dp')


# --- L10-F07: one stale-media clear for fill and force modes -----------------

class _Cur:
    def __init__(self, rowcounts):
        self.rowcounts = list(rowcounts)
        self.rowcount = 0
        self.sql = []

    def execute(self, sql, params):
        self.sql.append((sql, params))
        self.rowcount = self.rowcounts.pop(0)


class _Conn:
    commits = 0

    def commit(self):
        self.commits += 1


def test_clear_stale_media_nulls_only_the_value_it_saw():
    from scraper.hybrid_scraper import _clear_stale_media
    cur, conn, own = _Cur([1, 0]), _Conn(), {}
    _clear_stale_media(conn, cur, 7, [('boxart', 'a.png'), ('fanart', 'b.png')], own, '{n} {fields}')
    assert cur.sql[0] == ("UPDATE games SET boxart = NULL WHERE id = ? AND boxart = ?", (7, 'a.png'))
    assert cur.sql[1][1] == (7, 'b.png')
    assert own == {'boxart': None}      # the row a concurrent upload replaced is not ours
    assert conn.commits == 1


def test_single_media_dirs_names_every_one_file_column():
    from scraper.hybrid_scraper import _single_media_dirs
    assert set(_single_media_dirs()) == {
        'boxart', 'boxart_3d', 'fanart', 'game_logo', 'boxart_back', 'manual'}


# --- L10-F15: ScreenScraper classifications read the shared rating table -----

_SS_RATING_CASES = [
    ('ESRB', 'T', 'esrb_rating', 'T'),
    ('ESRB', 'E10+', 'esrb_rating', 'E10+'),
    ('ESRB', 'KA', 'esrb_rating', 'E'),
    ('ESRB', 'Odd', 'esrb_rating', 'Odd'),         # not on the table: kept as sent
    ('PEGI', '12', 'pegi_rating', 'PEGI 12'),
    ('PEGI', 'PEGI 7', 'pegi_rating', 'PEGI 7'),
    ('PEGI', '99', 'pegi_rating', 'PEGI 99'),
    ('CERO', 'b', 'cero_rating', 'B'),
    ('CERO', 'X', 'cero_rating', None),            # not a CERO rating: dropped
    ('USK', '12', 'usk_rating', '12'),
    ('USK', '13', 'usk_rating', None),
    ('ACB', 'MA15+', 'acb_rating', 'MA15+'),
    ('ACB', ' M ', 'acb_rating', 'M'),
    ('ACB', 'Odd', 'acb_rating', 'Odd'),
    ('CLASSIND', '14', 'classind_rating', '14'),
    ('CLASS_IND', 'L', 'classind_rating', 'L'),
    ('GRAC', '15', 'grac_rating', '15'),
]


@pytest.mark.parametrize('kind,text,field,expected', _SS_RATING_CASES)
def test_ss_classification_values(kind, text, field, expected):
    keys = ('title', 'description', 'release_date', 'developer', 'publisher', 'genre',
            'players', 'esrb_rating', 'boxart', 'boxart_3d', 'screenshots', 'fanart',
            'video', 'manual', 'region', 'modes', 'alternate_titles', 'pegi_rating')
    meta = {k: '' for k in keys}
    result = {'filled_fields': []}
    metadata_merger.apply_screenscraper_to_metadata(
        meta, {'classifications': [{'type': kind, 'text': text}]}, db_game_id=1, result=result)
    assert (meta.get(field) or None) == expected
    assert (f'{field} (ScreenScraper)' in result['filled_fields']) is bool(expected)


def test_a_rating_already_held_is_kept():
    meta = {k: '' for k in ('title', 'description', 'release_date', 'developer', 'publisher',
                            'genre', 'players', 'esrb_rating', 'boxart', 'boxart_3d',
                            'screenshots', 'fanart', 'video', 'manual', 'region', 'modes',
                            'alternate_titles')}
    meta['esrb_rating'] = 'M'
    metadata_merger.apply_screenscraper_to_metadata(
        meta, {'classifications': [{'type': 'ESRB', 'text': 'T'}]}, db_game_id=1,
        result={'filled_fields': []})
    assert meta['esrb_rating'] == 'M'

def test_fetch_atomic_returns_false_when_the_folder_cannot_be_prepared(monkeypatch, tmp_path):
    """A full disk or a folder it may not write makes the download fail
    (False), as download_ss_media did before the shared core; it must not
    raise into the scrape worker."""
    from scraper import metadata_merger as mm

    def refuse(*a, **k):
        raise OSError(28, 'No space left on device')

    monkeypatch.setattr(mm.os, 'makedirs', refuse)
    assert mm._fetch_atomic('https://example.com/m.pdf',
                            str(tmp_path / 'manuals' / 'm.pdf'), timeout=5) is False
