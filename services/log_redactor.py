"""
Log redaction filter — masks secrets in outbound log lines.

The scraper modules log HTTP request URLs, response bodies, and OAuth token
refreshes. Before this filter was added, `logs/scraping_*.log` accumulated
real JWTs, API keys, OAuth refresh tokens, and session cookies over time —
~200 gitleaks hits on a 45-day-old logs directory. See the 2026-04 audit
triage report for the original finding.

Usage:
    from services.log_redactor import SecretRedactor
    handler.addFilter(SecretRedactor())

Attach it to the handler the logger itself calls. Filters run in
``Handler.handle()``, so a filter on a handler that another handler drives
through ``emit()`` never runs (Pass 59.41).
"""

import collections.abc
import logging
import re


# Key names redacted in the JSON and repr() dict patterns below. One list, so
# a name added here is covered in both forms. A name may carry a prefix ending
# in "_", as the app's own keys do (ra_api_key, psn_npsso, igdb_client_secret).
# "has_password" and its like are yes/no flags.
_DICT_FIELD_NAMES = ("(?!has_)(?:[A-Za-z0-9]*_)*(?:access_token|refresh_token|id_token|api_key|apiKey|apikey|"
                     "rawg_key|authorization|authKey|authz_c|session_token|secret|password|"
                     "devpassword|npsso|token)")

# Ordered: most specific first so they win over the generic fallbacks.
_PATTERNS = [
    # JSON token fields: "access_token": "..." / "refresh_token": "..." / "api_key": "..." / etc.
    (re.compile(r'("(?:' + _DICT_FIELD_NAMES + r')"\s*:\s*")([^"]+)(")', re.IGNORECASE), r'\1<redacted>\3'),
    # Pass 33.10 — Python repr() form of the same dict keys, e.g.
    # "{'access_token': 'abc'}" coming out of `logger.info('%r', dct)`.
    (re.compile(r"('(?:" + _DICT_FIELD_NAMES + r")'\s*:\s*')([^']+)(')", re.IGNORECASE), r'\1<redacted>\3'),
    # PASS-59-240 — RetroArch cfg lines: cheevos_token = "..." and
    # cheevos_password = "..." (the RetroAchievements sign-in). The JSON key
    # lists above carry a bare `token` for RA's login reply ("Token": "...").
    (re.compile(r'(cheevos_(?:token|password)\s*=\s*")([^"]*)(")', re.IGNORECASE), r'\1<redacted>\3'),
    # Key shapes recognisable on their own: OpenAI/Anthropic, GitHub, AWS, PEM.
    (re.compile(r'\bsk-[A-Za-z0-9_\-]{20,}'), '<redacted-key>'),
    (re.compile(r'\bgh[pousr]_[A-Za-z0-9]{36,}'), '<redacted-key>'),
    (re.compile(r'\bAKIA[0-9A-Z]{16}\b'), '<redacted-key>'),
    (re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)',
                re.DOTALL), '<redacted-private-key>'),
    # JWT triples (header.payload.signature), 3 base64url segments separated by dots
    (re.compile(r'\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\b'), '<redacted-jwt>'),
    # Authorization header values: "Authorization: Bearer ..." / "Authorization: Basic ..."
    (re.compile(r'(Authorization:\s*(?:Bearer|Basic|XBL3\.0\s+x=[^;]+;))\s*\S+', re.IGNORECASE), r'\1 <redacted>'),
    # URL query params carrying credentials: ?apikey=... &password=... &token=...
    # Pass 41.5 — added `key` (Steam Web API: ?key=API_KEY_VALUE) and
    # `sspassword` (ScreenScraper: ?sspassword=...). The leading `[?&]`
    # boundary keeps `key` from over-matching `cache_key=` / `lookup_key=`
    # variants (those start with `&cache_key=` etc., not `&key=`).
    # Pass 45.13 — added `y` (RetroAchievements API key: ?y=KEY) and `z`
    # (RA username: ?z=USER) — single-character names that the previous
    # rule didn't cover. Same `[?&]` boundary so `?z=...` matches but
    # `?fancy=...` and `?lazy=...` don't.
    # PASS-59-362 — added `u` (the RA username in ra_sync's API calls) and
    # `devid` (ScreenScraper's developer id).
    (re.compile(r'([?&](?:apikey|api_key|key|token|auth|pwd|password|devid|devpassword|sspassword|ssid|u|y|z)=)([^&\s"\']+)', re.IGNORECASE), r'\1<redacted>'),
    # Raw "X-Auth: ..." / "X-API-Key: ..." header styles
    (re.compile(r'(X-(?:Auth|API-Key|Session-Token)[^:]*:\s*)\S+', re.IGNORECASE), r'\1<redacted>'),
    # Pass 24.8 — bare long tokens in sensitive-field contexts.
    # PSN NPSSO cookies are 64 chars of base64ish, Gemini API keys are
    # ~39 chars of [A-Za-z0-9_\-]; neither matches the hex-only rule
    # below. Gated to a `field_name: TOKEN` / `field_name=TOKEN` syntax
    # around a known-sensitive label so unrelated 32-char identifiers
    # (commit SHAs written with prefix, etc.) don't get false-positives.
    (re.compile(
        r'\b(npsso|NPSSO|api[_-]?key|access[_-]?token|refresh[_-]?token|bearer|session[_-]?token|client[_-]?secret)\b'
        r'(\s*[:=]\s*|\s+is\s+|\s+=>\s+)'
        r'([A-Za-z0-9_\-\.]{24,})',
        re.IGNORECASE,
    ), r'\1\2<redacted-token>'),
    # Hex secrets ≥32 chars in a named-secret context. Pass 33.10 narrows
    # this from "any 40-char hex string" to "a hex run that appears after
    # a known-secret label" so git commit SHAs in log output stop getting
    # clobbered. Labels are the names in the first group below (token, secret,
    # auth, key, bearer, hash, digest, ...) before `:` or `=`. `sha256=...` is
    # not a label, so that value is left as written.
    (re.compile(
        r'\b(token|secret|auth|key|bearer|hash|digest|npsso|sig|signature|session)\b'
        r'(\s*[:=]\s*|\s+is\s+|\s+=>\s+)'
        r'([a-f0-9]{32,})',
        re.IGNORECASE,
    ), r'\1\2<redacted-hex>'),
]


