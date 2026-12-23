"""PASS-59-218: achievement text in the user's language, and hidden
achievements that do not spoil the page."""

import importlib
import sqlite3

import pytest
from bs4 import BeautifulSoup

from scraper import scrape_steam
from services.jobs import platform_sync
from services.migrations._helpers import _add_column_if_missing
from tests.test_pass59_209_hltb import _game, db  # noqa: F401 — fixture
from tests.test_pass59_218_steam_import import sync  # noqa: F401 — fixture


class _Reply:
    status_code = 200

    def __init__(self, body):
        self._body = body

    def json(self):
        return self._body

    def raise_for_status(self):
        pass


@pytest.fixture
def steam(monkeypatch):
    """Steam as the two achievement calls see it. Texts carry the language
    asked for; `asked` lists (call, language)."""
    state = {'asked': [], 'schema_down': False}

    def get(url, params, **_kw):
        lang = params['l']
        if 'GetSchemaForGame' in url:
            state['asked'].append(('schema', lang))
            entries = [] if state['schema_down'] else [{
                'name': 'ACH_1', 'displayName': f'Name {lang}', 'description': f'Text {lang}',
                'icon': 'on.jpg', 'icongray': 'off.jpg', 'hidden': 1}]
            return _Reply({'game': {'availableGameStats': {'achievements': entries}}})
        state['asked'].append(('player', lang))
        return _Reply({'playerstats': {'success': True, 'achievements': [
            {'apiname': 'ACH_1', 'achieved': 0, 'unlocktime': 0}]}})

    monkeypatch.setattr(scrape_steam, 'http_get', get)
    monkeypatch.setattr(platform_sync, '_get_steam_credentials',
                        lambda user_id=None, **_: ('key', '1'))
    return state


def _user(db, user_id, locale):  # noqa: F811
    db.execute("CREATE TABLE IF NOT EXISTS user_settings "
               "(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL UNIQUE)")
    _add_column_if_missing(db.cursor(), 'user_settings', 'locale_preference', "TEXT DEFAULT 'en'")
    db.execute("INSERT OR REPLACE INTO user_settings (user_id, locale_preference) VALUES (?, ?)",
               (user_id, locale))
    db.commit()


def _steam_game(db):  # noqa: F811
    game_id = _game(db, 'Half-Life')
    db.execute("UPDATE games SET steam_app_id = '10' WHERE id = ?", (game_id,))
    db.commit()
    return game_id


def _sync_one(admin_test_client, game_id, user_id):
    client, csrf = admin_test_client(user={'id': user_id, 'username': 'a', 'role': 'admin'})
    reply = client.post(f'/api/steam-achievements/sync/{game_id}',
                        headers={'X-CSRF-Token': csrf})
    assert reply.status_code == 200


def _row(db, user_id):  # noqa: F811
    return dict(db.execute("SELECT * FROM steam_achievements WHERE apiname = 'ACH_1' "
                           "AND user_id = ?", (user_id,)).fetchone())


@pytest.mark.parametrize('locale, language', [('de', 'german'), ('he', 'english')])
def test_the_users_language_is_sent(db, steam, admin_test_client, locale, language):  # noqa: F811
    _user(db, 5, locale)
    _sync_one(admin_test_client, _steam_game(db), 5)
    assert steam['asked'] == [('player', language), ('schema', language)]
    row = _row(db, 5)
    assert (row['name'], row['lang'], row['hidden']) == (f'Name {language}', language, 1)


def test_the_bulk_sync_uses_the_users_language(sync, monkeypatch):  # noqa: F811
    with sync.conn() as c:
        c.executescript("""
            CREATE TABLE user_settings (user_id INTEGER, locale_preference TEXT);
            INSERT INTO user_settings VALUES (7, 'ja');
        """)
    asked = []
    monkeypatch.setattr(scrape_steam, 'get_player_achievements',
                        lambda *_a, **k: asked.append(k.get('lang')))
    sync.run()
    assert asked == ['japanese', 'japanese']


