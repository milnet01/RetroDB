"""PASS-59-845: a play session is recorded even when its error file is gone."""
from services.launcher import local


def test_a_missing_error_file_is_an_empty_tail(tmp_path):
    assert local._take_tail(tmp_path / 'cleared.err') == ''


def test_the_tail_is_read_and_the_file_removed(tmp_path):
    path = tmp_path / 'a.err'
    path.write_bytes(b'x' * 5000 + b'end')
    assert local._take_tail(path).endswith('end')
    assert len(local._take_tail(tmp_path / 'a.err')) == 0 and not path.exists()
