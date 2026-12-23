"""PASS-59-354 — ROM Tools > Duplicate Entries: find games listed twice on one
system, merge a pair into one, or mark it "not duplicates"."""
import importlib
import json
import sqlite3

import pytest

from services import duplicate_entries as de
from services import version_groups
from tests._versions_util import vdb  # noqa: F401 — fixture

VIEWER = {'id': 1, 'username': 'viewer-stub', 'role': 'viewer'}


def _groups(vdb):
    return [g for g in de.find_groups(vdb.sid)]


def _row(vdb, game_id):
    return vdb.conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()


def test_finds_an_import_listed_twice_and_suggests_the_rom_file(vdb):
    clz = vdb.game('Halo 2', rom='x', rom_path='clz_import/xbox/Halo 2')
    rom = vdb.game('HALO 2', rom='Halo 2 (USA).iso')
    psn = vdb.game('Fuse', rom_path='psn_import/ps3/NPWR03772_00')
    clz2 = vdb.game('FUSE', rom_path='clz_import/ps3/FUSE')
    vdb.game('Crysis 2', rom='Crysis 2 (USA).iso')
    vdb.game('Crysis 2', rom='Crysis 2 (Europe).iso')      # two files: versions, not entries
    vdb.game('Fuse', sid=vdb.sid2, rom_path='psn_import/ps4/NPWR1')  # another system
    groups = {tuple(sorted(g['id'] for g in grp['games'])): grp for grp in _groups(vdb)}
    assert set(groups) == {tuple(sorted((clz, rom))), tuple(sorted((psn, clz2)))}
    assert groups[tuple(sorted((clz, rom)))]['suggested_keep'] == rom
    assert {g['source'] for g in groups[tuple(sorted((psn, clz2)))]['games']} == {'psn', 'clz'}


def test_merge_moves_everything_the_removed_entry_held(vdb):
    conn = vdb.conn
    keep = vdb.game('Blast Factor', rom_path='clz_import/ps3/Blast Factor',
                    developer='Bluepoint', publisher=None)
    gone = vdb.game('Blast Factor™', rom_path='psn_import/ps3/NPWR00054_00',
                    psn_npwr_id='NPWR00054_00', developer='Other', publisher='Sony')
    conn.execute("INSERT INTO platform_play_time (user_id, game_id, source, minutes, last_played) "
                 "VALUES (1, ?, 'psn', 90, '2026-01-01')", (gone,))
    conn.execute("INSERT INTO user_game_status (user_id, game_id, status, set_by, asked, ask_pending) "
                 "VALUES (1, ?, 'completed', 'manual', 0, 0)", (gone,))
    conn.execute("INSERT INTO psn_games (npwr_id, user_id, linked_game_id, link_set_by_hand) "
                 "VALUES ('NPWR00054_00', 1, ?, 0)", (gone,))
    conn.commit()

    assert de.merge(keep, [gone]) == 1

    assert _row(vdb, gone) is None
    row = _row(vdb, keep)
    assert row['psn_npwr_id'] == 'NPWR00054_00'          # filled: the kept game had none
    assert row['publisher'] == 'Sony'
    assert row['developer'] == 'Bluepoint'              # the kept game's own value stays
    assert row['rom_path'] == 'clz_import/ps3/Blast Factor'
    assert [a['title'] for a in json.loads(row['alternate_titles'])] == ['Blast Factor™']
    for table, column in (('platform_play_time', 'game_id'), ('user_game_status', 'game_id'),
                          ('psn_games', 'linked_game_id')):
        moved = conn.execute(f"SELECT {column} FROM {table} WHERE {column} IN (?, ?)",
                             (keep, gone)).fetchall()
        assert [r[0] for r in moved] == [keep], table
    conn.execute("DELETE FROM psn_games WHERE npwr_id = 'NPWR00054_00'")
    conn.commit()


def test_merge_keeps_the_kept_entry_status(vdb):
    conn = vdb.conn
    keep = vdb.game('Fuse', rom_path='clz_import/ps3/FUSE')
    gone = vdb.game('Fuse', rom_path='psn_import/ps3/NPWR03772_00')
    for gid, status in ((keep, 'playing'), (gone, 'completed')):
        conn.execute("INSERT INTO user_game_status (user_id, game_id, status, set_by, asked, ask_pending) "
                     "VALUES (1, ?, ?, 'manual', 0, 0)", (gid, status))
    conn.commit()
    de.merge(keep, [gone])
    rows = conn.execute("SELECT game_id, status FROM user_game_status WHERE game_id IN (?, ?)",
                        (keep, gone)).fetchall()
    assert [tuple(r) for r in rows] == [(keep, 'playing')]