def test_a_changed_language_rewrites_the_texts(db, steam, admin_test_client):  # noqa: F811
    game_id = _steam_game(db)
    _user(db, 5, 'de')
    _sync_one(admin_test_client, game_id, 5)
    _user(db, 5, 'fr')
    steam['asked'].clear()
    _sync_one(admin_test_client, game_id, 5)
    assert steam['asked'] == [('player', 'french'), ('schema', 'french')]
    row = _row(db, 5)
    assert (row['name'], row['description'], row['lang']) == ('Name french', 'Text french', 'french')


def test_the_same_language_does_not_ask_for_the_schema_again(db, steam, admin_test_client):  # noqa: F811
    game_id = _steam_game(db)
    _user(db, 5, 'de')
    _sync_one(admin_test_client, game_id, 5)
    steam['asked'].clear()
    _sync_one(admin_test_client, game_id, 5)
    assert steam['asked'] == [('player', 'german')]


def test_refresh_asks_steam_before_it_writes(db, steam, admin_test_client, monkeypatch):  # noqa: F811
    """A write first would lock the database for the length of Steam's answer."""
    write = platform_sync._upsert_steam_progress

    def progress(*args):
        steam['asked'].append('write')
        write(*args)
    monkeypatch.setattr(platform_sync, '_upsert_steam_progress', progress)
    _user(db, 5, 'de')
    _sync_one(admin_test_client, _steam_game(db), 5)
    assert steam['asked'] == [('player', 'german'), ('schema', 'german'), 'write']


def test_a_failed_schema_keeps_text_hidden_and_language(db, steam, admin_test_client):  # noqa: F811
    game_id = _steam_game(db)
    _user(db, 5, 'de')
    _sync_one(admin_test_client, game_id, 5)
    _user(db, 5, 'fr')
    steam['schema_down'] = True
    _sync_one(admin_test_client, game_id, 5)
    row = _row(db, 5)
    assert (row['name'], row['description'], row['icon_url'], row['hidden'], row['lang']) == (
        'Name german', 'Text german', 'on.jpg', 1, 'german')


def test_a_locked_hidden_achievement_shows_only_on_request(db, admin_test_client):  # noqa: F811
    game_id = _steam_game(db)
    for apiname, name, achieved, hidden in (('A', 'Secret Ending', 0, 1),
                                            ('B', 'Open Goal', 0, 0),
                                            ('C', 'Found It', 1, 1)):
        db.execute("""INSERT INTO steam_achievements
                          (game_id, user_id, apiname, name, description, icon_url,
                           icon_locked_url, achieved, unlock_time, hidden)
                      VALUES (?, 1, ?, ?, ?, ?, ?, ?, 0, ?)""",
                   (game_id, apiname, name, f'About {name}', f'{apiname}-on.jpg',
                    f'{apiname}-off.jpg', achieved, hidden))
    db.commit()
    client, _csrf = admin_test_client()
    page = BeautifulSoup(client.get(f'/steam-achievements/game/{game_id}').data, 'html.parser')

    items = page.select('.trophy-item.locked')
    secret = next(i for i in items if i.find('details'))
    details = secret.find('details')
    assert details.find('summary').get_text(strip=True) == 'Show'
    assert 'Secret Ending' in details.get_text() and 'About Secret Ending' in details.get_text()
    assert not details.has_attr('open')
    details.extract()
    assert 'Secret Ending' not in str(secret)
    assert 'Hidden achievement' in secret.get_text()
    assert secret.find('img') is None and secret.select_one('.badge-placeholder')

    plain = next(i for i in items if i is not secret)
    assert plain.find('img')['alt'] == 'Open Goal' and not plain.find('details')
    unlocked = page.select_one('.trophy-item.unlocked')
    assert unlocked.find('img')['alt'] == 'Found It' and not unlocked.find('details')


def test_the_migration_adds_both_columns_and_runs_twice():
    migration = importlib.import_module('services.migrations.scripts.060_steam_achievement_text')
    conn = sqlite3.connect(':memory:')
    migration.apply(conn)  # no table yet: nothing to do
    conn.execute("CREATE TABLE steam_achievements (id INTEGER PRIMARY KEY, apiname TEXT)")
    conn.execute("INSERT INTO steam_achievements (apiname) VALUES ('ACH_1')")
    migration.apply(conn)
    migration.apply(conn)
    assert conn.execute("SELECT hidden, lang FROM steam_achievements").fetchone() == (0, '')
    conn.close()
