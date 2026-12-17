"""Internationalization helpers (Pass 43.1 — i18n foundation).

Single source of truth for the set of installed locales and the pseudolocale
code. Deliberately import-light (only stdlib + ``config``) so it can be unit
tested without constructing the Flask app.

The pseudolocale (``PSEUDO_LOCALE``) is a permanent QA tool, not throwaway
scaffolding: its bracketed + accented strings surface any *unwrapped* UI string
(renders plain English) and some layout/truncation bugs (the ⟦⟧ brackets
widen every string). See
``scripts/gen_pseudolocale.py`` and ``docs/specs/i18n.md``.
"""

import glob
import os

import config

# INV-1 (resolved at implementation 2026-06-12): the CLDR pseudo-locale
# ``en_XA`` is NOT parseable by Babel 2.18.0 (``Locale.parse('en_XA')`` raises
# UnknownLocaleError), which would break date/number formatting and
# display-name lookup. Per the design spec's decision tree we house the
# pseudolocale catalog under ``eo`` (Esperanto) — a real CLDR code Babel
# parses, which the project does not otherwise ship — while the Settings
# dropdown always labels it the fixed string "Pseudo" (see
# templates/_settings_tabs/account.html).
PSEUDO_LOCALE = 'eo'

# Absolute path to the committed catalog tree. Rooted at BUNDLE_DIR (read-only
# bundled assets), mirroring config.STATIC_PATH, so the path resolves
# identically in a source checkout and a frozen PyInstaller bundle — more
# robust than a root_path-relative 'translations' string under PyInstaller.
# Single directory by design: app.py feeds this same value to Flask-Babel's
# BABEL_TRANSLATION_DIRECTORIES (which treats it as a ';'-separated list), and
# available_locales() globs it as one path. A real catalog root never contains
# a literal ';', so the two readers stay in lockstep on every supported OS.
TRANSLATIONS_DIR = os.path.join(config.BUNDLE_DIR, 'translations')


_locale_cache = {}


def available_locales():
    """Return sorted locale codes for every compiled catalog plus implicit 'en'.

    Enumerates ``translations/<code>/LC_MESSAGES/messages.mo``. 'en' is the
    source language and needs no catalog. This list includes the pseudolocale:
    the Settings dropdown, the ``/api/users/settings`` validator and the
    saved-preference check must call ``selectable_locales`` instead, or
    non-admins are offered the test language.

    It runs on every request, so the list is read again only when the
    catalog folder changes, as adding a language folder does (PASS-59-249).
    """
    try:
        key = (TRANSLATIONS_DIR, os.stat(TRANSLATIONS_DIR).st_mtime_ns)
    except OSError:
        key = None
    if key is not None and _locale_cache.get('key') == key:
        return list(_locale_cache['locales'])
    locales = {'en'}
    pattern = os.path.join(TRANSLATIONS_DIR, '*', 'LC_MESSAGES', 'messages.mo')
    for mo_path in glob.glob(pattern):
        # .../translations/<code>/LC_MESSAGES/messages.mo -> <code>
        code = os.path.basename(os.path.dirname(os.path.dirname(mo_path)))
        locales.add(code)
    # A language folder made before its catalog is compiled changes the
    # folder's time, but the catalog landing later does not. So the list is
    # kept only once every language folder holds its catalog; until then it
    # is read again on the next call.
    try:
        folders = {e.name for e in os.scandir(TRANSLATIONS_DIR) if e.is_dir()}
    except OSError:
        folders = set()
    if folders <= locales:
        _locale_cache.update(key=key, locales=sorted(locales))
    return sorted(locales)


def selectable_locales(is_admin):
    """The locales a caller may choose: ``available_locales()``, without the
    pseudolocale unless ``is_admin`` (PASS-59-94, docs/specs/i18n.md §5).
    Feeds the Settings dropdown, the /api/users/settings validator and the
    saved-preference branch of app.select_locale()."""
    locales = available_locales()
    return locales if is_admin else [c for c in locales if c != PSEUDO_LOCALE]


def locale_display_name(code):
    """Human-facing label for a locale code, for the Settings dropdown.

    The pseudolocale always shows the fixed label "Pseudo" (special-cased
    before the parse so its real ``eo`` endonym "Esperanto" never surfaces).
    Otherwise the endonym (the language's own name) via Babel; an unparseable
    code falls back to the raw string.
    """
    if code == PSEUDO_LOCALE:
        return 'Pseudo'
    try:
        from babel import Locale
        return Locale.parse(code).get_display_name(code) or code
    except Exception:
        return code


def region_display_name(region_code, locale):
    """A CLDR territory code ("JP", "150") named in ``locale``'s language,
    via Babel's CLDR data (PASS-59-105). Falls back to English, then to the
    code itself. The first letter is capitalised: CLDR writes "world" in
    lower case."""
    from babel import Locale
    for loc in (str(locale or 'en'), 'en'):
        try:
            name = Locale.parse(loc).territories.get(region_code)
        except Exception:
            name = None
        if name:
            return name[:1].upper() + name[1:]
    return region_code
