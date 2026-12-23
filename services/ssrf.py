# =============================================================================
# RETRODB - SSRF guards (Pass 32.6 / 32.7)
# =============================================================================
# Shared helpers for validating outbound URLs against private-IP / metadata
# endpoints. Used by base_scraper.download_image, scrape_screenscraper media
# downloads, museum proxy, metadata_merger image/video downloads and
# services/image_utils.py.
#
# A safe fetch needs more than validate_outbound_url alone: walk redirects
# yourself (allow_redirects=False) through validate_and_pin_url, then make the
# request inside pin_host_ip(host, pinned_ip), so a second DNS lookup cannot
# point the connection somewhere else (DNS rebinding).
#
# Why a shared module: every ad-hoc check so far has shipped a slightly
# different allowlist of schemes and private ranges. This module defines the
# canonical set and a single `validate_outbound_url` helper, so adding a new
# network-sinking endpoint to the app only needs one line.
# =============================================================================

import ipaddress
import logging
import re
import socket
import threading
import unicodedata
from contextlib import contextmanager
from urllib.parse import urljoin, urlparse, urlunparse

import idna  # requests' own dependency, so the two convert names alike

logger = logging.getLogger(__name__)

# Only http and https are ever valid for our scraper / proxy paths. `file://`,
# `ftp://`, `gopher://`, etc. are how SSRF usually becomes RCE or LFI.
_ALLOWED_SCHEMES = frozenset({'http', 'https'})

# Resolve-time IP check: only a public address passes.
def _ip_is_public(ip_obj):
    # is_global follows IANA's special-purpose registries, so it refuses
    # private, loopback, link-local (169.254.169.254, the cloud metadata
    # address), reserved and unspecified ranges, and shared space such as
    # 100.64.0.0/10 (PASS-59-247). Multicast is refused on its own: some
    # multicast ranges count as global.
    return ip_obj.is_global and not ip_obj.is_multicast


_HOST_NAME = re.compile(r'[a-z0-9._-]+')


def _ascii_host(host):
    """The form of `host` that requests looks up: lower case, and IDNA 2008
    (the `idna` package, as requests uses) for a Unicode name. The standard
    library's codec is IDNA 2003 and turns a sharp s into "ss", another host.
    Raises ValueError for what is neither a host name nor an IPv6 address."""
    if host.isascii():
        name = host.lower()
    else:
        name = idna.encode(host, uts46=True).decode('ascii')
    if ':' in name:
        ipaddress.ip_address(name.split('%')[0])
    elif not _HOST_NAME.fullmatch(name):
        raise ValueError(f'not a host name: {name!r}')
    return name


def _checked_url(url):
    """`(url, host, parsed)` with a Unicode host already in its ASCII form, so
    the name validated is the name pinned and requested. Raises ValueError for
    a URL that urllib3 could read another way than urlparse does. A plain
    space becomes %20, as requests sends it."""
    url = url.strip(' ').replace(' ', '%20')
    if '\\' in url or any(c.isspace() or unicodedata.category(c) == 'Cc' for c in url):
        raise ValueError('backslash, white space or control character in URL')
    parsed = urlparse(url)
    if '@' in parsed.netloc:
        raise ValueError('URL holds a user name or password')
    port = parsed.port  # raises for a port that is not a number in range
    if not parsed.hostname:
        return url, None, parsed
    host = _ascii_host(parsed.hostname)
    if not parsed.netloc.isascii():
        netloc = f'[{host}]' if ':' in host else host
        if port is not None:
            netloc += f':{port}'
        url = urlunparse(parsed._replace(netloc=netloc))
    return url, host, parsed


