"""PASS-59-845 (medium finding): a system's emulator list gives command-line arguments
only to those who manage settings."""

import pytest

ROW = {'id': 1, 'name': 'Emu', 'is_default': 1, 'retroarch_core': None,
       'extra_args': '--secret /srv/path'}


@pytest.mark.parametrize('role, sees', [('viewer', False), ('editor', False), ('admin', True)])
def test_extra_args_follow_manage_settings(admin_test_client, monkeypatch, role, sees):
    monkeypatch.setattr('routes.emulators.query', lambda *a, **k: [dict(ROW)])
    client, _ = admin_test_client(user={'id': 1, 'username': 'u', 'role': role})
    body = client.get('/api/emulators/for-system/1').get_json()
    assert body['emulators'][0]['name'] == 'Emu'
    assert ('extra_args' in body['emulators'][0]) is sees