def test_an_import_kept_over_a_rom_file_takes_the_file(vdb):
    keep = vdb.game('Halo 3', rom_path='clz_import/xbox360/Halo 3')
    gone = vdb.game('Halo 3', rom='Halo 3 (USA, Europe).iso')
    de.merge(keep, [gone])
    assert _row(vdb, keep)['rom_path'] == '/roms/p59106/Halo 3 (USA, Europe).iso'


def _linked(vdb, count):
    """An import outside any group, and `count` imports linked as versions."""
    keep = vdb.game('Ico', rom_path='steam_import/ico')
    others = [vdb.game('Ico', rom_path=f'psn_import/ps2/ico{i}') for i in range(count)]
    return keep, others, version_groups.link(others)


def test_merge_takes_over_a_group_of_two(vdb):
    keep, (gone, other), group = _linked(vdb, 2)
    assert de.merge(keep, [gone]) == 1
    assert (vdb.group_of(keep), vdb.group_of(other)) == (group, group)
    assert vdb.orphan_groups() == 0


def test_merge_takes_over_a_larger_group_from_its_preferred_version(vdb):
    keep, (gone, b, c), group = _linked(vdb, 3)
    vdb.conn.execute("UPDATE games SET region = 'USA' WHERE id = ?", (gone,))
    vdb.conn.commit()
    de.merge(keep, [gone])
    assert [vdb.group_of(i) for i in (keep, b, c)] == [group] * 3


def test_merge_does_not_put_a_bonus_disc_in_a_group(vdb):
    keep, (gone, other), _ = _linked(vdb, 2)
    vdb.conn.execute("UPDATE games SET is_bonus_disc = 1 WHERE id = ?", (keep,))
    vdb.conn.commit()
    assert de.merge(keep, [gone]) == 1
    assert (vdb.group_of(keep), vdb.group_of(other)) == (None, None)
    assert vdb.orphan_groups() == 0


@pytest.mark.parametrize('bonus', [0, 1])
def test_merge_of_a_whole_group_leaves_no_group_of_one(vdb, bonus):
    keep, others, _ = _linked(vdb, 2)
    vdb.conn.execute("UPDATE games SET is_bonus_disc = ? WHERE id = ?", (bonus, keep))
    vdb.conn.commit()
    assert de.merge(keep, others) == 2
    assert vdb.group_of(keep) is None
    assert vdb.orphan_groups() == 0


def test_merging_a_bonus_disc_with_its_own_main_game_keeps_it_listed(vdb):
    # PASS-59-796 — the kept disc lost its parent but stayed hidden.
    main = vdb.game('Halo', rom_path='clz_import/xbox/Halo')
    disc = vdb.game('Halo Bonus Disc', rom='Halo Bonus Disc (USA).iso',
                    is_bonus_disc=1, parent_game_id=main)
    second = vdb.game('Halo Extras', rom_path='clz_import/xbox/Halo Extras',
                      is_bonus_disc=1, parent_game_id=main)
    de.merge(disc, [main])
    row = _row(vdb, disc)
    assert (row['is_bonus_disc'], row['parent_game_id'], row['not_bonus_disc']) == (0, None, 1)
    assert _row(vdb, second)['parent_game_id'] == disc


def test_merging_another_entry_into_a_bonus_disc_leaves_it_a_bonus_disc(vdb):
    main = vdb.game('Halo', rom_path='clz_import/xbox/Halo')
    disc = vdb.game('Halo Bonus Disc', is_bonus_disc=1, parent_game_id=main)
    other = vdb.game('Halo Bonus Disc', rom_path='psn_import/ps2/halodisc')
    de.merge(disc, [other])
    row = _row(vdb, disc)
    assert (row['is_bonus_disc'], row['parent_game_id']) == (1, main)


def test_merge_does_not_join_a_group_holding_a_rejected_version(vdb):
    # PASS-59-797 — the merge linked two games marked "not versions".
    keep, (gone, b, c), group = _linked(vdb, 3)
    version_groups.reject([keep, b])
    assert de.merge(keep, [gone]) == 1
    assert [vdb.group_of(i) for i in (keep, b, c)] == [None, group, group]


