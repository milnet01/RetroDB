"""PASS-59-845 batch G9: museum figures and catalogue facts."""
import json
import logging
import os

import pytest

import config
from tests.test_pass59_181_museum_seed import SEED, _db, photos  # noqa: F401
from tests.test_pass59_63_routes import _game, db  # noqa: F401


def test_top_ten_counts_each_game_once(db):  # noqa: F811
    from services.jobs.museum import top_games_db
    _game(db, 'G9 Quest (USA)', critic_score=95, version_group_id=990001)
    _game(db, 'G9 Quest (Europe)', critic_score=94, version_group_id=990001)
    _game(db, 'G9 Quest Bonus', critic_score=93, is_bonus_disc=1)
    _game(db, 'G9 Twin', critic_score=80)
    _game(db, 'G9 Twin', critic_score=79, rom_path='/roms/g9/twin2.zip')
    _game(db, 'G9 Other', critic_score=70)

    titles = [g['title'] for g in top_games_db(db.conn, db.sid)]

    assert titles == ['G9 Quest (USA)', 'G9 Twin', 'G9 Other']


def test_the_museum_page_uses_the_same_top_ten(db):  # noqa: F811
    import app as app_module
    from routes import museum
    _game(db, 'G9 Quest (USA)', critic_score=95, version_group_id=990001)
    _game(db, 'G9 Quest (Europe)', critic_score=94, version_group_id=990001)
    stored = json.dumps([{'title': 'G9 Quest (Europe)', 'source': 'db'},
                         {'title': 'G9 From AI', 'source': 'ai'}])

    with app_module.app.test_request_context():
        top = museum._get_top_games(db.sid, {'top_games': stored})

    assert [g['title'] for g in top] == ['G9 Quest (USA)', 'G9 From AI']


@pytest.mark.parametrize('released, expected', [
    ('1980–1991', [(1980, '')]),
    ('1990-1994', [(1990, '')]),
    ('1970s–Present', []),
    ('1983 (JP), 1985 (NA)', [(1983, 'JP'), (1985, 'NA')]),
])
def test_the_end_of_a_range_is_not_a_launch(released, expected):
    from services.museum_views import launches
    assert launches(released) == expected


@pytest.mark.parametrize('folder', ['supracan', 'scv', 'channelf'])
def test_consoles_sit_in_a_listed_generation(folder):
    from routes.museum import GENERATION_ORDER
    from services.system_catalog import SYSTEM_SPECS
    assert SYSTEM_SPECS[folder]['generation'] in GENERATION_ORDER


def test_a_kept_photo_gets_no_shipped_credit(photos):  # noqa: F811
    from services.museum_seed import apply_museum_seed
    conn = _db()
    mine = photos / 'user' / 'controllers'
    mine.mkdir(parents=True)
    (mine / 'mine.webp').write_bytes(b'my own photo')
    conn.execute("INSERT INTO controllers (id, name, manufacturer, release_year, image) "
                 "VALUES (5, 'SNES Controller', 'Nintendo', 1990, 'mine.webp')")
    item = {**SEED['controllers'][0], 'catalog_id': 'snes-pad',
            'photo_credit': {'author': 'Someone', 'licence': 'CC BY 4.0', 'page': 'x'}}

    apply_museum_seed(conn, {'systems': {}, 'controllers': [item]})

    row = conn.execute("SELECT image, photo_credit FROM controllers WHERE id = 5").fetchone()
    assert (row['image'], row['photo_credit']) == ('mine.webp', None)


def test_the_shipped_photo_keeps_its_credit(photos):  # noqa: F811
    from services.museum_seed import apply_museum_seed
    conn = _db()
    item = {**SEED['controllers'][0], 'catalog_id': 'snes-pad',
            'photo_credit': {'author': 'Someone', 'licence': 'CC BY 4.0', 'page': 'x'}}
    seed = {'systems': {}, 'controllers': [item]}

    apply_museum_seed(conn, seed)
    apply_museum_seed(conn, seed)

    row = conn.execute("SELECT image, photo_credit FROM controllers").fetchone()
    assert row['image'] == '5.webp' and 'Someone' in row['photo_credit']


