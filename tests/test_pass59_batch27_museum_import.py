"""Batch 27 (museum and imports): one pin per finding.

PASS-59-398  A15#5 a failed background removal is reported, the row is not
             marked edited; A15#15 a bad facts body or an oversized number is
             a 4xx; A15#17 a failed picture clean-up is logged.
PASS-59-450  A13#10 a malformed game entry fails alone; A13#11 a CLZ import
             gets a sort title; A13#12 Steam, Xbox and PSN imports refresh the
             statistics cache.
PASS-59-527  L01-C03 a settings cache hit is a deep copy; L04-C02 trophy
             matching strips every sign; L04-C04 a partial 007 run makes the
             two missing indexes.
PASS-59-569  L08-C02 auto-assign skips a hand-set default; L08-C03 32x and
             tg16 folders get one.
PASS-59-584  L15-C01 NEC and NEC / Hudson Soft are one family line; L15-C03
             Steam's last-played date is in the reader's timezone.
"""
import io
import logging
import os
import sqlite3

import pytest
from PIL import Image

import config
from tests._versions_util import vdb  # noqa: F401  (a fixture)
from tests.test_pass59_218_steam_import import windows  # noqa: F401  (a fixture)

CTRL_ID = 927001


@pytest.fixture(autouse=True)
def _fresh_rate_limits():
    import app as app_module
    app_module.limiter.reset()
    yield
    app_module.limiter.reset()


def _png():
    buf = io.BytesIO()
    Image.new('RGB', (64, 64), (200, 30, 30)).save(buf, 'PNG')
    return buf.getvalue()


@pytest.fixture
def pictured_controller(monkeypatch, tmp_path):
    import app  # noqa: F401 — builds the throwaway schema
    import routes.museum as museum
    monkeypatch.setattr(config, 'IMAGE_PATH', str(tmp_path))
    (tmp_path / 'controllers').mkdir()
    (tmp_path / 'controllers' / f'{CTRL_ID}.webp').write_bytes(_png())
    conn = sqlite3.connect(os.environ['RETRODB_DB_PATH'])
    conn.execute("INSERT OR REPLACE INTO controllers (id, name, image, edited) "
                 "VALUES (?, 'B27 Pad', ?, 0)", (CTRL_ID, f'{CTRL_ID}.webp'))
    conn.commit()
    monkeypatch.setattr(museum, '_get_removebg_key', lambda: '')
    from services import rembg_worker
    monkeypatch.setattr(rembg_worker, 'get', lambda: None)   # no remover installed
    yield conn
    conn.execute("DELETE FROM controllers WHERE id = ?", (CTRL_ID,))
    conn.commit()
    conn.close()


# --- PASS-59-398 --------------------------------------------------------------

def test_a15_5_failed_background_removal_is_an_error_and_not_an_edit(
        pictured_controller, admin_test_client):
    client, csrf = admin_test_client()
    resp = client.post(f'/api/museum/controller-image-removebg/{CTRL_ID}',
                       headers={'X-CSRF-Token': csrf})
    assert resp.status_code >= 400 and resp.get_json()['success'] is False
    edited = pictured_controller.execute(
        "SELECT edited FROM controllers WHERE id = ?", (CTRL_ID,)).fetchone()[0]
    assert edited == 0


def test_a15_5_upload_says_when_the_background_stayed(pictured_controller, admin_test_client):
    client, csrf = admin_test_client()
    resp = client.post(f'/api/museum/controller-image-upload/{CTRL_ID}',
                       data={'image': (io.BytesIO(_png() + bytes(2048)), 'pad.png'),
                             'remove_bg': 'true'},
                       content_type='multipart/form-data', headers={'X-CSRF-Token': csrf})
    body = resp.get_json()
    assert resp.status_code == 200 and body['success'] is True
    assert isinstance(body.get('warning'), str) and body['warning']


