"""PASS-59-687: a counted message takes the form its language uses for that count.

tn() runs in the browser, so the real utils.js runs in Node here, fed the
tables the real page puts in window for that language.
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

import build_js
from services.js_i18n_strings import JS_I18N_PLURALS
from tests._util import REPO_ROOT

ROOT = Path(REPO_ROOT)
COUNTS = [0, 1, 2, 5, 11, 12, 21, 22, 25, 100, 101, 111, 112, 121, 1001, 1002, 1011, 12521]


def _tables(app_module, locale):
    from flask_babel import force_locale
    with app_module.app.test_request_context('/'), force_locale(locale):
        return app_module.js_i18n_plurals(), app_module.js_plural_table()


def _tn(plurals, table, one, many, counts):
    src = (ROOT / 'static/js/utils.js').read_text(encoding='utf-8')
    fns = [re.search(r'^function ' + name + r'\(.*?^}', src, re.M | re.S).group(0)
           for name in ('formatNumber', 'tn')]
    script = (f'const window = {json.dumps({"I18N_PLURALS": plurals, "PLURAL_INDEX": table})};\n'
              + '\n'.join(fns)
              + f'\nconsole.log(JSON.stringify({json.dumps(counts)}.map('
                f'n => tn({json.dumps(one)}, {json.dumps(many)}, n))));')
    out = subprocess.run(['node', '-e', script], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


@pytest.fixture
def app_module():
    import app
    return app


needs_node = pytest.mark.skipif(not shutil.which('node'), reason='Node is not installed')


@needs_node
@pytest.mark.parametrize('locale', ['en', 'de', 'fr', 'he', 'ja', 'pl', 'ru', 'uk'])
def test_the_browser_picks_the_form_the_catalog_would(app_module, locale):
    from flask_babel import force_locale, get_translations
    plurals, table = _tables(app_module, locale)
    one, many = '{n} game', '{n} games'
    with app_module.app.test_request_context('/'), force_locale(locale):
        want = [get_translations().ngettext(one, many, n) for n in COUNTS]
    shown = [f'{n:,}'.replace(',', ' ') for n in COUNTS]
    assert _tn(plurals, table, one, many, COUNTS) == [
        w.replace('{n}', s) for w, s in zip(want, shown, strict=True)]


def test_a_slavic_language_has_three_forms(app_module):
    plurals, _table = _tables(app_module, 'pl')
    assert len(set(plurals['{n} game'])) == 3


@needs_node
def test_a_message_missing_from_the_table_reads_in_english():
    assert _tn({}, '', '{n} dog', '{n} dogs', [1, 2]) == ['1 dog', '2 dogs']


def test_every_counted_message_is_in_the_table():
    assert build_js.collect_js_plurals(build_js.get_js_dir()) == JS_I18N_PLURALS


def test_no_message_writes_its_plural_in_brackets():
    from babel.messages.pofile import read_po
    with open(ROOT / 'messages.pot', 'rb') as f:
        catalog = read_po(f)
    ids = [m.id if isinstance(m.id, str) else m.id[0] for m in catalog]
    assert [i for i in ids if re.search(r'[a-z]\(e?s\)', i)] == []
