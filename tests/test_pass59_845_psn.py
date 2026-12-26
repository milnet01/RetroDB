"""PASS-59-845: tokens renewed during a PSN refresh are saved. Fakes only."""
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize('stored_elsewhere', [False, True])
def test_a_renewed_token_is_saved_unless_the_sign_in_changed(monkeypatch, stored_elsewhere):
    import app  # noqa: F401 — builds the throwaway schema
    import services.psn_client as trophies
    from services.jobs.psn_refresh import PSNRefreshJob

    store = {'refresh_token': 'first'}
    authenticator = SimpleNamespace(token_response={'refresh_token': 'first'})
    client = SimpleNamespace(me=lambda: None, authenticator=authenticator)
    monkeypatch.setattr(trophies, 'create_psn_client', lambda *a, **k: (client, None))
    monkeypatch.setattr(trophies, 'load_psn_tokens', lambda uid=None: dict(store))
    monkeypatch.setattr(trophies, 'save_psn_tokens',
                        lambda tokens, user_id=None: store.update(tokens))

    def fetch(*_a):
        authenticator.token_response = {'refresh_token': 'renewed'}
        if stored_elsewhere:        # a new NPSSO was saved meanwhile
            store['refresh_token'] = 'another'
        return {}

    job = PSNRefreshJob()
    job._fetch_trophy_titles = fetch
    job.npwr_ids, job._user_id, job._npsso, job.running = [], 1, 'fake', True
    job._run_refresh()
    assert store['refresh_token'] == ('another' if stored_elsewhere else 'renewed')
