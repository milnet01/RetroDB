"""PASS-59-722: a folder the player made its own still shows files the user adds
to theirs later, and no real file is touched."""
from services import player_bios


def _setup(tmp_path):
    user, ours, bios = (tmp_path / n for n in ('user', 'ours', 'bios'))
    cheats = user / 'fbneo' / 'cheats'
    cheats.mkdir(parents=True)
    (cheats / 'old.ini').write_text('old')
    bios.mkdir()
    player_bios.prepare(ours, str(user), [], bios)
    player_bios._own_folder(ours / 'fbneo')
    player_bios._own_folder(ours / 'fbneo' / 'cheats')
    return user, ours, bios


def test_files_added_later_are_linked_on_the_next_launch(tmp_path):
    user, ours, bios = _setup(tmp_path)
    (user / 'fbneo' / 'cheats' / 'new.ini').write_text('new')
    (user / 'fbneo' / 'samples').mkdir()
    player_bios.prepare(ours, str(user), [], bios)
    assert (ours / 'fbneo' / 'cheats' / 'new.ini').read_text() == 'new'
    assert (ours / 'fbneo' / 'samples').is_symlink()


def test_a_real_file_of_the_players_is_kept(tmp_path):
    user, ours, bios = _setup(tmp_path)
    mine = ours / 'fbneo' / 'cheats' / 'mine.ini'
    mine.write_text('players own')
    (user / 'fbneo' / 'cheats' / 'mine.ini').write_text('users')
    player_bios.prepare(ours, str(user), [], bios)
    assert not mine.is_symlink()
    assert mine.read_text() == 'players own'
    assert (user / 'fbneo' / 'cheats' / 'mine.ini').read_text() == 'users'


def test_a_file_the_user_removed_leaves_no_dead_link(tmp_path):
    user, ours, bios = _setup(tmp_path)
    (user / 'fbneo' / 'cheats' / 'old.ini').unlink()
    player_bios.prepare(ours, str(user), [], bios)
    assert not (ours / 'fbneo' / 'cheats' / 'old.ini').is_symlink()


def test_nothing_is_written_through_a_link_into_the_users_folder(tmp_path):
    user, ours, bios = _setup(tmp_path)
    (user / 'dc').mkdir()
    player_bios.prepare(ours, str(user), [], bios)
    before = sorted(p.name for p in (user / 'dc').iterdir())
    player_bios.prepare(ours, str(user), [], bios)
    assert sorted(p.name for p in (user / 'dc').iterdir()) == before == []
