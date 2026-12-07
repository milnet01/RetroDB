"""PASS-59-362: keys, passwords and error text kept out of sight."""

import os
import stat
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parent.parent


def test_settings_json_is_written_owner_only(tmp_path):
    """A02#4 / A14#7: data/*.json hold API keys and were written 0644."""
    from services.atomic_io import atomic_write_json
    path = tmp_path / 'scraper_settings.json'
    atomic_write_json(str(path), {'api_keys': {'rawg': 'k'}})
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600


def test_bulk_scrape_outcome_detail_is_redacted(monkeypatch):
    """A03#5: an exception's URL with a key reached viewers unredacted."""
    from services.jobs import bulk_scrape
    seen = []
    monkeypatch.setattr(bulk_scrape, '_outcomes_sql', lambda sql, params=(), **k: seen.append(params))
    bulk_scrape.record_outcome('j', 1, 'T', 'failed', 'error',
                               'GET https://api.rawg.io/games?key=SECRETKEY123 failed')
    assert 'SECRETKEY123' not in seen[0][5]


@pytest.mark.parametrize('url, secret', [
    ('https://retroachievements.org/API/x.php?z=me&y=KEY&u=someplayer', 'someplayer'),
    ('https://api.screenscraper.fr/api2/x.php?devid=mydevid&ssid=a', 'mydevid'),
])
def test_redactor_hides_ra_user_and_ss_devid(url, secret):
    """A04#7, A09b#6."""
    from services.log_redactor import redact
    assert secret not in redact(url)


def test_switching_ra_account_signs_the_old_one_out(monkeypatch):
    """A04#5: the old account's token stayed in DuckStation/PCSX2."""
    from services import ra_sign_in, ra_standalone, platform_tokens
    monkeypatch.setattr(ra_sign_in, '_record', lambda uid: {'username': 'old', 'token': 't'})
    monkeypatch.setattr(ra_sign_in, '_ask_for_token', lambda u, p: ('new', 'tok2'))
    monkeypatch.setattr(ra_sign_in, 'status', lambda uid: {'hardcore': False})
    monkeypatch.setattr(platform_tokens, 'save_tokens', lambda *a, **k: None)
    signed_out = []
    monkeypatch.setattr(ra_standalone, 'sign_out', lambda name: signed_out.append(name))
    ra_sign_in.sign_in(1, 'new', 'pw')
    assert signed_out == ['old']


def test_token_ownership_is_recorded_before_the_file_is_written(monkeypatch, tmp_path):
    """A04#6: a crash between the write and the record orphaned the token."""
    from services import ra_standalone as rs
    ss = rs.ss
    order = []
    path = tmp_path / 'settings.ini'
    path.write_text('')
    binary_name = next(iter(rs._FILES))
    main_file, _section = rs._FILES[binary_name]
    (tmp_path / main_file).write_text('')
    monkeypatch.setattr(ss, '_read_lines', lambda p: [])
    monkeypatch.setattr(ss, '_written', lambda p: {})
    monkeypatch.setattr(ss, 'read_value', lambda lines, field: '')
    monkeypatch.setattr(ss, 'write_value', lambda lines, field, value: lines + [f'{field}={value}'])
    monkeypatch.setattr(ss, 'write_lines', lambda p, lines: order.append('write'))
    monkeypatch.setattr(rs, '_record_written', lambda emu_id, p, rec: order.append('record'))
    monkeypatch.setattr(rs, '_token_for_file', lambda name, rec, binary: 'TOKEN')
    rs._hand_over({'id': 1, 'binary_name': binary_name}, 'bin', tmp_path,
                  {'username': 'me', 'token': 't', 'hardcore': False})
    assert order and order[0] == 'record'


def test_ready_probe_does_not_return_error_text(monkeypatch):
    """L01-C02: /ready is unauthenticated and returned str(e)."""
    import app as app_module
    from services import database

    def boom():
        raise RuntimeError('/home/someone/secret/path.db is locked')
    monkeypatch.setattr(database, 'get_request_db', boom)
    resp = app_module.app.test_client().get('/ready')
    assert resp.status_code == 503
    assert 'secret' not in resp.get_data(as_text=True)


def test_ss_password_mask_shows_no_characters():
    """B05b#8: the admin page showed the password's last four characters."""
    from routes.scraper import mask_api_keys_for_response
    out = mask_api_keys_for_response({'screenscraper_password': 'hunter2pass',
                                      'screenscraper_devpassword': 'devpass99',
                                      'screenscraper_devid': 'mydevid',
                                      'rawg': 'abcdefgh1234'})
    assert out['screenscraper_password'] == '***'
    assert out['screenscraper_devpassword'] == '***'
    assert 'mydevid' not in out['screenscraper_devid']
    assert out['rawg'] == '***1234'


def test_steam_key_field_is_a_password_field():
    """B10a#13."""
    text = (ROOT / 'templates' / 'game_imports.html').read_text(encoding='utf-8')
    import re
    tag = re.search(r'<input[^>]*id="steamApiKey"[^>]*>', text).group(0)
    assert 'type="password"' in tag


def test_reset_time_fallback_is_escaped():
    """B05b#7 (PASS-59-364): an upstream reply's raw value reached innerHTML."""
    text = (ROOT / 'templates' / 'settings.html').read_text(encoding='utf-8')
    body = text[text.index('function formatResetTime(value)'):]
    body = body[:body.index('\n}\n')]
    assert 'return String(value);' not in body
    assert 'return escapeHtml(String(value));' in body


def test_failed_spawn_cleans_up_the_run_layer(monkeypatch):
    """A07#6: a failed spawn left the run layer (RA token) and FBNeo copy."""
    import routes.launch as launch_mod
    from services.launcher import LauncherError
    import app as app_module
    called = []
    ctx = SimpleNamespace(argv=['prog'], on_exit=lambda: called.append(True))

    class Boom:
        def launch(self, c):
            raise LauncherError('no such file')
    with app_module.app.test_request_context():
        resp = launch_mod._spawn(Boom(), 1, ctx)
    assert resp[1] == 500
    assert called == [True]
