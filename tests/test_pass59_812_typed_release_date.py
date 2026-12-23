"""PASS-59-812: a typed release date the server cannot read is refused with a
message, never stored as empty; 2024-1-5 and the like are accepted."""
import json
import os
import shutil
import sqlite3
import subprocess
from types import SimpleNamespace

import pytest

from services.game_metadata_service import normalize_game_edit
from tests._util import REPO_ROOT, read_source

FOLDER = 'pass59-812'


@pytest.fixture
def db():
    import app  # noqa: F401 -- builds the throwaway schema
    conn = sqlite3.connect(os.environ['RETRODB_DB_PATH'])
    # The form POST reads the signed-in user's role from this row.
    conn.execute("INSERT OR IGNORE INTO users (id, username, password_hash, role) "
                 "VALUES (1, 'admin-stub', 'x', 'admin')")
    conn.execute("INSERT INTO systems (name, folder) VALUES ('P812', ?)", (FOLDER,))
    sid = conn.execute("SELECT id FROM systems WHERE folder = ?", (FOLDER,)).fetchone()[0]
    gid = conn.execute(
        "INSERT INTO games (system_id, title, rom_path, scraped, release_date) "
        "VALUES (?, 'Dated', ?, 0, '1996-04-27')",
        (sid, f'/nonexistent/{FOLDER}/Dated.zip')).lastrowid
    conn.commit()

    def stored():
        return conn.execute(
            "SELECT release_date, publisher FROM games WHERE id = ?", (gid,)).fetchone()

    def set_date(value):
        conn.execute("UPDATE games SET release_date = ? WHERE id = ?", (value, gid))
        conn.commit()

    yield SimpleNamespace(gid=gid, stored=stored, set_date=set_date)
    conn.execute("DELETE FROM games WHERE system_id = ?", (sid,))
    conn.execute("DELETE FROM systems WHERE id = ?", (sid,))
    conn.commit()
    conn.close()


@pytest.mark.parametrize('typed,stored', [
    ('2024-1-5', '2024-01-05'),
    ('2024/1/15', '2024-01-15'),
    ('2024-1', '2024-01'),
])
def test_short_year_first_forms_are_read(typed, stored):
    assert normalize_game_edit({'release_date': typed})['release_date'] == stored


@pytest.mark.parametrize('typed', ['not-a-date', '5 Jan 2024', '1-5-2024', '2024-15', 20240105])
def test_an_unreadable_date_is_left_out_not_cleared(typed):
    assert 'release_date' not in normalize_game_edit({'release_date': typed})


def test_a_blank_date_still_clears():
    assert normalize_game_edit({'release_date': ' '})['release_date'] is None


def _save_json(client, csrf, gid, body):
    return client.post(f'/api/game/{gid}/edit', json=body,
                       headers={'X-CSRF-Token': csrf})


def test_json_save_refuses_and_writes_nothing(admin_test_client, db):
    client, csrf = admin_test_client()
    resp = _save_json(client, csrf, db.gid,
                      {'release_date': '5 Jan 2024', 'publisher': 'New'})
    assert resp.status_code == 422
    assert resp.get_json()['field'] == 'release_date'
    assert db.stored() == ('1996-04-27', None)


def test_json_save_keeps_an_unreadable_stored_date_sent_back(admin_test_client, db):
    db.set_date('TBA')
    client, csrf = admin_test_client()
    resp = _save_json(client, csrf, db.gid,
                      {'release_date': 'TBA', 'publisher': 'New'})
    assert resp.status_code == 200
    assert db.stored() == ('TBA', 'New')


def _save_form(client, csrf, gid, **fields):
    return client.post(f'/game/{gid}', data={
        'action': 'edit_metadata', 'edit_title': 'Dated',
        **{f'edit_{k}': v for k, v in fields.items()}},
        headers={'X-CSRF-Token': csrf}, content_type='multipart/form-data')


def test_form_save_refuses_with_a_message(admin_test_client, db):
    client, csrf = admin_test_client()
    resp = _save_form(client, csrf, db.gid, release_date='5 Jan 2024', publisher='New')
    assert resp.status_code == 302
    with client.session_transaction() as session:
        flashes = session.get('_flashes', [])
    assert [c for c, _m in flashes] == ['error']
    assert db.stored() == ('1996-04-27', None)


def test_form_save_keeps_an_unreadable_stored_date_sent_back(admin_test_client, db):
    db.set_date('TBA')
    client, csrf = admin_test_client()
    _save_form(client, csrf, db.gid, release_date='TBA', publisher='New')
    assert db.stored() == ('TBA', 'New')


_MASK = r"""
const handlers = {};
const input = {value: '', addEventListener: (name, fn) => { handlers[name] = fn; }};
global.window = {};
global.document = {getElementById: () => input};
eval(MASK);
window.initDateMask('x');
console.log(JSON.stringify(TYPED.map(text => {
    input.value = '';
    for (const ch of text) { input.value += ch; handlers.input.call(input); }
    handlers.blur.call(input);
    return input.value;
})));
"""


@pytest.mark.skipif(shutil.which('node') is None, reason='node not available')
def test_the_date_box_neither_mangles_nor_empties_what_was_typed():
    source = read_source('static/js/game-modals.js')
    start = source.index('window.initDateMask = ')
    mask = source[start:source.index('\n};\n', start) + 4]
    typed = ['19960427', '1996', '2024-1-5', '2024/1/5', '5 Jan 2024', '2024-02-30']
    script = (f'const MASK = {json.dumps(mask)};\nconst TYPED = {json.dumps(typed)};\n' + _MASK)
    out = subprocess.run([shutil.which('node'), '-e', script], capture_output=True,
                         text=True, cwd=REPO_ROOT, timeout=30)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) == [
        '1996-04-27', '1996', '2024-01-05', '2024-01-05', '5 Jan 2024', '2024-02-30']
