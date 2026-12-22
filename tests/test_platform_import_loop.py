"""PASS-59-576 (L09-F07) — what the Steam, Xbox and PSN imports each do with a
new game, a known platform ID, a title match, and a bad entry."""

import pytest

from tests._versions_util import vdb  # noqa: F401  (a fixture)

# platform -> (route, key the page sends the ID under, games column, folder)
PLATFORMS = {
    'steam': ('/api/steam/import', 'appid', 'steam_app_id', 'windows'),
    'xbox': ('/api/xbox/import', 'title_id', 'xbox_title_id', 'xbox360'),
    'psn': ('/api/psn/import', 'npwr_id', 'psn_npwr_id', 'ps3'),
}


@pytest.mark.parametrize('platform', PLATFORMS)
def test_an_import_adds_links_skips_and_counts(platform, vdb, monkeypatch,  # noqa: F811
                                               admin_test_client):
    import routes.platform_import as pi
    route, id_key, column, folder = PLATFORMS[platform]
    monkeypatch.setattr(pi, '_ensure_system_exists', lambda folder, name=None: {
        'id': vdb.sid, 'name': folder, 'folder': folder})
    monkeypatch.setattr('services.jobs.steam_sync_job.start',
                        lambda user_id=None: {'success': True})
    pid = f'L09F07-{platform}-{vdb.sid}-'
    known = vdb.game('Known Game', **{column: pid + 'known'})
    plain = vdb.game('Found By Title')
    taken = vdb.game('Already Claimed', **{column: pid + 'other'})

    def entry(key, name):
        return {id_key: pid + key, 'name': name, 'platform': folder}

    if platform == 'psn':
        vdb.conn.execute("INSERT OR REPLACE INTO psn_games (npwr_id, user_id, title) "
                         "VALUES (?, 1, 'Brand New Game')", (pid + 'new',))
        vdb.conn.commit()

    client, csrf = admin_test_client()
    reply = client.post(route, headers={'X-CSRF-Token': csrf}, json={'games': [
        entry('known', 'Renamed On The Store'),
        entry('title', 'FOUND BY TITLE'),
        entry('title', 'Found By Title'),          # the ID just given
        entry('claim', 'Already Claimed'),
        entry('new', 'Brand New Game™'),
        entry('new', 'Brand New Game'),            # the same ID again
        entry('again', 'Brand New Game'),          # the title just added
        entry('x', 'No Id') | {id_key: ''},
        'not a game',
    ]}).get_json()

    expected = {'imported': 1, 'linked': 1, 'skipped': 5, 'failed': 2}
    if platform == 'steam':
        expected['details_coming'] = True
    assert {k: v for k, v in reply.items() if k not in ('success', 'message')} == expected

    rows = {r['id']: r for r in vdb.conn.execute(
        "SELECT * FROM games WHERE system_id = ?", (vdb.sid,))}
    assert rows[plain][column] == pid + 'title'
    assert rows[taken][column] == pid + 'other'
    new, = [r for i, r in rows.items() if i not in (known, plain, taken)]
    assert (new['title'], new[column], new['scraped']) == ('Brand New Game', pid + 'new', 0)
    assert new['rom_path'] == f'{platform}_import/{folder}/{pid}new'

    if platform == 'psn':       # the new game's trophy row points at it
        linked = vdb.conn.execute("SELECT linked_game_id, link_set_by_hand FROM psn_games "
                                  "WHERE npwr_id = ?", (pid + 'new',)).fetchone()
        vdb.conn.execute("DELETE FROM psn_games WHERE npwr_id = ?", (pid + 'new',))
        vdb.conn.commit()
        assert tuple(linked) == (new['id'], 1)
