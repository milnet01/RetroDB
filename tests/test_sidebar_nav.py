"""Pass 53.3 — the slimmed sidebar.

The five trophy/achievement links became one "Achievements" link whose pages
share a tab strip, and the link reopens the tab last used. ROM Reports moved
from its own sidebar link into ROM Tools, as one more tool tab. No two sidebar
links share an icon.
"""

import pytest
from bs4 import BeautifulSoup

import app as app_module

app = app_module.app

# The four trophy pages that render without per-system data. The
# RetroAchievements tab's page needs a system with RA games, so it is pinned
# by test_achievement_system_page_has_the_tabs instead.
TROPHY_PAGES = ['/trophies', '/psn-trophies', '/steam-achievements', '/xbox-achievements']
TOOL_PAGES = ['/tools/archive-scanner', '/tools/chd-converter', '/tools/chd-verify',
              '/tools/duplicate-finder', '/tools/multi-disc-organizer',
              '/tools/screenshot-dedup', '/tools/screenshot-review', '/tools/settings']


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setitem(app.config, 'TESTING', True)
    monkeypatch.setattr('app.get_current_user',
                        lambda: {'id': 1, 'username': 'admin', 'role': 'admin'})
    monkeypatch.setattr('app.get_user_settings', lambda _uid: {})
    monkeypatch.setattr('app.settings_manager.load_settings',
                        lambda: {'setup_completed': True, 'rom_path': '/tmp'})
    c = app.test_client()
    with c.session_transaction() as sess:
        sess['user_id'] = 1
    return c


def _soup(client, path):
    resp = client.get(path)
    assert resp.status_code == 200, f'{path} -> {resp.status_code}'
    return BeautifulSoup(resp.get_data(as_text=True), 'html.parser')


def _sidebar_links(soup):
    return soup.select('nav.sidebar-nav a.nav-item')


def _achievements_link(soup):
    links = [a for a in _sidebar_links(soup)
             if a.select_one('.nav-text').get_text(strip=True) == 'Achievements']
    assert len(links) == 1, 'expected exactly one Achievements sidebar link'
    return links[0]


def test_sidebar_has_no_per_platform_trophy_or_reports_links(client):
    links = _sidebar_links(_soup(client, '/help'))
    assert links, 'no sidebar links found: the selector matches nothing'
    hrefs = {a.get('href') for a in links}
    assert all(hrefs), f'a sidebar link has an empty href: {hrefs}'
    gone = {'/trophies', '/psn-trophies', '/steam-achievements',
            '/xbox-achievements', '/reports'}
    assert not hrefs & gone, f'sidebar still links {sorted(hrefs & gone)}'


def test_sidebar_icons_are_unique(client):
    links = _sidebar_links(_soup(client, '/help'))
    assert links, 'no sidebar links found: the selector matches nothing'
    icons = [a.select_one('.nav-icon').get_text(strip=True) for a in links]
    assert all(icons), 'a sidebar link has an empty icon'
    dupes = sorted({i for i in icons if icons.count(i) > 1})
    assert not dupes, f'icons used twice: {dupes}'


def test_achievements_link_defaults_to_retroachievements(client):
    assert _achievements_link(_soup(client, '/help'))['href'] == '/achievements'


@pytest.mark.parametrize('page', TROPHY_PAGES)
def test_achievements_link_reopens_the_last_tab(client, page):
    client.get(page)
    assert _achievements_link(_soup(client, '/help'))['href'] == page


@pytest.mark.parametrize('page', TROPHY_PAGES)
def test_trophy_page_has_the_tabs_and_highlights_achievements(client, page):
    soup = _soup(client, page)
    tabs = soup.select('nav.achievement-tabs a.tool-tab')
    assert [t.select_one('.tab-label').get_text(strip=True) for t in tabs] == [
        'RetroAchievements', 'RPCS3', 'PSN', 'Steam', 'Xbox']
    active = [t['href'] for t in tabs if t.get('aria-current') == 'page']
    assert active == [page]
    assert _achievements_link(soup).get('aria-current') == 'page'


