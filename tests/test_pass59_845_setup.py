"""PASS-59-845 (medium finding): first-run setup can be tried again after a failed save."""

import sqlite3

from tests.test_pass59_360_setup_gate import _post_setup, _users, setup_env  # noqa: F401


def test_setup_can_be_retried_after_a_failed_save(setup_env, monkeypatch):  # noqa: F811
    import settings_manager
    client, db = setup_env([('admin', 'admin', 1)])
    monkeypatch.setattr(settings_manager, 'save_settings', lambda s: False)
    before = _users(db)
    assert _post_setup(client, timezone='UTC').status_code == 500
    assert _users(db) == before

    monkeypatch.setattr(settings_manager, 'save_settings', lambda s: True)
    resp = _post_setup(client)
    assert resp.status_code == 200, resp.get_json()
    assert _users(db)[0][0] == 'boss'


def _refuse_write(*_args, **_kwargs):
    raise OSError('disk full')


def test_setup_does_not_report_success_when_typed_keys_were_dropped(setup_env, monkeypatch):  # noqa: F811
    client, db = setup_env([('admin', 'admin', 1)])
    monkeypatch.setattr('app.atomic_write_json', _refuse_write)
    before = _users(db)
    resp = _post_setup(client, rawg_key='a-key')
    assert resp.status_code == 500, resp.get_json()
    assert _users(db) == before


def test_setup_without_keys_still_finishes_when_the_key_file_cannot_be_written(
        setup_env, monkeypatch):  # noqa: F811
    client, db = setup_env([('admin', 'admin', 1)])
    monkeypatch.setattr('app.atomic_write_json', _refuse_write)
    assert _post_setup(client).status_code == 200
    assert _users(db)[0][0] == 'boss'


def test_setup_still_saves_the_time_zone(setup_env):  # noqa: F811
    client, db = setup_env([('admin', 'admin', 1)])
    conn = sqlite3.connect(db)
    conn.execute("INSERT INTO user_settings (user_id) VALUES (1)")
    conn.commit()
    conn.close()
    assert _post_setup(client, timezone='Europe/London').status_code == 200
    conn = sqlite3.connect(db)
    assert conn.execute("SELECT timezone FROM user_settings").fetchone()[0] == 'Europe/London'
    conn.close()
