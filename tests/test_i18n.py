"""Regression pins for the i18n foundation (Pass 43.1).

These are regression pins, not correctness proofs — they lock the observable
behaviour the foundation ships with: the locale-selection chain, the locale
validator, and the pilot (login.html) being fully wrapped under the
pseudolocale. The pseudolocale code is read from services.i18n.PSEUDO_LOCALE
(never hard-coded) so resolving INV-1 to a different code updates every test
automatically.
"""

import pytest
from bs4 import BeautifulSoup, Comment

import app as app_module
from services.i18n import (
    available_locales, locale_display_name, selectable_locales, PSEUDO_LOCALE,
)

app = app_module.app

# The pseudolocale brackets every translated string (see scripts/gen_pseudolocale.py).
BRACKET = '⟦'


# ---------------------------------------------------------------------------
# available_locales() + display labels
# ---------------------------------------------------------------------------

def test_available_locales_enumerates_catalogs_plus_en():
    locales = available_locales()
    assert 'en' in locales                 # implicit source language
    assert PSEUDO_LOCALE in locales        # the one shipped catalog
    assert locales == sorted(locales)      # stable order


def test_pseudolocale_label_is_fixed_not_endonym():
    # eo's real endonym is "Esperanto"; the dropdown must hide that behind the
    # fixed "Pseudo" label so the QA locale never looks like a real language.
    assert locale_display_name(PSEUDO_LOCALE) == 'Pseudo'


def test_unparseable_locale_label_falls_back_to_code():
    assert locale_display_name('zz_NOPE') == 'zz_NOPE'


# ---------------------------------------------------------------------------
# Locale-selection chain: user pref > session > Accept-Language > 'en'
# ---------------------------------------------------------------------------

ADMIN = {'id': 1, 'username': 'admin', 'role': 'admin'}
VIEWER = {'id': 2, 'username': 'viewer', 'role': 'viewer'}


def _select(headers=None, user_settings=None, session_locale=None, user=None):
    """Invoke app.select_locale() inside a controlled request context."""
    from flask import g, session
    with app.test_request_context('/', headers=headers or {}):
        g.user_settings = user_settings
        if user is not None:
            g.user = user
        if session_locale is not None:
            session['locale'] = session_locale
        return app_module.select_locale()


def test_selector_user_pref_beats_everything():
    assert _select(
        headers={'Accept-Language': 'en'},
        user_settings={'locale_preference': PSEUDO_LOCALE},
        session_locale='en',
        user=ADMIN,
    ) == PSEUDO_LOCALE


# PASS-59-94 (§5): the pseudolocale is for admins only.
def test_selectable_locales_drop_pseudolocale_for_non_admins():
    assert PSEUDO_LOCALE not in selectable_locales(False)
    assert selectable_locales(True) == available_locales()
    assert set(selectable_locales(False)) == set(available_locales()) - {PSEUDO_LOCALE}


def test_selector_skips_a_non_admins_saved_pseudolocale():
    assert _select(
        headers={'Accept-Language': 'de'},
        user_settings={'locale_preference': PSEUDO_LOCALE},
        user=VIEWER,
    ) == 'de'


def test_selector_saved_pseudolocale_without_a_user_is_skipped():
    assert _select(
        headers={'Accept-Language': 'zz'},
        user_settings={'locale_preference': PSEUDO_LOCALE},
    ) == 'en'


def test_selector_session_beats_accept_language():
    assert _select(
        headers={'Accept-Language': 'en'},
        user_settings=None,
        session_locale=PSEUDO_LOCALE,
    ) == PSEUDO_LOCALE


def test_selector_accept_language_when_no_pref_or_session():
    assert _select(
        headers={'Accept-Language': PSEUDO_LOCALE},
        user_settings=None,
    ) == PSEUDO_LOCALE


def test_selector_defaults_to_en():
    assert _select(headers={'Accept-Language': 'zz'}, user_settings=None) == 'en'


def test_selector_stale_locale_does_not_raise_falls_through():
    # A removed/unknown saved pref must be ignored (membership-guarded), not
    # raise; with no other signal it degrades to 'en'.
    assert _select(
        headers={'Accept-Language': 'zz'},
        user_settings={'locale_preference': 'qq_GONE'},
    ) == 'en'


# ---------------------------------------------------------------------------
# Locale validator on /api/users/settings (§3)
# ---------------------------------------------------------------------------

def _authed_client(monkeypatch, no_op_execute=True, user=ADMIN):
    monkeypatch.setitem(app.config, 'TESTING', True)
    monkeypatch.setattr('app.get_current_user', lambda: user)
    monkeypatch.setattr('app.get_user_settings', lambda _uid: {})
    monkeypatch.setattr('app.settings_manager.load_settings',
                        lambda: {'setup_completed': True, 'rom_path': '/tmp'})
    if no_op_execute:
        # Don't mutate the real user_settings row in a test.
        monkeypatch.setattr('routes.auth.execute', lambda *a, **k: None)
    client = app.test_client()
    csrf = 'test-csrf-token'
    with client.session_transaction() as sess:
        sess['user_id'] = 1
        sess['_csrf_token'] = csrf
    return client, {'X-CSRF-Token': csrf}


def test_validator_accepts_installed_locale(monkeypatch):
    client, headers = _authed_client(monkeypatch)
    resp = client.post('/api/users/settings',
                       json={'locale_preference': PSEUDO_LOCALE}, headers=headers)
    assert resp.status_code == 200
    assert resp.get_json()['success'] is True


