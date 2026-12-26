# =============================================================================
# RETRODB - PSN sign-in
# =============================================================================
# The PSNAWP client and each user's cached PSN tokens. The trophy pages, the
# importer and the background jobs all sign in here (PASS-59-749).
# =============================================================================

import json
import logging

from flask import g
from flask_babel import gettext as _

# PSN API imports
try:
    from psnawp_api import PSNAWP
    from psnawp_api.core.psnawp_exceptions import (
        PSNAWPAuthenticationError, PSNAWPBadRequestError, PSNAWPError,
        PSNAWPNotFoundError, PSNAWPUnauthorizedError,
    )
    PSNAWP_AVAILABLE = True

    # Sony's sign-in server answers {"error": "invalid_grant", ...}, a string
    # where PSNAWP 3.1.0 and earlier expect an object. Their PSNAWPError then
    # raises AttributeError while being built, which hides Sony's answer and the
    # exception's type (PASS-59-226).
    def _psn_error_init(self, response):
        self.code = self.message = self.reference_id = None
        try:
            body = json.loads(response)
        except ValueError:
            body = None
        err = body.get('error') if isinstance(body, dict) else None
        if isinstance(err, dict):
            self.reference_id = err.get('referenceId')
            self.code = err.get('code')
            self.message = err.get('message')
        elif isinstance(err, str):
            self.code = err
            self.message = body.get('error_description') or err
        Exception.__init__(self, self.message or response)

    PSNAWPError.__init__ = _psn_error_init

    # PSNAWP paces its own requests with this limit: its own default, one
    # every 3 s, so no user's PSN account is flagged (user, 2026-11-24).
    from pyrate_limiter import Duration, Rate
    _PSN_RATE = Rate(1, Duration.SECOND * 3)

except ImportError:
    PSNAWP_AVAILABLE = False
    PSNAWPNotFoundError = Exception  # Fallback for when not installed
    PSNAWPBadRequestError = PSNAWPUnauthorizedError = Exception

logger = logging.getLogger('scraper')


# Pass 27.2 — PSN tokens moved from a single data/psn_tokens.json file (one
# per install, leaked across users on multi-user installs) to per-user rows
# in `user_platform_tokens`. The legacy file is ingested into the table for
# the first admin via migration 006 and then deleted.
from services.platform_tokens import (
    load_tokens as _platform_load_tokens,
    save_tokens as _platform_save_tokens,
    clear_tokens as _platform_clear_tokens,
)


def _current_user_id():
    """Resolve the user_id to attach PSN tokens to.

    Most callers run inside a request with `g.user` populated. Code outside a
    request, such as `run_psn_keepalive`, passes `user_id` to
    `create_psn_client(npsso, user_id=...)`, so this fallback is only hit by a
    caller that gives neither a user_id nor a request context — in which case
    there is nothing to authenticate as.
    """
    if g and getattr(g, 'user', None):
        return g.user['id']
    return None


def load_psn_tokens(user_id=None):
    """Load cached PSN OAuth tokens for the given user (defaults to current)."""
    return _platform_load_tokens(user_id or _current_user_id(), 'psn')


def save_psn_tokens(token_response, user_id=None):
    """Persist PSN OAuth tokens for the given user."""
    uid = user_id or _current_user_id()
    if not uid:
        logger.warning("PSN token save skipped — no current user")
        return
    _platform_save_tokens(uid, 'psn', dict(token_response))
    logger.debug("PSN token cache saved (user=%d)", uid)


def clear_psn_tokens(user_id=None):
    """Remove cached PSN tokens for the given user."""
    uid = user_id or _current_user_id()
    if not uid:
        return
    _platform_clear_tokens(uid, 'psn')
    logger.debug("PSN token cache cleared (user=%d)", uid)


