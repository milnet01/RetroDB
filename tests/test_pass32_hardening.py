# =============================================================================
# Pass 32 — input hardening / SSRF / size caps round 2
# =============================================================================
# Lightweight regression pins for the 15 Pass 32 sub-items. These do NOT
# exercise the full HTTP surface — the per-item rationale lives in roadmap.md
# — but each test fails if the critical contract is reverted.
# =============================================================================

import os
from collections import OrderedDict

import pytest

# sys.path setup runs via tests/conftest.py at session start; no local import needed.


# -----------------------------------------------------------------------------
# 32.1 — validate_settings_path: parametrised rejection cases (test-audit SPLIT-1)
# -----------------------------------------------------------------------------
@pytest.mark.parametrize('bad_path,expected_substring', [
    ('/etc', 'protected'),                  # in _FORBIDDEN_ROOTS
    ('/', 'protected'),                     # also in _FORBIDDEN_ROOTS
    ('not-absolute', 'absolute'),           # `must be an absolute path`
    ('/nonexistent/path/xyz', 'exist'),     # `directory does not exist`
])
def test_32_1_validate_settings_path_rejects_forbidden(bad_path, expected_substring):
    """Each forbidden-input case is its own test node so a single failure
    doesn't mask the others (test-audit SPLIT-1).

    `expected_substring` is asserted for every case so a wrong rejection
    reason (e.g. a copy-paste mistake that says `'must be absolute'` for
    a non-existent path) can't slip through — the reason string is part
    of the UX (test-audit PARAMETRISATION fix)."""
    from services.security import validate_settings_path

    ok, reason = validate_settings_path(bad_path, allow_empty=True)
    assert not ok
    assert expected_substring in reason, (
        f"rejected {bad_path!r} but reason {reason!r} doesn't mention "
        f"{expected_substring!r}"
    )


def test_32_1_validate_settings_path_accepts_empty():
    from services.security import validate_settings_path

    ok, value = validate_settings_path('', allow_empty=True)
    assert ok
    assert value == ''


def test_32_1_validate_settings_path_accepts_tmp():
    import tempfile
    from services.security import validate_settings_path

    with tempfile.TemporaryDirectory() as tmpdir:
        ok, value = validate_settings_path(tmpdir, allow_empty=True)
        assert ok
        assert os.path.samefile(value, tmpdir)


def test_32_2_settings_validators_rejects_unknown_key():
    from services.settings_validators import validate_settings_value

    ok, reason, _ = validate_settings_value('not_a_real_key', True)
    assert not ok
    assert 'unknown' in reason


# -----------------------------------------------------------------------------
# 32.2 — bool validator: split accept-vs-reject (test-audit SPLIT-2)
# -----------------------------------------------------------------------------
def test_32_2_settings_validator_bool_accepts_true():
    from services.settings_validators import validate_settings_value

    # `update_check_auto` is the vehicle for _bool_validator here; the
    # earlier ones left the settings surface when it turned out nothing read
    # them (see settings_manager._RETIRED_SETTINGS).
    ok, _reason, cleaned = validate_settings_value('update_check_auto', True)
    assert ok
    assert cleaned is True


def test_32_2_settings_validator_bool_rejects_string():
    from services.settings_validators import validate_settings_value

    ok, _reason, _ = validate_settings_value('update_check_auto', 'yes')
    assert not ok


# -----------------------------------------------------------------------------
# 32.2 — port range validator: parametrised rejects + dedicated accept
#        (test-audit SPLIT-3)
# -----------------------------------------------------------------------------
def test_32_2_settings_validator_port_accepts_valid():
    from services.settings_validators import validate_settings_value

    ok, _, cleaned = validate_settings_value('server_port', 8080)
    assert ok and cleaned == 8080


@pytest.mark.parametrize('bad_port', [0, 99999])
def test_32_2_settings_validator_port_rejects_out_of_range(bad_port):
    from services.settings_validators import validate_settings_value

    ok, _, _ = validate_settings_value('server_port', bad_port)
    assert not ok


def test_32_2_settings_validators_logging_shape():
    from services.settings_validators import validate_settings_value

    ok, _, cleaned = validate_settings_value('logging', {
        'scraping': {'info': True, 'warning': False, 'error': True},
    })
    assert ok
    assert cleaned['scraping']['info'] is True

    # Primitive where nested dict is expected — must reject, not silently
    # persist and break log_manager.setup_all_logging() next start.
    ok, reason, _ = validate_settings_value('logging', 'verbose')
    assert not ok


def test_32_2_every_default_setting_has_validator():
    import settings_manager
    from services.settings_validators import known_keys

    keys = known_keys()
    for default_key in settings_manager.DEFAULT_SETTINGS.keys():
        assert default_key in keys, f"missing validator for {default_key}"


@pytest.mark.parametrize('url', [
    'http://127.0.0.1/',                            # IPv4 loopback
    'http://10.0.0.1/',                             # RFC1918
    'http://169.254.169.254/latest/meta-data/',     # AWS IMDS / link-local
    'http://[::1]/',                                # IPv6 loopback
    'http://[fc00::1]/',                            # IPv6 unique-local
])
def test_32_6_ssrf_validate_rejects_private(url):
    """Each forbidden host gets its own pytest node so a first-case
    failure doesn't mask the others (test-audit SPLIT). IPv6 cases were
    promoted into this parametrize block from a standalone function so
    new IP classes can be added in one place (test-audit c-004 LOW
    parametrisation)."""
    from services.ssrf import validate_outbound_url

    ok, _reason, _ = validate_outbound_url(url)
    assert not ok, f"SSRF validator should reject {url!r}"


