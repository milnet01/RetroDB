# Pass 44 — settings validators for the 5 new launch keys.

import pytest


def _ok(key, value):
    from services.settings_validators import validate_settings_value
    ok, _reason, _cleaned = validate_settings_value(key, value)
    return ok


class TestLaunchSettingsValidators:
    def test_launcher_backend_accepts_local(self):
        assert _ok('launcher_backend', 'local')

    def test_launcher_backend_rejects_remote(self):
        # PASS-59-64 INV-7: the remote backend is not planned (§3 item 19).
        assert not _ok('launcher_backend', 'remote')

    def test_launcher_backend_rejects_unknown(self):
        assert not _ok('launcher_backend', 'spaceship')

    @pytest.mark.parametrize('value,expected', [
        ('reject', True),
        ('kill_and_relaunch', True),
        ('queue', False),
    ])
    def test_launch_concurrent_same_game_enum(self, value, expected):
        assert _ok('launch_concurrent_same_game', value) is expected

    def test_player_core_downloads_is_a_real_bool(self):
        # PASS-59-81 §3.6 — the admin switch for downloads at Play.
        assert _ok('player_core_downloads', True)
        assert _ok('player_core_downloads', False)
        assert not _ok('player_core_downloads', 'yes')

    @pytest.mark.parametrize('permission', ['launch', 'view', 'edit'])
    def test_launch_required_permission_accepts_known(self, permission):
        assert _ok('launch_required_permission', permission)

    def test_launch_required_permission_rejects_unknown(self):
        assert not _ok('launch_required_permission', 'fly')

    def test_retroarch_binary_accepts_empty(self):
        assert _ok('retroarch_binary', '')

    def test_retroarch_binary_accepts_absolute_path(self):
        assert _ok('retroarch_binary', '/usr/bin/retroarch')

    def test_retroarch_binary_accepts_flatpak_run(self):
        assert _ok('retroarch_binary', 'flatpak run org.libretro.RetroArch')

    @pytest.mark.parametrize('payload', [
        '/usr/bin/retroarch; rm -rf /',
        '/usr/bin/retroarch && evil',
        'flatpak run x | sh',
    ])
    def test_retroarch_binary_rejects_command_injection(self, payload):
        assert not _ok('retroarch_binary', payload)

    def test_retroarch_cores_dir_accepts_empty(self):
        assert _ok('retroarch_cores_dir', '')

    def test_retroarch_cores_dir_accepts_path(self):
        assert _ok('retroarch_cores_dir', '/usr/lib64/libretro/')


class TestSettingsManagerHasNewKeys:
    def test_default_settings_has_all_five(self):
        import settings_manager
        for k in ('retroarch_binary', 'retroarch_cores_dir', 'launcher_backend',
                  'launch_required_permission', 'launch_concurrent_same_game'):
            assert k in settings_manager.DEFAULT_SETTINGS, k

    @pytest.mark.parametrize("k", [
        'retroarch_binary', 'retroarch_cores_dir', 'launcher_backend',
        'launch_required_permission', 'launch_concurrent_same_game',
    ])
    def test_default_value_is_valid(self, k):
        """Sanity: every default value passes its own validator (otherwise
        the import-time check in settings_validators.py would have raised).
        Parametrized so one broken default doesn't hide the others."""
        import settings_manager
        from services.settings_validators import validate_settings_value
        ok, reason, _ = validate_settings_value(k, settings_manager.DEFAULT_SETTINGS[k])
        assert ok, f"{k} default {settings_manager.DEFAULT_SETTINGS[k]!r}: {reason}"


class TestRetroArchRealPaths:
    """PASS-59-418 (A14#6): accented, + and ( folders save; on Windows a
    drive path does too. Shell metacharacters and control characters still
    do not."""

    @pytest.mark.parametrize('path', [
        '/home/zoë/RetroArch/retroarch',
        '/opt/RetroArch (nightly)/retroarch',
        '/opt/c++/retroarch',
    ])
    def test_binary_accepts_real_absolute_paths(self, path):
        assert _ok('retroarch_binary', path)

    @pytest.mark.parametrize('path', [
        '/home/zoë/cores', 'C:\\RetroArch (x86)\\cores', '/opt/cores+extra',
    ])
    def test_cores_dir_accepts_real_paths(self, path):
        assert _ok('retroarch_cores_dir', path)

    def test_binary_accepts_a_windows_path_on_windows(self, monkeypatch):
        import ntpath
        import os
        monkeypatch.setattr(os.path, 'isabs', ntpath.isabs)
        assert _ok('retroarch_binary', 'C:\\Program Files (x86)\\RetroArch\\retroarch.exe')
        assert not _ok('retroarch_binary', 'C:retroarch.exe')   # drive-relative

    def test_binary_rejects_relative_path(self):
        assert not _ok('retroarch_binary', 'retroarch')

    @pytest.mark.parametrize('payload', ['/usr/bin/ra\n--evil', '/usr/bin/ra\x00', '/a/$(x)'])
    def test_rejects_control_and_shell_characters(self, payload):
        assert not _ok('retroarch_binary', payload)
        assert not _ok('retroarch_cores_dir', payload)
