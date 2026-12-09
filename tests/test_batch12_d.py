"""Batch 12 D: PASS-59-419 A16#4, #7, #8 (regional versions)."""
import json

from scraper import scrape_ai
from services import version_groups as vg
from tests._versions_util import vdb  # noqa: F401 — fixture


def _history(*filled):
    return json.dumps([{'source': 'x', 'fields_filled': list(filled)}])


def test_a16_4_moby_fields_not_sent_to_ai(vdb, monkeypatch):
    a = vdb.game('Alpha', release_date='1995-01-01', publisher='MobyPub',
                 scrape_history=_history('publisher (MobyGames)'))
    b = vdb.game('Alpha', rom='Alpha (Japan).zip', release_date='1996-02-02', publisher='OwnPub')
    vg.link([a, b])
    seen = {}

    def fake(system, versions):
        seen['v'] = {v['id']: v for v in versions}
        return ['x']
    monkeypatch.setattr(scrape_ai, 'summarize_version_differences', fake)
    vg.generate_ai_summary(a)
    assert not seen['v'][a]['publisher']
    assert seen['v'][a]['release_date'] == '1995-01-01'
    assert seen['v'][b]['publisher'] == 'OwnPub'


def test_a16_7_key_matches_members_sent(vdb, monkeypatch):
    a, b = vdb.game('Alpha'), vdb.game('Alpha', rom='Alpha (Japan).zip')
    c = vdb.game('Alpha', rom='Alpha (Europe).zip')
    vg.link([a, b])

    def fake(system, versions):
        vg.link([a, b, c])  # the group changes while the AI thinks
        return ['x']
    monkeypatch.setattr(scrape_ai, 'summarize_version_differences', fake)
    vg.generate_ai_summary(a)
    stored = vdb.conn.execute("SELECT ai_summary_members FROM version_groups WHERE id = ?",
                              (vdb.group_of(a),)).fetchone()[0]
    assert stored == f'{a},{b}'


def test_a16_8_rejection_holds_for_whole_group(vdb):
    a = vdb.game('Alpha', rom='Alpha (USA).zip')
    b = vdb.game('Alpha', rom='Alpha (Japan).zip')
    c = vdb.game('Alpha', rom='Alpha (Europe).zip')
    vg.link([a, b])
    lo, hi = sorted((a, c))
    vdb.conn.execute("INSERT INTO version_link_rejections (game_a, game_b, created_at) "
        "VALUES (?, ?, '2026-01-01')", (lo, hi))
    vdb.conn.commit()
    try:
        ids = {g['id'] for s in vg.suggest_groups(vdb.sid) for g in s['games']}
        # c is rejected against a, so c may not be suggested with b either
        assert not (c in ids and b in ids)
    finally:
        vdb.conn.execute("DELETE FROM version_link_rejections")
        vdb.conn.commit()
