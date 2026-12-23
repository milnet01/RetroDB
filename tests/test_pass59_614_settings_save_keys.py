"""PASS-59-614: ROM Tools Settings' Save sends only the keys the page shows.

It used to send five archive keys with fixed values, resetting whatever was
stored. The server merges the keys it gets into the saved file.
"""

import json
import re

RETIRED_KEYS = ('output_path', 'archive_types', 'verify_integrity',
                'generate_m3u', 'remove_unwanted')
ARCHIVE_KEYS = RETIRED_KEYS + ('recursive_scan',)


def _page_payload_keys():
    from tests._util import read_source
    src = read_source('templates/rom_tools_settings.html')
    body = re.search(r'const settings = \{(.*?)\n    \};', src, re.S).group(1)
    return re.findall(r'^\s*(\w+):', body, re.M)


def test_save_does_not_send_archive_keys():
    keys = _page_payload_keys()
    assert 'temp_path' in keys and 'include_archives' in keys
    assert not set(keys) & set(ARCHIVE_KEYS)


def test_a_file_holding_retired_keys_still_loads_and_saves(tmp_path, monkeypatch, admin_test_client):
    from routes import tools
    path = tmp_path / 'rom_tools_config.json'
    stored = {'output_path': '/x', 'archive_types': ['.zip'], 'recursive_scan': False,
              'verify_integrity': True, 'generate_m3u': True, 'remove_unwanted': True}
    path.write_text(json.dumps(stored))
    monkeypatch.setattr(tools, '_rom_tools_config_path', lambda: str(path))
    client, csrf = admin_test_client()
    payload = {'excluded_paths': [], 'chd_skip_existing': False}
    reply = client.post('/api/rom-tools/settings', json=payload,
                        headers={'X-CSRF-Token': csrf})
    assert reply.status_code == 200
    saved = json.loads(path.read_text())
    # recursive_scan is read, so it is kept; the rest are no longer settings.
    assert saved['recursive_scan'] is False
    assert not set(saved) & set(RETIRED_KEYS)