def create_psn_client(npsso, user_id=None, allow_npsso_fallback=True, use_cache=True):
    """Create an authenticated PSNAWP client with token caching.

    Tries cached refresh tokens first (Sony's refresh token lasts 10 days and
    renewing it does not move that date). Falls back to NPSSO if cached tokens
    are expired. Saves tokens after successful authentication. When Sony
    refuses the saved NPSSO, records `npsso_refused_at` in the cache so the
    Settings and dashboard banners can ask for a new one (PASS-59-111).

    Args:
        npsso: The NPSSO cookie string.
        user_id: Owner of the token cache. Defaults to the current request
            user; the background keep-alive (Pass 50.1) passes it explicitly so
            it can refresh a session with no request context.
        allow_npsso_fallback: When False, ONLY the cached refresh-token path is
            used — an expired or failed cache returns an error instead of
            pinging Sony with the (possibly stale) NPSSO. The keep-alive passes
            False so it never pings an already-expired session.
        use_cache: When False, sign in with this NPSSO and ignore the cached
            session, which a successful sign-in then replaces and a failed one
            leaves alone. Saving a new NPSSO passes False (PASS-59-111).

    Returns:
        (psnawp, None) on success, (None, error_string) on failure.
    """
    if not PSNAWP_AVAILABLE:
        return None, _('PSNAWP library not installed. Run: pip install psnawp')

    if not npsso:
        return None, _('PSN NPSSO cookie not configured')

    # Try cached tokens first
    cached_tokens = load_psn_tokens(user_id) if use_cache else None
    if cached_tokens:
        try:
            import time as _time
            refresh_expires = cached_tokens.get('refresh_token_expires_at', 0)
            if refresh_expires > _time.time():
                psnawp = PSNAWP(npsso, rate_limit=_PSN_RATE)
                psnawp.authenticator.token_response = cached_tokens
                # Validate by making a lightweight call (.online_id access
                # triggers the auth round-trip; result intentionally unused).
                _online_id = psnawp.me().online_id
                # Save refreshed tokens (access token may have been renewed)
                save_psn_tokens(psnawp.authenticator.token_response, user_id=user_id)
                logger.info("PSN authenticated using cached tokens")
                return psnawp, None
            else:
                logger.info("PSN cached refresh token expired, using NPSSO")
                if not allow_npsso_fallback:
                    # Keep-alive must not ping with NPSSO; leave the (expired)
                    # cache in place so token-info still reports `expired:true`.
                    return None, _('PSN refresh token expired')
                clear_psn_tokens(user_id)
        except Exception as e:
            logger.info(f"PSN cached tokens invalid ({e})")
            if not allow_npsso_fallback:
                if isinstance(e, (PSNAWPBadRequestError, PSNAWPUnauthorizedError)):
                    # Sony refused it, so it will never work again. Recording it
                    # as expired stops the keep-alive asking Sony on every
                    # server start. No notice: the next sync uses the NPSSO.
                    save_psn_tokens({**cached_tokens, 'refresh_token_expires_at': 0},
                                     user_id=user_id)
                return None, _('PSN cached-token refresh failed. Check the log for details.')
            logger.info("Falling back to NPSSO")
            if isinstance(e, (PSNAWPBadRequestError, PSNAWPUnauthorizedError)):
                # Only a session Sony refused is dead; a network blip leaves a
                # valid one in place (PASS-59-371).
                clear_psn_tokens(user_id)

    if not allow_npsso_fallback:
        # No usable cache and the keep-alive must not ping Sony with the NPSSO.
        return None, _('PSN refresh token expired')

    # Fresh auth via NPSSO
    try:
        psnawp = PSNAWP(npsso, rate_limit=_PSN_RATE)
        # Force authentication by making a call (.online_id access triggers
        # the auth round-trip; result intentionally unused).
        _online_id = psnawp.me().online_id
        # Cache the tokens for future use
        if psnawp.authenticator.token_response:
            save_psn_tokens(psnawp.authenticator.token_response, user_id=user_id)
            logger.info("PSN authenticated via NPSSO, tokens cached")
        return psnawp, None
    except PSNAWPAuthenticationError as e:
        logger.error(f"PSN authentication failed: {e}")
        if use_cache:
            # The saved NPSSO, not a new one being tried: that one is the
            # user's to replace. A refused new token changes nothing.
            import time as _time
            save_psn_tokens({'npsso_refused_at': _time.time(),
                              'refresh_token_expires_at': 0}, user_id=user_id)
        return None, _('PSN authentication failed. Your NPSSO may have expired.')
    except Exception as e:
        logger.error(f"PSN connection error: {e}")
        return None, _('PSN connection error. Check the log for details.')


def psn_setting(key):
    """One PSN setting of the signed-in user (`psn_npsso`, `psn_username`),
    '' when unset. Read from g.user_settings, which load_user() fills for every
    request, so a change to where the NPSSO is read happens here."""
    settings = getattr(g, 'user_settings', None)
    if not settings:
        return ''
    try:
        return settings[key] or ''
    except (KeyError, IndexError):
        return ''


def get_psn_client():
    """Get authenticated PSN client using NPSSO from user settings."""
    npsso = psn_setting('psn_npsso')

    try:
        return create_psn_client(npsso)
    except Exception:
        # Loading or saving the tokens can fail (a locked database); a caller
        # expects (client, error), and the full sync must clear its "running".
        logger.warning("PSN sign-in failed", exc_info=True)
        return None, _('An internal error occurred')


def get_psn_username():
    """Get configured PSN username from settings"""
    return psn_setting('psn_username')


def extract_psn_platform(title):
    """
    Extract platform string from PSNAWP TrophyTitle object.
    The title_platform can be a frozenset, enum, or string.
    """
    platform = 'PS4'  # Default
    
    try:
        if hasattr(title, 'title_platform') and title.title_platform:
            tp = title.title_platform
            # Handle frozenset (contains enum values like PlatformType.PS5)
            if isinstance(tp, frozenset):
                for item in tp:
                    item_str = str(item).upper()
                    if 'PS5' in item_str:
                        return 'PS5'
                    elif 'PS4' in item_str:
                        return 'PS4'
                    elif 'PS3' in item_str:
                        return 'PS3'
                    elif 'VITA' in item_str:
                        return 'PSVITA'
            else:
                # Single value - convert to string and check
                tp_str = str(tp).upper()
                if 'PS5' in tp_str:
                    return 'PS5'
                elif 'PS4' in tp_str:
                    return 'PS4'
                elif 'PS3' in tp_str:
                    return 'PS3'
                elif 'VITA' in tp_str:
                    return 'PSVITA'
        
        # Fallback to np_service_name
        if hasattr(title, 'np_service_name') and title.np_service_name:
            service = str(title.np_service_name).lower()
            if 'ps5' in service:
                return 'PS5'
            elif 'ps3' in service:
                return 'PS3'
            elif 'vita' in service:
                return 'PSVITA'
    except (AttributeError, TypeError, ValueError):
        pass  # Platform detection from various PSN API attributes may fail

    return platform
