"""PASS-59-845: a picture or a game's stored values are not lost."""
import ast
import io
import os
import sqlite3
from pathlib import Path

import pytest
from PIL import Image

from services.jobs.webp_migrate import _build_work_list, _migrate_one
from tests.test_webp_migrate import webp_env  # noqa: F401 — fixture

ROOT = Path(__file__).resolve().parent.parent


def _convert():
    items, _ = _build_work_list()
    return [_migrate_one(item)[0] for item in items]


# --- WebP conversion ----------------------------------------------------------

def test_conversion_keeps_a_photo_upright(webp_env):  # noqa: F811
    path = webp_env['tmp'] / 'images' / 'fanart' / '1.jpg'
    exif = Image.Exif()
    exif[0x0112] = 6  # turned a quarter
    Image.new('RGB', (40, 20)).save(path, 'JPEG', exif=exif)
    webp_env['insert_game'](fanart='1.jpg')

    assert _convert() == ['converted']

    with Image.open(path.with_suffix('.webp')) as out:
        assert out.size == (20, 40)


@pytest.mark.skipif(os.name == 'nt', reason='symlinks need admin on Windows')
def test_conversion_leaves_links_and_their_targets(webp_env):  # noqa: F811
    folder = webp_env['tmp'] / 'images' / 'fanart'
    Image.new('RGB', (40, 20)).save(folder / '13.jpg', 'JPEG')
    os.symlink('13.jpg', folder / '12.jpg')
    linked = webp_env['insert_game'](fanart='12.jpg')
    target = webp_env['insert_game'](fanart='13.jpg')

    _convert()

    for game_id in (linked, target):
        name = webp_env['read_game'](game_id)['fanart']
        assert (folder / name).is_file(), f'game {game_id} names a missing file: {name}'


# --- Decoder allow-list -------------------------------------------------------

def _tiff_bytes():
    """A format the allow-list refuses: a dark square on white."""
    img = Image.new('RGB', (100, 100), 'white')
    img.paste((20, 20, 20), (25, 25, 75, 75))
    buf = io.BytesIO()
    img.save(buf, 'TIFF')
    return buf.getvalue()


def test_a_box_scan_of_another_format_is_not_decoded(tmp_path):
    from services.box_scans import cut_out
    path = tmp_path / 'x.png'
    path.write_bytes(_tiff_bytes())
    assert cut_out(str(path)) is False
    assert path.read_bytes() == _tiff_bytes()


def test_background_removal_refuses_another_format():
    from services.rembg_worker import _check_picture
    with pytest.raises(ValueError):
        _check_picture(_tiff_bytes())


def test_a_download_of_another_format_is_refused(tmp_path):
    from scraper.base_scraper import downloaded_media_ok
    path = tmp_path / 'part'
    path.write_bytes(_tiff_bytes())
    assert downloaded_media_ok(str(path), str(tmp_path / 'x.png')) is False


def test_conversion_refuses_another_format(webp_env):  # noqa: F811
    path = webp_env['tmp'] / 'images' / 'fanart' / '1.jpg'
    path.write_bytes(_tiff_bytes())
    webp_env['insert_game'](fanart='1.jpg')
    assert _convert() == ['failed']
    assert path.is_file()


@pytest.mark.parametrize('module', [
    'services/box_scans.py', 'services/rembg_worker.py', 'routes/museum.py',
    'routes/auth.py', 'services/jobs/webp_migrate.py', 'scraper/base_scraper.py',
])
def test_every_open_of_untrusted_pictures_names_the_formats(module):
    tree = ast.parse((ROOT / module).read_text(encoding='utf-8'))
    bare = [node.lineno for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and ast.unparse(node.func) == 'Image.open'
            and not any(k.arg == 'formats' for k in node.keywords)]
    assert bare == []


# --- Saving and resizing ------------------------------------------------------

def test_a_drive_that_refuses_chmod_still_saves(tmp_path, monkeypatch):
    from services import image_utils

    def refuse(*_a, **_k):
        raise PermissionError(1, 'Operation not permitted')

    monkeypatch.setattr(image_utils.os, 'chmod', refuse)
    path = tmp_path / 'x.png'
    assert image_utils._save_image(Image.new('RGB', (4, 4)), str(path)) is True
    assert path.is_file()


@pytest.mark.parametrize('see_through', [False, True])
def test_a_palette_picture_is_resized_smoothly(see_through):
    from services.image_utils import _resize_to_target
    img = Image.new('P', (64, 64))
    img.putpalette([0, 0, 0, 255, 255, 255])
    for x in range(64):
        for y in range(64):
            img.putpixel((x, y), (x + y) % 2)
    if see_through:
        img.info['transparency'] = 0

    out = _resize_to_target(img, 'boxart', 32)

    assert out.mode == ('RGBA' if see_through else 'RGB')
    if not see_through:
        assert 60 < out.getpixel((16, 16))[0] < 200  # a blend, not one of the two


# --- Stored values ------------------------------------------------------------

