# =============================================================================
# RETRODB - Security Utilities
# =============================================================================
# Shared security functions for path validation, filename sanitization,
# and login rate limiting. Used across all route blueprints.
# =============================================================================

import ntpath
import os
import time
import threading
import logging
import unicodedata
from collections import OrderedDict

logger = logging.getLogger(__name__)

# =============================================================================
# FILENAME & PATH VALIDATION
# =============================================================================

def is_local_path(value):
    """True when `value` is a path on this site that is safe to redirect to:
    one leading "/", not two, and no backslash or control character (a browser
    reads a backslash as "/" and drops a tab or newline, so either can turn a
    path into another host's address)."""
    return (isinstance(value, str)
            and value.startswith('/') and not value.startswith('//')
            and '\\' not in value
            and not any(unicodedata.category(c) == 'Cc' for c in value))


def safe_filename(filename):
    """
    Validate a filename to prevent path traversal.

    Rejects filenames containing '..', '/', '\\', or os.sep.
    Returns the sanitized filename or None if invalid.

    Args:
        filename: User-supplied filename string

    Returns:
        str or None: The filename if safe, None if rejected
    """
    if not filename or not isinstance(filename, str):
        return None
    if '..' in filename or '/' in filename or '\\' in filename:
        logger.warning("Rejected unsafe filename: %r", filename)
        return None
    if os.sep != '/' and os.sep != '\\' and os.sep in filename:
        logger.warning("Rejected unsafe filename: %r", filename)
        return None
    return filename


# Absolute paths that must never be accepted as a user-configurable root:
# assigning any of these to ROM_PATH or ES-DE roots would let media cleanup
# / rescan code traverse the whole system.
_FORBIDDEN_ROOTS = frozenset({
    '/', '/etc', '/boot', '/root', '/proc', '/sys', '/dev',
    '/bin', '/sbin', '/lib', '/lib64', '/usr',
})


def _is_windows_system_path(path, environ):
    """True for the Windows system drive or the Windows folder itself."""
    drive = environ.get('SystemDrive', 'C:')
    roots = (drive + '\\', environ.get('SystemRoot', drive + '\\Windows'))

    def same(p):
        return ntpath.normcase(ntpath.normpath(p))
    return same(path) in {same(root) for root in roots}


def is_protected_root(canonical):
    """True when the resolved path is a system root no setting may name."""
    if canonical in _FORBIDDEN_ROOTS or canonical.rstrip('/') in _FORBIDDEN_ROOTS:
        return True
    return os.name == 'nt' and _is_windows_system_path(canonical, os.environ)


def validate_settings_path(user_path, *, allow_empty=True):
    """Validate an admin-supplied absolute directory path destined for settings.

    Accepts empty strings when allow_empty is True (unset path). Otherwise
    rejects anything that is not (a) absolute, (b) an existing directory,
    (c) free of a symlink as its last part (a symlinked parent folder is
    allowed; the resolved path is what is returned), (d) not a system root,
    and (e) not the current user's home directory itself.

    Returns (True, canonical_path) on success; (False, reason) on failure.
    """
    if user_path is None:
        user_path = ''
    if not isinstance(user_path, str):
        return False, 'must be a string'
    stripped = user_path.strip()
    if not stripped:
        if allow_empty:
            return True, ''
        return False, 'must not be empty'
    if not os.path.isabs(stripped):
        return False, 'must be an absolute path'
    if not os.path.isdir(stripped):
        return False, 'directory does not exist'
    try:
        canonical = os.path.realpath(stripped)
    except OSError as e:
        return False, f'could not resolve path: {e}'
    # Refuse a path whose last part is itself a symlink that resolves
    # elsewhere. There is no containment base here; a symlinked parent folder
    # is fine, and the resolved path is what is returned.
    if os.path.normpath(stripped.rstrip('/')) != canonical.rstrip('/') and os.path.islink(stripped.rstrip('/') or '/'):
        return False, 'path is a symlink that resolves elsewhere'
    if is_protected_root(canonical):
        return False, 'path is a protected system directory'
    try:
        home = os.path.realpath(os.path.expanduser('~'))
    except OSError:
        home = None
    if home and canonical == home:
        return False, 'path cannot be the home directory itself'
    return True, canonical


def safe_path(user_path, allowed_base):
    """
    Validate that a user-supplied path resolves within an allowed base directory.

    Resolves both paths with os.path.realpath() and verifies the user path
    starts with the allowed base. Prevents directory traversal attacks.

    Args:
        user_path: User-supplied path string
        allowed_base: The base directory the path must reside within

    Returns:
        str or None: The canonical path if safe, None if rejected
    """
    if not user_path or not isinstance(user_path, str):
        return None
    if not allowed_base or not isinstance(allowed_base, str):
        return None

    try:
        canonical = os.path.realpath(user_path)
        base = os.path.realpath(allowed_base)

        # A drive root already ends with the separator (PASS-59-845).
        prefix = base if base.endswith(os.sep) else base + os.sep
        if not canonical.startswith(prefix) and canonical != base:
            logger.warning("Rejected path traversal attempt: %r (resolved to %r, outside %r)",
                           user_path, canonical, base)
            return None

        return canonical
    except Exception as e:
        logger.warning(f"Path validation error: {e}")
        return None


