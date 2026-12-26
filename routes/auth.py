# =============================================================================
# RETRODB - Auth Routes Blueprint
# =============================================================================
# Handles user authentication, login/logout, and user management.
# =============================================================================

from flask import Blueprint, render_template, request, redirect, url_for, flash, session, g
from flask_babel import _
from datetime import datetime, timezone
from zoneinfo import available_timezones
import json
import os
import secrets
import time

import config
from services.database import query, execute, get_db_with_context
from services.api_helpers import handle_api_errors, success, error, json_body, text_field
from scraper.ss_regions import LANGUAGE_REGIONS
from services.i18n import selectable_locales
from services.settings_validators import ALLOWED_THEMES, MUSEUM_VIEWS, validate_settings_value
from services.auth import (
    hash_password, verify_password, needs_rehash, get_user_settings,
    admin_required, login_required, has_permission, VALID_ROLES, session_stamp,
    MIN_PASSWORD_LENGTH,
)
from services.security import (record_login_attempt, release_login_attempt, reserve_login_attempt,
                               safe_filename, validate_settings_path,
                               is_local_path)

bp = Blueprint('auth', __name__)

# PASS-59-295 — the per-user keys in user_settings. They reach the browser
# only as the Scraping tab's keys do, `***<last4>`, and a save that echoes
# that mask keeps the stored key (routes/scraper.py, Pass 26.5).
USER_SECRET_FIELDS = ('ra_api_key', 'psn_npsso', 'steam_api_key')

# 'default' is what a new account stores, and means "no theme of its own".
_SAVEABLE_THEMES = ALLOWED_THEMES | {'default'}


def mask_user_keys(settings):
    """A copy of a user_settings dict with USER_SECRET_FIELDS masked."""
    from routes.scraper import mask_api_key
    masked = dict(settings or {})
    for field in USER_SECRET_FIELDS:
        masked[field] = mask_api_key(masked.get(field))
    return masked


def _password_too_short(password):
    """The 422 answer for a password under MIN_PASSWORD_LENGTH, else None.
    Every route in this file that sets a password calls this one; app.py's
    first-run setup checks MIN_PASSWORD_LENGTH itself. The msgid names the
    length for translators; MIN_PASSWORD_LENGTH is the number that is checked."""
    if len(password) < MIN_PASSWORD_LENGTH:
        return error(_('Password must be at least 12 characters'), code=422, field='password')
    return None


def _start_session(user_id, password_hash, session_epoch):
    """Rotate the session on an auth boundary and return its new CSRF token.

    Any pre-login state (including an attacker-planted cookie) is discarded:
    Flask has no regenerate(), so clear-then-reset is the equivalent. The
    auth stamp ties the cookie to the password hash and session_epoch, so a
    password change or a sign-out elsewhere ends it. The token is minted here
    because load_user (app.py) already ran against the session just cleared.
    """
    session.clear()
    session['user_id'] = user_id
    session['auth_stamp'] = session_stamp(password_hash, session_epoch)
    session.permanent = True
    session['_csrf_token'] = secrets.token_hex(32)
    return session['_csrf_token']


def _replace_password_hash(user_id, old_hash, new_hash, *, chosen_by_user=False):
    """Store new_hash only while old_hash is still the stored one; False when
    it is not. Hashing takes long enough for an admin's reset to land in
    between, and the reset must win. `chosen_by_user` also ends the forced
    change."""
    flag = ', force_password_change = 0' if chosen_by_user else ''
    with get_db_with_context() as conn:
        return conn.execute(
            f"UPDATE users SET password_hash = ?{flag} WHERE id = ? AND password_hash = ?",
            (new_hash, user_id, old_hash)).rowcount == 1


# =============================================================================
# LOGIN / LOGOUT ROUTES
# =============================================================================

@bp.route('/login')
def login():
    """Login page - shows list of users to select"""
    if g.user:
        return redirect(url_for('dashboard'))
    
    users = query("""
        SELECT u.id, u.username, u.display_name, u.role, us.avatar
        FROM users u LEFT JOIN user_settings us ON u.id = us.user_id
        WHERE u.is_active = 1 ORDER BY u.role, u.username
    """)
    next_url = request.args.get('next', url_for('dashboard'))
    return render_template('login.html', users=users, next_url=next_url)


