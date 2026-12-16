"""PASS-59-557 (L06-C05): the unused PSN save-hltb route is gone, and the PSN
detail page shows HowLongToBeat times only from the linked library game."""
import os
import sqlite3

import pytest

NPWR = 'NPWR59557_00'


def test_save_hltb_route_is_gone():
    import app
    rules = {r.rule for r in app.app.url_map.iter_rules()}
    assert '/api/psn/save-hltb' not in rules


@pytest.fixture
def psn_row():
    import app  # noqa: F401 — builds the throwaway schema
    conn = sqlite3.connect(os.environ['RETRODB_DB_PATH'])
    conn.execute("INSERT OR IGNORE INTO users (id, username, password_hash, role) "
                 "VALUES (1, 'admin-stub', 'x', 'admin')")
    conn.execute("DELETE FROM psn_games WHERE npwr_id = ?", (NPWR,))
    conn.execute("INSERT INTO psn_games (npwr_id, user_id, title, platform, hltb_title, "
                 "hltb_main, hltb_extra, hltb_complete) "
                 "VALUES (?, 1, 'Saved Quest', 'PS4', 'Saved Quest HLTB', "
                 "'11 hrs', '22 hrs', '33 hrs')", (NPWR,))
    conn.commit()
    yield conn
    conn.execute("DELETE FROM psn_games WHERE npwr_id = ?", (NPWR,))
    conn.commit()
    conn.close()


def test_detail_page_ignores_times_saved_on_the_psn_game(psn_row, admin_test_client):
    client, _csrf = admin_test_client()
    response = client.get(f'/psn-trophies/{NPWR}')
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert 'Saved Quest' in html  # the real detail page, not a redirect or error page
    assert 'Saved Quest HLTB' not in html
    for value in ('11 hrs', '22 hrs', '33 hrs'):
        assert value not in html
