# =============================================================================
# RETRODB - Authentication Service
# =============================================================================
# Provides user authentication, authorization, and session management.
# Includes decorators for protecting routes based on login status and roles.
# =============================================================================

import hashlib
import hmac
import secrets
from functools import wraps
from flask_babel import gettext as _
from flask import current_app, g, session, redirect, url_for, flash, request

from services.database import query

# The names other modules import from here. The database helpers this file
# imports (`query`) are not part of it.
__all__ = (
    'hash_password', 'verify_password', 'needs_rehash', 'MIN_PASSWORD_LENGTH',
    'count_stale_password_hashes',
    'get_current_user', 'get_user_settings', 'session_stamp', 'get_user_ra_credentials',
    'has_permission', 'login_required', 'permission_required',
    'admin_required', 'editor_required',
    'ROLE_PERMISSIONS', 'VALID_ROLES', 'ROLE_ICONS', 'role_icon',
)


# =============================================================================
# ROLE PERMISSIONS
# =============================================================================

# Pass 45.1 — `track_progress` is granted to every signed-in role.
# Marking your own copy as played/100% and recording last-viewed timestamps
# are self-tracking actions that have nothing to do with editing the
# library; the indie-review caught Pass 41.9.A introducing the permission
# on /api/game/<id>/track-view + /completion without granting it to anyone,
# rendering both endpoints unreachable in production.
ROLE_PERMISSIONS = {
    'admin': {
        'view', 'edit', 'delete_metadata', 'delete_rom', 'scrape',
        'manage_users', 'manage_settings', 'system_functions',
        'launch', 'track_progress',
    },
    'editor': {
        'view', 'edit', 'delete_metadata', 'scrape',
        'launch', 'track_progress',
    },
    'player': {
        'view', 'launch', 'track_progress',
    },
    'viewer': {
        'view', 'track_progress',
    },
}

# The role values user create/update accept, so routes/auth.py does not
# re-list the keys. It says nothing about who may do what: a new role needs a
# ROLE_PERMISSIONS entry, and admin_required, editor_required (admin or
# editor only), the settings route's admin check and several templates name
# roles themselves, so a new role passes none of those until each is edited.
VALID_ROLES = tuple(ROLE_PERMISSIONS.keys())

# The picture a user without an avatar gets, by role. The role_icon Jinja
# global (app.py) is the one place templates read it; a role not listed here
# (viewer, player) gets the default.
ROLE_ICONS = {'admin': '👑', 'editor': '✏️'}
DEFAULT_ROLE_ICON = '👤'


def role_icon(role):
    """The emoji shown for a user with no avatar."""
    return ROLE_ICONS.get(role, DEFAULT_ROLE_ICON)


# =============================================================================
# PASSWORD HASHING
# =============================================================================

# OWASP 2026 Password Storage Cheat Sheet floor for PBKDF2-SHA256.
# Bumped from the pre-v2.84.0 value of 100,000 — still far below the Argon2id
# target but a no-dependency-change upgrade. Legacy 100k hashes are rehashed
# on next successful login (see needs_rehash() + api_login).
PBKDF2_ITERATIONS = 600_000

# The shortest password any route accepts (OWASP 2026 floor for accounts
# without MFA). Counted as typed: sign-in does not strip, so neither does this.
MIN_PASSWORD_LENGTH = 12


def hash_password(password, iterations=PBKDF2_ITERATIONS):
    """
    Hash a password with salt using PBKDF2-SHA256.

    Args:
        password: Plain text password
        iterations: PBKDF2 iteration count (defaults to current OWASP floor)

    Returns:
        str: Salted hash in format "pbkdf2:<iters>:<salt>:<hash>"
    """
    salt = secrets.token_hex(16)
    hash_obj = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), iterations)
    return f"pbkdf2:{iterations}:{salt}:{hash_obj.hex()}"


def verify_password(password, password_hash):
    """
    Verify a password against its stored hash.

    Accepts both the current format ("pbkdf2:<iters>:<salt>:<hash>") and the
    legacy pre-v2.84.0 format ("<salt>:<hash>", fixed at 100,000 iterations).
    Legacy hashes stay verifiable so existing users aren't locked out; they
    get upgraded to the current format the next time they log in (see
    needs_rehash() + the migrate-on-login branch in routes/auth.py::api_login).

    Args:
        password: Plain text password to verify
        password_hash: Stored hash string

    Returns:
        bool: True if password matches, False otherwise
    """
    try:
        parts = password_hash.split(':')
        if len(parts) == 4 and parts[0] == 'pbkdf2':
            iterations = int(parts[1])
            salt = parts[2]
            stored_hash = parts[3]
        elif len(parts) == 2:
            iterations = 100_000
            salt, stored_hash = parts
        else:
            return False
        hash_obj = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), iterations)
        return hmac.compare_digest(hash_obj.hex(), stored_hash)
    except Exception:
        return False


