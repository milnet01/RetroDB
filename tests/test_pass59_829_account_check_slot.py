"""PASS-59-829: the two ScreenScraper account checks each hold one of the
account's threads while they ask."""
import pytest
from flask import Flask

from routes import scraper as routes
from scraper import scrape_screenscraper as ss

KEYS = {'screenscraper_username': 'u', 'screenscraper_password': 'p',
        'screenscraper_devid': 'd', 'screenscraper_devpassword': 'dp'}


class Reply:
    status_code = 200
    text = '{"response": {"ssuser": {"maxthreads": "1"}}}'

    def json(self):
        return {'response': {'ssuser': {'maxthreads': '1'}}}


@pytest.mark.parametrize('ask', [
    lambda: routes._check_screenscraper(KEYS, 5),
    lambda: routes._allowance_screenscraper(KEYS),
])
def test_an_account_check_holds_a_slot(monkeypatch, ask):
    held = []

    def get(*_args, **_kwargs):
        held.append(ss._threads_in_use)
        return Reply()
    monkeypatch.setattr(routes.requests, 'get', get)
    before = ss._threads_in_use
    with Flask(__name__).test_request_context():
        ask()
    assert held == [before + 1]
    assert ss._threads_in_use == before