@bp.route('/api/login', methods=['POST'])
def api_login():
    """Process login — Pass 24.1: every role now requires a password. The
    prior passwordless branch for editor/viewer was a full authentication
    bypass (anyone hitting /api/login could assume any non-admin identity)."""
    # PASS-59-361: JSON only, with the CSRF header like every other POST. A
    # form post is what another site can make a browser send.
    if not request.is_json:
        return error(_('No user selected'), code=400)
    data = json_body()
    user_id = data.get('user_id')
    password = text_field(data, 'password')
    # A user id is a number, or a number sent as text by the login form.
    if isinstance(user_id, bool) or not isinstance(user_id, (int, str, type(None))):
        return error(_('No user selected'), code=400)

    # Rate limit login attempts. The attempt is counted as a failure up front,
    # so simultaneous guesses cannot all pass the check; a request that is not
    # a wrong guess hands it back (PASS-59-438).
    client_ip = request.remote_addr or '127.0.0.1'
    if not reserve_login_attempt(client_ip):
        return error(_('Too many login attempts. Please try again later.'), 429)

    if not user_id:
        release_login_attempt(client_ip)
        return error(_('No user selected'), code=400)

    user = query("SELECT * FROM users WHERE id = ? AND is_active = 1", (user_id,), one=True)

    if not user:
        return error(_('User not found'), code=404)

    # Pass 24.1 — every role requires a password.
    if not user['password_hash']:
        # Legacy editor/viewer account created before Pass 24. Refuse the
        # login until an admin sets a password via User Management. We
        # deliberately do NOT silently authenticate — that's the bug we
        # came here to fix.
        return error(
            _('This account has no password set. Ask an administrator to set one.'),
            code=403,
        )
    if not password:
        release_login_attempt(client_ip)
        return error(_('Password required'), code=401, needs_password=True)
    if not verify_password(password, user['password_hash']):
        return error(_('Invalid password'), code=401)
    release_login_attempt(client_ip)

    # Migrate legacy (pre-v2.84.0) password hash to current OWASP floor.
    # We have the plaintext here, so this is the natural rehash point.
    password_hash = user['password_hash']
    if needs_rehash(password_hash):
        new_hash = hash_password(password)
        if _replace_password_hash(user['id'], password_hash, new_hash):
            password_hash = new_hash

    # Login successful. The per-IP failure count is NOT cleared: it ends with
    # its window. Clearing it let any household account holder reset the
    # counter at will -- four guesses against `admin`, one successful login
    # as themselves, repeat forever -- the viewer-to-admin escalation the
    # threat model puts in scope (auth.md §9).

    # Pass 24.2 — rotate the session on the auth boundary.
    csrf_token = _start_session(user['id'], password_hash, user['session_epoch'])

    # Update last login
    execute("UPDATE users SET last_login = ? WHERE id = ?", (datetime.now(timezone.utc).isoformat(), user['id']))

    next_url = text_field(data, 'next') or url_for('dashboard')
    # Open redirect: only a path on this site (CVE-2023-49438 family).
    if not is_local_path(next_url):
        next_url = url_for('dashboard')
    # Pass 24.3 is handled by the app.py::check_force_password_change
    # before_request hook — if force_password_change=1 the next request
    # under this session will be intercepted and rendered as the
    # force-change-password template regardless of next_url, so we don't
    # need a special branch here.
    # Return the fresh CSRF token so a client that stashed a pre-login one
    # (e.g. from the /login GET) can refresh it without a GET round-trip.
    return success(redirect=next_url, csrf_token=csrf_token)