def count_stale_password_hashes():
    """Return the count of active users whose password_hash is below the
    current OWASP floor (PBKDF2_ITERATIONS) or malformed.

    Pass 41.1.C — needs_rehash() only fires on the next successful login,
    so dormant accounts retain pre-bump 100k-iteration hashes indefinitely.
    Surfacing the count at startup lets an operator force-change long-idle
    accounts (User Management → Reset Password) instead of waiting for
    an organic login that may never come.
    """
    rows = query("SELECT password_hash FROM users WHERE is_active = 1")
    return sum(1 for r in rows if needs_rehash(r['password_hash']))


def needs_rehash(password_hash):
    """
    Return True if the stored hash uses legacy parameters (pre-v2.84.0
    "<salt>:<hash>" format or a pbkdf2 iteration count below the current
    PBKDF2_ITERATIONS floor), or if the hash is malformed. Callers should
    re-hash on next successful login and UPDATE the stored value. Malformed
    hashes get flagged so callers migrate the credential rather than trust
    it forever.
    """
    try:
        parts = password_hash.split(':')
        if len(parts) != 4 or parts[0] != 'pbkdf2':
            return True
        return int(parts[1]) < PBKDF2_ITERATIONS
    except Exception:
        return True


# =============================================================================
# USER SESSION MANAGEMENT
# =============================================================================

def session_stamp(password_hash, epoch=0):
    """The sign-in's tie to the password it was made with (PASS-59-248).

    Stored in the session at sign-in and checked on every request, so a new
    password, set by the user or reset by an admin, signs every other
    session out. Keyed with the app's secret: the session cookie is signed,
    not encrypted, so it must not carry a bare hash of the password hash.

    The account's session_epoch is mixed in too, and sign-out raises it, so
    a cookie copied before sign-out stops working on every device
    (PASS-59-361; user, 2026-12-07: sign out everywhere). Epoch 0 keeps the
    old stamp, so no one is signed out by the upgrade.
    """
    key = current_app.secret_key
    if isinstance(key, str):
        key = key.encode()
    msg = password_hash or ''
    if epoch:
        msg = f"{msg}\x00{int(epoch)}"
    return hmac.new(key, msg.encode(), hashlib.sha256).hexdigest()


def get_current_user():
    """
    Get the currently logged in user from session.
    
    Returns:
        dict: User record or None if not logged in
    """
    user_id = session.get('user_id')
    if user_id:
        # `AND is_active = 1` matters as much here as it does in api_login
        # (routes/auth.py). Without it, deactivating a user hid them from
        # every UI surface while their existing session cookie kept full
        # role privileges for the remaining PERMANENT_SESSION_LIFETIME --
        # and deactivation is the only revocation short of deletion.
        user = query(
            "SELECT * FROM users WHERE id = ? AND is_active = 1",
            (user_id,), one=True,
        )
        # A session from before the password changed, or from before the
        # stamp existed, is signed out (user, 2026-11-05: one sign-out for
        # everyone at the 4.0.0 update is fine).
        if user and hmac.compare_digest(
                session.get('auth_stamp', ''),
                session_stamp(user['password_hash'], user['session_epoch'])):
            return user
    return None


def get_user_settings(user_id):
    """
    Get settings for a specific user.

    Args:
        user_id: Database ID of the user

    Returns:
        dict: User settings record or None
    """
    return query("SELECT * FROM user_settings WHERE user_id = ?", (user_id,), one=True)


def get_user_ra_credentials():
    """Get RetroAchievements credentials for the current user.

    Prefers the logged-in user's per-account credentials from user_settings;
    falls back to the global config.py / settings.json credentials if the user
    hasn't configured their own.

    Returns:
        tuple: (username, api_key). Either may be empty if neither the user
               nor the global config has them set.
    """
    if g.user and g.user_settings:
        try:
            user_username = g.user_settings['ra_username'] or ''
            user_api_key = g.user_settings['ra_api_key'] or ''
            if user_username and user_api_key:
                return user_username, user_api_key
        except (KeyError, TypeError):
            pass

    from scraper.retroachievements import get_ra_credentials
    return get_ra_credentials()


