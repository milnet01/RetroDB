"""PASS-59-743: a helper one script shares with the pages is really reachable.

build_js.py wraps each bundled file in a function, so only `window.<name>`
makes a name of it global. Declaring the name to ESLint exports nothing.
"""
import re
from pathlib import Path

import build_js
from tests._util import REPO_ROOT, read_source

ROOT = Path(REPO_ROOT)
SCRIPTS = {p.name: p.read_text(encoding='utf-8') for p in (ROOT / 'static' / 'js').glob('*.js')
           if not p.name.endswith('.bundle.js')}
TEMPLATES = [p.read_text(encoding='utf-8') for p in (ROOT / 'templates').rglob('*.html')]
DECLARED = r'^(?:async )?(?:function|const|let|var|class) ([A-Za-z_$][\w$]*)'


def _declared(source):
    return set(re.findall(DECLARED, source, re.M))


def _exported():
    return {name for source in SCRIPTS.values()
            for name in re.findall(r'\bwindow\.([A-Za-z_$][\w$]*)\s*=[^=]', source)}


def _reachable():
    """Exported on window, or declared at top level of a script no bundle wraps."""
    loose = [s for name, s in SCRIPTS.items() if name not in build_js.JS_ORDER]
    # A page's own <script> indents its top-level names.
    pages = {name for s in TEMPLATES
             for name in re.findall(r'^ {0,4}(?:(?:async )?function|const) ([A-Za-z_$][\w$]*)', s, re.M)}
    return _exported().union(pages, *(_declared(s) for s in loose))


def test_every_eslint_shared_global_is_reachable():
    config = read_source('eslint.config.js')
    shared = re.search(r'const shared = \{(.*?)^\};', config, re.M | re.S)[1]
    names = set(re.findall(r'^\s*([A-Za-z_$][\w$]*): "readonly"', shared, re.M))
    assert 'formatHltbPlaytime' in names
    assert not sorted(names - _reachable())


def test_every_bundled_helper_called_from_outside_its_file_is_reachable():
    hidden = {}
    for name in build_js.JS_ORDER:
        for helper in _declared(SCRIPTS[name]) - _reachable():
            call = re.compile(rf'(?<![.\w$]){re.escape(helper)}\(')
            others = [s for other, s in SCRIPTS.items() if other != name] + TEMPLATES
            if any(call.search(s) and helper not in _declared(s) for s in others):
                hidden[helper] = name
    assert not hidden, hidden