@bp.route('/logout', methods=['POST'])
def logout():
    """Log out current user.

    PASS-59-361: a POST with the CSRF token (another site could sign you out
    with a GET), and it raises the account's session_epoch, so a copy of
    the cookie stops working too. That signs the account out on every
    device (user, 2026-12-07).

    Pass 33.6: clear the whole session on logout. The old `session.pop` of
    just `user_id` (and later `oauth_state_xbox` per 31.9) left the CSRF
    token, `permanent` flag, and any other ambient state in the cookie,
    which survived into the next login. `session.clear()` wipes everything
    atomically; the next request cycles a fresh CSRF token via
    app.py's load_user hook.
    """
    if g.get('user'):
        execute("UPDATE users SET session_epoch = COALESCE(session_epoch, 0) + 1 WHERE id = ?",
                (g.user['id'],))
    session.clear()
    flash(_('You have been logged out'), 'info')
    return redirect(url_for('auth.login'))


# =============================================================================
# USER MANAGEMENT API ROUTES (Admin only)
# =============================================================================

@bp.route('/api/users')
@admin_required
def api_list_users():
    """List all users (admin only)"""
    users = query("""
        SELECT u.id, u.username, u.display_name, u.role, u.created_at, u.last_login, u.is_active,
               us.rpcs3_trophy_path, us.ra_username
        FROM users u
        LEFT JOIN user_settings us ON u.id = us.user_id
        ORDER BY u.role, u.username
    """)
    return success(users=[dict(u) for u in users])


@bp.route('/api/users/create', methods=['POST'])
@admin_required
@handle_api_errors
def api_create_user():
    """Create a new user (admin only)"""
    data = json_body()
    username = text_field(data, 'username').strip()
    display_name = text_field(data, 'display_name').strip() or username
    role = data.get('role', 'viewer')

    if not username:
        return error(_('Username is required'), code=400)

    if role not in VALID_ROLES:
        return error(_('Invalid role'), code=422, field='role')

    # Check if username already exists
    existing = query("SELECT id FROM users WHERE username = ?", (username,), one=True)
    if existing:
        return error(_('Username already exists'), code=409)

    # The admin types the first password; the user replaces it at first
    # sign-in (the force-change flow, as after an admin reset). There is
    # no default password: a fixed one let anyone sign in to a new account.
    # Kept as typed (PASS-59-360): sign-in does not strip.
    raw_password = text_field(data, 'password')
    too_short = _password_too_short(raw_password)
    if too_short:
        return too_short
    password_hash = hash_password(raw_password)
    must_change = 1

    # The account and its settings row in one transaction: neither alone.
    with get_db_with_context() as conn:
        user_id = conn.execute("""
            INSERT INTO users (username, display_name, password_hash, role, force_password_change)
            VALUES (?, ?, ?, ?, ?)
        """, (username, display_name, password_hash, role, must_change)).lastrowid
        conn.execute("INSERT INTO user_settings (user_id) VALUES (?)", (user_id,))

    return success(user_id=user_id,
                   message=_('User "%(name)s" created successfully', name=username))


