"""PASS-59-499 — AST-level guards that replace weak source-text greps.

Each test parses the production module and checks the exact function or
call it names, so a regression in that spot fails even when the same
module still contains the expected text somewhere else.
"""
import ast
import glob
import os
import re

from tests._util import REPO_ROOT, read_source


def _tree(rel):
    return ast.parse(read_source(rel))


def _func(tree, name):
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name:
            return n
    raise AssertionError(f"function {name} not found")


def _is_self_lock(expr):
    return (isinstance(expr, ast.Attribute) and expr.attr == '_lock'
            and isinstance(expr.value, ast.Name) and expr.value.id == 'self')


def _walk_with_lock_state(node, locked=False):
    """Yield (node, inside_self_lock_with) for every descendant of node."""
    for child in ast.iter_child_nodes(node):
        yield child, locked
        if isinstance(child, ast.With) and any(
                _is_self_lock(i.context_expr) for i in child.items):
            for stmt in child.body:
                yield stmt, True
                yield from _walk_with_lock_state(stmt, True)
            for item in child.items:
                yield from _walk_with_lock_state(item, locked)
        else:
            yield from _walk_with_lock_state(child, locked)


def _calls_name(node, name):
    return any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
               and n.func.id == name for n in ast.walk(node))


# ---- L27#4: image_resize counter writes are each under self._lock ----------
def test_image_resize_worker_counter_writes_all_under_lock():
    fn = _func(_tree('services/jobs/image_resize.py'), '_worker')
    writes = []
    for node, locked in _walk_with_lock_state(fn):
        targets = []
        if isinstance(node, ast.AugAssign):
            targets = [node.target]
        elif isinstance(node, ast.Assign):
            targets = node.targets
        for t in targets:
            if (isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name)
                    and t.value.id == 'self' and t.attr.endswith('_count')):
                writes.append((node.lineno, t.attr, locked))
    assert len(writes) >= 5, f"expected the counter writes to be found; got {writes}"
    unlocked = [w for w in writes if not w[2]]
    assert not unlocked, (
        f"counter writes outside 'with self._lock': {unlocked} (Pass 40.9)")


# ---- L28#4: the named handlers use the request-scoped connection -----------
def _assert_handler_request_db(rel, handler):
    fn = _func(_tree(rel), handler)
    assert _calls_name(fn, 'get_request_db'), (
        f"{rel}:{handler} must call get_request_db() (Pass 41.2.B)")
    assert not _calls_name(fn, 'get_db'), (
        f"{rel}:{handler} must not open a bare get_db() (Pass 41.2.B)")


def test_screenshot_dedup_handler_uses_request_db():
    _assert_handler_request_db('routes/tools.py', 'api_screenshot_dedup_delete')


def test_psn_save_npsso_handler_uses_request_db():
    _assert_handler_request_db('routes/trophies.py', 'api_psn_save_npsso')


def test_museum_handlers_use_request_db():
    for h in ('museum_system', 'generate_system', 'save_facts'):
        _assert_handler_request_db('routes/museum.py', h)


# ---- L28#5: every recursive walk in rom_tools is guarded -------------------
def test_every_rglob_walk_is_guarded_by_safe_under_root():
    tree = _tree('scraper/rom_tools.py')
    checked = 0
    for fn in ast.walk(tree):
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if fn.name == '_safe_under_root':
            continue
        for n in ast.walk(fn):
            if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                    and n.func.attr == 'rglob'):
                checked += 1
                assert _calls_name(fn, '_safe_under_root'), (f"scraper/rom_tools.py:{n.lineno} rglob in {fn.name}() "
                    "has no _safe_under_root filter (Pass 41.14.C)")
    # 1 since PASS-59-615: find_files_by_suffix holds the only rglob walk.
    assert checked >= 1, "expected to find the rglob walk"


# ---- L28#6: persist_job_progress is never called under self._lock ----------
def test_persist_job_progress_is_never_called_under_lock():
    calls = 0
    for path in sorted(glob.glob(os.path.join(REPO_ROOT, 'services', 'jobs', '*.py'))):
        rel = os.path.relpath(path, REPO_ROOT)
        tree = ast.parse(read_source(rel))
        for node, locked in _walk_with_lock_state(tree):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                    and node.func.id == 'persist_job_progress'):
                calls += 1
                assert not locked, (
                    f"{rel}:{node.lineno} persist_job_progress runs inside "
                    "'with self._lock' (Pass 41.6.B)")
    assert calls >= 10, f"expected to find the persist calls; found {calls}"


# ---- L29#11: no bare BEGIN / unscoped FK check, in any spelling ------------
def _string_constants(rel):
    return [(n.lineno, n.value) for n in ast.walk(_tree(rel))
            if isinstance(n, ast.Constant) and isinstance(n.value, str)]


def test_migration_runner_has_no_bare_begin():
    strings = _string_constants('services/migrations/__init__.py')
    bare = [(ln, s) for ln, s in strings
            if re.match(r'\s*BEGIN\b(?!\s+(IMMEDIATE|EXCLUSIVE)\b)', s, re.I)]
    assert not bare, f"bare/deferred BEGIN in migration runner: {bare} (Pass 45.10)"
    assert any(re.match(r'\s*BEGIN\s+IMMEDIATE\b', s, re.I) for _, s in strings)


def test_migration_runner_has_no_unscoped_fk_check():
    strings = _string_constants('services/migrations/__init__.py')
    bad = [(ln, s) for ln, s in strings
           if re.search(r'foreign_key_check\b(?!\s*\()', s, re.I)]
    assert not bad, f"unscoped foreign_key_check in runner: {bad} (Pass 45.10)"
