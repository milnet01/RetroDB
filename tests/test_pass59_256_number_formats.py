"""PASS-59-256: numbers and sizes use the reader's decimal mark and size units.

Thousands keep a space in every language (design standards section 18).
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._util import REPO_ROOT

ROOT = Path(REPO_ROOT)


@pytest.fixture
def app_module():
    import app
    return app


def _in(app_module, locale, fn):
    from flask_babel import force_locale
    with app_module.app.test_request_context('/'), force_locale(locale):
        return fn()


@pytest.mark.parametrize('locale,size,number', [
    ('en', '1.5 GB', '12 573.25'), ('de', '1,5 GB', '12 573,25'),
    ('fr', '1,5 Go', '12 573,25'), ('ru', '1,5 ГБ', '12 573,25'),
    ('ja', '1.5 GB', '12 573.25'),
])
def test_the_server_writes_numbers_for_the_reader(app_module, locale, size, number):
    from services.formatters import format_size
    from services.template_filters import format_number_filter
    assert _in(app_module, locale, lambda: format_size(1.5 * 1024 ** 3)) == size
    assert _in(app_module, locale, lambda: format_number_filter(12573.25)) == number
    assert _in(app_module, locale, lambda: format_number_filter(12573.0)) == '12 573'


def _js(window, *calls):
    src = (ROOT / 'static/js/utils.js').read_text(encoding='utf-8')
    fns = [re.search(r'^function ' + name + r'\(.*?^}', src, re.M | re.S).group(0)
           for name in ('formatBytes', 'formatNumber', 't')]
    script = (f'const window = {json.dumps(window)};\n' + '\n'.join(fns)
              + f'\nconsole.log(JSON.stringify([{", ".join(calls)}]));')
    out = subprocess.run(['node', '-e', script], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


@pytest.mark.skipif(not shutil.which('node'), reason='Node is not installed')
def test_the_browser_writes_them_the_same_way(app_module):
    from services.formatters import number_style
    calls = ('formatBytes(1.5 * 1024 ** 3)', 'formatBytes(0)', 'formatNumber(0.12345)',
             'formatNumber(-12573.5)', "t('{n} of {id}', {n: 12573, id: '12573'})")
    window = {'NUMBER_STYLE': _in(app_module, 'fr', number_style)}
    assert _js(window, *calls) == ['1,5 Go', '0 o', '0,12345', '-12 573,5', '12 573 of 12573']
    # A page without the style, such as the setup wizard, reads as English.
    assert _js({}, *calls) == ['1.5 GB', '0 B', '0.12345', '-12 573.5', '12 573 of 12573']


def test_analytics_keeps_sizes_as_numbers(app_module):
    """Its answer is remembered for a person who may change language."""
    from services import analytics
    with app_module.app.test_request_context('/'):
        analytics.invalidate_analytics_cache()
        context = analytics.build_analytics_context(1)
        analytics.invalidate_analytics_cache()
    assert isinstance(context['stats']['total_storage'], int)
