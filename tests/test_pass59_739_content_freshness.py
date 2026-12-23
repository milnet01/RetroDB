"""PASS-59-739: build_js and build_css judge freshness by content.

By modification time, a source edited while a build was running was older than
the bundle it was missing from, so the stale bundle read as up to date."""
import os
import shutil

import build_css
import build_js


def _sandbox(monkeypatch, tmp_path):
    work = tmp_path / 'js'
    shutil.copytree(build_js.get_js_dir(), work)
    monkeypatch.setattr(build_js, 'get_js_dir', lambda: work)
    monkeypatch.setattr(build_js, 'js_i18n_manifest_path', lambda: tmp_path / 'i18n.py')
    monkeypatch.setattr(build_js, 'get_manifest_path', lambda: tmp_path / 'manifest.json')
    build_js.build()
    return work


def test_an_edit_older_than_the_bundle_still_counts(monkeypatch, tmp_path):
    work = _sandbox(monkeypatch, tmp_path)
    assert build_js.is_output_fresh()
    source = work / 'game-modals.js'
    source.write_text(source.read_text(encoding='utf-8') + '\nwindow.x739 = 1;\n',
                      encoding='utf-8')
    os.utime(source, (0, 0))
    assert not build_js.is_output_fresh()


def test_a_touched_but_unchanged_source_is_still_fresh(monkeypatch, tmp_path):
    work = _sandbox(monkeypatch, tmp_path)
    os.utime(work / 'game-modals.js', (2**31, 2**31))
    assert build_js.is_output_fresh()


def test_an_unminified_build_is_fresh_only_as_unminified(monkeypatch, tmp_path):
    _sandbox(monkeypatch, tmp_path)
    build_js.build(do_minify=False)
    assert build_js.is_output_fresh(do_minify=False)
    assert not build_js.is_output_fresh()


def test_a_css_edit_older_than_the_bundle_still_counts(monkeypatch, tmp_path):
    work = tmp_path / 'css'
    shutil.copytree(build_css.get_css_dir(), work)
    monkeypatch.setattr(build_css, 'get_css_dir', lambda: work)
    monkeypatch.setattr(build_js, 'get_manifest_path', lambda: tmp_path / 'manifest.json')
    build_css.build()
    assert build_css.is_output_fresh()
    for name in ('utilities.css', 'core/fonts.css'):
        source = work / name
        before = source.read_text(encoding='utf-8')
        source.write_text(before + '\n.x739 { color: red; }\n', encoding='utf-8')
        os.utime(source, (0, 0))
        assert not build_css.is_output_fresh(), name
        source.write_text(before, encoding='utf-8')
        assert build_css.is_output_fresh(), name
