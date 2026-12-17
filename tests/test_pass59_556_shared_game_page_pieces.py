"""PASS-59-556: the achievement and trophy pages draw their shared parts from
one place: the key details, the playtime box, the letter bar, the filter and
sync script, and the PSN platform colours."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _src(rel):
    return (ROOT / rel).read_text(encoding='utf-8')


def _render(macro_file, call):
    import app as app_module
    env = app_module.app.jinja_env
    source = '{% from "' + macro_file + '" import ' + call.split('(')[0] + ' with context %}{{ ' + call + ' }}'
    with app_module.app.test_request_context('/'):
        return env.from_string(source).render()


def test_key_details_lists_publisher_and_developer_through_company_names():
    html = _render('_macros/game_page.html',
                   "key_details({'publisher': 'Acme Games', 'developer': 'Acme Games', 'genre': 'RPG', 'franchise': 'Acme'}, true, 'Series')")
    assert html.count('kd-item') == 4
    assert 'Series' in html and 'RPG' in html


def test_key_details_is_empty_without_any_field():
    assert 'key-details' not in _render('_macros/game_page.html', "key_details({'title': 'x'})")
    assert 'key-details' not in _render('_macros/game_page.html', "key_details(none)")


def test_letter_jump_bar_has_all_hash_and_every_letter():
    html = _render('_macros/letter_jump.html', "letter_jump_bar('Back to the top')")
    assert html.count('class="alphabet-btn') == 1 + 1 + 26  # All, #, A-Z
    assert 'data-letter="Z"' in html and 'data-letter="#"' in html
    assert 'role="navigation"' not in html
    labelled = _render('_macros/letter_jump.html', "letter_jump_bar('Back to the top', 'Jump')")
    assert 'role="navigation"' in labelled and 'aria-label="Jump"' in labelled


def test_list_pages_use_the_one_filter_and_sync_script():
    for page in ('steam_achievements', 'xbox_achievements', 'achievements_system'):
        html = _src(f'templates/{page}.html')
        assert 'js/achievement-list.js' in html, page
        assert 'function filterGames' not in html, page
    for page in ('steam_achievements', 'xbox_achievements'):
        html = _src(f'templates/{page}.html')
        assert 'function syncAll' not in html and 'pollSyncStatus' not in html, page
        assert 'data-api-prefix="/api/' in html, page


def test_game_pages_use_the_shared_playtime_box():
    for page in ('achievement_game', 'steam_achievement_game', 'xbox_achievement_game'):
        html = _src(f'templates/{page}.html')
        assert 'hltb_panel(' in html, page
        assert 'HLTBManager.bindPanel(' in html, page
        assert 'HltbCtx' not in html, page
    assert 'bindPanel(prefix, gameId, systemFolder)' in _src('static/js/game-modals.js')


def test_psn_pages_take_platform_colours_from_badges_css():
    for page in ('psn_trophies', 'psn_trophy_detail'):
        assert '.platform-ps3' not in _src(f'templates/{page}.html'), page
    assert '.platform-ps3' in _src('static/css/components/badges.css')


def test_psn_detail_page_has_no_dead_flat_trophy_branches():
    html = _src('templates/psn_trophy_detail.html')
    assert '{% elif unlocked_trophies %}' not in html
    assert '{% elif locked_trophies %}' not in html


def test_viewer_sees_no_refresh_hint_on_steam_and_xbox_empty_pages():
    for page in ('steam_achievement_game', 'xbox_achievement_game'):
        html = _src(f'templates/{page}.html')
        hint = html.index('Click <strong>Refresh</strong>')
        assert "{% if has_permission('edit') %}" in html[hint - 120:hint], page
