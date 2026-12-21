"""PASS-59-614: ROM Tools Settings' Save sends only the keys the page shows.

It used to send five archive keys with fixed values, resetting whatever was
stored. The server merges the keys it gets into the saved file.
"""

import json
import re

ARCHIVE_KEYS = ('archive_types', 'recursive_scan', 'verify_integrity',
                'generate_m3u', 'remove_unwanted')


def _page_payload_keys():
    from tests._util import read_source
    src = read_source('templates/rom_tools_settings.html')
    body = re.search(r'const settings = \{(.*?)\n    \};', src, re.S).group(1)
    return re.findall(r'^\s*(\w+):', body, re.M)


def test_save_does_not_send_archive_keys():
    keys = _page_payload_keys()
    assert 'temp_path' in keys and 'include_archives' in keys
    assert not set(keys) & set(ARCHIVE_KEYS)


def test_saving_the_page_payload_keeps_stored_archive_keys(tmp_path, monkeypatch, admin_test_client):
    from routes import tools
    path = tmp_path / 'rom_tools_config.json'
    stored = {'archive_types': ['.zip'], 'recursive_scan': False,
              'verify_integrity': True, 'generate_m3u': True, 'remove_unwanted': True}
    path.write_text(json.dumps(stored))
    monkeypatch.setattr(tools, '_rom_tools_config_path', lambda: str(path))
    client, csrf = admin_test_client()
    payload = {'excluded_paths': [], 'chd_skip_existing': False}
    reply = client.post('/api/rom-tools/settings', json=payload,
                        headers={'X-CSRF-Token': csrf})
    assert reply.status_code == 200
    saved = json.loads(path.read_text())
    for key in ARCHIVE_KEYS:
        assert saved[key] == stored[key]