def test_merge_ignores_a_rejection_of_a_game_it_removes(vdb):
    keep, (a, b, c), group = _linked(vdb, 3)
    version_groups.reject([keep, b])
    assert de.merge(keep, [a, b]) == 2
    assert (vdb.group_of(keep), vdb.group_of(c)) == (group, group)


def test_merge_from_two_groups_takes_the_first(vdb):
    keep, (a, b), group = _linked(vdb, 2)
    c, d = (vdb.game('Ico', rom_path=f'xbox_import/ico{i}') for i in range(2))
    version_groups.link([c, d])
    de.merge(keep, [a, c])
    assert (vdb.group_of(keep), vdb.group_of(b), vdb.group_of(d)) == (group, group, None)
    assert vdb.orphan_groups() == 0


def test_merge_refuses_two_rom_files_and_writes_nothing(vdb):
    a = vdb.game('Crysis 2', rom='Crysis 2 (USA).iso')
    b = vdb.game('Crysis 2', rom='Crysis 2 (Europe).iso', publisher='EA')
    with pytest.raises(de.MergeError) as exc:
        de.merge(a, [b])
    assert exc.value.reason == 'two_files'
    assert _row(vdb, b) is not None and _row(vdb, a)['publisher'] is None


def test_merge_refuses_another_system(vdb):
    a = vdb.game('Fuse', rom_path='clz_import/ps3/FUSE')
    b = vdb.game('Fuse', sid=vdb.sid2, rom_path='psn_import/ps4/NPWR1')
    with pytest.raises(de.MergeError) as exc:
        de.merge(a, [b])
    assert exc.value.reason == 'systems'
    assert _row(vdb, b) is not None


def test_not_duplicates_hides_the_group(vdb):
    a = vdb.game('The Ascent', rom_path='psn_import/ps5/NPWR38673_00')
    b = vdb.game('The Ascent', rom_path='psn_import/ps5/NPWR25382_00')
    assert len(_groups(vdb)) == 1
    de.reject([a, b])
    assert _groups(vdb) == []


def test_migration_strips_signs_but_not_from_a_locked_title(vdb):
    a = vdb.game('HEAVY RAIN™', rom_path='psn_import/ps4/NPWR09525_00', sort_title='HEAVY RAIN™')
    b = vdb.game('Tetris® Effect', rom_path='psn_import/ps4/NPWR16646_00')
    locked = vdb.game('Halo™', rom_path='psn_import/ps4/NPWRX', title_locked=1)
    migration = importlib.import_module('services.migrations.scripts.053_duplicate_entries')
    migration.apply(vdb.conn)
    vdb.conn.commit()
    assert (_row(vdb, a)['title'], _row(vdb, a)['sort_title']) == ('HEAVY RAIN', 'HEAVY RAIN')
    assert _row(vdb, b)['title'] == 'Tetris Effect'
    assert _row(vdb, locked)['title'] == 'Halo™'


def test_editor_merges_through_the_route(vdb, admin_test_client):
    keep = vdb.game('Fuse', rom_path='clz_import/ps3/FUSE')
    gone = vdb.game('Fuse', rom_path='psn_import/ps3/NPWR03772_00')
    client, csrf = admin_test_client()
    resp = client.post('/api/duplicate-entries/merge', json={'keep_id': keep, 'remove_ids': [gone]},
                       headers={'X-CSRF-Token': csrf})
    assert resp.status_code == 200, resp.get_data(as_text=True)[:300]
    assert _row(vdb, gone) is None


@pytest.mark.parametrize('url', ['/api/duplicate-entries/merge', '/api/duplicate-entries/reject'])
def test_viewer_refused(vdb, admin_test_client, url):
    keep = vdb.game('Fuse', rom_path='clz_import/ps3/FUSE')
    gone = vdb.game('Fuse', rom_path='psn_import/ps3/NPWR03772_00')
    client, csrf = admin_test_client(user=VIEWER)
    resp = client.post(url, json={'keep_id': keep, 'remove_ids': [gone], 'game_ids': [keep, gone]},
                       headers={'X-CSRF-Token': csrf})
    assert resp.status_code == 403
    assert _row(vdb, gone) is not None
    assert vdb.conn.execute("SELECT COUNT(*) FROM duplicate_rejections WHERE game_a = ?",
                            (keep,)).fetchone()[0] == 0