@pytest.mark.parametrize('body', [[1, 2], 'text', 7])
def test_a15_15_facts_body_that_is_not_an_object_is_refused(body, admin_test_client, vdb):  # noqa: F811
    client, csrf = admin_test_client()
    resp = client.post(f'/api/museum/facts/{vdb.sid}', json=body,
                       headers={'X-CSRF-Token': csrf})
    assert resp.status_code == 400 and resp.get_json()['success'] is False


def test_a15_15_units_sold_too_big_for_the_database_is_refused(admin_test_client, vdb):  # noqa: F811
    client, csrf = admin_test_client()
    resp = client.post(f'/api/museum/facts/{vdb.sid}', json={'units_sold': 10 ** 20},
                       headers={'X-CSRF-Token': csrf})
    assert resp.status_code == 422 and resp.get_json()['field'] == 'units_sold'


def test_a15_17_failed_picture_cleanup_is_logged(monkeypatch, tmp_path, caplog):
    import routes.museum as museum
    from services import image_utils
    monkeypatch.setattr(config, 'IMAGE_PATH', str(tmp_path))

    def broken(*_a, **_k):
        raise OSError('disk gone')
    monkeypatch.setattr(image_utils, 'standardize_downloaded_image', broken)
    with caplog.at_level(logging.WARNING):
        name = museum._persist_controller_image(CTRL_ID, _png())
    assert name == f'{CTRL_ID}.webp'
    assert any('disk gone' in r.getMessage() for r in caplog.records)


# --- PASS-59-450 --------------------------------------------------------------

def _steam_import(client, csrf, *games):
    return client.post('/api/steam/import', json={'games': list(games)},
                       headers={'X-CSRF-Token': csrf})


def test_a13_10_a_malformed_entry_fails_alone(windows, admin_test_client):  # noqa: F811
    client, csrf = admin_test_client()
    resp = _steam_import(client, csrf, 5, 'x', None, {'appid': 927010, 'name': 'B27 Good'})
    body = resp.get_json()
    assert resp.status_code == 200, body
    assert (body['imported'], body['failed']) == (1, 3)


def test_a13_12_steam_import_refreshes_the_statistics(windows, admin_test_client, monkeypatch):  # noqa: F811
    import routes.platform_import as pi
    calls = []
    monkeypatch.setattr(pi, 'invalidate_analytics_cache', lambda: calls.append(1), raising=False)
    client, csrf = admin_test_client()
    assert _steam_import(client, csrf, {'appid': 927011, 'name': 'B27 Stats'}).status_code == 200
    assert calls


def test_a13_11_clz_import_gives_a_sort_title_and_drops_signs(vdb, admin_test_client):  # noqa: F811
    from services.game_utils import generate_sort_title
    client, csrf = admin_test_client()
    reply = client.post('/api/clz-import/import', headers={'X-CSRF-Token': csrf}, json={
        'games': [{'title': 'The B27 Quest™', 'system_id': vdb.sid, 'system_folder': 'x'}]}).get_json()
    assert reply['imported'] == 1
    title, sort_title = vdb.conn.execute(
        "SELECT title, sort_title FROM games WHERE system_id = ? AND title LIKE '%B27 Quest%'",
        (vdb.sid,)).fetchone()
    assert title == 'The B27 Quest'
    assert sort_title == generate_sort_title('The B27 Quest')


# --- PASS-59-527 --------------------------------------------------------------

def test_l01_c03_a_cached_read_cannot_change_the_cache():
    import settings_manager
    first = settings_manager.load_settings()
    nested = next(k for k, v in first.items() if isinstance(v, dict))
    first[nested]['b27_poison'] = True
    again = settings_manager.load_settings()
    assert 'b27_poison' not in again[nested]


def test_l04_c02_trophy_match_strips_every_sign(monkeypatch):
    import routes.trophies as trophies
    from services import game_query
    monkeypatch.setattr(trophies, 'get_trophy_data', lambda: (
        {'NPWR27': {'title': 'B27 Racer©'}}, None))
    npwr, _ts = game_query.get_trophy_info_for_game('B27 Racer℠', 'Sony PlayStation 3')
    assert npwr == 'NPWR27'


