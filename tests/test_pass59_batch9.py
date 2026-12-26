"""Batch 9 (PASS-59-549, 550, 634, 635, 637, 669, 681): library and game
page edge cases, translated messages, and buttons that match what each role
may do.

Route tests use the throwaway schema conftest points RETRODB_DB_PATH at. The
browser-script checks read the source: the behaviour is walked in a browser.
"""
import io
import logging
import os
import re
import sqlite3
from types import SimpleNamespace

import pytest

from tests._util import read_source

FOLDER = 'batch9'
VIEWER = {'id': 1, 'username': 'viewer-stub', 'role': 'viewer'}
EDITOR = {'id': 1, 'username': 'editor-stub', 'role': 'editor'}


@pytest.fixture
def db():
    import app  # noqa: F401 — builds the throwaway schema
    conn = sqlite3.connect(os.environ['RETRODB_DB_PATH'])
    conn.row_factory = sqlite3.Row
    conn.execute("INSERT OR IGNORE INTO users (id, username, password_hash, role) "
                 "VALUES (1, 'admin-stub', 'x', 'admin')")
    conn.execute("INSERT INTO systems (name, folder) VALUES ('Batch 9', ?)", (FOLDER,))
    sid = conn.execute("SELECT id FROM systems WHERE folder = ?", (FOLDER,)).fetchone()[0]

    def add(title, **cols):
        cols = {'system_id': sid, 'title': title,
                'rom_path': f'/nonexistent/{FOLDER}/{title}.zip', **cols}
        names = ', '.join(cols)
        marks = ', '.join('?' for _ in cols)
        return conn.execute(f"INSERT INTO games ({names}) VALUES ({marks})",
                            tuple(cols.values())).lastrowid

    gid = add('Batch Nine Game', scraped=1, developer='Name, Inc.', genre='Action')
    bonus = add('Batch Nine Bonus Disc', is_bonus_disc=1, genre='Batch9BonusGenre')
    conn.commit()
    yield SimpleNamespace(conn=conn, sid=sid, gid=gid, bonus=bonus)
    conn.execute("DELETE FROM dropdown_options WHERE value LIKE 'Batch9%'")
    conn.execute("DELETE FROM normalization_rules WHERE from_value LIKE 'batch9%'")
    conn.execute("DELETE FROM wishlist WHERE title LIKE 'Batch9%'")
    conn.execute("DELETE FROM games WHERE system_id = ?", (sid,))
    conn.execute("DELETE FROM systems WHERE id = ?", (sid,))
    conn.commit()
    conn.close()


def _post(client, csrf, path, body):
    return client.post(path, json=body, headers={'X-CSRF-Token': csrf})


# --- PASS-59-549 -------------------------------------------------------------

def test_bulk_append_keeps_a_company_suffix_with_its_name(admin_test_client, db):
    client, csrf = admin_test_client()
    resp = _post(client, csrf, '/api/games/bulk-edit', {
        'game_ids': [db.gid], 'fields': {'developer': 'Name, Inc.'},
        'field_modes': {'developer': 'append'}})
    assert resp.status_code == 200
    row = db.conn.execute("SELECT developer FROM games WHERE id = ?", (db.gid,)).fetchone()
    assert row['developer'] == 'Name, Inc.'


@pytest.mark.parametrize('method', ['post', 'put'])
def test_wishlist_priority_true_is_refused(admin_test_client, db, method):
    client, csrf = admin_test_client()
    if method == 'post':
        resp = _post(client, csrf, '/api/wishlist', {'title': 'Batch9 Wish', 'priority': True})
    else:
        made = _post(client, csrf, '/api/wishlist', {'title': 'Batch9 Wish', 'priority': 2})
        item_id = made.get_json()['item']['id']
        resp = client.put(f'/api/wishlist/{item_id}', json={'priority': True},
                          headers={'X-CSRF-Token': csrf})
    assert resp.status_code in (400, 422)


def test_local_search_hides_bonus_discs(admin_test_client, db):
    client, _ = admin_test_client()
    titles = [g['title'] for g in client.get('/api/games/find?q=Batch Nine').get_json()['games']]
    assert 'Batch Nine Game' in titles
    assert 'Batch Nine Bonus Disc' not in titles


def test_filter_counts_leave_out_bonus_discs(db):
    from services import game_query
    game_query.invalidate_filter_cache()
    genres = dict(game_query._get_filter_options(db.sid)['genre'])
    assert 'Action' in genres
    assert 'Batch9BonusGenre' not in genres


def test_uploaded_video_is_readable_like_other_media(tmp_path):
    from werkzeug.datastructures import FileStorage
    from services.game_media_service import save_upload
    upload = FileStorage(stream=io.BytesIO(b'\x00' * 64), filename='clip.mp4')
    name = save_upload(upload, str(tmp_path), 7, 'custom', {'mp4'})
    assert name
    assert os.stat(tmp_path / name).st_mode & 0o777 == 0o644


