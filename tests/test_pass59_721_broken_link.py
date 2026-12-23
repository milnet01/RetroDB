"""PASS-59-721: a broken or wrong link is left as it is, never swapped for an
empty folder."""
import pytest

from services import player_bios


@pytest.mark.parametrize('to_a_file', [False, True])
def test_a_link_that_is_no_folder_stays(tmp_path, to_a_file):
    source = tmp_path / 'source'
    if to_a_file:
        source.write_bytes(b'x')
    link = tmp_path / 'fbneo'
    link.symlink_to(source)
    with pytest.raises(OSError):
        player_bios._own_folder(link)
    assert link.is_symlink()
