"""PASS-59-818: the PAL PS1 multiway case is black, with the PAL case's strip."""

from services.box3d import cases


def test_the_multiway_case_is_black_with_the_ridged_hinge_strip():
    pal = cases.CASE_TYPES['PS1 Jewel Case (PAL)']
    multiway = cases.CASE_TYPES['PS1 Multiway Case (PAL)']
    assert multiway.plastic == pal.plastic
    assert multiway.matte_hinge_strip and multiway.ridged_hinge_strip
    # No source shows a moulded "PlayStation" on this case.
    assert multiway.moulded_logo is None
