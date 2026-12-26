"""PASS-59-278: text that stayed English in every language.

The pseudolocale wraps each translated string in ⟦ ⟧, so a page rendered in it
shows which text went through the catalog.
"""
import re
from pathlib import Path

import pytest

import app as app_module
from routes import collector_trophies as ct
from routes import museum
from services.i18n import PSEUDO_LOCALE
from services.i18n_labels import display_field_value
from services.template_filters import play_time_filter, play_time_text_filter
from tests._util import REPO_ROOT

TEMPLATES = Path(REPO_ROOT) / 'templates'
BRACKET = '⟦'


@pytest.fixture
def pseudo():
    with app_module.app.test_request_context('/', headers={'Accept-Language': PSEUDO_LOCALE}):
        yield


@pytest.fixture
def english():
    with app_module.app.test_request_context('/', headers={'Accept-Language': 'en'}):
        yield


def test_every_page_title_is_translated():
    bare = {}
    for path in TEMPLATES.rglob('*.html'):
        for title in re.findall(r'{% block title %}(.*?){% endblock %}', path.read_text(encoding='utf-8')):
            words = re.sub(r'{{.*?}}|{%.*?%}|RetroDB', '', title)
            if re.search(r'[^\W\d_]', words):
                bare[path.name] = title
    assert not bare


def test_no_trans_block_holds_a_percent_sign_and_no_variable():
    """Jinja doubles the % before it looks such a text up, so the catalog's
    entry is never found and the text stays English."""
    found = []
    for path in TEMPLATES.rglob('*.html'):
        for body in re.findall(r'{%-?\s*trans\b.*?%}(.*?){%-?\s*endtrans', path.read_text(encoding='utf-8'), re.S):
            if '%' in body and '{{' not in body and body.strip() != '100%':
                found.append((path.name, body.strip()[:60]))
    assert not found


def test_collector_trophies_and_ranks_are_translated(pseudo):
    trophies = ct._in_reader_language(ct._empty_trophies_from_definitions())
    assert len(trophies) == len(ct.TROPHY_DEFINITIONS)
    for trophy in trophies:
        assert BRACKET in trophy['name'] and BRACKET in trophy['description'], trophy['id']
    rank = ct.compute_collector_rank(trophies)
    assert BRACKET in rank['name'] and BRACKET in rank['next_name']


def test_a_stored_trophy_takes_its_words_from_the_definition(english):
    row = {'id': 'first_game', 'name': 'Old name', 'description': 'Old text', 'progress': 3}
    assert ct._in_reader_language([row]) == [
        {'id': 'first_game', 'name': 'First Steps', 'description': 'Add your first game', 'progress': 3}]


def test_stored_words_are_translated(pseudo):
    for word in ('Console', 'Handheld', 'Viewer', 'Admin', 'Ultra Rare'):
        assert BRACKET in display_field_value('stored', word), word


def test_museum_generations_are_translated(pseudo):
    for name in museum.GENERATION_DISPLAY.values():
        assert BRACKET in museum._(name), name


def test_play_times_read_the_same_in_english(english):
    assert play_time_filter('2.5 hrs') == '2.5 hrs'
    assert play_time_filter('42 mins') == '42 mins'
    assert play_time_text_filter('Main: 7 hrs | 100%: 12.5 hrs') == 'Main Story: 7 hrs | Completionist: 12.5 hrs'


def test_play_times_are_translated(pseudo):
    assert BRACKET in play_time_filter('2.5 hrs') and '2' in play_time_filter('2.5 hrs')
    assert play_time_text_filter('Main: 7 hrs | Average: 12 hrs').count(BRACKET) == 4


@pytest.mark.parametrize('value', [None, '', '--', '25½ Hours', '25h'])
def test_other_play_time_text_is_left_alone(english, value):
    assert play_time_filter(value) == value


def test_dates_follow_the_chosen_language_not_the_browsers():
    """PASS-59-279: a script date names the page's language. The Swedish and
    British forms are the fixed 2026-01-31 13:05 layout, not a language."""
    wrong = []
    sources = [p for p in (Path(REPO_ROOT) / 'static/js').glob('*.js') if 'bundle' not in p.name]
    for path in sources + list(TEMPLATES.rglob('*.html')):
        for call in re.findall(r"toLocale(?:Date|Time)String\(([^,)]*)", path.read_text(encoding='utf-8')):
            if call not in ("document.documentElement.lang || undefined", "'sv-SE'", "'en-GB'"):
                wrong.append((path.name, call))
    assert wrong == []


def test_the_retroarch_check_answers_in_the_readers_language(monkeypatch, tmp_path):
    from routes import launch_settings
    monkeypatch.setattr(launch_settings, '_', lambda text: 'T:' + text)
    answers = [launch_settings._validate_binary(''), launch_settings._validate_binary('/no/such/file'),
               launch_settings._validate_cores_dir(''), launch_settings._validate_cores_dir('/no/such/folder'),
               launch_settings._validate_cores_dir(str(tmp_path))]
    assert all(a['error'].startswith('T:') for a in answers)