@bp.route('/api/users/<int:user_id>/update', methods=['POST'])
@admin_required
def api_update_user(user_id):
    """Update a user (admin only)"""
    data = json_body()

    user = query("SELECT * FROM users WHERE id = ?", (user_id,), one=True)
    if not user:
        return error(_('User not found'), code=404)
    if 'role' in data and data['role'] not in VALID_ROLES:
        return error(_('Invalid role'), code=422, field='role')

    # The last active admin cannot be demoted or deactivated: nobody would be
    # left who can manage users or settings. The delete route applies the same
    # rule (_is_last_active_admin). Checked again with the write, below.
    demoted = 'role' in data and data['role'] != 'admin'
    deactivated = 'is_active' in data and not data['is_active']

    updates = []
    params = []
    
    if 'display_name' in data:
        updates.append('display_name = ?')
        params.append(text_field(data, 'display_name'))
    
    if 'role' in data:
        updates.append('role = ?')
        params.append(data['role'])
    
    if 'is_active' in data:
        updates.append('is_active = ?')
        params.append(1 if data['is_active'] else 0)
    if deactivated:
        # A cookie from before must not work again if the account is
        # reactivated within its lifetime.
        updates.append('session_epoch = COALESCE(session_epoch, 0) + 1')
    
    raw_password = text_field(data, 'new_password')
    if raw_password:
        too_short = _password_too_short(raw_password)
        if too_short:
            return too_short
        updates.append('password_hash = ?')
        params.append(hash_password(raw_password))
        # Pass 33.4: admin-reset passwords must trigger a force-change on
        # the next login (OWASP ASVS). Admin can opt out of the forced
        # change by passing `skip_force_change: true` (e.g. re-issuing
        # one's own password during troubleshooting).
        if not data.get('skip_force_change'):
            updates.append('force_password_change = ?')
            params.append(1)

    if updates:
        params.append(user_id)
        with get_db_with_context() as conn:
            # One write lock over the count and the change, so two admins
            # demoting each other at once cannot both pass (PASS-59-438).
            conn.execute('BEGIN IMMEDIATE')
            if (demoted or deactivated) and _is_last_active_admin(conn, user_id):
                conn.rollback()
                return error(_('The last admin must stay an active admin'), code=403)
            conn.execute(f"UPDATE users SET {', '.join(updates)} WHERE id = ?", params)

    if 'is_active' in data and not data['is_active']:
        # Their RA token must not stay in the shared emulator files (PASS-59-240).
        from services import ra_sign_in
        ra_sign_in.sign_out(user_id)

    return success(message='User updated successfully')


@bp.route('/api/users/<int:user_id>/delete', methods=['POST'])
@admin_required
@handle_api_errors
def api_delete_user(user_id):
    """Delete a user (admin only)"""
    user = query("SELECT * FROM users WHERE id = ?", (user_id,), one=True)
    if not user:
        return error(_('User not found'), code=404)

    # Can't delete yourself
    if g.user['id'] == user_id:
        return error(_('Cannot delete your own account'), code=403)

    # Can't delete the last admin. Checked here before the avatar is looked up
    # or anyone is signed out, and again with the delete itself, by the same
    # rule the update route uses.
    with get_db_with_context() as conn:
        if _is_last_active_admin(conn, user_id):
            return error(_('Cannot delete the last admin user'), code=403)

    # Custom avatar file, removed only once the rows are gone.
    avatar_path = None
    user_settings = get_user_settings(user_id)
    if user_settings:
        avatar = dict(user_settings).get('avatar', '')
        if avatar and not avatar.startswith('default_'):
            clean_name = safe_filename(avatar)
            if clean_name:
                avatar_path = os.path.join(config.IMAGE_PATH, 'avatars', clean_name)

    # Before the rows go: sign-out reads the RA username from the user's own
    # token record, and takes it out of the shared emulator files (PASS-59-240).
    from services import ra_sign_in
    ra_sign_in.sign_out(user_id)
    if not _delete_user_and_owned_rows(user_id):
        return error(_('Cannot delete the last admin user'), code=403)
    if avatar_path and os.path.isfile(avatar_path):
        os.remove(avatar_path)
    # Any leftover upload under the avatar naming scheme (another extension).
    _delete_custom_avatar(user_id)
    return success(message='User deleted successfully')


def _is_last_active_admin(conn, user_id):
    """True when user_id is the only active admin. Call it inside BEGIN
    IMMEDIATE, so no other request can change the count before this one's
    write (PASS-59-438)."""
    row = conn.execute("SELECT role, is_active FROM users WHERE id = ?",
                       (user_id,)).fetchone()
    if not row or row['role'] != 'admin' or not row['is_active']:
        return False
    count = conn.execute("SELECT COUNT(*) FROM users "
                         "WHERE role = 'admin' AND is_active = 1").fetchone()[0]
    return count <= 1


