"""PASS-59-750: the PSN sync routes follow the viewer rule, and a title PSN
lists no console for is skipped, not failed."""
import logging
from types import SimpleNamespace

import pytest

from tests.test_pass59_batch30_trophies import refresh  # noqa: F401 — fixture
from tests.test_pass59_psn_counts import NPWR, _title
from tests.test_pass59_psn_counts import db as psn_db  # noqa: F401 — fixture

SYNC_ROUTES = [
    '/api/psn/sync',
    f'/api/psn/sync/{NPWR}',
    '/api/psn/bulk-refresh/start',
    '/api/psn/bulk-refresh/pause',
    '/api/psn/bulk-refresh/resume',
    '/api/psn/bulk-refresh/cancel',
]


@pytest.mark.parametrize('role', ['viewer', 'player'])
@pytest.mark.parametrize('url', SYNC_ROUTES)
def test_a_user_who_cannot_edit_cannot_sync(admin_test_client, monkeypatch, role, url):
    import routes.trophies
    monkeypatch.setattr(routes.trophies, 'get_psn_client', lambda: (None, 'reached the route'))
    client, csrf = admin_test_client(
        user={'id': 1, 'username': f'{role}-stub', 'role': role})
    resp = client.post(url, json={'npwr_ids': [NPWR]}, headers={'X-CSRF-Token': csrf})
    assert resp.status_code == 403, resp.get_data(as_text=True)[:200]


def test_refresh_of_a_title_with_no_console_does_not_say_try_again(
        psn_db, admin_test_client, monkeypatch):  # noqa: F811
    import routes.trophies
    me = SimpleNamespace(trophy_titles=lambda: iter([_title()]))
    monkeypatch.setattr(routes.trophies, 'get_psn_client',
                        lambda: (SimpleNamespace(me=lambda: me), None))
    client, csrf = admin_test_client()
    resp = client.post(f'/api/psn/sync/{NPWR}', headers={'X-CSRF-Token': csrf})
    assert resp.status_code == 422, resp.get_json()
    assert 'no console' in resp.get_json()['error']
    assert 'again' not in resp.get_json()['error']


def test_bulk_refresh_counts_a_title_with_no_console_as_skipped(
        refresh, psn_db, caplog):  # noqa: F811
    with caplog.at_level(logging.INFO):
        job = refresh.run(lambda _job: iter([_title()]))
    assert (job.skipped_count, job.failed_count, job.success_count) == (1, 0, 0)
    assert not [r for r in caplog.records
                if r.levelno >= logging.WARNING and NPWR in r.getMessage()]