def validate_outbound_url(url, *, require_https=False):
    """Validate that `url` is safe to dereference from the server.

    Checks:
        - no backslash, control character, user name or password, and no
          white space but plain spaces, which are encoded
        - scheme is http or https (or https only if require_https=True)
        - host is present, a Unicode name converted as requests converts it
        - every resolved A/AAAA record points at a public IP

    Returns:
        (ok: bool, reason_or_url: str, resolved_ips: list[str])
        On success: (True, url_to_request, resolved_ips); request that URL,
            whose Unicode host is now in ASCII
        On failure: (False, error_reason, [])

    NOTE: this does a getaddrinfo lookup. Callers concerned about DNS
    rebinding should pin the returned IP and connect to it directly rather
    than rely on another lookup at request time (see 32.7).
    """
    if not isinstance(url, str) or not url:
        return False, 'missing url', []

    try:
        url, host, parsed = _checked_url(url)
    except ValueError as e:
        return False, f'malformed URL: {e}', []
    if parsed.scheme not in _ALLOWED_SCHEMES:
        return False, f'disallowed scheme: {parsed.scheme}', []
    if require_https and parsed.scheme != 'https':
        return False, 'https is required', []
    if not host:
        return False, 'missing hostname', []

    try:
        infos = socket.getaddrinfo(host, None)
    except (socket.gaierror, UnicodeError) as e:
        return False, f'DNS failure: {e}', []

    resolved = []
    for info in infos:
        ip_str = info[4][0]
        try:
            ip = ipaddress.ip_address(ip_str)
        except ValueError:
            return False, f'invalid resolved IP: {ip_str}', []
        if not _ip_is_public(ip):
            logger.warning(
                f'SSRF block: {host} resolved to non-public IP {ip_str}'
            )
            return False, f'disallowed IP range: {ip_str} ({host})', []
        resolved.append(ip_str)

    return True, url, resolved


# -----------------------------------------------------------------------------
# Pass 32.7 — pin resolved IP against DNS rebinding
# -----------------------------------------------------------------------------
# Without this, an adversarial DNS server can return a public IP during
# validate_outbound_url() and flip to 127.0.0.1 before the actual GET fires
# (TOCTOU). We install a process-wide socket.getaddrinfo shim that checks a
# threading.local for a pinned (host → ip) binding; inside a pin_host_ip()
# block on the calling thread, resolution always returns the pinned IP. All
# other threads fall through to real DNS, so the shim is thread-safe.
_pinned = threading.local()
_orig_getaddrinfo = None


def _host_key(host):
    """`Example.COM.` and `example.com` name one host (PASS-49-7), and so do
    a Unicode name and the xn-- form the connection looks up."""
    if isinstance(host, bytes):
        host = host.decode('ascii', 'replace')
    if not host:
        return host
    host = str(host).rstrip('.').lower()
    try:
        return _ascii_host(host)
    except ValueError:
        return host


def _pinned_getaddrinfo(host, *args, **kwargs):
    pinned = getattr(_pinned, 'value', None)
    if pinned and pinned[0] == _host_key(host):
        ip = pinned[1]
        family = socket.AF_INET6 if ':' in ip else socket.AF_INET
        # The sockaddr must carry the port the caller connects to: getaddrinfo's
        # port argument is an int for a connect (urllib3 passes e.g. 443), or a
        # service-name str or None for a resolve-only lookup. An int is echoed;
        # anything else falls back to 0, which a resolve-only caller ignores.
        port = args[0] if args else kwargs.get('port', 0)
        if not isinstance(port, int):
            port = 0
        # sockaddr is a 2-tuple for IPv4, 4-tuple (ip, port, flowinfo, scope)
        # for IPv6. getaddrinfo 5-tuple: (family, type, proto, canonname, sockaddr)
        sockaddr = (ip, port, 0, 0) if family == socket.AF_INET6 else (ip, port)
        return [(family, socket.SOCK_STREAM, 0, '', sockaddr)]
    return _orig_getaddrinfo(host, *args, **kwargs)


def _install_getaddrinfo_shim():
    global _orig_getaddrinfo
    if _orig_getaddrinfo is None:
        _orig_getaddrinfo = socket.getaddrinfo
        socket.getaddrinfo = _pinned_getaddrinfo


_install_getaddrinfo_shim()


@contextmanager
def pin_host_ip(host, ip):
    """Within this block, socket.getaddrinfo(host, ...) always returns `ip`.

    Only the calling thread is affected. Use this to connect to the same IP
    that validate_outbound_url() just verified, defeating DNS rebinding.
    """
    previous = getattr(_pinned, 'value', None)
    _pinned.value = (_host_key(host), ip)
    try:
        yield
    finally:
        _pinned.value = previous


