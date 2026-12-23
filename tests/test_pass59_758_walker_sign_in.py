"""PASS-59-758: the page walker waits to be signed in and stops when it is not."""
import importlib.util

import pytest

from tests._util import REPO_ROOT


def _walker():
    spec = importlib.util.spec_from_file_location('walk_pages', f'{REPO_ROOT}/scripts/walk_pages.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Page:
    """A browser page that leaves the login page only if the sign-in works."""

    def __init__(self, lands_on):
        self.url, self.lands_on = '', lands_on

    def goto(self, url, **_):
        self.url = url

    def evaluate(self, *_):
        return None

    def wait_for_timeout(self, _):
        pass

    def wait_for_url(self, matches, **_):
        if not matches(self.lands_on):
            raise TimeoutError('still here')
        self.url = self.lands_on


def test_a_sign_in_that_lands_on_a_page_passes():
    _walker().sign_in(Page('http://h/dashboard'), 'http://h', 1, 'pw')


def test_a_sign_in_that_stays_on_login_stops_the_walk():
    with pytest.raises(SystemExit, match='sign-in failed'):
        _walker().sign_in(Page('http://h/login'), 'http://h', 1, 'pw')