def redact(text: str) -> str:
    """Apply all redaction patterns to a string. Public for use in non-logging contexts (e.g. error responses)."""
    if not text:
        return text
    for pattern, repl in _PATTERNS:
        text = pattern.sub(repl, text)
    return text


class SecretRedactor(logging.Filter):
    """Logging filter that redacts secrets from the formatted message.

    Applied at the handler level so both the main message and any positional
    args get cleaned before they're written to disk.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        """Redact secrets from the formatted record.

        Pass 33.10 — previously this filter only walked `record.msg` /
        positional string args. A call like
        ``logger.info("tokens=%r", response.json())`` passes a dict; the
        formatter `%r`'d it AFTER this filter ran, and the resulting line
        hit the handler unredacted. Fix: render the full message via
        ``record.getMessage()``, redact the composite, then overwrite
        ``record.msg`` with the result and empty ``record.args`` so the
        formatter doesn't re-interpolate.
        """
        try:
            # Bytes args: render via decode so regexes see the token.
            # Dict args (`logger.info("%(k)s", {'k': ...})` → LogRecord
            # collapses these to `record.args == {'k': ...}`) must stay a
            # mapping so getMessage() can resolve named placeholders;
            # only tuple/scalar args get the bytes-decode pass.
            if record.args:
                if isinstance(record.args, collections.abc.Mapping):
                    decoded_map = {}
                    for k, v in record.args.items():
                        if isinstance(v, (bytes, bytearray)):
                            try:
                                decoded_map[k] = v.decode('utf-8', errors='replace')
                            except Exception:
                                decoded_map[k] = repr(v)
                        else:
                            decoded_map[k] = v
                    record.args = decoded_map
                else:
                    normalized_args = record.args if isinstance(record.args, tuple) else (record.args,)
                    decoded = []
                    for a in normalized_args:
                        if isinstance(a, (bytes, bytearray)):
                            try:
                                decoded.append(a.decode('utf-8', errors='replace'))
                            except Exception:
                                decoded.append(repr(a))
                        else:
                            decoded.append(a)
                    record.args = tuple(decoded)

            rendered = record.getMessage()
            record.msg = redact(rendered)
            record.args = None

            # Exception tracebacks bypass the getMessage() redaction above: the
            # handler's formatter renders record.exc_info into record.exc_text
            # AFTER this filter runs and appends it verbatim. A scraper
            # exception whose repr carries a token-bearing URL would land in the
            # log unredacted. Pre-render + redact it here and cache into
            # exc_text so the formatter reuses our scrubbed copy. Same for
            # stack_info.
            if record.exc_info and not record.exc_text:
                record.exc_text = logging.Formatter().formatException(record.exc_info)
            if record.exc_text:
                record.exc_text = redact(record.exc_text)
            if record.stack_info:
                record.stack_info = redact(record.stack_info)
        except Exception:
            # Last-resort: fall back to the old behaviour so a
            # redactor bug doesn't drop the log line entirely.
            try:
                if isinstance(record.msg, str):
                    record.msg = redact(record.msg)
            except Exception:
                pass
        return True