def validate_and_pin_url(session, url, *, max_redirects=3, timeout=5, require_https=False):
    """Walk the redirect chain through the SSRF gate, then re-resolve the
    final URL to capture the IP that the caller will pin via pin_host_ip().

    This is the canonical helper for any outbound GET that needs DNS-rebinding
    protection (Pass 32.7 / 45.2). Pattern at the call site:

        safe_url, pinned_ip, err = validate_and_pin_url(session, url)
        if err:
            return False
        host = urlparse(safe_url).hostname
        with pin_host_ip(host, pinned_ip), session.get(safe_url, ...) as r:
            ...

    Returns:
        (safe_url, pinned_ip, None) on success
        (None, None, error_reason) on failure
    """
    safe_url, err = validate_redirect_chain(
        session, url, max_redirects=max_redirects, timeout=timeout,
        require_https=require_https,
    )
    if err:
        return None, None, err
    ok, _, ips = validate_outbound_url(safe_url, require_https=require_https)
    if not ok or not ips:
        return None, None, 'final URL re-validation failed'
    return safe_url, ips[0], None


class BlockedURL(Exception):
    """An outbound request the SSRF gate refused; str() gives the reason."""


_REDIRECT_CODES = (301, 302, 303, 307, 308)


@contextmanager
def pinned_get(session, url, *, max_redirects=3, timeout=5):
    """GET `url` streamed, following its redirects with the GET itself.

    One request per hop, where validate_and_pin_url plus a GET costs a HEAD
    walk and then the GET (PASS-59-412). Each hop is checked by
    validate_outbound_url and connects to the address just checked
    (pin_host_ip), so DNS rebinding is refused on every hop. Yields the first
    response that is not a redirect, still pinned while the caller reads it.
    Raises BlockedURL for a refused hop, a redirect with no Location, or more
    than `max_redirects` redirects.
    """
    current = url
    for _ in range(max_redirects + 1):
        ok, reason, ips = validate_outbound_url(current)
        if not ok:
            raise BlockedURL(reason)
        if not ips:
            raise BlockedURL('no address to pin')
        current = reason  # the URL as checked
        with pin_host_ip(urlparse(current).hostname, ips[0]), \
                session.get(current, timeout=timeout, stream=True, allow_redirects=False) as r:
            if r.status_code not in _REDIRECT_CODES:
                yield r
                return
            location = r.headers.get('Location')
            if not location:
                raise BlockedURL('redirect without Location')
            # A relative Location ("/next") is relative to this hop.
            current = urljoin(current, location)
    raise BlockedURL(f'exceeded {max_redirects} redirects')


def validate_redirect_chain(session, start_url, *, max_redirects=3, timeout=5,
                            require_https=False):
    """Follow a redirect chain manually, validating each hop.

    Uses `session.head(..., allow_redirects=False)` to peek at every
    Location header and re-run validate_outbound_url before dereferencing.
    Returns the final safe URL that the caller can then GET with
    allow_redirects=False. With require_https every hop must be https, not
    only the last.

    Returns:
        (final_url, None) on success
        (None, error_reason) on failure
    """
    current = start_url
    for _ in range(max_redirects + 1):
        ok, result, ips = validate_outbound_url(current, require_https=require_https)
        if not ok:
            return None, result
        if not ips:
            return None, 'no address to pin'
        current = result  # the URL as checked
        try:
            # PASS-49-3 — connect to the address just checked; a second
            # lookup could be answered with a private one (DNS rebinding).
            with pin_host_ip(urlparse(current).hostname, ips[0]):
                head = session.head(current, allow_redirects=False, timeout=timeout)
        except Exception as e:  # requests may raise many flavors here
            return None, f'HEAD failed: {e}'
        if head.status_code in (301, 302, 303, 307, 308):
            next_url = head.headers.get('Location')
            if not next_url:
                return None, 'redirect without Location'
            # A relative Location ("/next") is relative to this hop.
            current = urljoin(current, next_url)
            continue
        return current, None
    return None, f'exceeded {max_redirects} redirects'
