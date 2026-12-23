"""PASS-59-368: scraping never replaces good pictures or hand-typed data with worse.

Findings from the 2026-12-07 review: A08#1, A08#2, A08#6, A09a#12, A09a#13,
A09b#2, A05#5, L11-C04. A09a#7 (ES-DE copy via a temp file) has no test: the
copy is a closure inside scrape_esde's media step.
"""
import contextlib
import io
import json

from PIL import Image

from tests.test_ai_fill_bulk import _game, _row, db  # noqa: F401  (a fixture)


def _png_bytes(size=(4, 2)):
    buf = io.BytesIO()
    Image.new('RGB', size, (200, 10, 10)).save(buf, 'PNG')
    return buf.getvalue()


# --- A08#1: a 200 reply that is not the file ----------------------------------

class _Reply:
    status_code = 200
    headers = {}

    def __init__(self, body):
        self.body = body

    def iter_content(self, chunk_size):
        yield self.body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _fake_network(monkeypatch, body):
    from services import ssrf
    from scraper import base_scraper
    monkeypatch.setattr(ssrf, 'validate_outbound_url', lambda u: (True, u, ['93.184.216.34']))
    monkeypatch.setattr(ssrf, 'validate_and_pin_url', lambda s, u, **k: (u, '93.184.216.34', None))
    monkeypatch.setattr(ssrf, 'pin_host_ip', lambda h, ip: contextlib.nullcontext())
    monkeypatch.setattr(base_scraper._download_session, 'get', lambda *a, **k: _Reply(body))


def test_a_nomedia_reply_never_replaces_good_boxart(tmp_path, monkeypatch):
    from scraper.metadata_merger import _download_and_finalize
    good = tmp_path / 'boxart' / '1_boxart.png'
    good.parent.mkdir()
    good.write_bytes(_png_bytes())
    _fake_network(monkeypatch, b'NOMEDIA')
    assert _download_and_finalize('https://example.com/x.png', str(good), 'boxart') is False
    assert good.read_bytes() == _png_bytes()


def test_a_nomedia_reply_never_replaces_a_video(tmp_path, monkeypatch):
    from scraper.metadata_merger import _download_and_finalize
    video = tmp_path / '1_video.mp4'
    video.write_bytes(b'\x00\x00\x00\x18ftypmp42rest')
    _fake_network(monkeypatch, b'<html>error</html>')
    assert _download_and_finalize('https://example.com/v.mp4', str(video), 'video') is False
    assert video.read_bytes().startswith(b'\x00\x00\x00\x18ftyp')


def test_base_download_refuses_text_for_an_image(tmp_path, monkeypatch):
    from scraper import base_scraper
    dest = tmp_path / 'boxart' / '1.png'
    dest.parent.mkdir()
    _fake_network(monkeypatch, b'NOMEDIA')
    assert base_scraper.download_image('https://example.com/x.png', str(dest)) is False
    assert not dest.exists()


# --- A08#2: Full Re-scrape keeps the scans no source replaced -----------------

def test_merged_scans_keep_sources_that_did_not_answer():
    from services import box_scans
    old = json.dumps({'version': 1, 'mobygames': {'items': [{'file': 'm.webp'}]}})
    new = json.dumps({'version': 1, 'esde': {'items': [{'file': 'e.webp'}]}})
    record = json.loads(box_scans.merged(old, new))
    assert set(record) >= {'mobygames', 'esde'}
    assert box_scans.merged(old, None) == old


def test_keep_media_seeds_box_scans():
    from scraper import hybrid_scraper
    metadata = {'box_scans': None}
    stored = json.dumps({'mobygames': {'items': []}})
    hybrid_scraper._seed_kept_media(metadata, {'box_scans': stored}, set())
    assert metadata['box_scans'] == stored


# --- A08#6: a typed sort title stays -----------------------------------------

