"""PASS-59-841 — a ROM that cannot be read keeps its RetroAchievements link."""
import pytest

from scraper import retroachievements as ra
from tests.test_pass59_210_ra_links import _run_refresh
from tests.test_pass59_rom_tools import rom_client  # noqa: F401
from tests._versions_util import vdb  # noqa: F401

# No title here matches the game 'Unlisted Name'; 'Other Game' matches another.
RA_LIST = [{'ID': 7, 'Title': 'Other Game', 'NumAchievements': 5, 'Points': 10,
            'Hashes': ['ffffffffffffffffffffffffffffffff']}]


@pytest.fixture
def ra_list(monkeypatch):
    monkeypatch.setattr(ra, 'fetch_ra_game_list', lambda _c: RA_LIST)
    monkeypatch.setattr(ra, 'get_ra_console_id', lambda _f: 1)
    monkeypatch.setattr(ra, 'get_ra_credentials', lambda: ('user', 'key'))


@pytest.fixture
def linked(vdb, tmp_path):  # noqa: F811
    """A megadrive game linked to RA game 5, with progress, whose file is gone."""
    vdb.conn.execute("UPDATE systems SET folder = 'megadrive' WHERE id = ?", (vdb.sid,))

    def make(title, ra_game_id=5):
        gid = vdb.game(title, rom_path=str(tmp_path / 'unplugged' / f'{title}.md'),
                       ra_game_id=ra_game_id)
        vdb.conn.execute(
            "INSERT INTO game_achievement_progress (user_id, game_id, source) "
            "VALUES (1, ?, 'ra')", (gid,))
        vdb.conn.commit()
        return gid

    def state(gid):
        link = vdb.conn.execute("SELECT ra_game_id FROM games WHERE id = ?", (gid,)).fetchone()[0]
        progress = vdb.conn.execute(
            "SELECT COUNT(*) FROM game_achievement_progress WHERE game_id = ?", (gid,)).fetchone()[0]
        return link, progress
    yield make, state
    vdb.conn.execute("DELETE FROM game_achievement_progress")
    vdb.conn.commit()


@pytest.mark.parametrize('title', ['Unlisted Name', 'Other Game'])
def test_scrape_keeps_the_link_of_an_unreadable_rom(ra_list, linked, title):
    from scraper.hybrid_scraper import _apply_retroachievements_check
    make, state = linked
    gid = make(title)
    assert _apply_retroachievements_check(gid, title, 'megadrive') is False
    assert state(gid) == (5, 1)


@pytest.mark.parametrize('title', ['Unlisted Name', 'Other Game'])
def test_single_game_route_keeps_the_link(ra_list, linked, rom_client, title):  # noqa: F811
    make, state = linked
    post, _roms = rom_client
    gid = make(title)
    resp = post(f'/api/achievements/refresh/{gid}', {})
    assert resp.status_code == 503, resp.get_data(as_text=True)[:300]
    assert state(gid) == (5, 1)


def test_a_game_with_no_link_still_takes_a_title_match(ra_list, linked):
    from scraper.hybrid_scraper import _apply_retroachievements_check
    make, state = linked
    gid = make('Other Game', ra_game_id=None)
    assert _apply_retroachievements_check(gid, 'Other Game', 'megadrive') is True
    assert state(gid)[0] == 7


def test_refresh_job_keeps_links_of_unreadable_roms(tmp_path, monkeypatch):
    job, rows = _run_refresh(tmp_path, monkeypatch, [{**RA_LIST[0], 'Title': 'Tetris'}],
                             folder='megadrive')
    assert [r[2] for r in rows] == [15540, 15540], rows
    assert job.get_status()['failed'] == 2, job.get_status()
