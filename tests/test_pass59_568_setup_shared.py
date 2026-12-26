"""PASS-59-568: first-run setup shares the folder browser and its rules.

One folder browser (base.html), one list of step names, one copy of each
sign-up address.
"""

import re

from tests._util import read_source


def _setup_page(monkeypatch, tmp_path):
    import app as app_module
    monkeypatch.setattr(app_module.config, 'BASE_DIR', str(tmp_path))
    monkeypatch.setattr('app.settings_manager.load_settings', lambda: {})
    monkeypatch.setattr('app._accounts_show_setup_done', lambda: False)
    resp = app_module.app.test_client().get('/setup')
    assert resp.status_code == 200
    return resp.get_data(as_text=True)


def test_setup_uses_the_shared_folder_browser():
    setup = read_source('templates/setup.html')
    assert 'renderSetupFolderBrowser' not in setup
    assert 'navigateSetupFolder' not in setup
    assert 'setupBrowseFolder' not in setup
    assert 'openFolderBrowser' in setup
    assert '/api/setup/browse-folders' in setup
    base = read_source('templates/base.html')
    assert 'folderBrowserEndpoint' in base
    assert "tn('{count} file', '{count} files', folder.file_count)" in base


def test_setup_browse_buttons_name_the_setup_route(monkeypatch, tmp_path):
    html = _setup_page(monkeypatch, tmp_path)
    buttons = re.findall(r'data-on-click="openFolderBrowser" data-args=\'([^\']*)\'', html)
    assert len(buttons) == 3
    for args in buttons:
        assert args.endswith('null, null, "/api/setup/browse-folders"]'), args


def test_setup_step_order_is_written_once(monkeypatch, tmp_path):
    setup = read_source('templates/setup.html')
    assert "['welcome', 'admin'" not in setup
    assert 'data-on-click="showTab" data-args=' in setup  # the tab bar only
    assert len(re.findall(r'data-on-click="showTab"', setup)) == 1
    html = _setup_page(monkeypatch, tmp_path)
    steps = re.findall(r'class="setup-tab[^"]*" data-tab="(\w+)"', html)
    assert steps == ['welcome', 'admin', 'library', 'esde', 'apikeys', 'complete']


def test_sign_up_addresses_come_from_one_macro_file(monkeypatch, tmp_path):
    for page in ('templates/setup.html', 'templates/_settings_tabs/scraping.html'):
        src = read_source(page)
        assert 'api_links.html' in src, page
        assert 'screenscraper.fr/forumsujets' not in src, page
        assert 'api-docs.igdb.com' not in src, page
    html = _setup_page(monkeypatch, tmp_path)
    assert 'https://www.screenscraper.fr/forumsujets.php?frub=12' in html
    assert 'https://api-docs.igdb.com/#getting-started' in html


def test_password_checks_count_the_password_as_typed():
    # Neither server route trims a password, so no browser check may.
    for page in ('templates/setup.html', 'templates/settings.html'):
        # data.password.trim(), getElementById('admin_password').value.trim(), across lines too.
        # ScreenScraper's own login is an outside service's key, trimmed like the others.
        source = re.sub(r'[^\n]*screenscraper[^\n]*', '', read_source(page))
        assert not re.search(r"(?i)password[\w'\")\]]*(?:\s*\.\s*value)?\s*\.\s*trim\(\)", source), page
