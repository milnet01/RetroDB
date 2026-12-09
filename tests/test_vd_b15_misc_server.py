"""VD-L2, L5, L18, L19, L21 — small server-side round-trip fixes (Batch 15)."""
import zipfile

import pytest

import routes.tools as tools
from scraper.rom_tools import ArchiveScanner
from tests.test_pass59_rom_tools import rom_client  # noqa: F401
from tests._versions_util import vdb  # noqa: F401


def test_service_mark_is_stripped_from_an_import_title():
    from routes.platform_import import _TRADE_MARKS
    from services.achievement_linking import normalize_title_for_dedup
    assert _TRADE_MARKS.sub('', 'Game\u2120') == 'Game'
    assert normalize_title_for_dedup('Game\u2120') == normalize_title_for_dedup('Game')


@pytest.mark.parametrize('field', ['region', 'players'])
def test_bulk_edit_append_on_a_single_value_field_is_refused(rom_client, vdb, field):  # noqa: F811
    post, _roms = rom_client
    gid = vdb.game('Game')
    value = 'Europe' if field == 'region' else 2
    resp = post('/api/games/bulk-edit', {'game_ids': [gid], 'fields': {field: value},
                                         'field_modes': {field: 'append'}})
    assert resp.status_code == 400, resp.get_json()


def _users_client(admin_test_client, monkeypatch):
    sql = []
    monkeypatch.setattr('routes.auth.execute', lambda q, p=(): sql.append(q))
    client, csrf = admin_test_client()
    return client, {'X-CSRF-Token': csrf}, sql


def test_user_settings_accepts_the_default_theme_get_returns(admin_test_client, monkeypatch):
    client, headers, _sql = _users_client(admin_test_client, monkeypatch)
    resp = client.post('/api/users/settings', json={'theme_preference': 'default'},
                       headers=headers)
    assert resp.status_code == 200, resp.get_json()
    bad = client.post('/api/users/settings', json={'theme_preference': 'nope'},
                      headers=headers)
    assert bad.status_code == 422


def test_user_settings_creates_the_row_before_updating_it(admin_test_client, monkeypatch):
    client, headers, sql = _users_client(admin_test_client, monkeypatch)
    resp = client.post('/api/users/settings', json={'theme_preference': 'matrix'},
                       headers=headers)
    assert resp.status_code == 200
    assert sql[0].startswith('INSERT OR IGNORE INTO user_settings')
    assert sql[1].startswith('UPDATE user_settings')


def test_get_settings_leaves_out_keys_the_save_would_refuse(admin_test_client):
    client, _csrf = admin_test_client(settings={
        'setup_completed': True, 'theme': 'elite', 'default_region': 'Europe'})
    body = client.get('/api/settings').get_json()
    assert 'theme' not in body['settings']
    assert body['settings']['default_region'] == 'Europe'


def test_batch_m3u_counts_an_outside_path_as_failed_and_goes_on(
        admin_test_client, monkeypatch, tmp_path):
    roms = tmp_path / 'roms'
    roms.mkdir()
    monkeypatch.setattr(tools, '_get_rom_path', lambda: str(roms))
    monkeypatch.setattr(ArchiveScanner, '_staging_folder',
                        lambda self: str(tmp_path / 'staging'))
    good = roms / 'Good.zip'
    with zipfile.ZipFile(good, 'w') as zf:
        zf.writestr('Good (Disk 1).d64', b'one')
        zf.writestr('Good (Disk 2).d64', b'two')
    client, csrf = admin_test_client()
    resp = client.post('/api/rom-tools/archive-scanner/batch-create-m3u',
                       json={'paths': ['/etc/passwd', str(good)]},
                       headers={'X-CSRF-Token': csrf})
    assert resp.status_code == 200, resp.get_data(as_text=True)[:300]
    body = resp.get_json()
    assert body['succeeded'] == 1 and body['failed'] == 1 and body['processed'] == 2
    assert good.with_suffix('.m3u').exists()
