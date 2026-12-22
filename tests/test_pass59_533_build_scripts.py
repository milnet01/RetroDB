"""PASS-59-533: build_js derives the list of scripts outside its bundles."""
import build_js


def test_excluded_is_every_source_outside_the_bundles():
    sources = build_js.js_i18n_sources(build_js.get_js_dir())
    assert build_js.EXCLUDED == [n for n in sources if n not in build_js.JS_ORDER]
