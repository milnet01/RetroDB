"""PASS-59-655: the dashboard, analytics, settings and game pages keep each
repeated block in one place: score bands, the box-art cell, the scraper status
rows, the scroll-highlight nav, the chart options and the section headings."""
import pathlib
import re

import pytest

from tests.test_pass59_205_esde_merge import library  # noqa: F401  (fixture)

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _read(name):
    return (ROOT / 'templates' / name).read_text(encoding='utf-8')


def _render(client, source, **context):
    env = client.application.jinja_env
    with client.application.test_request_context():
        return env.from_string(source).render(**context).strip()


@pytest.fixture
def client(admin_test_client):
    return admin_test_client()[0]


IMPORT = '{% from "_macros/score_bands.html" import rating_class, health_band, health_color, health_label %}'


@pytest.mark.parametrize('score, expected', [
    (100, 'score-good'), (75, 'score-good'), (74.9, 'score-mixed'),
    (50, 'score-mixed'), (49.9, 'score-bad'), (0, 'score-bad'), (None, 'score-bad'),
])
def test_rating_bands(client, score, expected):
    assert _render(client, IMPORT + '{{ rating_class(s) }}', s=score) == expected


@pytest.mark.parametrize('score, band, color, label', [
    (80, 'good', 'var(--neon-green)', 'Excellent'),
    (79.9, 'okay', 'var(--neon-cyan)', 'Good'),
    (60, 'okay', 'var(--neon-cyan)', 'Good'),
    (40, 'warn', 'var(--neon-orange)', 'Fair'),
    (39.9, 'bad', 'var(--neon-red)', 'Needs Work'),
])
def test_health_bands_agree_on_band_colour_and_word(client, score, band, color, label):
    out = _render(client, IMPORT + '{{ health_band(s) }}|{{ health_color(s) }}|{{ health_label(s) }}', s=score)
    assert out == f'{band}|{color}|{label}'


def test_no_page_writes_a_score_band_by_hand():
    for name in ('dashboard.html', 'analytics.html', 'game_detail.html'):
        html = _read(name)
        assert 'score-good{% elif' not in html, name
        assert not re.search(r'health_score >= \d', html), name
        assert not re.search(r'field\.pct >= \d', html), name


def test_boxart_cell_picks_3d_only_when_chosen_and_present(client):
    src = '{% from "_macros/boxart_cell.html" import boxart_cell %}{{ boxart_cell(game, settings) }}'
    both = {'title': 'A', 'boxart': 'a.png', 'boxart_3d': 'a3.png'}
    three_d = _render(client, src, game=both, settings={'preferred_boxart': '3d'})
    assert 'images/boxart_3d/a3.png' in three_d and 'boxart-3d' in three_d
    flat = _render(client, src, game=both, settings={})
    assert 'images/boxart/a.png' in flat and 'boxart-3d' not in flat
    no_3d = _render(client, src, game={'title': 'A', 'boxart': 'a.png', 'boxart_3d': None},
                    settings={'preferred_boxart': '3d'})
    assert 'images/boxart/a.png' in no_3d
    none = _render(client, src, game={'title': 'A', 'boxart': None, 'boxart_3d': None}, settings={})
    assert '<img' not in none and 'game-row-boxart-placeholder' in none


def test_scraper_row_states(client):
    src = ('{% from "_macros/scraper_status.html" import scraper_status_row %}'
           "{{ scraper_status_row('rawg', 'RAWG.io API', api_status) }}")
    row = lambda status, disabled: _render(  # noqa: E731
        client, src, api_status={'rawg': status, '_disabled': {'rawg': disabled}})
    assert 'data-scraper="rawg"' in row(True, False) and 'id="status-rawg"' in row(True, False)
    assert 'Checking...' in row(True, False)
    assert 'Disabled' in row(False, True)
    assert 'Not Configured' in row(False, False)


def test_dashboard_has_one_row_per_scraper_and_no_second_list():
    html = _read('dashboard.html')
    assert html.count('scraper_status_row(') == 5
    assert "['tgdb', 'igdb', 'rawg', 'mobygames', 'screenscraper']" not in html
    assert html.count('boxart_cell(') == 4
    assert 'preferred_boxart' not in html


def test_one_scroll_highlight_script():
    for name, selector in (('dashboard.html', '.dashboard-nav-link'),
                           ('analytics.html', '.analytics-nav-link')):
        html = _read(name)
        assert f"initNavScrollSpy('{selector}'" in html, name
        assert 'function updateActiveLink' not in html, name
        assert 'function updateActiveNav' not in html, name
    # settings.html has no .settings-nav-link markup, so no spy (PASS-59-566).
    assert 'initNavScrollSpy' not in _read('settings.html')
    js = (ROOT / 'static/js/utils.js').read_text(encoding='utf-8')
    assert js.count('function initNavScrollSpy(') == 1
    assert 'window.initNavScrollSpy = initNavScrollSpy;' in js


def test_analytics_charts_share_their_options():
    html = _read('analytics.html')
    assert html.count('function barOptions(') == 1
    assert html.count('function pieOptions(') == 1
    assert 'maintainAspectRatio: false' in html
    # Only the helper spells it out.
    assert html.count('maintainAspectRatio: false') == 1
    assert html.count('withAlpha(theme.border, 0.3)') == 1


def test_analytics_section_headings_have_one_rule():
    html = _read('analytics.html')
    # The grouped rule ends at the score list; one more rule makes that list's headings plain.
    assert len(re.findall(r'^\.(?:score|age|devpub|gameplay|playtime|metadata|dq|leaderboard)[\w-]* h4 \{', html, re.M)) == 2
    grouped = html.split('.score-chart-section h4,', 1)[1].split('{', 1)[0]
    for section in ('devpub-chart', 'devpub-franchise', 'metadata-radar', 'metadata-bars'):
        assert f'.{section}-section h4' in grouped, section
    # A selector list that styles a heading styles only headings.
    style = html.split('<style', 1)[1].split('</style>', 1)[0]
    for selectors in re.findall(r'([^{}]+)\{', style):
        names = [s.strip() for s in selectors.split(',') if s.strip() and not s.strip().startswith('/*')]
        if any(n.endswith(' h4') for n in names):
            assert all(n.endswith(' h4') for n in names), names


def test_dashboard_and_analytics_render_with_the_shared_script(library, client):  # noqa: F811
    library.add_game()
    dash = client.get('/dashboard')
    assert dash.status_code == 200
    html = dash.get_data(as_text=True)
    assert "initNavScrollSpy('.dashboard-nav-link'" in html
    assert html.count('data-scraper="') == 5
    page = client.get('/analytics')
    assert page.status_code == 200
    assert "initNavScrollSpy('.analytics-nav-link'" in page.get_data(as_text=True)


def test_settings_renders_without_the_dead_nav_highlighter(admin_test_client, setup_complete):
    import copy
    import settings_manager
    settings = copy.deepcopy(settings_manager.DEFAULT_SETTINGS)
    settings['setup_completed'] = True
    client, _csrf = admin_test_client(settings=settings)
    page = client.get('/settings')
    assert page.status_code == 200
    # No markup has a .settings-nav-link; the sub-navigation highlight is the
    # IntersectionObserver in the page script (PASS-59-566).
    assert 'settings-nav-link' not in page.get_data(as_text=True)