def _delete_user_and_owned_rows(user_id):
    """Delete a user and every row they own, in one transaction (Pass 59.76).
    Returns False, deleting nothing, when the user is the last active admin.

    The per-user tables are read from the schema — every table with a
    `user_id` or `owner_id` column — so a new one cannot be missed the way the
    old two-table delete missed them. Rows elsewhere that reference an owned
    row without ON DELETE CASCADE (psn_trophies -> psn_games) go first, or the
    owned row's delete fails its FOREIGN KEY check.
    """
    with get_db_with_context() as conn:
        conn.execute('BEGIN IMMEDIATE')
        if _is_last_active_admin(conn, user_id):
            conn.rollback()
            return False
        tables = [r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' "
            "AND name NOT LIKE 'sqlite_%' AND name != 'users'")]
        owned = []
        for t in tables:
            cols = {r[1] for r in conn.execute(f"PRAGMA table_info('{t}')")}
            owned += [(t, c) for c in ('user_id', 'owner_id') if c in cols]
        owned_names = {t for t, _c in owned}
        for child in tables:
            for fk in conn.execute(f"PRAGMA foreign_key_list('{child}')"):
                parent, frm, to, on_delete = fk[2], fk[3], fk[4], fk[6]
                if parent not in owned_names or on_delete == 'CASCADE':
                    continue
                for t, c in owned:
                    if t == parent:
                        conn.execute(
                            f"DELETE FROM {child} WHERE {frm} IN "
                            f"(SELECT {to or 'rowid'} FROM {parent} WHERE {c} = ?)",
                            (user_id,))
        for t, c in owned:
            conn.execute(f"DELETE FROM {t} WHERE {c} = ?", (user_id,))
        conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
        conn.commit()
    return True


