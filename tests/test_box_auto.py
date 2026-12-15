"""PASS-59-326 — a game's 3D box built from its scraped scans.
docs/specs/PASS-59-326-auto-3d-box.md, INV-1 to INV-10.
"""
import io
import json
import os

import numpy as np
import pytest
from PIL import Image

from services import box_faces
from services.box3d import build
from services.database import execute, query


def _picture(path, w, h, colour=(40, 90, 200)):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new('RGB', (w, h), colour).save(path, 'WEBP')
    return path.name


@pytest.fixture
def images(tmp_path, monkeypatch):
    root = tmp_path / 'images'
    root.mkdir()
    monkeypatch.setattr('config.IMAGE_PATH', str(root))
    return root


def _system(folder):
    row = query("SELECT id FROM systems WHERE folder = ?", (folder,), one=True)
    return row['id'] if row else execute(
        "INSERT INTO systems (name, folder) VALUES (?, ?)", (f'Probe {folder}', folder))


@pytest.fixture
def make_game(images, setup_complete):
    made = []
    new_systems = []

    def make(folder='ps2', region='USA', front=(1350, 1900), back=None, scans=None):
        if not query("SELECT id FROM systems WHERE folder = ?", (folder,), one=True):
            new_systems.append(folder)
        gid = execute("INSERT INTO games (system_id, title, rom_path, region) "
                      "VALUES (?, 'Box Probe', ?, ?)",
                      (_system(folder), f'/x/probe{len(made)}.iso', region))
        made.append(gid)
        if front:
            name = _picture(images / 'boxart' / f'{gid}_boxart.webp', *front)
            execute("UPDATE games SET boxart = ? WHERE id = ?", (name, gid))
        if back:
            name = _picture(images / 'boxart_back' / f'{gid}_back.webp', *back)
            execute("UPDATE games SET boxart_back = ? WHERE id = ?", (name, gid))
        if scans:
            execute("UPDATE games SET box_scans = ? WHERE id = ?", (json.dumps(scans), gid))
        return gid

    yield make
    for gid in made:
        execute("DELETE FROM games WHERE id = ?", (gid,))
    for folder in new_systems:
        execute("DELETE FROM systems WHERE folder = ?", (folder,))


def _record(gid):
    value = query("SELECT box_faces FROM games WHERE id = ?", (gid,), one=True)['box_faces']
    return json.loads(value) if value else None


def _files(images):
    folder = images / 'box_faces'
    return sorted(os.listdir(folder)) if folder.exists() else []


def _import(gid, replace=False):
    def png(w, h):
        buf = io.BytesIO()
        Image.new('RGB', (w, h), (200, 30, 30)).save(buf, 'PNG')
        return buf.getvalue()
    box = {'format': 'slipcase-box', 'version': 1,
           'case': {'name': 'PS2 DVD Case', 'width_mm': 135, 'height_mm': 190, 'depth_mm': 14},
           'colours': {'top': '#1C1C1C', 'bottom': '#1C1C1C', 'edge': '#1C1C1C'},
           'faces': {'front': 'S.front.png', 'spine': 'S.spine.png'}}
    return box_faces.import_box_file(gid, {
        'S.box.json': json.dumps(box).encode(),
        'S.front.png': png(270, 380), 'S.spine.png': png(28, 380)}, replace=replace)


def test_a_game_with_a_cover_gets_a_built_box(make_game, images):
    gid = make_game()
    assert build.build_for_game(gid) == 'built'
    record = _record(gid)
    assert record['source'] == 'auto'
    assert record['case']['name'] == 'PS2 DVD Case'
    assert box_faces.faces_for({'box_faces': json.dumps(record)}) is not None


def test_inv1_a_build_never_writes_over_an_imported_box(make_game, images):
    gid = make_game()
    _import(gid)
    before, files = _record(gid), _files(images)
    assert build.build_for_game(gid) == 'imported'
    assert _record(gid) == before and _files(images) == files


def test_inv2_an_import_replaces_a_built_box_without_asking(make_game, images):
    gid = make_game()
    build.build_for_game(gid)
    built_files = _files(images)
    _import(gid, replace=False)
    record = _record(gid)
    assert 'source' not in record
    assert not set(built_files) & set(_files(images))


