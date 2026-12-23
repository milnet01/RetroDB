# =============================================================================
# PASS-59-834 — videos live beside the program, not inside it
# =============================================================================
# A standalone update replaces _internal/ whole. Videos saved there were lost,
# so they now live under config.VIDEO_PATH beside IMAGE_PATH, and the updater
# carries across those an older version saved in the bundle.
# =============================================================================
import importlib.util
import os
import sys
from pathlib import Path

import pytest

import config
import updater_apply
from tests._util import REPO_ROOT
from tests.test_updater import fake_install  # noqa: F401  (fixture)

VIDEOS = Path('static', 'videos')


@pytest.fixture
def split(tmp_path, monkeypatch):
    """The standalone layout for a config.py with no VIDEO_PATH of its own."""
    base, bundle = tmp_path / 'app', tmp_path / 'app' / '_internal'
    (base / VIDEOS).mkdir(parents=True)
    (base / 'static' / 'images').mkdir()
    (bundle / VIDEOS).mkdir(parents=True)
    monkeypatch.delattr(config, 'VIDEO_PATH', raising=False)
    monkeypatch.setattr(config, 'BASE_DIR', str(base))
    monkeypatch.setattr(config, 'BUNDLE_DIR', str(bundle))
    monkeypatch.setattr(config, 'STATIC_PATH', str(bundle / 'static'))
    monkeypatch.setattr(config, 'IMAGE_PATH', str(base / 'static' / 'images'))
    return base, bundle