@bp.route('/api/users/settings', methods=['GET', 'POST'])
def api_user_settings():
    """Get or update current user's settings"""
    if not g.user:
        # 401 for an anonymous caller (api-contracts.md §3, Pass 49.5).
        return error(_('Not logged in'), 401)

    if request.method == 'GET':
        settings = get_user_settings(g.user['id'])
        if settings:
            return success(settings=mask_user_keys(dict(settings)))
        return success(settings={})
    
    # POST - update settings. A body that is not a JSON object yields an empty
    # dict ("No changes made"); a list would otherwise pass the membership
    # tests below and fail on data[field] (PASS-59-438).
    data = json_body()

    updates = []
    params = []

    # Pass 33.2: `avatar` is deliberately omitted from this allowlist. The
    # avatar field is owned by the dedicated upload flow
    # (api_upload_avatar / api_remove_avatar), which writes a sanitized
    # filename via safe_filename(). Accepting a free-form `avatar` value
    # here would let any authenticated user POST
    # `{"avatar": "../../.secret_key"}` and have the resulting DB value
    # reconstructed verbatim into `os.path.join(IMAGE_PATH, 'avatars',
    # clean_name)` — anyone downstream that re-derives a path from that
    # stored string inherits the traversal.
    allowed_fields = [
        'rpcs3_trophy_path', 'ra_username', 'ra_api_key', 'theme_preference',
        'items_per_page', 'psn_username', 'psn_npsso', 'timezone',
        'locale_preference', 'steam_api_key', 'steam_id', 'notification_timeouts',
        'read_languages', 'hide_scanlines', 'museum_view',
    ]

    # Stored as given, so a list or an object is refused here, not by SQLite
    # or a membership test.
    for field in ('ra_username', 'ra_api_key', 'psn_username', 'psn_npsso', 'steam_api_key',
                  'theme_preference', 'locale_preference', 'museum_view', 'timezone'):
        if data.get(field) is not None and not isinstance(data[field], str):
            return error(_('Invalid value'), code=422, field=field)
    per_page = data.get('items_per_page')
    if per_page is not None and (isinstance(per_page, bool) or not isinstance(per_page, int)):
        return error(_('Invalid value'), code=422, field='items_per_page')

    # The languages boxes and titles are chosen in; only people who scrape
    # have a say. Stored as comma-separated codes; empty means the screen
    # language (scraper.ss_regions.reading_languages).
    if 'read_languages' in data:
        codes = data['read_languages']
        if not has_permission('scrape'):
            return error(_('Only people who can scrape choose these languages.'),
                         code=403, field='read_languages')
        if (not isinstance(codes, list)
                or not all(isinstance(c, str) and c in LANGUAGE_REGIONS for c in codes)):
            return error(_('Invalid language'), code=422, field='read_languages')
        data['read_languages'] = ','.join(dict.fromkeys(codes))

    # PASS-59-253 — the Steam sync job takes the number as it is stored.
    if 'steam_id' in data:
        data['steam_id'] = str(data['steam_id'] or '').strip()
        if data['steam_id'] and not data['steam_id'].isdigit():
            return error(_('Steam ID must be the number, not a profile name.'),
                         code=422, field='steam_id')

    # Pass 43.1 — validate the locale at request time (not against a frozen
    # snapshot) so a catalog added after process start is accepted and a
    # removed one cannot be persisted.
    # PASS-59-94 — the pseudolocale is accepted from admins only.
    if ('locale_preference' in data and data['locale_preference']
            not in selectable_locales(has_permission('manage_settings'))):
        return error(_('Invalid locale'), code=422, field='locale_preference')

    # PASS-59-438 — a time zone the server knows, as the setup wizard checks;
    # empty falls back to UTC.
    if data.get('timezone') and data['timezone'] not in available_timezones():
        return error(_('Unknown time zone'), code=422, field='timezone')

    # Pass 59.38 — the stored theme is emitted into every page's FOUC script,
    # so only a known theme key may be saved.
    if 'theme_preference' in data and data['theme_preference'] not in _SAVEABLE_THEMES:
        return error(_('Invalid theme'), code=422, field='theme_preference')

    # PASS-59-342 — the scan-line switch stores 1 or 0.
    if 'hide_scanlines' in data:
        if not isinstance(data['hide_scanlines'], bool):
            return error(_('Invalid value'), code=422, field='hide_scanlines')
        data['hide_scanlines'] = int(data['hide_scanlines'])

    # PASS-59-181 — the museum view this person picked.
    if 'museum_view' in data and data['museum_view'] not in MUSEUM_VIEWS:
        return error(_('Invalid value'), code=422, field='museum_view')

    # PASS-59-311 — a person's own message times, held to the household
    # setting's rules; the column stores them as JSON.
    if 'notification_timeouts' in data:
        ok, _reason, cleaned = validate_settings_value('notification_timeouts',
                                                       data['notification_timeouts'])
        if not ok:
            return error(_('Notification times must be whole seconds from 1 to 60.'),
                         code=422, field='notification_timeouts')
        data['notification_timeouts'] = json.dumps(cleaned)

    # PASS-59-118 — the same check the global RPCS3 path gets in settings.
    if 'rpcs3_trophy_path' in data:
        ok, result = validate_settings_path(data['rpcs3_trophy_path'], allow_empty=True)
        if not ok:
            # The reasons tell which folders exist on the server, so only
            # an admin reads them.
            message = (_('Invalid RPCS3 trophy folder: %(reason)s') % {'reason': result}
                       if has_permission('manage_settings')
                       else _('That folder cannot be used as your RPCS3 trophy folder.'))
            return error(message, code=422, field='rpcs3_trophy_path')
        data['rpcs3_trophy_path'] = result

    # A key box left showing its mask means "unchanged" (PASS-59-295).
    from routes.scraper import is_masked_sentinel
    for field in USER_SECRET_FIELDS:
        if isinstance(data, dict) and is_masked_sentinel(data.get(field)):
            del data[field]

    for field in allowed_fields:
        if field in data:
            updates.append(f'{field} = ?')
            params.append(data[field])

    if updates:
        # A changed NPSSO ends the cached PSN session, so the next connection
        # signs in with the new token instead of the old session (PASS-59-111).
        npsso_changed = False
        if 'psn_npsso' in data:
            old = get_user_settings(g.user['id'])
            npsso_changed = (old['psn_npsso'] if old else None) != data['psn_npsso']
        params.append(g.user['id'])
        # VD-L19 — an account with no settings row would otherwise match
        # nothing and still answer 200.
        execute("INSERT OR IGNORE INTO user_settings (user_id) VALUES (?)", (g.user['id'],))
        execute(f"UPDATE user_settings SET {', '.join(updates)} WHERE user_id = ?", params)
        if npsso_changed:
            from services.psn_client import clear_psn_tokens
            clear_psn_tokens(g.user['id'])
        return success(message='Settings updated')

    return success(message='No changes made')


