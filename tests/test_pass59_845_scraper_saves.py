"""PASS-59-845: two saves of one settings file cannot drop each other's change."""
import json
import threading


def _overlap(module, name, first, second, monkeypatch):
    """Run `first` up to its write, then `second` while it waits there."""
    real = getattr(module, name)
    writing, release = threading.Event(), threading.Event()

    def held(*args, **kwargs):
        if not writing.is_set():
            writing.set()
            release.wait(10)
        return real(*args, **kwargs)

    monkeypatch.setattr(module, name, held)
    replies = []
    one = threading.Thread(target=lambda: replies.append(first()))
    two = threading.Thread(target=lambda: replies.append(second()))
    one.start()
    assert writing.wait(10)
    two.start()
    two.join(1)         # without a lock it finishes here; with one it waits
    release.set()
    one.join(10)
    two.join(10)
    assert [r.status_code for r in replies] == [200, 200]


def _post(make_client, url, body):
    client, csrf = make_client()
    return lambda: client.post(url, json=body, headers={'X-CSRF-Token': csrf})


def test_a_toggle_saved_during_a_key_save_keeps_the_new_key(
        tmp_path, monkeypatch, admin_test_client):
    import routes.scraper as scraper
    path = tmp_path / 'scraper_settings.json'
    path.write_text(json.dumps({'api_keys': {'tgdb': 'old'}}), encoding='utf-8')
    monkeypatch.setattr(scraper, 'SCRAPER_SETTINGS_FILE', str(path))
    toggle = _post(admin_test_client, '/api/scraper-settings', {})
    keys = _post(admin_test_client, '/api/scraper-api-keys', {'tgdb': 'new'})
    _overlap(scraper, 'atomic_write_json', toggle, keys, monkeypatch)
    assert json.loads(path.read_text(encoding='utf-8'))['api_keys'] == {'tgdb': 'new'}


def test_two_rom_tools_saves_keep_both_changes(tmp_path, monkeypatch, admin_test_client):
    import routes.tools as tools
    path = tmp_path / 'rom_tools_config.json'
    monkeypatch.setattr(tools, '_rom_tools_config_path', lambda: str(path))
    one = _post(admin_test_client, '/api/rom-tools/settings', {'recursive_scan': False})
    two = _post(admin_test_client, '/api/rom-tools/settings', {'chd_delete_originals': True})
    _overlap(tools, 'atomic_write_json', one, two, monkeypatch)
    saved = json.loads(path.read_text(encoding='utf-8'))
    assert saved['recursive_scan'] is False
    assert saved['chd_delete_originals'] is True
