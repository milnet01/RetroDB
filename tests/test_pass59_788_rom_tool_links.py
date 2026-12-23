"""PASS-59-788: links to an editor-only tool page show only to those who may
open it.
"""
import pytest

VIEWER = {'id': 2, 'username': 'vd-viewer', 'role': 'viewer'}
EDITOR = {'id': 3, 'username': 'vd-editor', 'role': 'editor'}


@pytest.mark.parametrize('page,link', [
    ('/dashboard', 'a.quick-fix[href="/tools/duplicate-finder"]'),
    ('/tools/settings', '.info-banner a[href="/tools/archive-scanner"]'),
])
def test_the_link_is_for_editors_only(admin_test_client, monkeypatch, page, link):
    from bs4 import BeautifulSoup

    import app as app_module
    # The dashboard shows its quick fixes only for a library with games.
    stats = app_module.get_stats
    monkeypatch.setattr(app_module, 'get_stats', lambda: {**stats(), 'total_games': 1})
    seen = {}
    for user in (VIEWER, EDITOR):
        client, _csrf = admin_test_client(user=user)
        html = client.get(page).get_data(as_text=True)
        links = BeautifulSoup(html, 'html.parser').select(link)
        seen[user['role']] = bool(links)
    assert seen == {'viewer': False, 'editor': True}
