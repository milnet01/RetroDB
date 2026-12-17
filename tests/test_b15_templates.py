"""Batch 15 template fixes: permission gates, dates, emoji, labels, theme colours."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
T = ROOT / 'templates'


def _t(name):
    return (T / name).read_text(encoding='utf-8')


def test_ra_dates_use_tz():
    s = _t('achievement_game.html')
    assert "first_achievement_date|tz('short')" in s
    assert "last_achievement_date|tz('short')" in s


def test_hltb_and_refresh_buttons_gated_on_edit():
    for name, marker in [('achievement_game.html', 'refreshRAProgress'),
                         ('steam_achievement_game.html', 'data-on-click="refreshAchievements"'),
                         ('xbox_achievement_game.html', 'data-on-click="refreshAchievements"')]:
        s = _t(name)
        i = s.index(marker)
        assert "has_permission('edit')" in s[max(0, i - 120):i], name
    # The three pages draw the playtime box from one macro; its search box and
    # Clear button are editor-only.
    for name in ('achievement_game.html', 'steam_achievement_game.html', 'xbox_achievement_game.html'):
        assert "hltb_panel(" in _t(name), name
    s = _t('_macros/game_page.html')
    panel = s[s.index('{% macro hltb_panel'):]
    i = panel.index('{{ hltb_search(')
    assert "has_permission('edit')" in panel[max(0, i - 120):i]
    j = panel.index('{{ hltb_clear(')
    assert "has_permission('edit')" in panel[max(0, j - 120):j]
    s = _t('local_trophy_detail.html')
    assert s.count("has_permission('edit')") >= 2


def test_confidence_clause_omitted_when_missing():
    s = _t('local_trophy_detail.html')
    assert 'confidence ? t(' in s
    assert '({confidence} confidence){alt}' not in s


def test_tier_medals_distinct():
    s = _t('collector_trophies.html')
    assert "'gold' %}&#129351;" in s and "'silver' %}&#129352;" in s and '&#129353;' in s


def test_sync_stats_start_hidden():
    s = _t('psn_trophies.html')
    tag = re.search(r'<div id="syncStats"[^>]*>', s).group(0)
    assert tag.count('display') == 1 and 'display: none' in tag


def test_failure_labels_translated():
    for name in ('collector_trophies.html', 'steam_achievements.html', 'xbox_achievements.html',
                 'achievement_game.html', 'steam_achievement_game.html', 'xbox_achievement_game.html'):
        s = _t(name)
        assert not re.search(r"""(textContent|innerHTML) = '[^']*(Refresh Progress|Sync All|Refresh RA|> Refresh)'""", s), name
        assert not re.search(r"</span> Refresh';", s), name


def test_shutdown_confirm_is_danger():
    s = (ROOT / 'static/js/main.js').read_text(encoding='utf-8')
    i = s.index('async function shutdownServer')
    # The whole function, up to the next top-level declaration.
    end = s.index('\nasync function ', i + 1)
    assert '{danger: true}' in s[i:end]
    # The dialog must act on it: the OK button turns red (VD-L14).
    b = _t('base.html')
    j = b.index('function showModal')
    body = b[j:b.index('function modalKeyHandler')]
    assert 'options.danger' in body and 'btn-danger' in body


def test_no_hardcoded_colours_in_touched_styles():
    for c in ('#1a1a2e', '#f87171', '#fbbf24', '#c084fc', '#7209b3'):
        assert c not in _t('archive_scanner.html')
    for c in ('#6699ff', '#cccccc', '#4dc8e8', '#2dd36f', 'rgba(0, 150, 200'):
        assert c not in _t('psn_trophies.html')
    assert '#1a1a2e' not in _t('psn_trophies.html')
    assert 'rgba(76, 201, 240' not in _t('controllers.html')
    assert 'rgba(245, 158, 11' not in _t('hltb_review.html')
    for c in ('#7bb8d4', '#cd9a2a', '#a8a8a8', '#cd7f32'):
        assert c not in _t('psn_trophies.html')


def test_no_inline_copies():
    assert '.tool-tab' not in _t('multi_disc_organizer.html')
    assert '.achievement-game-card {' not in _t('achievements_system.html')
    css = (ROOT / 'static/css/layout/responsive.css').read_text(encoding='utf-8')
    assert '.log-category-tabs' in css
