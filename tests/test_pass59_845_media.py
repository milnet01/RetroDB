"""PASS-59-845: a ScreenScraper video or manual is checked before it is kept."""
import pytest

from tests.test_batch12_a import _Reply, merger_network  # noqa: F401


@pytest.mark.parametrize('name', ['manuals/m.pdf', 'videos/v.mp4'])
def test_a_nomedia_reply_is_not_saved(merger_network, name):  # noqa: F811
    from scraper import metadata_merger as mod
    session, folder = merger_network
    url = 'http://93.184.216.34/media'
    session.replies[url] = _Reply(200, b'NOMEDIA')
    dest = folder / name
    dest.parent.mkdir(exist_ok=True)
    dest.write_bytes(b'the good file')
    assert mod.download_ss_media(url, str(dest)) is False
    assert dest.read_bytes() == b'the good file'
