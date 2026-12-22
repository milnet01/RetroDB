"""PASS-59-622: the case picker has one source, and a console's variants add to
its Universal Cart Case without replacing it."""

from services.box3d import build, cases


def test_a_pc_case_added_to_the_list_reaches_the_picker(monkeypatch):
    monkeypatch.setitem(cases.EXTRA_CASES, 'PC', ('CD Jewel Case', 'DS Case'))
    assert build.case_choices('pc') == ['PC DVD Case', 'CD Jewel Case', 'DS Case']


def test_every_cartridge_platform_offers_the_universal_case_last():
    for platform in cases._CARTRIDGE_PLATFORMS:
        assert cases.EXTRA_CASES[platform][-1] == 'Universal Cart Case', platform
    assert cases.EXTRA_CASES['NES'] == ('NES Cartridge Box (hang tab)', 'Universal Cart Case')
