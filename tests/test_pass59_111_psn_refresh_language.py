"""PASS-59-111: the PSN refresh speaks the reader's language."""
import pytest
from flask_babel import force_locale, gettext

from services.jobs.psn_refresh import PSNRefreshJob


def _run(monkeypatch, client_result):
    """A finished job whose sign-in gave `client_result`."""
    from services import psn_client
    from services.jobs import psn_refresh as mod
    monkeypatch.setattr(psn_client, 'create_psn_client', lambda *_a, **_k: client_result)
    monkeypatch.setattr(mod, 'persist_job_start', lambda *_a, **_k: 1)
    monkeypatch.setattr(mod, 'persist_job_complete', lambda *_a, **_k: None)
    job = PSNRefreshJob()
    job.npwr_ids, job._npsso, job._user_id, job.running = ['NPWR1'], 'x', 1, True
    job._run_refresh()
    return job


@pytest.fixture
def app():
    from app import app
    return app


class _Client:
    def me(self):
        return self

    def trophy_titles(self):
        return []


@pytest.mark.parametrize('client_result, message', [
    ((None, 'PSN authentication failed. Your NPSSO may have expired.'),
     'PSN authentication failed. Your NPSSO may have expired.'),
    ((_Client(), None), 'No PSN Trophies Found'),
])
def test_a_failed_refresh_says_why_in_german(app, monkeypatch, client_result, message):
    job = _run(monkeypatch, client_result)
    with app.test_request_context(), force_locale('de'):
        said = job.get_status()['error']
        assert said == gettext(message) != message


def test_the_phase_is_translated_and_a_game_title_is_not(app):
    job = PSNRefreshJob()
    with app.test_request_context(), force_locale('de'):
        job.current_game_title, job.titles_fetched = 'Fetching game list from PSN...', 25
        said = job.get_status()['current_game']
        assert said == gettext('Fetching game list from PSN...') + ' (25)'
        assert not said.startswith('Fetching')
        job.current_game_title = 'Settings'  # a game may be called what a button is
        assert job.get_status()['current_game'] == 'Settings'