def test_inv3_unchanged_inputs_write_nothing_and_a_new_back_rebuilds(make_game, images):
    gid = make_game()
    assert build.build_for_game(gid) == 'built'
    first = _files(images)
    assert build.build_for_game(gid) == 'unchanged'
    assert _files(images) == first
    name = _picture(images / 'boxart_back' / f'{gid}_back.webp', 1350, 1900, (10, 200, 10))
    execute("UPDATE games SET boxart_back = ? WHERE id = ?", (name, gid))
    assert build.build_for_game(gid) == 'built'
    assert not set(first) & set(_files(images))
    assert _record(gid)['faces']['back']


def test_inv4_clear_removes_a_built_box_and_keeps_an_imported_one(make_game, images):
    from services.game_cleanup import clear_scraped_data
    built, imported = make_game(), make_game()
    build.build_for_game(built)
    _import(imported)
    kept = _record(imported)
    execute("UPDATE games SET scraped = 1 WHERE id IN (?, ?)", (built, imported))
    clear_scraped_data()
    assert _record(built) is None
    assert _record(imported) == kept
    assert all(name.startswith(f'{imported}_') for name in _files(images))


@pytest.mark.parametrize('folder, region, packaging, expected', [
    ('ps2', 'USA', None, 'PS2 DVD Case'),
    ('psx', 'Europe', None, 'PS1 Jewel Case (PAL)'),
    ('sfc', 'USA', None, 'Super Famicom Cartridge Box'),
    ('pc', 'USA', None, None),
    ('pc', 'USA', 'Jewel Case', 'CD Jewel Case'),
    ('pc', 'USA', 'Box', None),
    ('arcade', 'USA', None, None),
])
def test_inv5_the_case_follows_folder_region_and_packaging(folder, region, packaging, expected):
    case = build.case_for_game(folder, build.region_for(folder, [], region), packaging)
    assert (case.name if case else None) == expected


def test_inv5_the_scanned_box_country_beats_the_game_region(make_game, images):
    assert build.region_for('psx', ['de'], 'USA') == 'PAL'
    assert build.region_for('psx', [], 'Japan') == 'NTSC-J'


def test_inv6_faces_are_webp_and_the_front_at_most_1080_tall(make_game, images):
    big, small = make_game(front=(1700, 2400)), make_game(front=(427, 600))
    build.build_for_game(big)
    build.build_for_game(small)
    for gid, height in ((big, 1080), (small, 600)):
        path = images / 'box_faces' / _record(gid)['faces']['front']
        with Image.open(path) as im:
            assert im.format == 'WEBP' and im.height == height


