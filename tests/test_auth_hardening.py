# Pass 24 — auth/authz hardening regression coverage.
# Pass 22.7 — destructive-endpoint test coverage (unblocked by Pass 24.5).
#
# Full end-to-end auth tests need a real users table with admin / editor /
# viewer seeds, which the smoke suite doesn't guarantee on a fresh CI DB.
# We prefer narrow unit checks per sub-item: each one pins one invariant,
# and collectively they cover the pass. Where DB state matters we use
# `session_transaction()` to stub `session['user_id']` and seed the DB
# inline — the pattern the existing tests (test_etag_and_gzip.py,
# test_input_hardening_app.py) already use.
#
# Pass 45.21 audit (2026-04-27): rename-rom traversal test rewritten to
# exercise safe_filename() directly. Rate-limit-on-change-password test
# removed — covered functionally in test_pass41_security.py (composite
# bucket isolation tests that actually call rate_limit_login). Remaining
# source-grep tests pin the no-passwordless-account invariant, session-
# clear ordering before user_id assignment, and the destructive-endpoint
# decorator-stack regex (functional anonymous-redirect coverage exists in
# TestDestructiveEndpointsRequireAuth).

import os
from contextlib import nullcontext
from types import SimpleNamespace

import pytest

from tests._util import REPO_ROOT as _REPO_ROOT, read_module_source, read_source


@pytest.fixture(autouse=True)
def _fresh_login_attempts(monkeypatch):
    """The login limiter counts failures per address and conftest resets only
    the flask limiter, so wrong guesses from earlier tests piled up for
    127.0.0.1 and would turn a later test's answer into a 429."""
    import services.security as sec
    monkeypatch.setattr(sec, '_login_attempts', {})


# =============================================================================
# 24.1 — password required for all roles
# =============================================================================

class TestPasswordRequiredForAllRoles:
    """api_login must verify password for editor/viewer too, not just admin."""

    def test_null_password_hash_rejects_login(self, anon_client, monkeypatch):
        """An account created before Pass 24 with password_hash=NULL is
        dormant: login refuses until an admin sets a password. Drive the
        route with a password check that would say yes to anything, so only
        the no-hash guard can refuse; the same account with a hash is the
        control that proves the stub really would let a login through."""
        import routes.auth as auth_mod
        account = {'id': 7, 'password_hash': None, 'role': 'viewer', 'session_epoch': 0}
        monkeypatch.setattr(auth_mod, 'query', lambda *a, **k: account)
        monkeypatch.setattr(auth_mod, 'verify_password', lambda pw, h: True)
        monkeypatch.setattr(auth_mod, 'needs_rehash', lambda h: False)
        monkeypatch.setattr(auth_mod, 'execute', lambda *a, **k: None)

        resp = anon_client.post('/api/login', json={'user_id': 7, 'password': 'anything'})
        assert resp.status_code == 403, resp.get_data(as_text=True)[:200]
        body = resp.get_json()
        assert body['success'] is False
        assert body['error'] == ('This account has no password set. '
                                 'Ask an administrator to set one.')
        with anon_client.session_transaction() as sess:
            assert 'user_id' not in sess

        # Control: the same account holding a hash signs in.
        account['password_hash'] = 'stub-hash'
        resp = anon_client.post('/api/login', json={'user_id': 7, 'password': 'anything'})
        assert resp.status_code == 200, resp.get_data(as_text=True)[:200]
        with anon_client.session_transaction() as sess:
            assert sess.get('user_id') == 7

    def test_login_endpoint_rejects_missing_user_id(self, anon_client):
        """An empty login body is refused with the route's own 400, and
        nobody is signed in. (A broken or deleted route would answer 404 or
        500; a tripped limiter 429.)"""
        resp = anon_client.post('/api/login', json={})
        assert resp.status_code == 400, resp.get_data(as_text=True)[:200]
        body = resp.get_json()
        assert body['success'] is False
        assert body['error'] == 'No user selected'
        with anon_client.session_transaction() as sess:
            assert 'user_id' not in sess

    @pytest.mark.parametrize('role', ['editor', 'viewer'])
    def test_create_user_stores_a_hash_for_non_admin(self, admin_test_client,
                                                     monkeypatch, role):
        """New editor/viewer accounts get a real password hash (never NULL)
        and must change the password at first sign-in. Behaviour check: the
        route is called and the INSERT's parameters are inspected."""
        from routes import auth as auth_mod
        inserts = []
        monkeypatch.setattr(auth_mod, 'query', lambda *a, **kw: None)

        def _execute(sql, params=()):
            inserts.append((sql, tuple(params)))
            return SimpleNamespace(lastrowid=1)
        monkeypatch.setattr(auth_mod, 'get_db_with_context',
                            lambda: nullcontext(SimpleNamespace(execute=_execute)))
        client, csrf = admin_test_client()
        resp = client.post('/api/users/create', headers={'X-CSRF-Token': csrf},
                           json={'username': 'hash-check', 'role': role,
                                 'password': 'a-long-enough-password'})
        assert resp.status_code == 200, resp.get_json()
        sql, params = next(i for i in inserts if 'INSERT INTO users' in i[0])
        username, _display, pw_hash, got_role, must_change = params
        assert got_role == role
        assert pw_hash and pw_hash != 'a-long-enough-password'
        assert must_change == 1