def test_a_typed_sort_title_survives_a_scrape_of_the_same_title():
    from scraper.hybrid_scraper import _normalize_players_and_sort_title
    game = {'title': 'The Legend of Zelda', 'sort_title': 'Zelda 1'}
    metadata = {'title': 'The Legend of Zelda', 'sort_title': 'Zelda 1'}
    _normalize_players_and_sort_title(metadata, game)
    assert metadata['sort_title'] == 'Zelda 1'
    renamed = {'title': 'Zelda II', 'sort_title': 'Zelda 1'}
    _normalize_players_and_sort_title(renamed, game)
    assert renamed['sort_title'] != 'Zelda 1'


# --- A09a#12 / A09a#13: odd AI answers ----------------------------------------

def test_an_object_answer_is_not_stored_as_text():
    from scraper.scrape_ai import _validate_field
    assert _validate_field('description', {'text': 'x'}) == ''


def test_an_infinite_count_is_dropped_not_raised():
    from scraper.scrape_ai import _validate_field
    assert _validate_field('critic_score_count', 'inf') == ''


# --- L11-C04: AI Fill keeps typed similar games ------------------------------

def test_ai_fill_keeps_hand_typed_similar_games(db, monkeypatch):  # noqa: F811
    from scraper import scrape_ai
    from services import ai_fill
    history = json.dumps([{'primary_source': 'manual', 'sources_used': ['Manual edit'],
                           'fields_filled': ['similar_games (manual)'], 'fields_missing': []}])
    gid = _game(db, 'Typed Similar', similar_games='Mine A, Mine B', scrape_history=history)
    monkeypatch.setattr(scrape_ai, 'get_game_details',
                        lambda game_id, title, *a, **k: {'similar_games': 'AI X, AI Y'})
    ai_fill.fill_game(ai_fill.load_game(gid))
    assert _row(db, gid)['similar_games'] == 'Mine A, Mine B'


def test_a_similar_games_edit_is_credited_to_the_person():
    from services.field_sources import hand_edit_history
    out = hand_edit_history(None, {'similar_games': ''}, {'similar_games': 'Mine'})
    assert out and 'similar_games (manual)' in out


# --- A09b#2: ScreenScraper retries without a refused developer login ---------

class _SSReply:
    def __init__(self, status, text, payload=None):
        self.status_code, self.text, self._payload = status, text, payload

    def json(self):
        return self._payload


def test_get_game_by_id_retries_without_rejected_dev_credentials(monkeypatch):
    from scraper import scrape_screenscraper as ss
    sent = []

    def fake(url, params, timeout=60, retries=2):
        sent.append(dict(params))
        if 'devid' in dict(params):
            return _SSReply(200, 'Erreur de login : Vérifier vos identifiants développeur !')
        return _SSReply(200, '{}', {'response': {'jeu': {'id': '5'}}})

    monkeypatch.setattr(ss, '_ss_request_with_retry', fake)
    assert ss.get_game_by_id(5, 'u', 'p', 'dev', 'devpw') == {'id': '5'}
    assert len(sent) == 2 and 'devid' not in sent[1]


def test_a_not_found_is_not_asked_twice(monkeypatch):
    from scraper import scrape_screenscraper as ss
    sent = []
    monkeypatch.setattr(ss, '_ss_request_with_retry',
                        lambda url, params, timeout=60, retries=2: sent.append(1) or _SSReply(404, ''))
    assert ss.get_game_by_id(5, 'u', 'p', 'dev', 'devpw') is None
    assert len(sent) == 1


# --- A05#5: a photo turned by EXIF stays turned -------------------------------

def test_a_re_encode_keeps_exif_orientation(tmp_path):
    from services.image_utils import _ensure_format_matches_extension
    img = Image.new('RGB', (40, 20), (0, 0, 0))
    exif = Image.Exif()
    exif[0x0112] = 6        # shown turned 90 degrees
    path = tmp_path / 'shot.webp'
    img.save(path, 'JPEG', exif=exif.tobytes())   # JPEG bytes under a .webp name
    _ensure_format_matches_extension(str(path))
    with Image.open(path) as out:
        assert out.format == 'WEBP'
        assert out.size == (20, 40)