def test_page_renders_for_an_editor(admin_test_client):
    client, _csrf = admin_test_client()
    resp = client.get('/tools/duplicate-entries')
    assert resp.status_code == 200
    assert b'id="duplicateEntries"' in resp.data


def _bonus(vdb, game_id, parent):
    vdb.conn.execute("UPDATE games SET is_bonus_disc = 1, parent_game_id = ? WHERE id = ?",
                     (parent, game_id))
    vdb.conn.commit()


def test_a_kept_game_that_is_no_bonus_disc_takes_no_parent(vdb):
    """PASS-59-813"""
    other = vdb.game('Collection', rom='Collection.iso')
    keep = vdb.game('Fuse', rom='Fuse.iso')
    gone = vdb.game('Fuse', rom_path='clz_import/ps3/FUSE')
    _bonus(vdb, gone, other)
    de.merge(keep, [gone])
    assert _row(vdb, keep)['parent_game_id'] is None


def test_a_kept_bonus_disc_takes_the_removed_games_parent(vdb):
    other = vdb.game('Collection', rom='Collection.iso')
    keep = vdb.game('Fuse Disc', rom='Fuse.iso', is_bonus_disc=1)
    gone = vdb.game('Fuse Disc', rom_path='clz_import/ps3/Fuse Disc')
    _bonus(vdb, gone, other)
    de.merge(keep, [gone])
    assert _row(vdb, keep)['parent_game_id'] == other


def test_not_versions_answers_move_to_the_kept_game(vdb):
    """PASS-59-813"""
    other = vdb.game('Fuse 2', rom='Fuse 2.iso')
    both = vdb.game('Fuse 3', rom='Fuse 3.iso')
    keep = vdb.game('Fuse', rom='Fuse.iso')
    gone = vdb.game('Fuse', rom_path='clz_import/ps3/FUSE')
    for a, b in ((other, gone), (both, keep), (both, gone), (keep, gone)):
        vdb.conn.execute("INSERT INTO version_link_rejections VALUES (?, ?, '2026-01-01')",
                         (min(a, b), max(a, b)))
    vdb.conn.commit()
    de.merge(keep, [gone])
    pairs = vdb.conn.execute("SELECT game_a, game_b FROM version_link_rejections "
                             "WHERE ? IN (game_a, game_b) OR ? IN (game_a, game_b) "
                             "ORDER BY 1, 2", (keep, gone)).fetchall()
    assert [tuple(p) for p in pairs] == [(other, keep), (both, keep)]


@pytest.mark.parametrize('parent_first', [True, False])
def test_the_result_does_not_depend_on_which_row_is_older(vdb, parent_first):
    """PASS-59-796: a kept bonus disc merged with its own game and another
    entry of it ends up in that entry's version group in either order."""
    def parent():
        return vdb.game('Fuse', rom_path='clz_import/ps3/Fuse')

    def grouped():
        other = vdb.game('Fuse', rom_path='psn_import/ps3/NPWR1')
        mate = vdb.game('Fuse (Japan)', rom='Fuse (Japan).iso')
        version_groups.link([other, mate])
        return other

    if parent_first:
        main, other = parent(), grouped()
    else:
        other, main = grouped(), parent()
    keep = vdb.game('Fuse', rom='Fuse.iso', is_bonus_disc=1, parent_game_id=main)
    group = vdb.group_of(other)
    de.merge(keep, [main, other])
    assert vdb.group_of(keep) == group


def test_a_kept_main_game_is_not_made_a_bonus_disc_by_its_own_disc(vdb):
    """PASS-59-796"""
    keep = vdb.game('Fuse', rom='Fuse.iso', is_bonus_disc=None)
    disc = vdb.game('Fuse', rom_path='clz_import/ps3/Fuse', is_bonus_disc=1, parent_game_id=keep)
    de.merge(keep, [disc])
    assert not _row(vdb, keep)['is_bonus_disc']