# =============================================================================
# 24.2 — session rotation on login
# =============================================================================

class TestSessionRotationOnLogin:
    """Pre-login session state must be discarded on successful login."""

    def test_login_calls_session_clear(self):
        """ACC-2: source-level check that `session.clear()` precedes the
        `session['user_id'] = user['id']` assignment. Stronger AST-based
        ordering — locate the assignment statement and the prior
        `session.clear()` call within the `api_login` function body so
        the check can't be fooled by a stray comment elsewhere in the
        file. Pair this with the behavioural test below."""
        import ast
        from routes import auth as auth_mod
        src = read_module_source(auth_mod)
        tree = ast.parse(src)
        # The reset lives in _start_session (PASS-59-561); api_login must call it.
        assert '_start_session(' in ast.get_source_segment(src, next(
            n for n in ast.walk(tree)
            if isinstance(n, ast.FunctionDef) and n.name == 'api_login')), \
            "api_login does not rotate the session through _start_session"
        login_fn = next(
            (n for n in ast.walk(tree)
             if isinstance(n, ast.FunctionDef) and n.name == '_start_session'),
            None,
        )
        assert login_fn is not None, "_start_session() not found in routes/auth.py"

        clear_line = assign_line = None
        for sub in ast.walk(login_fn):
            # session.clear() — Call with attr=='clear' on Name('session')
            if (
                isinstance(sub, ast.Expr)
                and isinstance(sub.value, ast.Call)
                and isinstance(sub.value.func, ast.Attribute)
                and sub.value.func.attr == 'clear'
                and isinstance(sub.value.func.value, ast.Name)
                and sub.value.func.value.id == 'session'
                and clear_line is None
            ):
                clear_line = sub.lineno
            # session['user_id'] = ... — Assign with Subscript target on session
            if (
                isinstance(sub, ast.Assign)
                and any(
                    isinstance(t, ast.Subscript)
                    and isinstance(t.value, ast.Name)
                    and t.value.id == 'session'
                    for t in sub.targets
                )
                and assign_line is None
            ):
                assign_line = sub.lineno

        assert clear_line is not None, "session.clear() not called in api_login"
        assert assign_line is not None, "session['…'] = … not present in api_login"
        assert clear_line < assign_line, (
            "session.clear() must come before any session[...] = ... assignment"
        )

    def test_login_unknown_user_is_refused_and_signs_nobody_in(self, anon_client, monkeypatch):
        """A login for a user that does not exist gets the route's own 404
        'User not found' and the planted pre-login value is not turned into a
        session. (The lookup is stubbed so the answer does not depend on the
        shared test database.)"""
        import routes.auth as auth_mod
        monkeypatch.setattr(auth_mod, 'query', lambda *a, **k: None)
        with anon_client.session_transaction() as sess:
            sess['leftover_pre_login'] = 'attacker-planted'
        resp = anon_client.post('/api/login', json={'user_id': 999999, 'password': 'x'})
        assert resp.status_code == 404, resp.get_data(as_text=True)[:200]
        body = resp.get_json()
        assert body['success'] is False
        assert body['error'] == 'User not found'
        with anon_client.session_transaction() as sess:
            assert 'user_id' not in sess

    def test_successful_login_discards_planted_session_key(self, anon_client, monkeypatch):
        """The refused-login test above cannot reach session.clear(). Drive a
        login that succeeds (user lookup and password check stubbed) and
        check the planted key is gone and the real user is signed in."""
        import routes.auth as auth_mod
        user = {'id': 7, 'password_hash': 'stub-hash', 'role': 'editor', 'session_epoch': 0}
        monkeypatch.setattr(auth_mod, 'reserve_login_attempt', lambda ip: True)
        monkeypatch.setattr(auth_mod, 'query', lambda *a, **k: user)
        monkeypatch.setattr(auth_mod, 'verify_password', lambda pw, h: True)
        monkeypatch.setattr(auth_mod, 'needs_rehash', lambda h: False)
        monkeypatch.setattr(auth_mod, 'execute', lambda *a, **k: None)
        with anon_client.session_transaction() as sess:
            sess['leftover_pre_login'] = 'attacker-planted'
            sess['_csrf_token'] = 'tok'
        resp = anon_client.post('/api/login', json={'user_id': 7, 'password': 'pw'},
                                headers={'X-CSRF-Token': 'tok'})
        assert resp.status_code == 200, resp.get_data(as_text=True)[:200]
        with anon_client.session_transaction() as sess:
            assert 'leftover_pre_login' not in sess, "planted key survived login"
            assert sess.get('user_id') == 7


