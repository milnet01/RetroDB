"""PASS-59-567: the Settings page writes each repeated rule once."""

import re

from flask import g, render_template

import build_js
from tests._util import read_source


def test_two_parts_of_the_page_script_are_their_own_files():
    page = read_source('templates/settings.html')
    for name in ('settings-accounts.js', 'settings-maintenance.js'):
        assert f"asset_url('js/{name}')" in page, name
        assert name in build_js.EXCLUDED, name
        # A file in static/js has no Jinja: strings are t('...'), values data attributes.
        assert '{{' not in read_source(f'static/js/{name}'), name
    for moved in ('function psnSaveAndTest', 'function xboxSaveKey', 'function saveAvatarChoice',
                  'function previewOrphanedMedia', 'function optimizeDatabase'):
        assert moved not in page, moved


def test_buttons_are_restored_by_the_shared_helper():
    assert 'function setButtonBusy' in read_source('static/js/utils.js')
    # The page scripts call it by bare name, so the bundle must export it:
    # without this line the minifier drops it and every busy button throws.
    assert 'window.setButtonBusy = setButtonBusy;' in read_source('static/js/utils.js')
    assert 'setButtonBusy' in read_source('static/js/core.bundle.js')
    for src in ('templates/settings.html', 'static/js/settings-maintenance.js'):
        assert '<span class="btn-icon">⏳</span>' not in read_source(src), src
        assert 'originalText' not in read_source(src), src


def test_rate_limit_thresholds_are_written_once():
    page = read_source('templates/settings.html')
    assert "'text-success' :" not in page
    assert page.count('TGDB_GREEN_ABOVE = 500') == 1
    assert page.count('USAGE_GREEN_ABOVE = 0.5') == 1


def test_maintenance_result_boxes_use_one_helper():
    js = read_source('static/js/settings-maintenance.js')
    assert js.count('<div class="alert alert-') == 1  # inside resultBoxHtml


def test_role_icon_is_one_rule_with_player_as_viewer():
    from services.auth import role_icon
    assert [role_icon(r) for r in ('admin', 'editor', 'viewer', 'player', None)] == \
        ['👑', '✏️', '👤', '👤', '👤']
    import app
    assert app.app.jinja_env.globals['role_icon'] is role_icon
    for page in ('base', 'login', 'settings', '_settings_tabs/account'):
        assert '👑' not in read_source(f'templates/{page}.html'), page


def test_admin_checks_in_settings_tabs_use_the_permission():
    for tab in ('system', 'scraping', 'account', '_tab_bar'):
        # Role badges (a colour per role) are not permission checks.
        checks = re.sub(r'class="badge[^\n]*', '', read_source(f'templates/_settings_tabs/{tab}.html'))
        assert not re.search(r"role\s*==\s*['\"]admin['\"]", checks), tab


def test_scraper_defaults_come_from_the_scraper_module():
    from scraper.scraper_manager import (DEFAULT_MATCH_CRITERIA, MATCH_PRESET_SCORES,
                                         MIN_MATCH_SCORE, get_match_settings)
    assert MATCH_PRESET_SCORES['normal'] == MIN_MATCH_SCORE
    assert DEFAULT_MATCH_CRITERIA == {'title_quality': 'close', 'platform_required': True}
    page = read_source('templates/settings.html')
    assert 'scraper_defaults.match_presets' in page
    assert 'scraper_defaults.match_criteria' in page
    assert "title_quality: 'close'" not in page
    assert get_match_settings()['title_quality'] in ('exact', 'close', 'partial', 'any')


def test_logging_card_has_one_section_per_server_category():
    import settings_manager
    from app import app
    with app.test_request_context('/'):
        g.user = {'id': 1, 'role': 'admin'}
        html = render_template(
            '_settings_tabs/system.html',
            settings=settings_manager.DEFAULT_SETTINGS,
            log_categories=tuple(settings_manager.DEFAULT_SETTINGS['logging']),
            log_levels=settings_manager.LOG_LEVELS)
    ids = re.findall(r'<input type="checkbox" name="log_(\w+)" id="log_', html)
    expected = [f'{c}_{lv}' for c in settings_manager.DEFAULT_SETTINGS['logging']
                for lv in settings_manager.LOG_LEVELS]
    assert ids == expected
    assert 'data-log-category="rom_tools" data-log-level="warning"' in html