def test_l04_c04_partial_007_run_makes_the_missing_indexes():
    from tests.test_migration_015 import _load
    conn = sqlite3.connect(':memory:')
    conn.execute("CREATE TABLE psn_games (id INTEGER PRIMARY KEY, npwr_id TEXT, "
                 "user_id INTEGER, linked_game_id INTEGER)")
    conn.execute("CREATE TABLE psn_trophies (id INTEGER PRIMARY KEY, psn_game_id INTEGER, "
                 "trophy_id INTEGER, user_id INTEGER)")
    _load('007_psn_user_id').apply(conn)
    names = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'index'")}
    assert {'idx_psn_games_linked', 'idx_psn_trophies_game'} <= names


# --- PASS-59-569 --------------------------------------------------------------

@pytest.fixture
def ctl_db():
    import app  # noqa: F401
    conn = sqlite3.connect(os.environ['RETRODB_DB_PATH'])
    conn.row_factory = sqlite3.Row
    sids = {}
    for folder in ('sega-32x', 'tg-16', 'snes-na'):
        sids[folder] = conn.execute("INSERT INTO systems (name, folder) VALUES (?, ?)",
                                    (folder, folder)).lastrowid
    cids = [conn.execute("INSERT INTO controllers (name) VALUES (?)", (n,)).lastrowid
            for n in ('3-Button Control Pad B27', 'PC Engine Pad B27', 'SNES Controller B27 Hand')]
    conn.execute("INSERT INTO system_controllers (system_id, controller_id, is_default) "
                 "VALUES (?, ?, 1)", (sids['snes-na'], cids[2]))
    conn.commit()
    yield conn, sids
    marks = ','.join('?' * 3)
    conn.execute(f"DELETE FROM system_controllers WHERE system_id IN ({marks})", list(sids.values()))
    conn.execute(f"DELETE FROM systems WHERE id IN ({marks})", list(sids.values()))
    conn.execute(f"DELETE FROM controllers WHERE id IN ({marks})", cids)
    conn.commit()
    conn.close()


def test_l08_c02_c03_auto_assign(ctl_db, admin_test_client):
    conn, sids = ctl_db
    client, csrf = admin_test_client()
    resp = client.post('/api/systems/assign-default-controllers', json={},
                       headers={'X-CSRF-Token': csrf})
    assert resp.status_code == 200
    got = {f: conn.execute("SELECT default_controller_id FROM systems WHERE id = ?",
                           (sid,)).fetchone()[0] for f, sid in sids.items()}
    assert got['sega-32x'] is not None      # L08-C03
    assert got['tg-16'] is not None      # L08-C03
    assert got['snes-na'] is None          # L08-C02: its hand-set default stands


# --- PASS-59-584 --------------------------------------------------------------

def test_l15_c01_a_maker_and_its_partner_are_one_line():
    from services import museum_views as mv
    entries = [
        {'id': 1, 'name': 'PC-FX', 'manufacturer': 'NEC', 'system_type': 'Console', 'first_year': 1994},
        {'id': 2, 'name': 'PC Engine', 'manufacturer': 'NEC / Hudson Soft',
         'system_type': 'Console', 'first_year': 1987},
    ]
    lines = mv.family_lines(entries)
    assert len(lines) == 1 and [e['id'] for e in lines[0][2]] == [2, 1]
    assert [e['id'] for e in mv.family_line(entries, entries[0])] == [2, 1]


def test_l15_c03_steam_last_played_uses_the_readers_timezone():
    with open(os.path.join(config.BASE_DIR, 'templates', 'game_detail.html'), encoding='utf-8') as f:
        page = f.read()
    assert "steam_play.last_played|tz('date')" in page
    import app as app_module
    from flask import g
    from services.template_filters import tz_filter
    with app_module.app.test_request_context():
        g.user_settings = {'timezone': 'Pacific/Auckland'}
        assert tz_filter(1700000000, 'date') == '2023-11-15'   # 22:13 UTC on the 14th
