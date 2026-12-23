"""PASS-59-609: the one way a finished folder replaces an old one."""

import os

import pytest

from services import folder_swap


def _folder(path, name):
    path.mkdir()
    (path / name).write_text(name)
    return path


def test_the_new_folder_replaces_the_old_and_nothing_is_left(tmp_path):
    _folder(tmp_path / 'app', 'old')
    folder_swap.swap_into_place(_folder(tmp_path / 'new', 'new'), tmp_path / 'app')
    assert [p.name for p in tmp_path.iterdir()] == ['app']
    assert [p.name for p in (tmp_path / 'app').iterdir()] == ['new']


def test_a_first_install_needs_no_old_folder(tmp_path):
    folder_swap.swap_into_place(_folder(tmp_path / 'new', 'new'), tmp_path / 'app')
    assert (tmp_path / 'app' / 'new').exists()


def test_an_old_folder_that_will_not_move_stays_and_nothing_is_left(tmp_path, monkeypatch):
    _folder(tmp_path / 'app', 'old')
    staging = _folder(tmp_path / 'new', 'new')

    def replace(src, dst):
        raise OSError('in use')

    monkeypatch.setattr(os, 'replace', replace)
    with pytest.raises(OSError, match='in use'):
        folder_swap.swap_into_place(staging, tmp_path / 'app')
    assert (tmp_path / 'app' / 'old').exists()
    assert sorted(p.name for p in tmp_path.iterdir()) == ['app', 'new']


def test_a_failed_move_puts_the_old_folder_back(tmp_path, monkeypatch):
    _folder(tmp_path / 'app', 'old')
    staging = _folder(tmp_path / 'new', 'new')
    real_replace = os.replace

    def replace(src, dst):
        if str(src) == str(staging):
            raise OSError('disk full')
        return real_replace(src, dst)

    monkeypatch.setattr(os, 'replace', replace)
    with pytest.raises(OSError, match='disk full'):
        folder_swap.swap_into_place(staging, tmp_path / 'app')
    assert (tmp_path / 'app' / 'old').exists()
    assert sorted(p.name for p in tmp_path.iterdir()) == ['app', 'new']
