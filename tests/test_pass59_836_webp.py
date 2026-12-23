"""PASS-59-836: WebP migration adopts a same-named .webp only for one picture."""
from PIL import Image

from services.jobs.webp_migrate import _build_work_list, _migrate_one
from tests.test_webp_migrate import webp_env  # noqa: F401 — fixture


def _draw(path, fmt, flip=False, colour=2):
    """A gradient picture; `flip` or `colour` give one that looks different."""
    img = Image.new('RGB', (64, 64))
    for x in range(64):
        for y in range(64):
            level = (63 - x if flip else x) * 4
            pixel = [level, level, level]
            pixel[colour] = 40
            img.putpixel((x, y), tuple(pixel))
    img.save(path, format=fmt)


def _run():
    items, _ = _build_work_list()
    return [_migrate_one(item)[0] for item in items]


def _shots(env):
    return env['tmp'] / 'images' / 'screenshots'


def _listed(env, game_id):
    return env['read_game'](game_id)['screenshots'].split(',')


def _is_flipped(path):
    with Image.open(path) as img:
        rgb = img.convert('RGB')
        return rgb.getpixel((2, 30))[0] > rgb.getpixel((60, 30))[0]


def test_two_different_shots_of_one_name_stay_two(webp_env):  # noqa: F811
    _draw(_shots(webp_env) / '7_ss.png', 'PNG')
    _draw(_shots(webp_env) / '7_ss.jpg', 'JPEG', flip=True)
    game_id = webp_env['insert_game'](screenshots='7_ss.png,7_ss.jpg')

    assert _run() == ['converted', 'converted']

    names = _listed(webp_env, game_id)
    assert len(set(names)) == 2, names
    assert [_is_flipped(_shots(webp_env) / n) for n in names] == [False, True]


def test_a_listed_webp_is_not_adopted_even_when_it_looks_the_same(webp_env):  # noqa: F811
    _draw(_shots(webp_env) / '7_ss.webp', 'WEBP')
    _draw(_shots(webp_env) / '7_ss.png', 'PNG')
    game_id = webp_env['insert_game'](screenshots='7_ss.webp,7_ss.png')

    assert _run() == ['converted']

    assert _listed(webp_env, game_id) == ['7_ss.webp', '7_ss_1.webp']
    assert (_shots(webp_env) / '7_ss_1.webp').is_file()


def test_an_unlisted_webp_of_another_colour_is_left_alone(webp_env):  # noqa: F811
    other = _shots(webp_env) / '7_ss.webp'
    _draw(other, 'WEBP', colour=0)
    before = other.read_bytes()
    _draw(_shots(webp_env) / '7_ss.png', 'PNG')
    game_id = webp_env['insert_game'](screenshots='7_ss.png')

    assert _run() == ['converted']

    assert other.read_bytes() == before
    assert _listed(webp_env, game_id) == ['7_ss_1.webp']


def test_two_rows_sharing_a_shot_beside_another_webp_both_keep_it(webp_env):  # noqa: F811
    _draw(_shots(webp_env) / '7_ss.webp', 'WEBP', flip=True)
    _draw(_shots(webp_env) / '7_ss.png', 'PNG')
    first = webp_env['insert_game'](screenshots='7_ss.png')
    second = webp_env['insert_game'](screenshots='7_ss.png')

    assert _run() == ['converted', 'converted']

    assert _listed(webp_env, first) == _listed(webp_env, second) == ['7_ss_1.webp']
    assert not (_shots(webp_env) / '7_ss.png').exists()