# =============================================================================
# 24.3 — force_password_change middleware
# =============================================================================

class TestForcePasswordChangeMiddleware:
    """The before_request hook redirects force_password_change=1 users to
    the change-password page for all non-auth routes."""

    def test_middleware_registered(self):
        import app as app_module
        # Flask stores before_request handlers in before_request_funcs[None]
        # (None = app-wide, not blueprint-scoped).
        funcs = app_module.app.before_request_funcs.get(None, [])
        names = {f.__name__ for f in funcs}
        assert 'check_force_password_change' in names


# =============================================================================
# 24.4 — password policy + rate-limit change
# =============================================================================

class TestPasswordPolicyAndRateLimit:
    LENGTH_MSG = 'Password must be at least 12 characters'

    @staticmethod
    def _stub_account_db(monkeypatch):
        import routes.auth as auth_mod
        monkeypatch.setattr(auth_mod, 'query', lambda *a, **k: None)
        monkeypatch.setattr(auth_mod, 'execute', lambda *a, **k: 1)
        monkeypatch.setattr(auth_mod, '_replace_password_hash', lambda *a, **k: True)
        return auth_mod

    def test_create_user_needs_12_characters(self, admin_test_client, monkeypatch):
        self._stub_account_db(monkeypatch)
        client, csrf = admin_test_client()

        def post(pw):
            return client.post('/api/users/create', headers={'X-CSRF-Token': csrf},
                               json={'username': 'len-check', 'role': 'viewer',
                                     'password': pw})
        short = post('x' * 11)
        assert short.status_code == 422
        assert short.get_json()['error'] == self.LENGTH_MSG
        assert post('x' * 12).status_code == 200

    def test_admin_reset_needs_12_characters(self, admin_test_client, monkeypatch):
        """api_update_user: a short new_password is refused before any write;
        a 12-character one gets as far as the database write (stopped here)."""
        auth_mod = self._stub_account_db(monkeypatch)
        monkeypatch.setattr(auth_mod, 'query',
                            lambda *a, **k: {'id': 5, 'role': 'viewer'})

        class _ReachedWrite(Exception):
            pass

        def _no_db():
            raise _ReachedWrite()
        monkeypatch.setattr(auth_mod, 'get_db_with_context', _no_db)
        client, csrf = admin_test_client()

        def post(pw):
            return client.post('/api/users/5/update', headers={'X-CSRF-Token': csrf},
                               json={'new_password': pw})
        short = post('x' * 11)
        assert short.status_code == 422
        assert short.get_json()['error'] == self.LENGTH_MSG
        with pytest.raises(_ReachedWrite):
            post('x' * 12)

    def test_change_password_needs_12_characters(self, admin_test_client, monkeypatch):
        """api_change_password: 11 characters is a 422; 12 gets past the
        length check and meets the next one (the current password)."""
        auth_mod = self._stub_account_db(monkeypatch)
        monkeypatch.setattr(auth_mod, 'query',
                            lambda *a, **k: {'password_hash': 'h', 'session_epoch': 0})
        monkeypatch.setattr(auth_mod, 'verify_password', lambda pw, h: False)
        client, csrf = admin_test_client()

        def post(pw):
            return client.post('/api/profile/password',
                               headers={'X-CSRF-Token': csrf},
                               json={'current_password': 'old', 'new_password': pw})
        short = post('x' * 11)
        assert short.status_code == 422
        assert short.get_json()['error'] == self.LENGTH_MSG
        ok_length = post('x' * 12)
        assert ok_length.status_code == 403
        assert ok_length.get_json()['error'] == 'Current password is incorrect'

    def test_forced_change_needs_12_characters(self, admin_test_client, monkeypatch):
        self._stub_account_db(monkeypatch)
        client, csrf = admin_test_client(
            user={'id': 1, 'username': 'forced', 'role': 'admin',
                  'force_password_change': 1, 'password_hash': 'h'})

        def post(pw):
            return client.post('/api/profile/force-change-password',
                               headers={'X-CSRF-Token': csrf},
                               json={'new_password': pw})
        short = post('x' * 11)
        assert short.status_code == 422
        assert short.get_json()['error'] == self.LENGTH_MSG
        assert post('x' * 12).status_code == 200

    # Note: rate-limit functional coverage moved to test_pass41_security.py
    # ::TestPass41_1BChangePasswordBucket — those tests run actual
    # rate_limit_login()/record_login_attempt() calls and assert the bucket
    # isolation contract, which is stronger than asserting "string in source".