def test_normalization_rule_to_an_unknown_value_changes_nothing(db):
    from services.normalization import apply_normalization
    db.conn.execute("UPDATE games SET genre = 'batch9old' WHERE id = ?", (db.gid,))
    db.conn.commit()
    result = apply_normalization('genre', [{'old': 'batch9old', 'new': 'Batch9NotAGenre'}])
    assert result['rules_saved'] == 0
    assert result['games_updated'] == 0
    row = db.conn.execute("SELECT genre FROM games WHERE id = ?", (db.gid,)).fetchone()
    assert row['genre'] == 'batch9old'


# --- PASS-59-550 -------------------------------------------------------------

def test_game_page_messages_are_wrapped_for_translation():
    src = read_source('routes/games.py')
    bare = re.findall(r'message = f?"[^"]*"', src)
    assert bare == []


def test_search_message_counts_every_source(admin_test_client, db, monkeypatch):
    import routes.games as games_routes
    found = [{'source': s, 'title': 'x'} for s in
             ('esde', 'igdb', 'mobygames', 'mobygames', 'screenscraper')]
    monkeypatch.setattr(games_routes, 'search_games', lambda *a, **k: found)
    client, csrf = admin_test_client()
    html = client.post(f'/game/{db.gid}', data={'action': 'search', 'title': 'x'},
                       headers={'X-CSRF-Token': csrf}).get_data(as_text=True)
    assert 'MobyGames: 2' in html
    assert 'ScreenScraper: 1' in html


def test_form_edit_writes_the_game_edit_log_line(admin_test_client, db, caplog):
    client, csrf = admin_test_client()
    with caplog.at_level(logging.INFO, logger='routes.games'):
        client.post(f'/game/{db.gid}', data={'action': 'edit_metadata',
                                             'edit_title': 'Batch Nine Game',
                                             'edit_publisher': 'Batch9 Pub'},
                    headers={'X-CSRF-Token': csrf})
    assert any('game_edit' in r.getMessage() and f'game_id={db.gid}' in r.getMessage()
               for r in caplog.records)


def test_unused_esrb_to_pegi_mapper_is_gone():
    from services import game_utils
    assert not hasattr(game_utils, 'map_esrb_to_pegi')


# --- PASS-59-634, 635, 637 (browser scripts) ---------------------------------

def _body(src, start):
    body = src[src.index(start):]
    return body[:body.index('\n    }\n')]


def test_library_load_has_its_own_timeout():
    src = read_source('static/js/all-games-controller.js')
    assert 'AbortSignal.timeout(' in _body(src, 'async function fetchGames')


def test_versions_count_follows_a_removed_card():
    src = read_source('static/js/versions.js')
    after = src[src.index('card.remove()'):][:200]
    assert 'showCount(' in after


def test_bulk_scrape_shows_a_refusal_with_success_false():
    src = read_source('static/js/bulk-scrape.js')
    assert "t('Could not start the scrape')" in src


def test_bulk_edit_close_releases_the_trap_only_when_open():
    src = read_source('static/js/bulk-edit.js')
    assert "classList.contains('active')" in _body(src, 'function close()')


def test_bulk_edit_dropdown_labels_are_translated():
    src = read_source('static/js/bulk-edit.js')
    assert 'option.textContent = opt.value;' not in src
    # One loader fills all four dropdowns (PASS-59-627).
    assert src.count('option.textContent = tField(opt.value);') == 1
    assert len(re.findall(r"loadDropdownOptions\('bulkEdit\w+', '\w+'\)", src)) == 4


def test_relative_times_are_translated():
    body = _body(read_source('static/js/utils.js'), 'relative(date)')
    assert "tn('{count} day ago', '{count} days ago', days)" in body
    assert "t('Just now')" in body
    assert 'day$' '{' not in body


def test_lists_icon_picker_announces_the_choice():
    src = read_source('templates/lists.html')
    icons = re.findall(r'<button[^>]*class="list-icon-option[^>]*>', src)
    assert icons and all('aria-pressed=' in b for b in icons)
    assert "markChosen('.list-icon-option'" in src  # sets aria-pressed (utils.js)
    assert src.count('markListIcon();') == 3   # new list, edit list, pick


# --- PASS-59-669: editors may use what they are shown ------------------------

@pytest.fixture
def no_hltb_work(monkeypatch):
    import routes.games_hltb as hltb
    for name in ('approve', 'reject', 'approve_all', 'reject_all',
                 'count_stored_suspects', 'queue_stored_suspects'):
        monkeypatch.setattr(hltb.pending_queue, name, lambda *a, **k: 0)