def test_achievement_system_page_has_the_tabs(client, monkeypatch):
    # Renders the page (with stub data) and reads the tab strip from the HTML,
    # so a comment or dead branch in the template cannot satisfy it.
    stats = {'total_games': 1, 'total_achievements': 10, 'total_points': 100,
             'earned_achievements': 2, 'earned_points': 20}
    system = {'id': 1, 'name': 'Atari 2600', 'folder': 'atari2600', 'game_count': 1,
              'total_achievements': 10, 'total_points': 100, 'earned_achievements': 2,
              'earned_points': 20, 'last_synced': None}

    def fake_query(sql, params=(), one=False):
        if 'FROM systems s' in sql and 'WHERE s.id = ?' in sql:
            return system
        if one:
            return stats
        return []
    monkeypatch.setattr('routes.achievements.query', fake_query)
    monkeypatch.setattr('routes.achievements.get_user_ra_credentials',
                        lambda: ('someone', 'key'))
    soup = _soup(client, '/achievements/system/1')
    tabs = soup.select('nav.achievement-tabs a.tool-tab')
    assert [t.select_one('.tab-label').get_text(strip=True) for t in tabs] == [
        'RetroAchievements', 'RPCS3', 'PSN', 'Steam', 'Xbox']
    assert [t.get('aria-current') for t in tabs].count('page') == 1
    assert tabs[0].get('aria-current') == 'page'


def test_no_retroachievements_games_opens_the_rpcs3_tab(client, monkeypatch):
    monkeypatch.setattr('app.get_current_user',
                        lambda: {'id': 2, 'username': 'viewer', 'role': 'viewer'})
    monkeypatch.setattr('routes.achievements.query', lambda *a, **k: None)
    resp = client.get('/achievements')
    assert resp.status_code == 302
    assert resp.headers['Location'].endswith('/trophies')


def test_no_retroachievements_games_shows_an_admin_the_find_button(client, monkeypatch):
    # PASS-59-232: the button that links games lives on this tab, so a
    # library with none linked must still reach it.
    monkeypatch.setattr('routes.achievements.query', lambda *a, **k: None)
    resp = client.get('/achievements')
    assert resp.status_code == 200
    soup = BeautifulSoup(resp.data, 'html.parser')
    assert soup.find(id='refreshRABtn') is not None
    tab = soup.select_one('.achievement-tabs [aria-current=page]')
    assert tab.get_text(strip=True).endswith('RetroAchievements')


@pytest.mark.parametrize('page', TOOL_PAGES + ['/reports'])
def test_rom_tool_pages_list_rom_reports(client, page):
    soup = _soup(client, page)
    tabs = soup.select('nav.tool-tabs a.tool-tab')
    assert '/reports' in [t['href'] for t in tabs]
    active = [t['href'] for t in tabs if t.get('aria-current') == 'page']
    assert active == [page]


@pytest.mark.parametrize('page', ['/tools/box-regions', '/hltb/review'])
def test_tool_pages_outside_the_tools_blueprint_have_the_tabs(client, page):
    # Both open from a ROM Tools card, so both carry the strip.
    tabs = _soup(client, page).select('nav.tool-tabs a.tool-tab')
    assert '/tools/archive-scanner' in [t['href'] for t in tabs]
    assert [t['href'] for t in tabs if t.get('aria-current') == 'page'] == [page]


def test_hltb_review_tab_shows_only_on_its_own_page(client):
    # Its hub card hides when nothing waits for review; so does its tab.
    tabs = _soup(client, '/tools/chd-verify').select('nav.tool-tabs a.tool-tab')
    hrefs = [t['href'] for t in tabs]
    assert '/tools/box-regions' in hrefs
    assert '/hltb/review' not in hrefs


def test_reports_page_highlights_rom_tools(client):
    links = _sidebar_links(_soup(client, '/reports'))
    active = [a.select_one('.nav-text').get_text(strip=True)
              for a in links if a.get('aria-current') == 'page']
    assert active == ['ROM Tools']


def test_rom_tools_hub_has_a_rom_reports_card(client):
    soup = _soup(client, '/tools/')
    assert soup.select_one('a.tool-card[href="/reports"]') is not None


def test_achievements_redirect_script_runs_under_the_csp(client, monkeypatch):
    # /achievements answers with an inline script that reopens the last
    # system; without the request's nonce the CSP blocks it and the page
    # stays blank on "Redirecting...".
    monkeypatch.setattr('routes.achievements.query', lambda *a, **k: [{'id': 7}])
    resp = client.get('/achievements')
    assert resp.status_code == 200
    csp = resp.headers['Content-Security-Policy']
    nonce = csp.split("'nonce-", 1)[1].split("'", 1)[0]
    script = BeautifulSoup(resp.get_data(as_text=True), 'html.parser').script
    assert script.get('nonce') == nonce