# =============================================================================
# 24.5 — editor_required on destructive endpoints
# =============================================================================

class TestEditorRequiredOnDestructiveEndpoints:
    """Destructive metadata endpoints must be gated at editor or above.

    2026-09-01, two corrections to this docstring's old claim that a viewer
    "must get a 302 redirect to /dashboard":

    1. On /api/* the reject path is now 401/403 JSON, not a 302. A redirect
       there is the Pass 45.1 defect -- fetch() follows it and the caller
       reads 200-with-dashboard-HTML as success.
    2. collector-trophies refresh left this list. It recalculates the
       CALLER'S OWN rows, which auth.md grants to every signed-in role via
       `track_progress`; gated at editor it made the feature unusable for
       player and viewer, and it is the only writer of those rows.
    """

    DESTRUCTIVE_ENDPOINTS = [
        ('games_media.api_delete_game', '/api/delete-game/1', 'POST'),
        ('games_media.api_rename_rom', '/api/rename-rom/1', 'POST'),
        ('games_media.api_delete_screenshot', '/api/delete-screenshot/1', 'POST'),
        ('games.api_game_edit', '/api/game/1/edit', 'POST'),
        ('games.api_game_apply_metadata', '/api/game/1/apply-metadata', 'POST'),
        ('games.api_games_bulk_edit', '/api/games/bulk-edit', 'POST'),
        ('bulk_scrape.api_bulk_scrape_job_start', '/api/bulk-scrape-job/start', 'POST'),
        ('bulk_scrape.api_bulk_scrape_job_cancel', '/api/bulk-scrape-job/cancel', 'POST'),
        ('achievements.api_sync_game_achievements', '/api/achievements/sync/1', 'POST'),
        ('achievements.api_refresh_achievements', '/api/achievements/refresh/1', 'POST'),
    ]

    # Not destructive metadata work -- self-tracking, and therefore
    # `track_progress`. Pinned explicitly so the move off editor_required is
    # a recorded decision rather than a gap in the list above.
    SELF_TRACKING_ENDPOINTS = [
        ('collector_trophies.refresh_trophies',
         '/api/collector-trophies/refresh', 'track_progress'),
    ]

    def test_self_tracking_endpoints_use_track_progress(self):
        """A route writing only the caller's own rows is gated at
        `track_progress`, which every signed-in role holds -- not at editor.
        """
        import re as _re
        for endpoint, _path, permission in self.SELF_TRACKING_ENDPOINTS:
            module_name, view_name = endpoint.split('.', 1)
            src = read_source(os.path.join('routes', f'{module_name}.py'))
            pat = _re.compile(
                rf'((?:@\w+(?:\([^)]*\))?\s*\n)+)\s*def {view_name}\b',
                _re.MULTILINE,
            )
            m = pat.search(src)
            assert m, f"Could not locate {endpoint}"
            decorators = m.group(1)
            assert f"@permission_required('{permission}')" in decorators, (
                f"{endpoint} should be @permission_required('{permission}'), "
                f"got: {decorators!r}"
            )
            assert '@editor_required' not in decorators, (
                f"{endpoint} is back on @editor_required -- that made the "
                f"feature unreachable for player and viewer, who are the "
                f"roles it exists for"
            )

    def test_all_destructive_endpoints_use_editor_required(self):
        """Source-level check: each destructive endpoint has @editor_required
        (not @login_required). Reads the view function's wrapped chain via
        Flask's view_functions dict — every editor_required-wrapped handler
        has the decorator's closure cell visible as __wrapped__.__qualname__
        or via the defining source line. Simpler: grep the source file."""
        import re as _re
        for endpoint, _path, _method in self.DESTRUCTIVE_ENDPOINTS:
            module_name, view_name = endpoint.split('.', 1)
            rel_path = os.path.join('routes', f'{module_name}.py')
            src = read_source(rel_path)
            # Find the decorator stack above `def view_name(`
            pat = _re.compile(
                rf'((?:@\w+(?:\([^)]*\))?\s*\n)+)\s*def {view_name}\b',
                _re.MULTILINE,
            )
            m = pat.search(src)
            assert m, f"Could not locate {endpoint} in {rel_path}"
            decorators = m.group(1)
            assert '@editor_required' in decorators, \
                f"{endpoint} should be @editor_required, got: {decorators!r}"