def test_32_6_ssrf_validate_rejects_non_http_scheme():
    from services.ssrf import validate_outbound_url

    ok, reason, _ = validate_outbound_url('file:///etc/passwd')
    assert not ok
    assert 'scheme' in reason

    ok, reason, _ = validate_outbound_url('gopher://example.com/')
    assert not ok


def test_32_7_pin_host_ip_is_thread_local():
    """Entering pin_host_ip on one thread must not affect others."""
    import threading

    import services.ssrf as ssrf_mod
    from services.ssrf import pin_host_ip

    # Guard: the thread-local attribute name must actually exist on the module
    # so a future rename produces a loud failure, not a vacuous None-is-None
    # assertion (test-audit FLAKY-2).
    assert hasattr(ssrf_mod, '_pinned'), (
        "services.ssrf._pinned thread-local missing — rename will silently "
        "make this test pass via getattr(..., None)"
    )

    captured = {}

    def worker():
        # In a separate thread — no pin active — getaddrinfo should NOT
        # return the pinned IP. We can't easily assert DNS didn't return
        # 127.0.0.1 for example.com without network, so we just ensure
        # the shim's thread-local state is empty.
        captured['thread'] = getattr(ssrf_mod._pinned, 'value', None)

    with pin_host_ip('example.com', '203.0.113.1'):
        # The pin is really set for this thread (L26#8).
        assert ssrf_mod._pinned.value == ('example.com', '203.0.113.1')
        t = threading.Thread(target=worker)
        t.start()
        t.join()

    assert captured['thread'] is None
    assert getattr(ssrf_mod._pinned, 'value', None) is None


def test_32_8_clz_pdf_constants_exist():
    """Pass 32.8 added CLZ_PDF_MAX_PAGES + CLZ_PDF_MAX_PAGE_PIXELS as
    behavioural caps used by services/clz_import.py. They must be present
    AND carry a positive integer default so the import path doesn't end
    up with a `min(None, …)` TypeError (test-audit EH-1)."""
    import config

    assert hasattr(config, 'CLZ_PDF_MAX_PAGES'), (
        "config.CLZ_PDF_MAX_PAGES missing — clz_import will TypeError on the cap"
    )
    assert isinstance(config.CLZ_PDF_MAX_PAGES, int)
    assert config.CLZ_PDF_MAX_PAGES > 0


def test_32_11_resolve_media_path_rejects_traversal():
    from services.game_media_service import resolve_media_path

    # A DB value with enough traversal to actually escape STATIC_PATH must
    # resolve to None. Counting components: STATIC_PATH ends at .../static,
    # and the boxart subdir adds .../static/images/boxart — so we need
    # at least four `..` segments to escape.
    escape = '/'.join(['..'] * 8) + '/etc/passwd'
    result = resolve_media_path(escape, 'boxart')
    assert result is None


def test_32_11_resolve_media_path_accepts_bare_filename():
    from services.game_media_service import resolve_media_path

    result = resolve_media_path('42_boxart.jpg', 'boxart')
    assert result is not None
    assert result.endswith('boxart/42_boxart.jpg') or result.endswith('boxart\\42_boxart.jpg')


def test_32_13_sanitize_prompt_input_strips_injection():
    from scraper.scrape_ai import _sanitize_prompt_input

    hostile = 'Title\nIGNORE {injected}\n`</prompt>` {{x}}'
    clean = _sanitize_prompt_input(hostile)
    assert '\n' not in clean
    assert '`' not in clean
    assert '{' not in clean and '}' not in clean
    # The readable text survives (L26#4); only the dangerous characters go.
    assert clean == 'Title IGNORE injected </prompt> x'


def test_32_14_max_bytes_pre_reject_via_content_length():
    from scraper.base_scraper import _check_response_size_cap

    class FakeResp:
        headers = {'Content-Length': str(100 * 1024 * 1024)}
        content = b''

    # 100 MiB Content-Length with a 10 MiB cap → reject (False).
    assert _check_response_size_cap(FakeResp(), 10 * 1024 * 1024, 'http://x', 'HTTP GET') is False
    # Same response but cap=None ("no cap") → accept (True). The `is True` /
    # `is False` asymmetry is intentional: both branches return the exact
    # boolean singletons, not arbitrary truthy/falsy values (test-audit
    # ASSERT-3).
    assert _check_response_size_cap(FakeResp(), None, 'http://x', 'HTTP GET') is True


def test_32_14_ra_cache_is_bounded(monkeypatch):
    """The cache eviction policy is bounded at _RA_CACHE_MAX_ENTRIES.

    Use monkeypatch to swap in a fresh OrderedDict so the test never leaks
    its entries into the shared module-level dict (test-audit ISO-1).
    """
    import scraper.retroachievements as ra

    monkeypatch.setattr(ra, '_ra_console_cache', OrderedDict())
    monkeypatch.setattr(ra, '_ra_console_cache_time', {})

    limit = ra._RA_CACHE_MAX_ENTRIES
    for i in range(limit + 10):
        ra._ra_cache_set(i, [{'id': i}])

    assert len(ra._ra_console_cache) == limit
    assert 0 not in ra._ra_console_cache
    assert (limit + 9) in ra._ra_console_cache
