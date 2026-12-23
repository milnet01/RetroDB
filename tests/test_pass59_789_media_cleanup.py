# PASS-59-789 — media cleanup defects. Every one must fail safe: when unsure,
# nothing is deleted and no stored reference is cleared.

import os

import pytest

import config
from services import media_cleanup

FOLDERS = ('boxart', 'boxart_3d', 'screenshots', 'fanart', 'game_logos',
           'boxart_back', 'manuals')


@pytest.fixture
def media(tmp_path, monkeypatch):
    static = tmp_path / 'static'
    monkeypatch.setattr(config, 'STATIC_PATH', str(static))
    monkeypatch.setattr(config, 'VIDEO_PATH', str(static / 'videos'), raising=False)
    monkeypatch.setattr(config, 'IMAGE_PATH', str(static / 'images'))
    for sub in FOLDERS:
        (static / 'images' / sub).mkdir(parents=True)
    (static / 'videos').mkdir()
    return static


def _put(path):
    path.write_bytes(b'x')
    return path


def _game(**over):
    row = {f: None for f, _r, _p, _l in media_cleanup._media_layout()}
    row.update({'id': 1, 'title': 'Sonic'}, **over)
    return row


# D-01 — a path value stays inside its own field's folder
@pytest.mark.parametrize('value', ['images/../keep.txt', 'images/fanart/2_f.png',
                                   '/images/../keep.txt'])
def test_delete_stays_in_the_fields_folder(media, value):
    other = _put(media / os.path.normpath(value.lstrip('/')))
    assert media_cleanup.delete_game_images([_game(boxart=value)]) == 0
    assert other.exists()


def test_path_value_in_a_symlinked_folder_is_not_missing(media, tmp_path):
    boxart = media / 'images' / 'boxart'
    boxart.rmdir()
    elsewhere = tmp_path / 'drive'
    elsewhere.mkdir()
    boxart.symlink_to(elsewhere)
    _put(elsewhere / '1_boxart.png')
    game = _game(boxart='images/boxart/1_boxart.png')
    assert media_cleanup.find_missing_media_refs([game]) == ([], [])


# D-02 — a symlinked media file deletes neither its target nor the link
def test_delete_leaves_a_symlinked_file_and_its_target(media):
    boxart = media / 'images' / 'boxart'
    target = _put(boxart / 'original.png')
    variant = _put(boxart / 'original-sm.png')
    link = boxart / '1_boxart.png'
    link.symlink_to(target)
    assert media_cleanup.delete_game_images([_game(boxart='1_boxart.png')]) == 0
    assert target.exists() and variant.exists() and link.is_symlink()


# D-03 — a single-value field is one name, commas and all
def test_shared_single_value_with_a_comma_is_kept(media, monkeypatch):
    shared = _put(media / 'images' / 'boxart' / 'a,b.png')
    monkeypatch.setattr('services.database.query',
                        lambda *a, **k: [_game(id=2, boxart='a,b.png')])
    media_cleanup.delete_unshared_media(_game(boxart='a,b.png'), box_faces=False)
    assert shared.exists()


# D-04 — folders and file-manager leftovers are not media
@pytest.mark.parametrize('leftover', ['Thumbs.db', 'desktop.ini', 'sub/'])
def test_a_folder_holding_only_leftovers_is_not_healthy(tmp_path, leftover):
    if leftover.endswith('/'):
        (tmp_path / leftover).mkdir()
    else:
        _put(tmp_path / leftover)
    assert not media_cleanup.media_dir_is_healthy(str(tmp_path))


# D-05 — the small copies of a kept original are kept
def test_sweep_keeps_the_variants_of_a_shared_original(media):
    boxart = media / 'images' / 'boxart'
    for name in ('5_boxart.png', '5_boxart-sm.png', '5_boxart-md.png', '6_boxart-sm.png'):
        _put(boxart / name)
    orphans, _ = media_cleanup.find_orphaned_media([_game(id=9, boxart='5_boxart.png')])
    assert [o['filename'] for o in orphans] == ['6_boxart-sm.png']


# D-06 — space is counted only for files really deleted
def test_failed_delete_frees_nothing(media, monkeypatch):
    path = _put(media / 'images' / 'boxart' / '6_boxart.png')

    def refuse(_path):
        raise PermissionError('no')

    monkeypatch.setattr(os, 'remove', refuse)
    assert media_cleanup.clean_orphaned_files([{'path': str(path)}]) == (0, 1, 0)


# D-09 — the scan's start time can be taken before the rows are read
def test_file_written_after_the_rows_were_read_is_spared(media):
    before_read = 1000.0
    path = _put(media / 'images' / 'boxart' / '7_boxart.png')
    orphans, _ = media_cleanup.find_orphaned_media([], scan_started_at=before_read)
    assert media_cleanup.clean_orphaned_files(orphans)[0] == 0
    assert path.exists()