@pytest.fixture
def game():
    from services.database import execute, query
    sys_id = execute("INSERT INTO systems (name, folder) VALUES (?, ?)",
                     ('Pass845 System', 'pass845-system'))
    game_id = execute("INSERT INTO games (system_id, title, rom_path) VALUES (?, ?, ?)",
                      (sys_id, 'Pass845 Game', '/nonexistent/pass845/game.iso'))

    def row():
        return query("SELECT * FROM games WHERE id = ?", (game_id,), one=True)

    yield {'id': game_id, 'system_id': sys_id, 'row': row}
    execute("DELETE FROM games WHERE id = ?", (game_id,))
    execute("DELETE FROM systems WHERE id = ?", (sys_id,))


def test_clearing_scraped_data_lets_play_time_be_looked_up_again(game):
    from services.database import execute
    from services.game_cleanup import scraped_fields_null_clause
    execute("UPDATE games SET hltb_match_reviewed = 1 WHERE id = ?", (game['id'],))
    execute(f"UPDATE games SET {scraped_fields_null_clause()} WHERE id = ?", (game['id'],))
    assert game['row']()['hltb_match_reviewed'] == 0


def test_an_emulator_a_game_chose_can_be_deleted(game, admin_test_client):
    from services.database import execute, query
    emu_id = execute("INSERT INTO emulators (name, binary_name, args_template) "
                     "VALUES (?, ?, '')", ('Pass845 Emulator', 'pass845-emu'))
    execute("UPDATE games SET emulator_override_id = ? WHERE id = ?", (emu_id, game['id']))
    client, csrf = admin_test_client()

    rv = client.delete(f'/api/emulators/{emu_id}', headers={'X-CSRF-Token': csrf})

    assert rv.status_code == 200, rv.get_json()
    assert game['row']()['emulator_override_id'] is None
    assert query("SELECT 1 FROM emulators WHERE id = ?", (emu_id,)) == []


@pytest.mark.parametrize('had_file', [True, False])
def test_emulator_file_is_left_alone_when_its_record_cannot_be_saved(
        game, tmp_path, monkeypatch, had_file):
    from services import standalone_settings as ss
    from services.database import execute
    path = tmp_path / 'game.ini'
    if had_file:
        path.write_text('mine=1\n')
    emu_id = execute("INSERT INTO emulators (name, binary_name, args_template) "
                     "VALUES (?, ?, '')", ('Pass845 Writer', 'pass845-writer'))
    monkeypatch.setattr(ss, '_context', lambda _id: {
        'file': path, 'emulator': {'id': emu_id}, 'table': {'scale': {'values': {'a': '1'}}},
        'game': {'system_id': game['system_id']}})
    monkeypatch.setattr(ss, 'read_value', lambda *_a: None)
    monkeypatch.setattr(ss, 'write_value', lambda lines, *_a: lines + ['scale=1\n'])
    monkeypatch.setattr(ss, 'effective', lambda *_a: ('a', 'default'))
    execute("CREATE TRIGGER pass845_full BEFORE INSERT ON emulator_written_settings "
            "BEGIN SELECT RAISE(ABORT, 'disk is full'); END")
    try:
        assert ss.apply_for_launch(game['id']) is None
    finally:
        execute("DROP TRIGGER pass845_full")
        execute("DELETE FROM emulators WHERE id = ?", (emu_id,))

    if had_file:
        assert path.read_text() == 'mine=1\n'
    else:
        assert not path.exists()


def test_an_absent_rom_is_not_recorded_as_read(game):
    from services.standalone_settings import disc_ids
    row = dict(game['row'](), system_folder='ps2')
    assert disc_ids(row) == ('', None)
    assert game['row']()['disc_serial'] is None


def test_region_repair_keeps_a_file_another_game_names(game, monkeypatch):
    import config
    from services.database import execute, get_db_with_context
    from services.jobs import ss_region_repair as repair
    folder = os.path.join(config.IMAGE_PATH, 'boxart')
    os.makedirs(folder, exist_ok=True)
    old = os.path.join(folder, 'pass845_shared.webp')
    Image.new('RGB', (10, 10)).save(old, 'WEBP')
    execute("UPDATE games SET boxart = 'pass845_shared.webp' WHERE id = ?", (game['id'],))
    other = execute("INSERT INTO games (system_id, title, rom_path, boxart) VALUES (?, ?, ?, ?)",
                    (game['system_id'], 'Pass845 Twin', '/nonexistent/pass845/twin.iso',
                     'pass845_shared.webp'))
    monkeypatch.setattr(repair, '_swapped_region', lambda *_a: None)
    monkeypatch.setattr(repair, '_is_old_name', lambda *_a: True)
    monkeypatch.setattr(repair, 'own_region', lambda _g: 'eu')
    monkeypatch.setattr(repair, 'by_region', lambda listed, _r: listed[::-1])
    monkeypatch.setattr(repair, '_new_name', lambda *_a: f"{game['id']}_new.webp")
    monkeypatch.setattr(repair, '_fetch', lambda _m, path, _c: Path(path).write_bytes(b'x') > 0)
    record = {'medias': [{'type': 'box', 'url': 'a'}, {'type': 'box', 'url': 'b'}]}
    try:
        with get_db_with_context() as conn:
            job = next(c for n, c in vars(repair).items()
                       if isinstance(c, type) and hasattr(c, '_repair_kind'))
            assert job._repair_kind(None, conn, game['row'](), record,
                                    ('boxart', ('box',), 'boxart', 'boxart', '.webp'))
        assert os.path.isfile(old), 'the other game lost its cover'
    finally:
        execute("DELETE FROM games WHERE id = ?", (other,))
        for name in ('pass845_shared.webp', f"{game['id']}_new.webp"):
            if os.path.exists(os.path.join(folder, name)):
                os.remove(os.path.join(folder, name))


