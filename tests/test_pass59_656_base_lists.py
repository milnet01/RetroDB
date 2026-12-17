"""PASS-59-656: the base and login pages keep each list once.

The age-rating options, the achievement platforms, the default region list, the
login avatar address and the non-JSON reply handling each have one home.
"""
import re

import jinja2

from services.game_utils import RATING_VALUES
from tests._util import REPO_ROOT, read_source


def _env():
    env = jinja2.Environment(loader=jinja2.FileSystemLoader(f'{REPO_ROOT}/templates'))
    env.globals['_'] = lambda s, **k: s
    env.globals['rating_values'] = RATING_VALUES
    return env


def _options(system, selected=None):
    tpl = _env().from_string(
        "{% from '_macros/rating_options.html' import rating_options %}"
        "{{ rating_options(system, selected) }}")
    return tpl.render(system=system, selected=selected)


def test_every_rating_system_offers_exactly_its_rating_values():
    for system, values in RATING_VALUES.items():
        assert re.findall(r'value="([^"]*)"', _options(system)) == values, system


def test_the_fpb_pg_option_reads_the_same_in_every_editor():
    assert '>PG - Parental Guidance</option>' in _options('fpb', 'PG')
    assert 'value="PG" selected' in _options('fpb', 'PG')
    assert '>USK 12</option>' in _options('usk')


def test_no_template_types_its_own_rating_options():
    for page in ('base', '_modals/edit_modal', '_bulk_edit_modal'):
        src = read_source(f'templates/{page}.html')
        assert '<option value="PEGI' not in src, page
        assert 'MA15+' not in src, page


def test_the_achievement_tabs_and_sidebar_read_one_list():
    import app
    tabs = app.ACHIEVEMENT_TABS
    endpoints = {rule.endpoint for rule in app.app.url_map.iter_rules()}
    for _key, link, page, _icon, _label in tabs:
        assert link in endpoints and page in endpoints
    assert app._ACHIEVEMENT_TAB_ENDPOINTS == {tab[2] for tab in tabs}
    assert set(app.app.jinja_env.globals['achievement_blueprints']) == {
        'achievements', 'trophies', 'steam_achievements', 'xbox_achievements'}
    assert "'steam_achievements'" not in read_source('templates/base.html')
    assert 'RetroAchievements' not in read_source('templates/_macros/nav_tabs.html').split('#}')[1]


def test_templates_read_the_default_regions_from_one_constant():
    import app
    import settings_manager
    assert app.app.jinja_env.globals['default_region_options'] is settings_manager.DEFAULT_REGION_OPTIONS
    for page in ('base', '_modals/edit_modal', '_settings_tabs/library'):
        assert "['USA', 'Europe'" not in read_source(f'templates/{page}.html'), page


def test_login_draws_the_avatar_from_get_avatar_url():
    src = read_source('templates/login.html')
    assert 'get_avatar_url(user, user)' in src
    assert '/static/images/avatars/' not in src


def test_three_pages_share_one_non_json_reply_helper():
    assert 'function readJsonReply' in read_source('static/js/utils.js')
    for page in ('login', 'force_change_password', 'setup'):
        src = read_source(f'templates/{page}.html')
        assert '.then(readJsonReply)' in src, page
        assert 'answered with an error' not in src, page