@bp.route('/api/profile/password', methods=['POST'])
def api_change_password():
    """Change current user's password (any authenticated role — Pass 24.1)."""
    if not g.user:
        return error(_('Not logged in'), 401)

    # Pass 41.1.B — bucket on (ip, user_id), not bare IP.  The legacy
    # IP-only bucket was shared with /api/login, so 5 failed
    # change-password attempts from user A on a shared LAN locked out
    # /api/login for every other user on that LAN.  Per-(ip, user)
    # buckets isolate the change-password counter from /api/login AND
    # from other users.  Same MAX_ATTEMPTS budget as Pass 24.4.
    client_ip = request.remote_addr or '127.0.0.1'
    user_id = g.user['id']
    rl_bucket = f"{client_ip}:cpw:{user_id}"
    if not reserve_login_attempt(rl_bucket):
        return error(_('Too many attempts. Please try again later.'), 429)

    data = json_body()
    current_password = text_field(data, 'current_password')
    new_password = text_field(data, 'new_password')

    if not new_password:
        release_login_attempt(rl_bucket)
        return error(_('New password is required'), code=400)

    too_short = _password_too_short(new_password)
    if too_short:
        release_login_attempt(rl_bucket)
        return too_short

    # Verify current password (a wrong one stays counted)
    user = query("SELECT password_hash, session_epoch FROM users WHERE id = ?", (user_id,), one=True)
    if not user or not verify_password(current_password, user['password_hash']):
        return error(_('Current password is incorrect'), code=403)

    # Update password and clear force_password_change flag
    new_hash = hash_password(new_password)
    if not _replace_password_hash(user_id, user['password_hash'], new_hash, chosen_by_user=True):
        return error(_('Current password is incorrect'), code=403)

    record_login_attempt(rl_bucket, True)

    # Pass 33.5 — OWASP ASVS V3.7. A credentials-change is a
    # session-rotation boundary: a hijacked cookie that reaches this path
    # must not keep its authenticated state, and concurrent sessions of
    # the same account must be invalidated. The fresh CSRF token lets the
    # client keep POSTing without a GET round-trip.
    csrf_token = _start_session(user_id, new_hash, user['session_epoch'])
    return success(message='Password changed successfully', csrf_token=csrf_token)


@bp.route('/api/profile/force-change-password', methods=['POST'])
def api_force_change_password():
    """Change password when forced (a new account, or after an admin reset)"""
    if not g.user:
        return error(_('Not logged in'), 401)

    if not g.user.get('force_password_change'):
        return error(_('Password change not required'), code=400)

    data = json_body()
    new_password = text_field(data, 'new_password')

    if not new_password:
        return error(_('New password is required'), code=400)

    too_short = _password_too_short(new_password)
    if too_short:
        return too_short

    # Update password and clear force flag
    new_hash = hash_password(new_password)
    user_id = g.user['id']
    if not _replace_password_hash(user_id, g.user['password_hash'], new_hash, chosen_by_user=True):
        # Reset again meanwhile: this session has ended with the old password.
        return error(_('Not logged in'), 401)

    # Pass 33.5 — same session-rotation contract as api_change_password.
    # force-change-password is the first place a user touches after a
    # first sign-in or an admin-reset one; rotating here means the original
    # bootstrap cookie cannot be replayed after the password is set.
    csrf_token = _start_session(user_id, new_hash, g.user.get('session_epoch'))
    return success(message='Password changed successfully', csrf_token=csrf_token)


# =============================================================================
# AVATAR ROUTES
# =============================================================================

ALLOWED_AVATAR_EXTENSIONS = {'jpg', 'jpeg', 'png', 'gif', 'webp'}
MAX_AVATAR_SIZE = 2 * 1024 * 1024  # 2MB