def test_the_route_times_the_scan_from_before_its_queries(monkeypatch):
    from routes import maintenance
    calls = []
    monkeypatch.setattr(maintenance.time, 'time', lambda: calls.append('time') or 5.0)
    monkeypatch.setattr(maintenance, 'query', lambda *a, **k: calls.append('query') or [])
    monkeypatch.setattr(maintenance, 'find_orphaned_media',
                        lambda g, w, scan_started_at: calls.append(scan_started_at))
    maintenance._scan_orphaned_media()
    assert calls == ['time', 'query', 'query', 5.0]


# D-11 — a folder that cannot be read says nothing about its files
@pytest.mark.skipif(not hasattr(os, 'geteuid') or os.geteuid() == 0,
                    reason='needs a folder the user cannot read')
def test_refs_into_an_unreadable_folder_are_guarded(media):
    boxart = media / 'images' / 'boxart'
    _put(boxart / '2_boxart.png')
    sub = boxart / 'sub'
    sub.mkdir()
    _put(sub / '1_boxart.png')
    sub.chmod(0)
    try:
        affected, guarded = media_cleanup.find_missing_media_refs(
            [_game(boxart='sub/1_boxart.png')])
    finally:
        sub.chmod(0o755)
    assert affected == []
    assert guarded == [{'field': 'boxart', 'count': 1}]


@pytest.mark.skipif(not hasattr(os, 'geteuid') or os.geteuid() == 0,
                    reason='needs a folder the user cannot list')
def test_a_file_in_an_unlistable_folder_is_found(media):
    sub = media / 'images' / 'boxart' / 'sub'
    sub.mkdir()
    _put(sub / '1_boxart.png')
    sub.chmod(0o111)
    try:
        answer = media_cleanup.find_missing_media_refs(
            [_game(boxart='sub/1_boxart.png')])
    finally:
        sub.chmod(0o755)
    assert answer == ([], [])


# D-12 — the games may be read only once
def test_sweep_accepts_a_one_shot_iterable(media):
    _put(media / 'images' / 'boxart' / '5_boxart.png')
    games = iter([_game(id=9, boxart='5_boxart.png')])
    assert media_cleanup.find_orphaned_media(games) == ([], 0)


def test_a_single_value_with_a_space_after_the_comma_deletes_only_itself(media, monkeypatch):
    boxart = media / 'images' / 'boxart'
    own = _put(boxart / 'a, b.png')
    others = _put(boxart / 'a,b.png')
    monkeypatch.setattr('services.database.query', lambda *a, **k: [])
    assert media_cleanup.delete_unshared_media(_game(boxart='a, b.png'), box_faces=False) == 1
    assert others.exists() and not own.exists()


# PASS-59-819 — a file a referenced link points at is in use
@pytest.mark.parametrize('folder', ['boxart', 'fanart'])
def test_sweep_keeps_the_target_of_a_referenced_link(media, folder):
    images = media / 'images'
    target = _put(images / folder / 'original.png')
    (images / 'boxart' / 'linked.png').symlink_to(target)
    orphans, _ = media_cleanup.find_orphaned_media([_game(id=9, boxart='linked.png')])
    assert orphans == []


def test_sweep_takes_the_target_of_a_link_nothing_names(media):
    boxart = media / 'images' / 'boxart'
    (boxart / 'linked.png').symlink_to(_put(boxart / 'original.png'))
    orphans, _ = media_cleanup.find_orphaned_media([])
    assert [o['filename'] for o in orphans] == ['original.png']


@pytest.mark.parametrize('delete', ['delete_game_images', 'delete_unshared_media'])
def test_deleting_a_game_keeps_a_file_another_games_link_points_at(media, monkeypatch, delete):
    boxart = media / 'images' / 'boxart'
    target = _put(boxart / 'original.png')
    (boxart / 'linked.png').symlink_to(target)
    monkeypatch.setattr('services.database.query',
                        lambda sql, *a, **k: [_game(id=2, boxart='linked.png')]
                        if 'FROM games' in sql else [])
    row = _game(boxart='original.png')
    if delete == 'delete_game_images':
        assert media_cleanup.delete_game_images([row]) == 0
    else:
        assert media_cleanup.delete_unshared_media(row, box_faces=False) == 0
    assert target.exists()


def test_deleting_keeps_the_file_when_the_links_cannot_be_checked(media, monkeypatch):
    boxart = media / 'images' / 'boxart'
    target = _put(boxart / 'original.png')
    (boxart / 'linked.png').symlink_to(target)

    def broken(*a, **k):
        raise RuntimeError('no database')

    monkeypatch.setattr('services.database.query', broken)
    assert media_cleanup.delete_game_images([_game(boxart='original.png')]) == 0
    assert target.exists()


def test_a_link_nothing_names_does_not_keep_a_file(media, monkeypatch):
    boxart = media / 'images' / 'boxart'
    target = _put(boxart / 'original.png')
    (boxart / 'linked.png').symlink_to(target)
    monkeypatch.setattr('services.database.query', lambda *a, **k: [])
    assert media_cleanup.delete_game_images([_game(boxart='original.png')]) == 1
