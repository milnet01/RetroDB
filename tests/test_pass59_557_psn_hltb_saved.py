"""PASS-59-557 (L06-C05): the PSN detail page shows the HowLongToBeat times
saved on the PSN game itself when there is no linked library game (or the
linked game has no playtime estimate), so a looked-up result survives a reload.
"""
import os
import sqlite3

import pytest

NPWR = 'NPWR59557_00'


@pytest.fixture
def psn_row():
    import app  # noqa: F401 — builds the throwaway schema
    conn = sqlite3.connect(os.environ['RETRODB_DB_PATH'])
    conn.row_factory = sqlite3.Row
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


def test_detail_page_shows_saved_psn_times_without_a_linked_game(psn_row, admin_test_client):
    client, _csrf = admin_test_client()
    html = client.get(f'/psn-trophies/{NPWR}').get_data(as_text=True)
    assert 'Saved Quest HLTB' in html
    for value in ('11 hrs', '22 hrs', '33 hrs'):
        assert value in html


def test_no_saved_times_means_no_fabricated_block(psn_row, admin_test_client):
    psn_row.execute("UPDATE psn_games SET hltb_title = NULL, hltb_main = NULL, "
                    "hltb_extra = NULL, hltb_complete = NULL WHERE npwr_id = ?", (NPWR,))
    psn_row.commit()
    client, _csrf = admin_test_client()
    html = client.get(f'/psn-trophies/{NPWR}').get_data(as_text=True)
    assert 'Saved Quest HLTB' not in html