def has_permission(permission):
    """
    Check if current user has a specific permission.
    
    Args:
        permission: Permission name to check (e.g., 'edit', 'delete_rom')
    
    Returns:
        bool: True if user has permission, False otherwise
    """
    # getattr: a template or locale selector can run before load_user has
    # set g.user (PASS-59-94); no user means no permission, not an error.
    user = getattr(g, 'user', None)
    if not user:
        return False
    role = user['role']
    return permission in ROLE_PERMISSIONS.get(role, set())


# =============================================================================
# ROUTE DECORATORS
# =============================================================================

def login_required(f):
    """
    Decorator to require login for a route.

    Pass 41.1.A — the legacy 5-name endpoint allow-list (auth.login,
    auth.api_login, static, help_page, changelog) was removed: any future
    endpoint colliding with one of those names became silently public,
    a footgun the indie-review flagged.  Public pages must simply not
    apply this decorator.

    Usage:
        @app.route('/protected')
        @login_required
        def protected_page():
            return render_template('protected.html')
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not g.user:
            return _deny_unauthenticated()
        return f(*args, **kwargs)
    return decorated_function


def _deny_unauthenticated():
    """Reject a caller with no session, in the shape the caller can read.

    Pass 45.1 established this for `permission_required` and the branch was
    never copied to its three siblings, so 115 `/api/*` routes answered a
    denial with a 302 to /dashboard. `fetch()` follows a redirect
    transparently, so the calling JS saw a 200 carrying dashboard HTML --
    indistinguishable from success, and impossible to handle. Two live
    callers gated on `response.ok` alone and read it as success.

    Hoisted here so the four decorators cannot drift again.
    """
    if request.path.startswith('/api/'):
        from services.api_helpers import error as api_error
        return api_error(_('Authentication required'), 401)
    flash(_('Please log in to access this page'), 'warning')
    # A path, not request.url: api_login's open-redirect check rejects any
    # value with a scheme or host, so an absolute URL always fell back to
    # /dashboard (Pass 59.74).
    next_path = request.script_root + request.path
    if request.query_string:
        next_path += '?' + request.query_string.decode('utf-8', 'replace')
    return redirect(url_for('auth.login', next=next_path))


def _deny_forbidden(flash_message):
    """Reject an authenticated caller who lacks the right, same split.

    `flash_message` is used only on the HTML branch; the JSON branch returns
    one canonical string so a client never has to parse prose to tell a
    permission failure from anything else.
    """
    if request.path.startswith('/api/'):
        from services.api_helpers import error as api_error
        return api_error(
            _('You do not have permission to perform this action'), 403,
        )
    flash(flash_message, 'error')
    return redirect(url_for('dashboard'))


def permission_required(permission):
    """
    Decorator factory to require a specific permission.
    
    Args:
        permission: Permission name required (e.g., 'edit', 'manage_users')
    
    Usage:
        @app.route('/admin-only')
        @permission_required('manage_users')
        def admin_page():
            return render_template('admin.html')
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # Pass 45.1 — /api/* callers need the canonical JSON envelope,
            # not a 302 to /dashboard. Shared with the three sibling
            # decorators via _deny_* since 2026-09-01.
            if not g.user:
                return _deny_unauthenticated()
            if not has_permission(permission):
                return _deny_forbidden(
                    _('You do not have permission to access this feature'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def admin_required(f):
    """
    Decorator to require admin role.
    
    Usage:
        @app.route('/admin')
        @admin_required
        def admin_page():
            return render_template('admin.html')
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not g.user:
            return _deny_unauthenticated()
        if g.user['role'] != 'admin':
            return _deny_forbidden(_('This action requires administrator privileges'))
        return f(*args, **kwargs)
    return decorated_function


def editor_required(f):
    """
    Decorator to require editor or admin role.
    
    Usage:
        @app.route('/edit-game')
        @editor_required
        def edit_game():
            return render_template('edit_game.html')
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not g.user:
            return _deny_unauthenticated()
        if g.user['role'] not in ['admin', 'editor']:
            return _deny_forbidden('This action requires editor privileges')
        return f(*args, **kwargs)
    return decorated_function
