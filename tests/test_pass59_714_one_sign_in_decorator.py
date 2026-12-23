"""PASS-59-714: a route carries one sign-in decorator (docs/specs/auth.md §4).

Each role decorator refuses a signed-out caller by itself, so a second
`login_required` on top added nothing but a second place to change."""
import ast
import re
from pathlib import Path

import pytest

ROUTES = Path(__file__).resolve().parent.parent / 'routes'
GUARDS = {'login_required', 'admin_required', 'editor_required', 'permission_required'}
MODULES = ['emulators', 'cheats', 'launch', 'games', 'launch_settings', 'controllers']


def _guard_name(node):
    node = node.func if isinstance(node, ast.Call) else node
    return getattr(node, 'id', getattr(node, 'attr', None))


def test_no_route_stacks_two_sign_in_decorators():
    stacked = []
    for path in ROUTES.glob('*.py'):
        for node in ast.walk(ast.parse(path.read_text(encoding='utf-8'))):
            if isinstance(node, ast.FunctionDef):
                guards = [_guard_name(d) for d in node.decorator_list
                          if _guard_name(d) in GUARDS]
                if len(guards) > 1:
                    stacked.append(f'{path.name}:{node.name}')
    assert not stacked, stacked


def _guarded_urls(module):
    """(method, url) for every guarded view in routes/<module>.py."""
    import app
    tree = ast.parse((ROUTES / f'{module}.py').read_text(encoding='utf-8'))
    guarded = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)
               and any(_guard_name(d) in GUARDS for d in n.decorator_list)}
    found = []
    for rule in app.app.url_map.iter_rules():
        view = app.app.view_functions[rule.endpoint]
        if view.__module__ == f'routes.{module}' and view.__name__ in guarded:
            url = re.sub(r'<[^>]+>', '1', rule.rule)
            found += [(m.lower(), url) for m in rule.methods - {'HEAD', 'OPTIONS'}]
    return found


@pytest.mark.parametrize('module', MODULES)
def test_every_guarded_route_still_refuses_a_stranger(anon_client, assert_sign_in_refused,
                                                      module):
    urls = _guarded_urls(module)
    assert urls, module
    for method, url in urls:
        assert_sign_in_refused(getattr(anon_client, method)(url), url)