# =============================================================================
# 27.2 — per-user platform token store (supersedes 24.7's file-permissions
# tests, since tokens now live in the DB rather than data/{psn,xbox}_tokens.json)
# =============================================================================

class TestPerUserPlatformTokens:
    """Pass 27.2 moved PSN / Xbox OAuth tokens from per-install JSON files to
    per-user rows in `user_platform_tokens`. Verifies (a) round-trip storage,
    (b) per-(user, platform) isolation so one user's tokens can't leak to
    another, and (c) clear_tokens() truly removes the row."""

    @pytest.fixture
    def isolated_db(self, tmp_path, monkeypatch):
        """A migrated on-disk DB under tmp_path, wired in as config.DB_PATH."""
        import sqlite3
        from services import migrations
        db_path = str(tmp_path / 'tokens.db')
        # Run migrations against a real on-disk DB so the helpers can
        # connect through services.database.get_db.
        # Patch the config object services.database actually holds, not
        # whatever `import config` returns now: a re-imported config module
        # would leave the shared test DB in use (PASS-59-513).
        from services import database
        monkeypatch.setattr(database.config, 'DB_PATH', db_path)
        conn = sqlite3.connect(db_path)
        conn.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, role TEXT)")
        conn.execute("INSERT INTO users (id, role) VALUES (1, 'admin'), (2, 'editor')")
        conn.commit()
        migrations.apply_pending(conn)
        conn.close()
        return db_path

    def test_psn_save_and_load_round_trip(self, isolated_db):
        from services.platform_tokens import save_tokens, load_tokens
        save_tokens(1, 'psn', {'access_token': 'abc', 'refresh_token': 'def'})
        got = load_tokens(1, 'psn')
        assert got == {'access_token': 'abc', 'refresh_token': 'def'}

    def test_tokens_isolated_between_users(self, isolated_db):
        from services.platform_tokens import save_tokens, load_tokens
        save_tokens(1, 'psn', {'access_token': 'admin_token'})
        save_tokens(2, 'psn', {'access_token': 'editor_token'})
        assert load_tokens(1, 'psn') == {'access_token': 'admin_token'}
        assert load_tokens(2, 'psn') == {'access_token': 'editor_token'}

    def test_tokens_isolated_between_platforms(self, isolated_db):
        from services.platform_tokens import save_tokens, load_tokens
        save_tokens(1, 'psn', {'a': 1})
        save_tokens(1, 'xbox', {'b': 2})
        assert load_tokens(1, 'psn') == {'a': 1}
        assert load_tokens(1, 'xbox') == {'b': 2}

    def test_clear_tokens_removes_row(self, isolated_db):
        from services.platform_tokens import save_tokens, load_tokens, clear_tokens
        save_tokens(1, 'psn', {'access_token': 'abc'})
        clear_tokens(1, 'psn')
        assert load_tokens(1, 'psn') is None

    def test_save_with_no_user_id_is_noop(self, isolated_db):
        """Defence-in-depth: a misconfigured caller that passes user_id=None
        must not write a row that would later be ambiguous to read."""
        from services.platform_tokens import save_tokens, load_tokens
        save_tokens(None, 'psn', {'access_token': 'abc'})
        # Nothing to load for any real user.
        assert load_tokens(1, 'psn') is None