@pytest.mark.parametrize('path', [
    '/api/hltb/stored-check/queue', '/api/hltb/pending/1/approve',
    '/api/hltb/pending/1/reject', '/api/hltb/pending/approve-all',
    '/api/hltb/pending/reject-all'])
def test_editor_can_review_hltb_matches(admin_test_client, no_hltb_work, path):
    client, csrf = admin_test_client(user=EDITOR)
    assert _post(client, csrf, path, {}).status_code == 200


def test_editor_can_preview_saved_play_times(admin_test_client, no_hltb_work):
    client, _ = admin_test_client(user=EDITOR)
    assert client.get('/api/hltb/stored-check/preview').status_code == 200


def test_viewer_still_cannot_review_hltb_matches(admin_test_client, no_hltb_work):
    client, csrf = admin_test_client(user=VIEWER)
    assert _post(client, csrf, '/api/hltb/pending/1/reject', {}).status_code == 403


def test_editor_can_add_and_delete_dropdown_options(admin_test_client, db):
    client, csrf = admin_test_client(user=EDITOR)
    assert _post(client, csrf, '/api/dropdown-options/genre',
                 {'value': 'Batch9 Option'}).status_code == 200
    opt = db.conn.execute("SELECT id FROM dropdown_options WHERE value = 'Batch9 Option'").fetchone()
    resp = client.delete(f"/api/dropdown-options/{opt['id']}", headers={'X-CSRF-Token': csrf})
    assert resp.status_code == 200


def test_dropdown_option_has_a_line_cap(admin_test_client, db):
    client, csrf = admin_test_client(user=EDITOR)
    resp = _post(client, csrf, '/api/dropdown-options/genre', {'value': 'Batch9' + 'x' * 200})
    assert resp.status_code == 422
    assert resp.get_json()['field'] == 'value'


def test_a_new_dropdown_option_is_a_known_value_at_once(admin_test_client, db):
    from services.normalization import _canonical_values, apply_normalization
    _canonical_values('genre')  # warm the cache before the option exists
    client, csrf = admin_test_client(user=EDITOR)
    assert _post(client, csrf, '/api/dropdown-options/genre',
                 {'value': 'Batch9Fresh'}).status_code == 200
    db.conn.execute("UPDATE games SET genre = 'batch9old' WHERE id = ?", (db.gid,))
    db.conn.commit()
    result = apply_normalization('genre', [{'old': 'batch9old', 'new': 'Batch9Fresh'}])
    assert result['skipped'] == []
    assert result['games_updated'] == 1


def test_settings_show_editors_the_dropdowns_only(admin_test_client):
    client, _ = admin_test_client(user=EDITOR)
    html = client.get('/settings').get_data(as_text=True)
    assert 'id="dropdowns"' in html
    assert 'id="normalization"' not in html
    viewer, _ = admin_test_client(user=VIEWER)
    assert 'id="dropdowns"' not in viewer.get('/settings').get_data(as_text=True)


@pytest.mark.parametrize('action', ['start', 'pause', 'resume', 'cancel'])
def test_editor_can_run_box_regions(admin_test_client, monkeypatch, action):
    from services.jobs import ss_region_repair_job
    monkeypatch.setattr(ss_region_repair_job, action, lambda *a, **k: {'success': True})
    client, csrf = admin_test_client(user=EDITOR)
    resp = _post(client, csrf, f'/api/maintenance/ss-region-repair/{action}', {})
    assert resp.status_code == 200


def test_box_regions_page_gives_editors_the_controls(admin_test_client):
    client, _ = admin_test_client(user=EDITOR)
    assert 'id="regionFixStart"' in client.get('/tools/box-regions').get_data(as_text=True)
    viewer, _ = admin_test_client(user=VIEWER)
    assert 'id="regionFixStart"' not in viewer.get('/tools/box-regions').get_data(as_text=True)


def test_scan_stays_admin_only(admin_test_client):
    client, csrf = admin_test_client(user=EDITOR)
    assert _post(client, csrf, '/api/scan', {}).status_code == 403


# --- PASS-59-681: game page buttons per role ---------------------------------

GAME_BUTTONS = ('data-on-click="confirmClearMetadata"', 'data-on-click="openScrapeModal"',
                'data-on-click="deleteGame"')


def test_viewer_sees_no_clear_scrape_or_delete(admin_test_client, db):
    client, _ = admin_test_client(user=VIEWER)
    html = client.get(f'/game/{db.gid}').get_data(as_text=True)
    for button in GAME_BUTTONS:
        assert button not in html


@pytest.mark.parametrize('user', [None, EDITOR])
def test_editor_and_admin_keep_clear_scrape_and_delete(admin_test_client, db, user):
    client, _ = admin_test_client(user=user)
    html = client.get(f'/game/{db.gid}').get_data(as_text=True)
    for button in GAME_BUTTONS:
        assert button in html
