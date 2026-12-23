"""PASS-59-843: ROM Tools settings live in the data folder beside the program,
so a standalone update, which replaces _internal/ whole, does not lose them."""
import json
import os
from pathlib import Path

import config
import updater_apply
from routes import tools
from tests.test_updater import fake_install  # noqa: F401  (fixture)

SETTINGS = Path('data', 'rom_tools_config.json')


def test_the_settings_follow_the_data_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(config, 'BASE_DIR', str(tmp_path))
    assert tools._rom_tools_config_path() == os.path.join(str(tmp_path), str(SETTINGS))


def test_an_update_keeps_the_settings_of_the_old_bundle(fake_install):  # noqa: F811
    install, tree, plan, _db = fake_install
    plan['kind'] = 'standalone'
    (install / '_internal' / 'data').mkdir(parents=True)
    (install / '_internal' / SETTINGS).write_text('{"chd_threads": 3}')
    (tree / '_internal').mkdir()
    assert updater_apply.apply(plan) == 0
    assert json.loads((install / SETTINGS).read_text()) == {'chd_threads': 3}


def test_first_start_moves_an_old_copy_once_and_never_over_a_newer(tmp_path):
    bundle = tmp_path / '_internal'
    (bundle / 'data').mkdir(parents=True)
    (bundle / SETTINGS).write_text('old')
    updater_apply.recover_misplaced(str(tmp_path), str(bundle), lambda m: None)
    assert (tmp_path / SETTINGS).read_text() == 'old'
    assert not (bundle / SETTINGS).exists()
    (bundle / SETTINGS).write_text('stale')
    updater_apply.recover_misplaced(str(tmp_path), str(bundle), lambda m: None)
    assert (tmp_path / SETTINGS).read_text() == 'old'
