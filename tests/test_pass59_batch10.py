"""Batch 10 (PASS-59-674, 675): features Help promised exist, and the last
hard-coded English on Systems, Settings and Duplicate Entries is translated.

Route tests use the throwaway schema conftest points RETRODB_DB_PATH at.
"""
import os
import sqlite3
from types import SimpleNamespace

import pytest

from tests._util import read_source

FOLDER = 'batch10'


@pytest.fixture
def db():
    import app  # noqa: F401 — builds the throwaway schema
    conn = sqlite3.connect(os.environ['RETRODB_DB_PATH'])
    conn.row_factory = sqlite3.Row
    conn.execute("INSERT OR IGNORE INTO users (id, username, password_hash, role) "
                 "VALUES (1, 'admin-stub', 'x', 'admin')")
    conn.execute("INSERT INTO systems (name, folder, system_type) VALUES ('Batch 10', ?, 'Handheld')",
                 (FOLDER,))
    sid = conn.execute("SELECT id FROM systems WHERE folder = ?", (FOLDER,)).fetchone()[0]

    def add(title, rom_path=None, **cols):
        cols = {'system_id': sid, 'title': title,
                'rom_path': rom_path or f'/nonexistent/{FOLDER}/{title}.zip', **cols}
        names = ', '.join(cols)
        marks = ', '.join('?' for _ in cols)
        return conn.execute(f"INSERT INTO games ({names}) VALUES ({marks})",
                            tuple(cols.values())).lastrowid

    one = add('Batch10 Only One', file_size=2048)
    add('Batch10 Twice', rom_path=f'/nonexistent/{FOLDER}/Batch10 Twice (USA).zip')
    add('Batch10 Twice', rom_path=f'/nonexistent/{FOLDER}/Batch10 Twice (Europe).zip')
    imported = add('Batch10 Imported', rom_path=f'clz_import/{FOLDER}/Batch10 Imported')
    add('Batch10 Bios', arcade_category='BIOS')
    conn.commit()
    yield SimpleNamespace(conn=conn, sid=sid, one=one, imported=imported)
    conn.execute("DELETE FROM wishlist WHERE title LIKE 'Batch10%'")
    conn.execute("DELETE FROM games WHERE system_id = ?", (sid,))
    conn.execute("DELETE FROM systems WHERE id = ?", (sid,))
    conn.commit()
    conn.close()


def _wish(client, csrf, **body):
    resp = client.post('/api/wishlist', json=body, headers={'X-CSRF-Token': csrf})
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()['item']['game_id']


# --- PASS-59-674 -------------------------------------------------------------

def test_wishlist_links_the_one_library_game_with_that_title(admin_test_client, db):
    client, csrf = admin_test_client()
    assert _wish(client, csrf, title='batch10 only one', system_id=db.sid) == db.one


def test_wishlist_leaves_the_link_open_when_unsure(admin_test_client, db):
    client, csrf = admin_test_client()
    # Two regional versions: the user picks, so nothing is linked.
    assert _wish(client, csrf, title='Batch10 Twice', system_id=db.sid) is None
    # A hidden BIOS set is not a library game to link.
    assert _wish(client, csrf, title='Batch10 Bios', system_id=db.sid) is None
    # No system: a title alone could be any console's game.
    assert _wish(client, csrf, title='Batch10 Only One') is None


def test_game_popup_gets_file_size_and_rom_path(admin_test_client, db):
    client, _csrf = admin_test_client()
    game = client.get(f'/api/game/{db.one}/detail').get_json()['game']
    assert game['file_size'] == 2048
    assert game['rom_path'].endswith('Batch10 Only One.zip')
    # An imported game's path is a made-up key, not a file to show.
    game = client.get(f'/api/game/{db.imported}/detail').get_json()['game']
    assert game['rom_path'] is None


def test_game_popup_shows_tags_size_and_path_rows():
    js = read_source('static/js/game-modals.js')
    assert "/api/games/${gameId}/tags" in js
    detail = read_source('templates/_modals/game_detail_modal.html')
    for row in ('gdmTagsRow', 'gdmFileSizeRow', 'gdmRomPathRow'):
        assert f'id="{row}"' in detail


def test_system_page_shows_the_type_badge(admin_test_client, db):
    client, _csrf = admin_test_client()
    html = client.get(f'/system/{db.sid}').get_data(as_text=True)
    assert 'class="system-type-tag handheld"' in html


def test_mobygames_rate_check_spends_no_request(admin_test_client, monkeypatch):
    import requests

    def no_network(*a, **k):
        raise AssertionError('the MobyGames check must not call out')
    monkeypatch.setattr(requests, 'get', no_network)
    client, _csrf = admin_test_client()
    body = client.get('/api/scraper-allowance/mobygames').get_json()
    assert body['success'] is True and body['limit_type'] == 'pace'
    assert "fetch('/api/scraper-allowance/mobygames')" in read_source('templates/settings.html')


def test_rom_tools_status_checks_zip():
    """Remove files from archive runs `zip -d`, so its absence must show."""
    from routes.tools import check_rom_tools_availability
    assert 'zip' in check_rom_tools_availability()['tools']
    assert 'tool_status.tools.zip' in read_source('templates/rom_tools_settings.html')


def test_help_no_longer_promises_steam_global_unlock_rates():
    assert 'Global player unlock percentage' not in read_source('templates/help.html')


# --- PASS-59-675 -------------------------------------------------------------

def test_duplicate_entries_has_a_singular():
    js = read_source('static/js/duplicate-entries.js')
    assert "tn('{count} game is listed more than once.'" in js


@pytest.mark.parametrize('path, english', [
    ('templates/systems.html', '`Showing ${visibleCount} of ${totalCount} systems`'),
    ('templates/settings.html', "'⏳ Refreshing...'"),
    ('templates/settings.html', "'✓ Found'"),
    ('templates/settings.html', ">No systems found in database<"),
])
def test_hard_coded_english_is_gone(path, english):
    assert english not in read_source(path)
