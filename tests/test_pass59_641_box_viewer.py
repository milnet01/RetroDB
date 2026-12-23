"""PASS-59-641: the server says what a case holds; the viewer draws that."""

import json
from types import SimpleNamespace

from services import box_faces
from services.box3d import cases
from tests.test_pass59_505_viewer_versions_js import _VIEWER_SETUP, _run

# Platforms whose games come on a cartridge, a card or a UMD.
_NOT_DISC = {*cases._CARTRIDGE_PLATFORMS, 'DS', '3DS', 'PSP', 'Vita', 'Switch', 'Switch 2'}


def test_every_case_listed_for_a_platform_holds_what_that_platform_uses():
    seen = set()
    for platform in cases.ALL_PLATFORMS:
        expected = 'cartridge' if platform in _NOT_DISC else 'disc'
        for name in cases.cases_for_platform(platform):
            seen.add(name)
            assert cases.CASE_TYPES[name].holds == expected, f'{name} on {platform}'
    assert seen == set(cases.CASE_TYPES)


def test_the_record_carries_what_the_case_holds(monkeypatch):
    monkeypatch.setattr(box_faces, '_face_path', lambda name: __file__)
    for name, holds in (('PS1 Long Box', 'disc'), ('PC Engine HuCard Case', 'cartridge'),
                        ('A case Slipcase added later', None)):
        record = {'faces': {face: 'x.webp' for face in box_faces.FACES}, 'case': {'name': name}}
        row = SimpleNamespace(box_faces=json.dumps(record), rom_path=None)
        assert box_faces.faces_for(vars(row))['holds'] == holds, name


def test_the_viewer_draws_what_the_record_says_and_guesses_without_it():
    out = _run(_VIEWER_SETUP + r"""
const scans = [{kind: 'media', url: 'm.webp', width: 500, height: 500}];
// A disc's printed top is drawn in many slices; a cartridge has one picture.
const disc = (name, holds) => BV.insideParts('keep', {name, width_mm: 135, height_mm: 190, depth_mm: 14},
    null, [0, 0, 0], scans, {holds}).filter(q => q.tex).length > 6;
console.log(JSON.stringify([disc('Some Box', 'disc'), disc('Some DVD Box', 'cartridge'),
    disc('Some DVD Box', null), disc('Some Box', undefined)]));
""")
    assert out == [True, False, True, False]


def test_each_case_opens_the_way_the_real_one_does():
    """PASS-59-799: by what the case is made of, not by its name."""
    opens = {name: cases.CASE_TYPES[name].opens for name in cases.CASE_TYPES}
    for name in ('PS1 Multiway Case (PAL)', 'PS1 Maxibox (PAL)', 'PC Engine HuCard Case',
                 'PS1 Jewel Case (PAL)', 'CD Jewel Case'):
        assert opens[name] == 'jewel', name
    for name in ('Universal Cart Case', 'PS1 Long Box', 'PS2 DVD Case', 'Genesis Clamshell'):
        assert opens[name] == 'keep', name
    assert opens['NES Cartridge Box'] == 'carton'


def test_the_record_says_how_the_case_opens(monkeypatch):
    monkeypatch.setattr(box_faces, '_face_path', lambda name: __file__)
    for name, opens in (('PS1 Maxibox (PAL)', 'jewel'), ('Universal Cart Case', 'keep'),
                        ('A case Slipcase added later', None)):
        record = {'faces': {face: 'x.webp' for face in box_faces.FACES}, 'case': {'name': name}}
        row = SimpleNamespace(box_faces=json.dumps(record), rom_path=None)
        assert box_faces.faces_for(vars(row))['opens'] == opens, name


def test_the_viewer_opens_a_case_as_the_record_says():
    out = _run(_VIEWER_SETUP + r"""
console.log(JSON.stringify([BV.caseKind('PS1 Maxibox (PAL)', 'jewel'), BV.caseKind('GBA Box', 'keep'),
    BV.caseKind('GBA Box', null)]));
""")
    assert out == ['jewel', 'keep', 'carton']