def _delete_custom_avatar(user_id, keep=None):
    """Delete a user's custom avatar files, except the one named `keep`."""
    avatars_dir = os.path.join(config.IMAGE_PATH, 'avatars')
    for ext in ALLOWED_AVATAR_EXTENSIONS:
        name = f'user_{user_id}_avatar.{ext}'
        path = os.path.join(avatars_dir, name)
        if name != keep and os.path.isfile(path):
            os.remove(path)


@bp.route('/api/users/avatar', methods=['POST'])
@login_required
def api_upload_avatar():
    """Upload a custom avatar image"""
    if 'avatar' not in request.files:
        return error(_('No file provided'), code=400)

    file = request.files['avatar']
    if not file.filename:
        return error(_('No file selected'), code=400)

    # Validate extension
    ext = file.filename.rsplit('.', 1)[-1].lower() if '.' in file.filename else ''
    if ext not in ALLOWED_AVATAR_EXTENSIONS:
        return error(_('Invalid file type. Allowed: jpg, png, gif, webp'), code=415)

    # Read file data and check size
    file_data = file.read()
    if len(file_data) > MAX_AVATAR_SIZE:
        return error(_('File too large. Maximum size is 2MB'), code=413)

    filename = f"user_{g.user['id']}_avatar.{ext}"
    avatar_path = os.path.join(config.IMAGE_PATH, 'avatars', filename)

    # Pass 33.7 — Pillow is a hard dependency for avatar uploads. Without
    # it we have only extension validation, and a `.png`-renamed PHP / JSP
    # / ASP payload would persist verbatim on a proxied deploy that hands
    # `static/images/avatars/` to an interpreter. Pillow is pinned in
    # requirements.txt / requirements.lock, so ImportError is now a fatal
    # 500 rather than a quiet fallback.
    try:
        from PIL import Image
    except ImportError:
        return error(
            _('Avatar uploads require Pillow; please ask the operator to '
              'install the project requirements.'),
            code=500,
        )
    import io
    from services.image_utils import ALLOWED_IMAGE_FORMATS
    try:
        # verify() consumes the stream, so open a fresh BytesIO for the
        # actual processing step afterwards.
        with Image.open(io.BytesIO(file_data), formats=ALLOWED_IMAGE_FORMATS) as _probe:
            _probe.verify()
        img = Image.open(io.BytesIO(file_data), formats=ALLOWED_IMAGE_FORMATS)
        img = img.convert('RGB') if ext in ('jpg', 'jpeg') else img.convert('RGBA')
        img.thumbnail((200, 200), Image.LANCZOS)
        # Saved whole or not at all, so a failed save keeps the current one
        # (PASS-59-373).
        from services.image_utils import _atomic_save
        _atomic_save(img, avatar_path, Image.registered_extensions()[f'.{ext}'], quality=90)
    except Exception:
        # PIL.verify() failed or decode error — treat as invalid upload.
        return error(_('Invalid image file'), code=422)

    # Update user settings. An account with no settings row would otherwise
    # match nothing and still answer 200.
    execute("INSERT OR IGNORE INTO user_settings (user_id) SELECT id FROM users WHERE id = ?",
            (g.user['id'],))
    execute("UPDATE user_settings SET avatar = ? WHERE user_id = ?", (filename, g.user['id']))
    # Only now that the new picture is saved and named does the old one go, so
    # a rejected upload or a failed write keeps it (PASS-59-248).
    _delete_custom_avatar(g.user['id'], keep=filename)

    cache_bust = int(time.time())
    avatar_url = f'/static/images/avatars/{filename}?t={cache_bust}'
    return success(avatar_url=avatar_url)


@bp.route('/api/users/avatar/remove', methods=['POST'])
@login_required
def api_remove_avatar():
    """Remove current user's avatar (reset to role emoji)"""
    user_settings = get_user_settings(g.user['id'])
    if user_settings:
        avatar = dict(user_settings).get('avatar', '')
        if avatar and not avatar.startswith('default_'):
            _delete_custom_avatar(g.user['id'])

    execute("UPDATE user_settings SET avatar = '' WHERE user_id = ?", (g.user['id'],))
    return success()