def safe_file_path(folder, name):
    """Absolute path of `name` in `folder`, or None when the name is empty or
    not a string, would leave the folder, or is a symlink."""
    if not isinstance(name, str) or not name:
        return None
    joined = os.path.join(folder, name)
    # Before safe_path: it resolves a symlink to its target, so a link to
    # another file inside the folder would pass it.
    if os.path.islink(joined):
        return None
    return safe_path(joined, folder)


# =============================================================================
# LOGIN RATE LIMITING
# =============================================================================
# Pass 33.9 — replace the O(N) + O(N log N) sweep of a plain dict with an
# OrderedDict ordered by `first_attempt`. Eviction happens only when a new
# entry is inserted, and lazy per-key TTL check runs at read time. This
# removes the per-request full-scan and full-sort that made the previous
# implementation a soft-DoS amplifier under sustained load.

_login_attempts = OrderedDict()
_lock = threading.Lock()

# Configuration
MAX_ATTEMPTS = 5
WINDOW_SECONDS = 300  # 5 minutes
_MAX_ENTRIES = 10000


def _evict_if_over_cap():
    """If we're above the cap, evict the oldest entries until we're back
    under. OrderedDict insertion order is first_attempt order: a key is only
    ever added at the end (an expired one is popped before it is re-added) and
    existing entries are never moved.
    """
    while len(_login_attempts) > _MAX_ENTRIES:
        _login_attempts.popitem(last=False)


def _entry_is_expired(entry, now):
    return now - entry['first_attempt'] > WINDOW_SECONDS


def rate_limit_login(key):
    """
    Check if a login attempt under this key should be rate limited.

    Returns False (blocked) once MAX_ATTEMPTS failed attempts are counted
    under the key within WINDOW_SECONDS. True means the attempt is allowed.

    Args:
        key: The client IP address, or a composite bucket such as
            `<ip>:cpw:<user_id>` (change password)

    Returns:
        bool: True if the attempt is allowed, False if rate limited
    """
    with _lock:
        entry = _login_attempts.get(key)
        if not entry:
            return True
        now = time.time()
        if _entry_is_expired(entry, now):
            # Lazy TTL expiry — the window has elapsed, drop the stale
            # record and allow this attempt.
            _login_attempts.pop(key, None)
            return True
        if entry['failures'] >= MAX_ATTEMPTS:
            elapsed = now - entry['first_attempt']
            logger.warning(
                f"Login rate limited for IP: {key} "
                f"({entry['failures']} failures in {elapsed:.0f}s)"
            )
            return False
        return True


def reserve_login_attempt(key):
    """Check the limit and count this attempt as a failure, in one step.

    Checking first and counting only after the password check let a burst of
    simultaneous guesses all pass the check (PASS-59-438). A request that
    turns out not to be a wrong guess hands the attempt back with
    release_login_attempt.

    Returns:
        bool: True if the attempt may go ahead, False if rate limited
    """
    with _lock:
        now = time.time()
        entry = _login_attempts.get(key)
        if entry and _entry_is_expired(entry, now):
            _login_attempts.pop(key, None)
            entry = None
        if entry and entry['failures'] >= MAX_ATTEMPTS:
            logger.warning(
                f"Login rate limited for IP: {key} "
                f"({entry['failures']} failures in {now - entry['first_attempt']:.0f}s)"
            )
            return False
        if entry:
            entry['failures'] += 1
        else:
            _login_attempts[key] = {'failures': 1, 'first_attempt': now}
            _evict_if_over_cap()
        return True


def release_login_attempt(key):
    """Hand back the attempt reserve_login_attempt counted, for a request
    that was not a wrong guess. Earlier failures stay counted."""
    with _lock:
        entry = _login_attempts.get(key)
        if entry and entry['failures'] > 0:
            entry['failures'] -= 1
            # No failure left: the window must run from the next one, not
            # from this request (auth.md §9).
            if not entry['failures']:
                _login_attempts.pop(key, None)


def record_login_attempt(key, success):
    """
    Record a login attempt result for rate limiting.

    On success, clears the failure counter for the IP.
    On failure, increments the counter or starts tracking.

    Args:
        key: The client IP address, or a composite bucket such as
            `<ip>:cpw:<user_id>` (change password)
        success: True if login succeeded, False if failed
    """
    with _lock:
        if success:
            _login_attempts.pop(key, None)
            return
        entry = _login_attempts.get(key)
        now = time.time()
        if entry and not _entry_is_expired(entry, now):
            entry['failures'] += 1
            return
        # Either no entry, or an expired one — (re)seed.
        if entry:
            _login_attempts.pop(key, None)
        _login_attempts[key] = {'failures': 1, 'first_attempt': now}
        _evict_if_over_cap()