def test_a_shipped_photo_the_image_tools_saved_again_keeps_its_credit(photos):  # noqa: F811
    from PIL import Image

    from services.museum_seed import apply_museum_seed
    conn = _db()
    item = {**SEED['controllers'][0], 'catalog_id': 'snes-pad',
            'photo_credit': {'author': 'Someone', 'licence': 'CC BY 4.0', 'page': 'x'}}
    seed = {'systems': {}, 'controllers': [item]}
    shipped = os.path.join(config.STATIC_PATH, 'images', 'controllers', item['image'])
    Image.radial_gradient('L').convert('RGB').save(shipped, 'WEBP', quality=95)
    apply_museum_seed(conn, seed)
    os.makedirs(os.path.join(config.IMAGE_PATH, 'controllers'))
    with Image.open(shipped) as im:
        im.resize((128, 128)).save(
            os.path.join(config.IMAGE_PATH, 'controllers', '5.webp'), 'WEBP', quality=60)

    apply_museum_seed(conn, seed)

    row = conn.execute("SELECT photo_credit FROM controllers").fetchone()
    assert 'Someone' in (row['photo_credit'] or '')


def test_a_hardware_picture_is_found_in_the_user_folder(tmp_path, monkeypatch):
    from routes.museum import _find_hardware_image
    folder = tmp_path / 'user' / 'hardware'
    folder.mkdir(parents=True)
    (folder / 'megacd.png').write_bytes(b'x')
    monkeypatch.setattr(config, 'IMAGE_PATH', str(tmp_path / 'user'))
    monkeypatch.setattr(config, 'STATIC_PATH', str(tmp_path / 'static'))

    assert _find_hardware_image('MegaCD') == 'images/hardware/megacd.png'


def test_unhandled_api_errors_use_one_wording():
    import app as app_module
    with app_module.app.test_request_context('/api/x'):
        reply, status = app_module.handle_internal_error(RuntimeError('boom'))
    assert (status, reply.get_json()['error']) == (500, 'An internal error occurred')


def _post(client, csrf, url, **kwargs):
    return client.post(url, headers={'X-CSRF-Token': csrf}, **kwargs)


def test_bulk_generate_refuses_a_list_body(admin_test_client):
    client, csrf = admin_test_client()

    resp = _post(client, csrf, '/api/museum/generate-all', json=['overwrite'])

    assert resp.status_code == 400


@pytest.mark.parametrize('history, expected', [
    (['One.', 'Two.'], 'One.' + chr(10) * 2 + 'Two.'), ({'a': 1}, ''), ('Text.', 'Text.')])
def test_ai_history_is_always_text(history, expected):
    from services.jobs.museum import _parse_museum_response
    data = _parse_museum_response(json.dumps({'history': history, 'summary': 7}))
    assert (data['history'], data['summary']) == (expected, '')


def test_a_failed_picture_download_is_logged(monkeypatch, caplog):
    from routes import museum

    def _fail(*_a):
        raise OSError('connection reset')

    monkeypatch.setattr(museum, '_download_image_bytes', _fail)
    with caplog.at_level(logging.WARNING, logger='routes.museum'):
        assert museum._download_first_usable_image(['http://x/pad.png'], 'Pad') is None
    assert 'http://x/pad.png' in caplog.text and 'connection reset' in caplog.text


def test_an_unreadable_model_list_is_logged(tmp_path, monkeypatch, caplog):
    from services import hardware_models
    monkeypatch.setattr(config, 'STATIC_PATH', str(tmp_path))
    hardware_models._models.cache_clear()
    with caplog.at_level(logging.WARNING, logger='services.hardware_models'):
        assert hardware_models.for_system('psx') is None
    hardware_models._models.cache_clear()
    assert 'models.json' in caplog.text
