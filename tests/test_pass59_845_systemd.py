"""PASS-59-845 (medium finding): a server run as a systemd service is not offered
one-click update, which would be killed with the service."""

import pytest

from services import updater


def _kind(monkeypatch, tmp_path, unit, invocation='1' * 32):
    cgroup = tmp_path / 'cgroup'
    cgroup.write_text(f'0::/user.slice/user@1000.service/app.slice/{unit}\n')
    monkeypatch.setattr(updater, '_CGROUP_FILE', str(cgroup), raising=False)
    monkeypatch.delenv('LWSM_MANAGED', raising=False)
    if invocation:
        monkeypatch.setenv('INVOCATION_ID', invocation)
    monkeypatch.setattr(updater, '_base', lambda: str(tmp_path))
    return updater.install_kind()


def test_a_systemd_service_is_managed(monkeypatch, tmp_path):
    assert _kind(monkeypatch, tmp_path, 'retrodb.service') == (None, 'managed')


@pytest.mark.parametrize('unit', [
    'app-org.kde.konsole-12.scope',            # a terminal
    'app-retrodb@autostart.service',           # started by the desktop
    'app-org.retrodb.RetroDB@abc123.service',  # started from the app menu
])
def test_a_desktop_start_is_not_managed(monkeypatch, tmp_path, unit):
    assert _kind(monkeypatch, tmp_path, unit) == ('source', None)


def test_without_systemd_it_is_not_managed(monkeypatch, tmp_path):
    assert _kind(monkeypatch, tmp_path, 'retrodb.service', invocation='') == ('source', None)