def _spine_colour(images, gid):
    with Image.open(images / 'box_faces' / _record(gid)['faces']['spine']) as im:
        im = im.convert('RGB')
        return im.getpixel((im.width // 2, im.height // 2))


def test_inv7_a_scanned_spine_is_used_and_none_is_generated(make_game, images):
    scanned = make_game()
    name = _picture(images / 'box_scans' / f'{scanned}_spine_0_ab.webp', 140, 1900, (220, 0, 0))
    execute("UPDATE games SET box_scans = ? WHERE id = ?", (json.dumps({'version': 1, 'mobygames': {
        'items': [{'kind': 'spine', 'caption': 'Left', 'file': name}]}}), scanned))
    generated = make_game()
    build.build_for_game(scanned)
    build.build_for_game(generated)
    r, g, b = _spine_colour(images, scanned)
    assert r > 180 and g < 60 and b < 60
    r, g, b = _spine_colour(images, generated)
    assert r < 100   # PS2's generated spine is black


def test_inv8_a_failed_write_changes_nothing(make_game, images, monkeypatch):
    gid = make_game()

    def broken(path, data):
        raise OSError('disk full')
    monkeypatch.setattr('services.atomic_io.atomic_write_bytes', broken)
    assert build.build_for_game(gid) == 'failed'
    assert _record(gid) is None and _files(images) == []


def test_inv9_the_running_mean_matches_scipy():
    from services.box3d.image_ops import uniform_filter1d
    values = np.array([3., 1., 4., 1., 5., 9., 2.])
    # scipy.ndimage.uniform_filter1d(values, size=n) under SciPy 1.17.1.
    expected = {
        2: [3.0, 2.0, 2.5, 2.5, 3.0, 7.0, 5.5],
        3: [2.333333, 2.666667, 2.0, 3.333333, 5.0, 5.333333, 4.333333],
        4: [2.0, 2.75, 2.25, 2.75, 4.75, 4.25, 4.5],
        9: [2.555556, 3.444444, 3.222222, 3.333333, 4.0, 4.222222, 4.222222],
    }
    for size, want in expected.items():
        assert np.allclose(uniform_filter1d(values, size), want, atol=1e-5), size


def test_no_front_and_no_case_build_nothing(make_game, images):
    assert build.build_for_game(make_game(front=None)) == 'no_front'
    assert build.build_for_game(make_game(folder='arcade')) == 'no_case'
    assert _files(images) == []


def test_inv10_only_an_admin_starts_or_cancels_the_job(admin_test_client, monkeypatch):
    from services.jobs import box_build_job
    started = []
    monkeypatch.setattr(box_build_job, 'start', lambda: started.append(1) or {'success': True})
    for role in ('viewer', 'editor'):
        client, csrf = admin_test_client(user={'id': 2, 'username': f'{role}-stub', 'role': role})
        for action in ('start', 'cancel'):
            reply = client.post(f'/api/maintenance/box-build/{action}', headers={'X-CSRF-Token': csrf})
            assert reply.status_code == 403, (role, action)
    client, csrf = admin_test_client()
    assert client.post('/api/maintenance/box-build/start',
                       headers={'X-CSRF-Token': csrf}).status_code == 200
    assert started == [1]


def test_inv10_a_signed_in_user_reads_the_status(admin_test_client):
    client, _ = admin_test_client(user={'id': 2, 'username': 'viewer-stub', 'role': 'viewer'})
    assert client.get('/api/maintenance/box-build/status').get_json()['success'] is True


def test_inv10_a_signed_out_visitor_is_refused_the_status(anon_client, assert_sign_in_refused):
    path = '/api/maintenance/box-build/status'
    assert_sign_in_refused(anon_client.get(path), path)


def test_the_job_builds_only_games_without_an_imported_box(make_game, images):
    from services.jobs.box_build import BoxBuildJob
    to_build, imported, arcade = make_game(), make_game(), make_game(folder='arcade')
    _import(imported)
    kept = _record(imported)
    job = BoxBuildJob()
    assert job.start()['success']
    job._thread.join(timeout=60)
    status = job.get_status()
    assert status['completed'] and status['success_count'] >= 1
    assert _record(to_build)['source'] == 'auto'
    assert _record(imported) == kept
    assert _record(arcade) is None


# PASS-59-325 — every keep case shows the seam where it opens (user, 2026-11-21).
@pytest.mark.parametrize('name', ['PS2 DVD Case', 'Genesis Clamshell', 'Master System Case',
                                  'DS Case', 'Switch Case', 'PS2 Platinum Case (PAL)'])
def test_keep_cases_have_a_seam(name):
    from services.box3d.cases import CASE_TYPES
    case = CASE_TYPES[name]
    assert case.shape is not None and case.shape.seam_width > 0
    assert case.shape.lip_width == case.rim_mm


def test_the_sega_case_lip_is_wider_down_the_opening_side():
    # PASS-59-329, from the user's measure of a PAL Sonic case (2026-11-21).
    from PIL import Image
    from services.box3d.cases import CASE_TYPES
    from services.box3d.image_ops import inset_in_rim
    case = CASE_TYPES['Genesis Clamshell']
    assert (case.shape.lip_width, case.shape.lip_side_width) == (2.0, 3.0)
    assert case.side_rim_mm == case.shape.lip_side_width
    face = Image.new('RGB', (case.width * 10, case.height * 10), (255, 255, 255))
    framed = inset_in_rim(face, case, None, 'right', wall=False)
    mid_x, mid_y = framed.width // 2, framed.height // 2
    # 2 mm of plastic above the sheet, 3 mm beside it: 20 px and 30 px here.
    assert framed.getpixel((mid_x, 19))[:3] != (255, 255, 255)
    assert framed.getpixel((mid_x, 21))[:3] == (255, 255, 255)
    assert framed.getpixel((framed.width - 29, mid_y))[:3] != (255, 255, 255)
    assert framed.getpixel((framed.width - 31, mid_y))[:3] == (255, 255, 255)


def test_a_ps3_cover_starts_below_the_clear_top_strip():
    # PASS-59-329, from the user's photos of a PAL Heavenly Sword case
    # (2026-11-25): the sheet starts 16.5 mm down, and a PS3 cover (0.854
    # wide to tall) fits what is left without stretching.
    from PIL import Image
    from services.box3d.cases import CASE_TYPES
    from services.box3d.image_ops import inset_in_rim, wrap_panels_mm
    case = CASE_TYPES['PS3 Blu-ray Case']
    face = Image.new('RGB', (1350, 1715), (255, 255, 255))
    framed = inset_in_rim(face, case, None, 'right', wall=False)
    mid_x = framed.width // 2
    assert framed.getpixel((mid_x, 163))[:3] != (255, 255, 255)
    assert framed.getpixel((mid_x, 167))[:3] == (255, 255, 255)
    art_w = (case.width - case.side_rim_mm) / (case.height - 2 * case.rim_mm - case.top_band_mm)
    assert abs(art_w - 0.854) < 0.02
    assert wrap_panels_mm(case)[3] == case.height - case.top_band_mm


def test_the_ps3_strip_carries_its_moulded_logos(monkeypatch):
    # PASS-59-329: the logos the user supplied, read from services/box3d/marks/.
    import numpy as np
    from services.box3d import overlays
    from services.box3d.cases import CASE_TYPES
    case = CASE_TYPES['PS3 Blu-ray Case']
    with_logos = np.asarray(overlays.generate_front_texture(case, 1350, 1715)).astype(int)
    marks = dict(overlays.BAND_MARKS)
    monkeypatch.setattr(overlays, 'BAND_MARKS', {})
    bare = np.asarray(overlays.generate_front_texture(case, 1350, 1715)).astype(int)
    for _file, (x0, y0, x1, y1) in marks.values():
        sl = (slice(round(y0 * 10), round(y1 * 10)), slice(round(x0 * 10), round(x1 * 10)))
        # The strip is solid with or without logos; the logos are what differ.
        assert (with_logos[sl] != bare[sl]).any(axis=-1).mean() > 0.02


def test_a_built_ps2_box_carries_its_shape(make_game, images):
    gid = make_game()
    assert build.build_for_game(gid) == 'built'
    assert _record(gid)['shape']['seam_width_mm'] > 0


def test_a_new_shape_rebuilds_the_box(make_game, images, monkeypatch):
    from dataclasses import replace
    from services.box3d import cases
    gid = make_game()
    assert build.build_for_game(gid) == 'built'
    case = cases.CASE_TYPES['PS2 DVD Case']
    monkeypatch.setitem(cases.CASE_TYPES, 'PS2 DVD Case',
                        replace(case, shape=replace(case.shape, corner_radius=5.0)))
    assert build.build_for_game(gid) == 'built'
    assert _record(gid)['shape']['corner_radius_mm'] == 5.0


def test_a_clamshell_with_a_shop_tab_says_so_to_the_viewer(make_game, images):
    # The viewer draws the hanging tab from the case type, read as the page
    # loads, so a box built or imported before still gets it.
    gid = make_game()
    build.build_for_game(gid)
    record = _record(gid)
    assert box_faces.faces_for({'box_faces': json.dumps(record)})['hanging_tab'] is False
    record['case']['name'] = 'Genesis Clamshell'
    assert box_faces.faces_for({'box_faces': json.dumps(record)})['hanging_tab'] is True
    record['case']['name'] = 'A case Slipcase added later'
    assert box_faces.faces_for({'box_faces': json.dumps(record)})['hanging_tab'] is False


def test_a_built_box_records_its_case_region(make_game, images):
    # The viewer draws a European GameCube case's own mouldings from it.
    for region, want in (('Europe', 'PAL'), ('USA', 'NTSC-U')):
        gid = make_game(folder='gc', region=region)
        assert build.build_for_game(gid) == 'built'
        assert _record(gid)['region'] == want


def test_the_viewer_is_told_how_many_discs_the_case_holds(make_game, images, tmp_path):
    # A two-disc GameCube case holds its first disc on a flap over the
    # second (PASS-59-329); the count comes from the game's playlist.
    gid = make_game()
    build.build_for_game(gid)
    stored = json.dumps(_record(gid))
    playlist = tmp_path / 'Game (Europe).m3u'
    playlist.write_text('Game (Disc 1).rvz\nGame (Disc 2).rvz\n')
    assert box_faces.faces_for({'box_faces': stored, 'rom_path': str(playlist)})['discs'] == 2
    assert box_faces.faces_for({'box_faces': stored, 'rom_path': str(tmp_path / 'Game.rvz')})['discs'] == 1
    assert box_faces.faces_for({'box_faces': stored})['discs'] == 1


# ---------------------------------------------------------------------------
# PASS-59-331: the downloaded 3D box picture shows the box as it looks.
# ---------------------------------------------------------------------------

def _art(seed, size=(240, 360)):
    """A front's artwork: blocks of colour no other seed repeats."""
    rng = np.random.default_rng(seed)
    blocks = rng.integers(0, 256, (9, 6, 3), dtype=np.uint8)
    return Image.fromarray(blocks).resize(size, Image.Resampling.NEAREST)


def _box_3d(path, art, opaque=False):
    """A 3D box picture as ES-DE's look: a red spine on the left, `art` on
    the front to its right, the fold the highest point of the outline."""
    from PIL import ImageDraw
    im = Image.new('RGBA', (400, 620), (255, 255, 255, 255) if opaque else (0, 0, 0, 0))
    im.paste(art.convert('RGBA').resize((300, 560)), (80, 30))
    mask = Image.new('L', im.size, 0)
    ImageDraw.Draw(mask).polygon([(80, 30), (380, 50), (380, 570), (80, 590)], fill=255)
    if not opaque:
        im.putalpha(mask)
    ImageDraw.Draw(im).polygon([(20, 60), (80, 30), (80, 590), (20, 560)], fill=(220, 0, 0, 255))
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path, 'PNG')
    return path.name


def _game_with_3d(make_game, images, cover_seed, box_seed, opaque=False):
    gid = make_game(folder='saturn', front=None)
    cover = images / 'boxart' / f'{gid}_cover.webp'
    cover.parent.mkdir(parents=True, exist_ok=True)
    _art(cover_seed).save(cover, 'WEBP')
    box = _box_3d(images / 'boxart_3d' / f'{gid}_3d.png', _art(box_seed), opaque)
    execute("UPDATE games SET boxart = ?, boxart_3d = ? WHERE id = ?", (cover.name, box, gid))
    return gid


def _face(images, gid, face):
    with Image.open(images / 'box_faces' / _record(gid)['faces'][face]) as im:
        return im.convert('RGB')


def test_a_3d_picture_is_cut_into_a_straight_front_and_spine(tmp_path):
    from services.box3d import cut3d
    path = tmp_path / 'box.png'
    _box_3d(path, _art(1))
    case = build.case_for_game('saturn', 'PAL')
    front, spine = cut3d.cut_faces(str(path), case, 1080)
    assert front.height == spine.height == 560   # the near edge; never enlarged
    assert abs(front.width / front.height - case.width / case.height) < 0.01
    r, g, b = spine.getpixel((spine.width // 2, spine.height // 2))
    assert r > 180 and g < 60 and b < 60
    assert cut3d.same_art(front, _art(1)) >= cut3d.SAME_ART
    assert cut3d.same_art(front, _art(2)) < cut3d.SAME_ART


def test_a_picture_with_no_transparent_background_is_not_cut(tmp_path):
    from services.box3d import cut3d
    path = tmp_path / 'box.png'
    _box_3d(path, _art(1), opaque=True)
    assert cut3d.cut_faces(str(path), None, 1080) is None


def test_with_no_spine_scan_the_3d_pictures_spine_is_used(make_game, images):
    gid = _game_with_3d(make_game, images, cover_seed=1, box_seed=1)
    assert build.build_for_game(gid) == 'built'
    r, g, b = _spine_colour(images, gid)
    assert r > 180 and g < 60 and b < 60


def test_another_releases_cover_gives_way_to_the_3d_pictures_front(make_game, images):
    from services.box3d import cut3d
    gid = _game_with_3d(make_game, images, cover_seed=2, box_seed=1)
    assert build.build_for_game(gid) == 'built'
    front = _face(images, gid, 'front')
    assert cut3d.same_art(front, _art(1)) >= cut3d.SAME_ART
    r, g, b = _spine_colour(images, gid)
    assert r > 180 and g < 60 and b < 60


def test_a_3d_picture_that_cannot_be_cut_leaves_the_generated_spine(make_game, images):
    gid = _game_with_3d(make_game, images, cover_seed=1, box_seed=1, opaque=True)
    assert build.build_for_game(gid) == 'built'
    r, _g, _b = _spine_colour(images, gid)
    assert r < 180


@pytest.mark.parametrize('aspect, expected', [
    (513 / 800, 'Sega Long Box'),    # MobyGames' "Jewel Case" for a tall PAL Saturn box
    (1.12, 'CD Jewel Case'),
    (None, 'CD Jewel Case'),         # a wrap: the label decides, as before
])
def test_a_jewel_case_label_follows_the_scanned_fronts_shape(aspect, expected):
    assert build.case_for_game('saturn', 'PAL', 'Jewel Case', aspect).name == expected


# PASS-59-329: an early US PlayStation game came in a long box; its tall front says so.
@pytest.mark.parametrize('aspect, expected', [
    (144 / 207, 'PS1 Long Box'),
    (1.0, 'PS1 Jewel Case (NTSC-U)'),
    (None, 'PS1 Jewel Case (NTSC-U)'),
])
def test_a_tall_us_playstation_front_gets_the_long_box(aspect, expected):
    assert build.case_for_game('psx', 'NTSC-U', None, aspect).name == expected


# PASS-59-329: US NES boxes had a hang tab from October 1985 to September 1987.
@pytest.mark.parametrize('folder, region, released, tab', [
    ('nes', 'NTSC-U', '1985-10-18', True),
    ('nes', 'NTSC-U', '1986', True),
    ('nes', 'NTSC-U', '1987-09', True),
    ('nes', 'NTSC-U', '1987-10-01', False),
    ('nes', 'NTSC-U', '1987', False),     # the year alone cannot say which side
    ('nes', 'NTSC-U', None, False),
    ('nes', 'PAL', '1986-05', False),
])
def test_us_nes_boxes_carry_a_hang_tab_in_its_years(folder, region, released, tab):
    assert build.case_for_game(folder, region, released=released).hanging_tab is tab


def test_a_japanese_mega_drive_case_has_no_hang_tab():
    assert build.case_for_game('megadrivejp', 'NTSC-J').hanging_tab is False
    assert build.case_for_game('megadrive', 'PAL').hanging_tab is True


def test_a_japanese_game_gear_box_has_no_hang_tab():
    assert build.case_for_game('gamegear', 'NTSC-J').hanging_tab is False
    assert build.case_for_game('gamegear', 'NTSC-U').hanging_tab is True


# PASS-59-329 round 2: PAL multi-disc PS1 games, the Edition field, and the
# games every copy of which came in one colour.
@pytest.mark.parametrize('region, discs, released, expected', [
    ('PAL', 3, '1999-09-03', 'PS1 Multiway Case (PAL)'),
    ('PAL', 2, '1997-10-01', 'PS1 Multiway Case (PAL)'),
    ('PAL', 2, '1997-11-01', 'PS1 Jewel Case (PAL)'),
    ('PAL', 2, None, 'PS1 Jewel Case (PAL)'),
    ('PAL', 1, '1996-01-01', 'PS1 Jewel Case (PAL)'),
    ('NTSC-U', 4, '1999-11-18', 'PS1 Jewel Case (NTSC-U)'),
])
def test_pal_multi_disc_playstation_games_get_the_multiway_case(region, discs, released, expected):
    assert build.case_for_game('psx', region, released=released, discs=discs).name == expected


@pytest.mark.parametrize('folder, region, edition, expected', [
    ('ps3', 'NTSC-U', 'Greatest Hits', 'PS3 Greatest Hits Case'),
    ('ps3', 'PAL', 'Platinum', 'PS3 Platinum Case (PAL)'),
    ('ps4', 'PAL', 'PlayStation Hits', 'PS4 PlayStation Hits Case'),
    ('ps2', 'PAL', 'Platinum', 'PS2 Platinum Case (PAL)'),
    ('xbox360', 'NTSC-U', 'Platinum Hits', 'Xbox 360 Platinum Hits Case'),
    ('gc', 'PAL', "Player's Choice", "GameCube Player's Choice Case (PAL)"),
    ('gc', 'NTSC-U', "Player's Choice", 'GameCube DVD Case'),   # the US kept black
    ('ps3', 'NTSC-U', 'Standard Edition', 'PS3 Blu-ray Case'),
    ('ps3', 'NTSC-U', None, 'PS3 Blu-ray Case'),
])
def test_the_edition_field_picks_the_edition_case(folder, region, edition, expected):
    assert build.case_for_game(folder, region, edition=edition).name == expected


@pytest.mark.parametrize('region, title, expected', [
    ('PAL', 'New Super Luigi U', 'Wii U Case (green)'),
    ('NTSC-U', 'Mario Kart 8', 'Wii U Case (red)'),
    ('PAL', 'Mario Kart 8', 'Wii U Case'),
    ('NTSC-U', 'Super Mario Maker', 'Wii U Case (red)'),
    ('NTSC-U', 'Mario Kart 8 Deluxe', 'Wii U Case'),
])
def test_games_sold_in_one_colour_get_it(region, title, expected):
    assert build.case_for_game('wiiu', region, title=title).name == expected


def test_disc_count_reads_the_playlist(tmp_path):
    playlist = tmp_path / 'Game (Europe).m3u'
    playlist.write_text('#EXTM3U\nGame (Disc 1).chd\n\nGame (Disc 2).chd\nGame (Disc 3).chd\n')
    assert build.disc_count(str(playlist)) == 3
    assert build.disc_count(str(tmp_path / 'missing.m3u')) == 1
    assert build.disc_count(str(tmp_path / 'Game.chd')) == 1
    assert build.disc_count(None) == 1


def test_every_hand_picked_case_exists():
    from services.box3d import cases
    for platform, names in cases.EXTRA_CASES.items():
        for name in names:
            assert name in cases.CASE_TYPES, (platform, name)


def test_an_embossed_front_logo_marks_only_the_top_of_the_front():
    from services.box3d import cases, overlays
    case = cases.CASE_TYPES['Xbox One Case (embossed logo)']
    plain = overlays.generate_front_texture(cases.CASE_TYPES['Xbox One Case'], 540, 686)
    logo = overlays.generate_front_texture(case, 540, 686)
    changed = (np.asarray(plain, dtype=int) != np.asarray(logo, dtype=int)).any(axis=2)
    rows = np.nonzero(changed.any(axis=1))[0]
    assert rows.size
    p = 540 / case.width
    assert rows.max() < 14 * p                    # within the top 14 mm
    assert overlays.generate_front_texture(case, 540, 686, back=True).getextrema() == \
        overlays.generate_front_texture(cases.CASE_TYPES['Xbox One Case'], 540, 686,
                                        back=True).getextrema()


def test_a_belgian_box_is_pal():
    assert build.region_for('psx', ['be', 'fr'], 'USA') == 'PAL'


def _groups(*seeds):
    return [{'cover_group_id': seed, 'images': [
        {'type': {'name': 'Front Cover'}, 'thumbnail_url': f'https://cdn.example/{seed}.webp'}]}
        for seed in seeds]


@pytest.fixture
def probes(tmp_path, monkeypatch):
    """MobyGames' thumbnails, drawn from the seed in their URL; the URLs
    asked for, in order."""
    from scraper import metadata_merger
    (tmp_path / 'box_scans').mkdir()
    monkeypatch.setattr(metadata_merger, 'IMAGE_PATH', str(tmp_path))
    asked = []

    def fetch(url, path, image_type, **_kw):
        asked.append(url)
        _art(int(url.rsplit('/', 1)[1].split('.')[0]), (120, 180)).save(path, 'WEBP')
        return True
    monkeypatch.setattr(metadata_merger, '_download_and_finalize', fetch)
    return tmp_path, asked


def test_the_mobygames_group_the_3d_picture_shows_is_chosen(probes):
    from scraper.metadata_merger import _group_like_3d_box
    root, asked = probes
    _box_3d(root / 'boxart_3d' / '7_3d.png', _art(5))
    assert _group_like_3d_box(7, _groups(4, 5, 6), '7_3d.png')['cover_group_id'] == 5
    assert len(asked) == 2                              # stops at the match
    assert not list((root / 'box_scans').iterdir())     # the probes are deleted


def test_with_no_match_or_no_3d_picture_the_best_ranked_group_stays(probes):
    from scraper.metadata_merger import _group_like_3d_box
    root, asked = probes
    _box_3d(root / 'boxart_3d' / '7_3d.png', _art(5))
    assert _group_like_3d_box(7, _groups(1, 2), '7_3d.png')['cover_group_id'] == 1
    asked.clear()
    assert _group_like_3d_box(7, _groups(1, 2), None)['cover_group_id'] == 1
    assert asked == []


# PASS-59-329: a case a person picks in the Edit window.
def _built_case(gid):
    record = query("SELECT box_faces FROM games WHERE id = ?", (gid,), one=True)['box_faces']
    return json.loads(record)['case']['name']


def test_a_picked_case_is_built_and_one_not_offered_is_ignored(make_game):
    gid = make_game('ps3')
    execute("UPDATE games SET box_case = 'PS3 Greatest Hits Case' WHERE id = ?", (gid,))
    assert build.build_for_game(gid) == 'built'
    assert _built_case(gid) == 'PS3 Greatest Hits Case'
    execute("UPDATE games SET box_case = 'Switch Case' WHERE id = ?", (gid,))
    assert build.build_for_game(gid) == 'built'
    assert _built_case(gid) == 'PS3 Blu-ray Case'


def test_the_edit_window_saves_the_case_and_rebuilds(make_game, admin_test_client):
    from unittest.mock import patch
    gid = make_game('ps3')
    client, csrf = admin_test_client()
    with patch('scraper.retroachievements.check_retroachievements', return_value=None):
        page = client.get(f'/game/{gid}').get_data(as_text=True)
    assert 'id="edit_box_case"' in page
    assert '<option value="PS3 Greatest Hits Case">' in page

    def save(**form):
        return client.post(f'/game/{gid}', data={
            'action': 'edit_metadata', 'edit_title': 'Box Probe', **form,
        }, headers={'X-CSRF-Token': csrf}, content_type='multipart/form-data')

    assert save(edit_box_case='PS3 Greatest Hits Case').status_code == 200
    assert query("SELECT box_case FROM games WHERE id = ?", (gid,), one=True)['box_case'] \
        == 'PS3 Greatest Hits Case'
    assert _built_case(gid) == 'PS3 Greatest Hits Case'
    # Not a PS3 case: the choice stays, and the rest of the form still saves.
    assert save(edit_box_case='Switch Case', edit_title='Box Probe Two').status_code == 200
    assert query("SELECT title FROM games WHERE id = ?", (gid,), one=True)['title'] \
        == 'Box Probe Two'
    assert query("SELECT box_case FROM games WHERE id = ?", (gid,), one=True)['box_case'] \
        == 'PS3 Greatest Hits Case'
    save(edit_box_case='')                  # Automatic
    assert query("SELECT box_case FROM games WHERE id = ?", (gid,), one=True)['box_case'] is None
    assert _built_case(gid) == 'PS3 Blu-ray Case'


def test_a_new_edition_in_the_quick_editor_rebuilds_the_box(make_game, admin_test_client):
    gid = make_game('ps3')
    assert build.build_for_game(gid) == 'built'
    client, csrf = admin_test_client()
    rv = client.post(f'/api/game/{gid}/edit', json={'edition': 'Greatest Hits'},
                     headers={'X-CSRF-Token': csrf})
    assert rv.status_code == 200
    assert _built_case(gid) == 'PS3 Greatest Hits Case'