def _example_config(monkeypatch, frozen_in=None, static=None):
    """config.example.py run as the real one, with its default paths."""
    for name in ('RETRODB_STATIC_PATH', 'RETRODB_IMAGE_PATH'):
        monkeypatch.delenv(name, raising=False)
    if static:
        monkeypatch.setenv('RETRODB_STATIC_PATH', static)
    if frozen_in:
        monkeypatch.setattr(sys, 'frozen', True, raising=False)
        monkeypatch.setattr(sys, '_MEIPASS', str(frozen_in / '_internal'), raising=False)
        monkeypatch.setattr(sys, 'executable', str(frozen_in / 'retrodb'))
    spec = importlib.util.spec_from_file_location(
        'config_example_834', os.path.join(REPO_ROOT, 'config.example.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_a_packaged_config_puts_videos_outside_the_bundle(tmp_path, monkeypatch):
    cfg = _example_config(monkeypatch, frozen_in=tmp_path)
    assert cfg.VIDEO_PATH == str(tmp_path / VIDEOS)
    assert os.path.dirname(cfg.VIDEO_PATH) == os.path.dirname(cfg.IMAGE_PATH)


def test_a_source_checkout_keeps_its_video_folder(tmp_path, monkeypatch):
    assert _example_config(monkeypatch).VIDEO_PATH == os.path.join(REPO_ROOT, 'static', 'videos')
    moved = _example_config(monkeypatch, static=str(tmp_path / 'elsewhere'))
    assert moved.VIDEO_PATH == str(tmp_path / 'elsewhere' / 'videos')


def test_a_config_without_video_path_falls_back_to_the_same_places(split, monkeypatch, tmp_path):
    from services import media_paths
    base, _bundle = split
    assert media_paths.video_dir() == str(base / VIDEOS)
    # Source: one tree. A moved static folder keeps its videos.
    monkeypatch.setattr(config, 'BUNDLE_DIR', str(base))
    monkeypatch.setattr(config, 'STATIC_PATH', str(base / 'static'))
    assert media_paths.video_dir() == str(base / VIDEOS)
    monkeypatch.setattr(config, 'STATIC_PATH', str(tmp_path / 'other'))
    assert media_paths.video_dir() == str(tmp_path / 'other' / 'videos')


def test_every_reader_and_writer_uses_the_video_folder(split, tmp_path):
    from scraper import scrape_esde
    from services import game_media_service, media_cleanup
    base, bundle = split
    folder = str(base / VIDEOS)
    assert {f: root for f, root, _p, _l in media_cleanup._media_layout()}['video'] == folder
    assert media_cleanup._container_base('videos/') == str(base / 'static')
    for stored in ('1.mp4', 'videos/1.mp4'):
        assert game_media_service.resolve_media_path(stored, 'video') == str(base / VIDEOS / '1.mp4')
    assert game_media_service.resolve_media_path('../../../x', 'video') is None
    source = tmp_path / 'clip.mp4'
    source.write_bytes(b'clip')
    assert scrape_esde._copy_media(7, str(source), 'videos', 'esde') == '7_esde.mp4'
    assert (base / VIDEOS / '7_esde.mp4').exists()
    assert not list((bundle / VIDEOS).iterdir())


def test_the_route_serves_the_video_folder_with_ranges(split):
    from app import app
    base, _bundle = split
    (base / VIDEOS / '1.mp4').write_bytes(b'0123456789')
    client = app.test_client()
    reply = client.get('/static/videos/1.mp4', headers={'Range': 'bytes=2-4'})
    assert (reply.status_code, reply.data) == (206, b'234')
    assert client.get('/static/videos/none.mp4').status_code == 404
    assert client.get('/static/videos/..%2f..%2fconfig.py').status_code == 404


# --- The updater carries old videos across ----------------------------------

def _standalone(fake_install, videos):  # noqa: F811
    """fake_install as a standalone whose old version kept videos inside."""
    install, tree, plan, _db = fake_install
    plan['kind'] = 'standalone'
    plan['rollback_dir'] = str(install / '.update' / 'rollback-1.0.0')
    (tree / '_internal').mkdir()
    (tree / '_internal' / 'new_lib.so').write_text('new')
    folder = install / '_internal' / VIDEOS
    folder.mkdir(parents=True)
    for name, body in videos.items():
        (folder / name).write_text(body)
    return install, tree, plan


@pytest.mark.parametrize('links', [True, False])
def test_an_update_keeps_the_videos_of_the_old_bundle(fake_install, monkeypatch, links):  # noqa: F811
    install, _tree, plan = _standalone(fake_install, {'1.mp4': 'old', '2.mp4': 'two'})
    if not links:   # an exFAT drive, say
        def refuse(*a, **k):
            raise OSError('no hard links here')
        monkeypatch.setattr(updater_apply.os, 'link', refuse)
    (install / VIDEOS).mkdir(parents=True)
    (install / VIDEOS / '1.mp4').write_text('newer')
    # What the update before this one, done by an older helper, set aside.
    earlier = install / '.update' / 'rollback-0.9.0' / '_internal' / VIDEOS
    earlier.mkdir(parents=True)
    (earlier / '2.mp4').write_text('older two')
    (earlier / '3.mp4').write_text('three')

    assert updater_apply.apply(plan) == 0

    kept = {p.name: p.read_text() for p in (install / VIDEOS).iterdir()}
    assert kept == {'1.mp4': 'newer', '2.mp4': 'two', '3.mp4': 'three'}
    assert (install / '_internal' / 'new_lib.so').exists()
    assert not (install / '.update' / 'rollback-0.9.0').exists()


@pytest.mark.parametrize('links', [True, False])
def test_a_rolled_back_update_gives_the_videos_back(fake_install, monkeypatch, links):  # noqa: F811
    install, tree, plan = _standalone(fake_install, {'1.mp4': 'old'})
    if not links:
        def refuse(*a, **k):
            raise OSError('no hard links here')
        monkeypatch.setattr(updater_apply.os, 'link', refuse)
    (tree / 'VERSION').write_text('broken')
    assert updater_apply.apply(plan) == 1
    assert (install / '_internal' / VIDEOS / '1.mp4').read_text() == 'old'
    assert not (install / VIDEOS / '1.mp4').exists()


def test_a_video_that_could_not_be_carried_keeps_its_rollback_folder(fake_install, monkeypatch):  # noqa: F811
    install, _tree, plan = _standalone(fake_install, {})
    earlier = install / '.update' / 'rollback-0.9.0' / '_internal' / VIDEOS
    earlier.mkdir(parents=True)
    (earlier / '3.mp4').write_text('three')

    def refuse(*a, **k):
        raise OSError('disk full')
    monkeypatch.setattr(updater_apply, '_place', refuse)
    assert updater_apply.apply(plan) == 0
    assert (earlier / '3.mp4').exists()


@pytest.mark.skipif(os.name == 'nt', reason='symlinks')
def test_a_linked_video_folder_stays_a_link(tmp_path):
    big = tmp_path / 'big_drive'
    big.mkdir()
    (big / '1.mp4').write_text('one')
    bundle = tmp_path / '_internal'
    (bundle / 'static').mkdir(parents=True)
    (bundle / VIDEOS).symlink_to(big)
    (tmp_path / VIDEOS).mkdir(parents=True)          # start-up makes it, empty
    updater_apply.recover_misplaced(str(tmp_path), str(bundle), lambda m: None)
    assert (tmp_path / VIDEOS).is_symlink()
    assert (tmp_path / VIDEOS / '1.mp4').read_text() == 'one'
    assert (big / '1.mp4').exists()


def test_first_start_recovers_videos_once(tmp_path):
    """A new version unzipped over the old one, after an older helper's update."""
    bundle = tmp_path / '_internal'
    rollback = tmp_path / '.update' / 'rollback-1.0.0' / '_internal'
    for tree, name in ((bundle, 'a.mp4'), (rollback, 'b.mp4')):
        (tree / VIDEOS).mkdir(parents=True)
        (tree / VIDEOS / name).write_text(name)
    updater_apply.recover_misplaced(str(tmp_path), str(bundle), lambda m: None)
    folder = tmp_path / VIDEOS
    assert sorted(p.name for p in folder.iterdir()) == ['a.mp4', 'b.mp4']
    assert not (bundle / VIDEOS / 'a.mp4').exists()
    # A video deleted later does not come back at the next start.
    for p in folder.iterdir():
        p.unlink()
    updater_apply.recover_misplaced(str(tmp_path), str(bundle), lambda m: None)
    assert list(folder.iterdir()) == []


@pytest.mark.parametrize('frozen', [True, False])
def test_only_a_packaged_start_moves_anything(split, monkeypatch, frozen):
    import app as app_module
    base, bundle = split
    (bundle / VIDEOS / '1.mp4').write_text('one')
    monkeypatch.setattr(sys, 'frozen', frozen, raising=False)
    app_module._prepare_folders(log_to_files=False)
    assert (base / VIDEOS / '1.mp4').exists() is frozen