# --- The edit window and screenshots -----------------------------------------

def _save_form(client, csrf, game_id, **fields):
    return client.post(f'/game/{game_id}', data={
        'action': 'edit_metadata', 'edit_title': 'Pass845 Game', **fields,
    }, headers={'X-CSRF-Token': csrf}, content_type='multipart/form-data')


@pytest.mark.parametrize('field', ['custom_boxart', 'custom_screenshots'])
def test_a_refused_picture_is_reported(game, admin_test_client, field):
    client, csrf = admin_test_client()

    rv = _save_form(client, csrf, game['id'],
                    **{field: (io.BytesIO(b'not a picture'), 'x.png')})

    assert 'Invalid image file' in rv.get_data(as_text=True)


@pytest.mark.parametrize('field', ['custom_boxart', 'custom_screenshots'])
def test_an_oversize_picture_is_reported(game, admin_test_client, monkeypatch, field):
    import routes.games
    import services.game_media_service as media
    monkeypatch.setattr(media, 'MAX_IMAGE_SIZE', 4)
    monkeypatch.setattr(routes.games, 'MAX_IMAGE_SIZE', 4, raising=False)
    client, csrf = admin_test_client()

    rv = _save_form(client, csrf, game['id'],
                    **{field: (io.BytesIO(b'too many bytes'), 'x.png')})

    assert 'File too large' in rv.get_data(as_text=True)


def test_deleting_a_screenshot_keeps_one_added_meanwhile(game, admin_test_client, monkeypatch):
    import routes.games_media as media_routes
    from services.database import execute
    execute("UPDATE games SET screenshots = 'a.webp,b.webp' WHERE id = ?", (game['id'],))
    real_query = media_routes.query

    def scrape_after_the_read(sql, *args, **kwargs):
        found = real_query(sql, *args, **kwargs)
        monkeypatch.setattr(media_routes, 'query', real_query)
        execute("UPDATE games SET screenshots = 'a.webp,b.webp,c.webp' WHERE id = ?",
                (game['id'],))
        return found

    monkeypatch.setattr(media_routes, 'query', scrape_after_the_read)
    client, csrf = admin_test_client()

    rv = client.post(f"/api/delete-screenshot/{game['id']}", json={'screenshot': 'a.webp'},
                     headers={'X-CSRF-Token': csrf})

    assert rv.status_code == 200, rv.get_json()
    assert game['row']()['screenshots'] == 'b.webp,c.webp'
    assert rv.get_json()['screenshots'] == ['b.webp', 'c.webp']


def test_a_save_does_not_undo_a_scrape_since_the_page_was_opened(game, admin_test_client):
    import html
    import json
    import re
    from services.database import execute
    execute("UPDATE games SET publisher = 'Old', developer = 'Old Dev' WHERE id = ?",
            (game['id'],))
    client, csrf = admin_test_client()
    page = client.get(f"/game/{game['id']}").get_data(as_text=True)
    found = re.search(r"name=\"edit_loaded\" value='([^']*)'", page)
    assert found, 'the form does not carry what it was opened with'
    loaded = json.loads(html.unescape(found.group(1)))
    execute("UPDATE games SET publisher = 'Scraped', description = 'Scraped text', "
            "boxart = 'scraped.webp' WHERE id = ?", (game['id'],))

    _save_form(client, csrf, game['id'], edit_loaded=found.group(1) and json.dumps(loaded),
               edit_publisher='Old', edit_description='', edit_developer='Typed Dev')

    row = game['row']()
    assert (row['publisher'], row['description'], row['boxart'], row['developer']) == (
        'Scraped', 'Scraped text', 'scraped.webp', 'Typed Dev')
    assert 'publisher' not in (row['scrape_history'] or '')


def test_a_save_does_not_undo_a_scrape_that_lands_during_it(
        game, admin_test_client, monkeypatch):
    import routes.games
    from services.database import execute

    def scrape_during_the_upload(_files, _game_id, existing):
        execute("UPDATE games SET boxart = 'scraped.webp' WHERE id = ?", (game['id'],))
        return existing or '', 0

    monkeypatch.setattr(routes.games, 'save_screenshots', scrape_during_the_upload)
    client, csrf = admin_test_client()

    _save_form(client, csrf, game['id'], edit_publisher='Typed')

    row = game['row']()
    assert (row['publisher'], row['boxart']) == ('Typed', 'scraped.webp')