# =============================================================================
# 24.8 — broadened SecretRedactor
# =============================================================================

class TestSecretRedactorBroadened:
    def test_api_key_field_redacted(self):
        # SEC-1: do NOT use a real-looking key prefix (`AIzaSy…`). The
        # redactor fires on the `api_key=` field-name trigger, not on the
        # value's shape, so any 36-char token reproduces the test.
        from services.log_redactor import redact
        fake_key = "FAKE_API_KEY_ABCDEFGHIJKLMNOPQRSTUVWXYZ01234567"
        s = f"Scraper config: api_key={fake_key}"
        redacted = redact(s)
        assert fake_key not in redacted
        assert '<redacted' in redacted

    def test_npsso_field_redacted(self):
        from services.log_redactor import redact
        # NPSSO-ish 64-char token
        tok = 'A' * 64
        s = f"psn.npsso: {tok} (from settings)"
        redacted = redact(s)
        assert tok not in redacted

    def test_unrelated_long_strings_not_redacted(self):
        """A 40-char git commit SHA in free text should stay visible as
        long as it's not preceded by a sensitive field name. False
        positives defeat the purpose of log grep."""
        from services.log_redactor import redact
        # Alphanumeric hash that wouldn't trigger the hex-only rule.
        s = "Refactored MergePolicy in commit marker AbcDefGhIjKlMnOpQrStUvWxYz123456789"
        redacted = redact(s)
        # Not asserting the token survives — the broad hex fallback or
        # other rules might still hit it. Assert that the sensitive-field
        # rule didn't fire (no "<redacted-token>" in output).
        assert "commit marker" in redacted
        # The long token itself must survive: a redactor that wipes every
        # long alphanumeric run would drop it.
        assert "AbcDefGhIjKlMnOpQrStUvWxYz123456789" in redacted


# =============================================================================
# 22.7 — destructive-endpoint coverage (unblocked by 24.5)
# =============================================================================

class TestDestructiveEndpointsRequireAuth:
    """Smoke tests that the destructive endpoints reject unauthenticated
    callers. Paired with the 24.5 source-level check above, this gives
    us a two-level guarantee: the decorator is correct AND it fires."""

    @pytest.mark.parametrize("path", [
        '/api/delete-game/1',
        '/api/rename-rom/1',
        '/api/delete-screenshot/1',
    ])
    def test_destructive_endpoint_rejects_unauthenticated(
            self, anon_client, assert_sign_in_refused, path):
        # anon_client gets past the CSRF and setup checks, so only
        # @editor_required can refuse this (PASS-59-288).
        resp = anon_client.post(path, json={}, follow_redirects=False)
        assert_sign_in_refused(resp, path)

    def test_rename_rom_rejects_path_traversal_in_filename(self):
        """Functional: the safe_filename primitive (which the rename-rom
        route delegates to) must reject path-traversal and separator inputs.
        Stronger than source-grep — this exercises the validator behavior
        directly."""
        from services.security import safe_filename
        # The validator returns None for unsafe inputs.
        assert safe_filename('../etc/passwd') is None, (
            "Pass 32.5 — safe_filename must reject `..` traversal"
        )
        assert safe_filename('foo/bar.zip') is None, (
            "Pass 32.5 — safe_filename must reject path separators"
        )
        # And accept clean filenames.
        assert safe_filename('legit-rom.zip') == 'legit-rom.zip'
