"""PASS-59-501: security tests that must fail when the guarded code breaks.

Each test drives the real route or function and checks the outcome, not the
source text or the standard library.
"""
import subprocess
import sys

import pytest

from tests.test_pass59_rom_tools import rom_client  # noqa: F401


def _repo_root():
    import os
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# L26#3 — the rename route itself refuses traversal in the new name.
@pytest.mark.parametrize('bad', ['../etc/passwd', 'foo/bar.zip', '..'])
def test_rename_rom_route_rejects_unsafe_names(admin_test_client, bad):
    client, csrf = admin_test_client()
    resp = client.post('/api/rename-rom/999999999',
                       json={'new_filename': bad},
                       headers={'X-CSRF-Token': csrf})
    assert resp.status_code == 422, resp.get_data(as_text=True)[:200]
    assert resp.get_json()['field'] == 'new_filename'


def test_rename_rom_route_lets_a_clean_name_past_the_name_check(admin_test_client):
    """Control: a clean name is not refused as an invalid filename (this
    game id does not exist, so the next check answers 404)."""
    client, csrf = admin_test_client()
    resp = client.post('/api/rename-rom/999999999',
                       json={'new_filename': 'legit-rom.zip'},
                       headers={'X-CSRF-Token': csrf})
    assert resp.status_code == 404, resp.get_data(as_text=True)[:200]


# L27#12 — validators refuse bad values, not only accept good ones.
@pytest.mark.parametrize('key,value', [
    ('unwanted_patterns', ['*']),
    ('unwanted_patterns', ['*.*']),
    ('unwanted_patterns', 'nfo'),
    ('excluded_paths', 'not-a-list'),
    ('excluded_paths', ['x' * 5000]),
    ('excluded_paths', [5]),
    ('duplicate_method', 'bogus'),
    ('duplicate_method', 1),
    ('chdman_path', '/tmp/evil/chdman'),
    ('chdman_path', '/usr/bin/python3'),
    ('chdman_path', '/usr/bin/sub/chdman'),
])
def test_rom_tools_validators_reject_bad_values(key, value):
    from services.rom_tools_validators import validate_rom_tools_value
    ok, reason, cleaned = validate_rom_tools_value(key, value)
    assert not ok, f"{key}={value!r} must be refused"
    assert reason
    assert cleaned is None


def test_rom_tools_validators_clean_good_values():
    from services.rom_tools_validators import validate_rom_tools_value
    assert validate_rom_tools_value('unwanted_patterns', [' *.nfo '])[2] == ['*.nfo']
    assert validate_rom_tools_value('duplicate_method', 'name')[2] == 'name'
    assert validate_rom_tools_value('chdman_path', '/usr/bin/chdman')[2] == '/usr/bin/chdman'


# L28#2 — the CHD convert route hands out a full UUID task id.
def test_chd_convert_task_id_is_a_full_uuid(rom_client, monkeypatch):  # noqa: F811
    import uuid
    import routes.tools as tools
    post, _roms = rom_client
    monkeypatch.setattr(tools.shutil, 'which', lambda _p: '/usr/bin/chdman')
    resp = post('/api/rom-tools/chd-converter/convert', {'files': []})
    task_id = resp.get_json()['task_id']
    try:
        assert len(task_id) == 36, task_id
        assert str(uuid.UUID(task_id)) == task_id
    finally:
        tools._rom_tool_tasks.pop(task_id, None)


# L29#2 — the configured pixel limit really is applied at import.
@pytest.mark.parametrize('module', ['services.game_media_service',
                                    'services.image_utils'])
def test_configured_image_max_pixels_is_applied(module):
    code = (
        "import config, PIL.Image as I\n"
        "config.IMAGE_MAX_PIXELS = 12345678\n"
        "import importlib\n"
        f"importlib.import_module({module!r})\n"
        "print(I.MAX_IMAGE_PIXELS)\n"
    )
    out = subprocess.run([sys.executable, '-c', code], cwd=_repo_root(),
                         capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr[-500:]
    assert out.stdout.strip().splitlines()[-1] == '12345678'