@pytest.mark.parametrize('grouped_first', [True, False])
def test_not_versions_answers_of_every_removed_game_count(vdb, grouped_first):
    """PASS-59-797: whichever row is older, the kept game does not join a group
    holding a game another removed row was not a version of."""
    keep = vdb.game('Fuse', rom='Fuse.iso')
    mate = vdb.game('Fuse (Japan)', rom='Fuse (Japan).iso')

    def grouped():
        other = vdb.game('Fuse', rom_path='psn_import/ps3/NPWR1')
        version_groups.link([other, mate])
        return other

    def answering():
        other = vdb.game('Fuse', rom_path='clz_import/ps3/Fuse')
        version_groups.reject([other, mate])
        return other

    if grouped_first:
        first, second = grouped(), answering()
    else:
        first, second = answering(), grouped()
    de.merge(keep, [first, second])
    assert vdb.group_of(keep) is None


def test_the_kept_games_own_group_beats_a_removed_games_answer(vdb):
    """PASS-59-797"""
    keep = vdb.game('Fuse', rom='Fuse.iso')
    mate = vdb.game('Fuse (Japan)', rom='Fuse (Japan).iso')
    version_groups.link([keep, mate])
    gone = vdb.game('Fuse', rom_path='clz_import/ps3/Fuse')
    version_groups.reject([gone, mate])
    group = vdb.group_of(keep)
    de.merge(keep, [gone])
    assert vdb.group_of(keep) == group
    assert vdb.conn.execute(
        "SELECT COUNT(*) FROM version_link_rejections WHERE ? IN (game_a, game_b)",
        (keep,)).fetchone()[0] == 0


@pytest.mark.parametrize('main_first', [True, False])
def test_an_unlinked_bonus_disc_merged_with_its_game_stays_listed(vdb, main_first):
    """PASS-59-796: no list shows a bonus disc with no parent."""
    def main():
        return vdb.game('Fuse', rom_path='clz_import/ps3/Fuse')

    def disc():
        return vdb.game('Fuse', rom='Fuse.iso', is_bonus_disc=1)

    if main_first:
        gone, keep = main(), disc()
    else:
        keep, gone = disc(), main()
    de.merge(keep, [gone])
    row = _row(vdb, keep)
    assert (row['is_bonus_disc'], row['not_bonus_disc']) == (0, 1)


def test_a_disc_whose_new_parent_is_also_removed_stays_listed(vdb):
    """PASS-59-796"""
    keep = vdb.game('Fuse', rom='Fuse.iso', is_bonus_disc=1)
    main = vdb.game('Fuse', rom_path='clz_import/ps3/Fuse')
    disc = vdb.game('Fuse', rom_path='psn_import/ps3/NPWR1', is_bonus_disc=1, parent_game_id=main)
    de.merge(keep, [disc, main])
    row = _row(vdb, keep)
    assert (row['is_bonus_disc'], row['parent_game_id']) == (0, None)


def _answers(vdb, a, b):
    return vdb.conn.execute(
        "SELECT COUNT(*) FROM version_link_rejections WHERE game_a = ? AND game_b = ?",
        (min(a, b), max(a, b))).fetchone()[0]


def test_linking_games_drops_their_not_versions_answers(vdb):
    """PASS-59-813: link, unlink, link leaves no answer behind."""
    a, b = vdb.game('Fuse', rom='Fuse.iso'), vdb.game('Fuse 2', rom='Fuse 2.iso')
    version_groups.reject([a, b])
    version_groups.link([a, b])
    assert _answers(vdb, a, b) == 0
    version_groups.unlink(a)
    version_groups.link([a, b])
    assert _answers(vdb, a, b) == 0 and vdb.group_of(a) == vdb.group_of(b)


def test_an_old_answer_inside_the_removed_games_group_is_not_copied(vdb):
    """PASS-59-813"""
    keep = vdb.game('Fuse', rom='Fuse.iso')
    mate = vdb.game('Fuse (Japan)', rom='Fuse (Japan).iso')
    gone = vdb.game('Fuse', rom_path='clz_import/ps3/Fuse')
    third = vdb.game('Fuse (Europe)', rom='Fuse (Europe).iso')
    group = version_groups.link([gone, mate, third])
    vdb.conn.execute("INSERT INTO version_link_rejections VALUES (?, ?, '2026-01-01')",
                     (min(gone, mate), max(gone, mate)))
    vdb.conn.commit()
    de.merge(keep, [gone])
    assert vdb.group_of(keep) == group
    assert _answers(vdb, keep, mate) == 0