def test_validator_saves_the_chosen_locale(monkeypatch):
    client, headers = _authed_client(monkeypatch)
    writes = []
    monkeypatch.setattr('routes.auth.execute',
                        lambda sql, params=(): writes.append((sql, list(params))))
    resp = client.post('/api/users/settings',
                       json={'locale_preference': PSEUDO_LOCALE}, headers=headers)
    assert resp.status_code == 200
    updates = [w for w in writes if w[0].startswith('UPDATE user_settings')]
    assert len(updates) == 1
    sql, params = updates[0]
    assert 'locale_preference = ?' in sql
    assert PSEUDO_LOCALE in params


def _settings_page(monkeypatch, user, user_settings=None):
    """Render /settings as `user`. The page needs the full settings shape, so
    the setup-gate stub carries the defaults rather than two keys."""
    import settings_manager
    client, _headers = _authed_client(monkeypatch, user=user)
    monkeypatch.setattr('app.settings_manager.load_settings', lambda: {
        **settings_manager.DEFAULT_SETTINGS, 'setup_completed': True, 'rom_path': '/tmp'})
    if user_settings is not None:
        monkeypatch.setattr('app.get_user_settings', lambda _uid: user_settings)
    resp = client.get('/settings')
    assert resp.status_code == 200, resp.status_code
    return BeautifulSoup(resp.data, 'html.parser')


def test_validator_rejects_pseudolocale_for_a_non_admin(monkeypatch):
    client, headers = _authed_client(monkeypatch, user=VIEWER)
    resp = client.post('/api/users/settings',
                       json={'locale_preference': PSEUDO_LOCALE}, headers=headers)
    assert resp.status_code == 422  # PASS-59-120
    assert resp.get_json()['success'] is False
    assert resp.get_json()['error'] == 'Invalid locale'


@pytest.mark.parametrize('user, shown', [(ADMIN, True), (VIEWER, False)])
def test_language_dropdown_offers_pseudo_to_admins_only(monkeypatch, user, shown):
    soup = _settings_page(monkeypatch, user)
    values = [o['value'] for o in soup.select('#languageSelect option')]
    assert values, 'no language dropdown rendered'
    assert (PSEUDO_LOCALE in values) is shown


def test_language_dropdown_falls_back_to_en_for_a_hidden_saved_choice(monkeypatch):
    soup = _settings_page(monkeypatch, VIEWER, {'locale_preference': PSEUDO_LOCALE})
    selected = soup.select_one('#languageSelect option[selected]')
    assert selected is not None and selected['value'] == 'en'


def test_validator_rejects_unknown_locale(monkeypatch):
    client, headers = _authed_client(monkeypatch)
    resp = client.post('/api/users/settings',
                       json={'locale_preference': 'qq_GONE'}, headers=headers)
    assert resp.status_code == 422  # PASS-59-120
    assert resp.get_json()['success'] is False
    assert resp.get_json()['error'] == 'Invalid locale'


# ---------------------------------------------------------------------------
# Pseudolocale render + coverage signal (§5)
# ---------------------------------------------------------------------------

def test_wrapped_string_pseudolocalized_unwrapped_control_stays_english():
    from flask_babel import gettext
    with app.test_request_context('/', headers={'Accept-Language': PSEUDO_LOCALE}):
        # A wrapped + extracted pilot string is bracketed.
        translated = gettext('Welcome to RetroDB')
        assert translated != 'Welcome to RetroDB'
        assert BRACKET in translated
        # A string that was never wrapped in source (so never extracted) stays
        # English — this is the coverage signal the pseudolocale provides. The
        # msgid is assembled at runtime (not a literal) precisely so `pybabel
        # extract` — which scans tests/ too under babel.cfg's [python: **.py] —
        # cannot pull it into the catalog; a literal here would be bracketed and
        # invert this assertion.
        never_wrapped = 'This sentence is ' + 'deliberately never wrapped in source'
        control = gettext(never_wrapped)
        assert control == 'This sentence is deliberately never wrapped in source'
        assert BRACKET not in control


# ---------------------------------------------------------------------------
# Pilot completeness scan (§8 acceptance criterion, §5)
# ---------------------------------------------------------------------------

def test_login_pilot_every_visible_string_pseudolocalized(monkeypatch):
    monkeypatch.setitem(app.config, 'TESTING', True)
    # Render the empty-user-list branch so only static UI strings appear —
    # user-card data (role / username / display_name) is dynamic content, not
    # translatable UI, and would otherwise be an un-bracketed false positive.
    monkeypatch.setattr('routes.auth.query', lambda *a, **k: [])
    client = app.test_client()

    resp = client.get('/login', headers={'Accept-Language': PSEUDO_LOCALE})
    assert resp.status_code == 200

    soup = BeautifulSoup(resp.get_data(as_text=True), 'html.parser')
    # Scope to login.html's own content roots — the login card + the password
    # modal. base.html chrome that lives inside <main> (mobile-menu toggle,
    # skip-link, flash region, <title>) is out of the pilot's scope; only the
    # bulk migration (Pass 43.5) wraps it.
    roots = soup.select('.login-container, .password-modal')
    assert roots, 'login.html content roots not found'

    for root in roots:
        # The <script> block's JS strings are the Pass 43.3 boundary — English.
        for tag in root.find_all('script'):
            tag.decompose()

        # (a) Every visible text run containing letters must be bracketed.
        for node in root.find_all(string=True):
            if isinstance(node, Comment):
                continue
            text = node.strip()
            if text and any(ch.isalpha() for ch in text):
                assert BRACKET in text, f'unwrapped visible text: {text!r}'

        # (b) Every non-empty user-visible attribute value must be bracketed.
        for el in root.find_all(True):
            for attr in ('placeholder', 'title', 'aria-label'):
                val = el.get(attr)
                if val and val.strip():
                    assert BRACKET in val, f'unwrapped {attr}: {val!r}'
