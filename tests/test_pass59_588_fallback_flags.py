"""PASS-59-588: the fallback helpers name the flag they take (media_force) and an
unknown fallback source raises instead of being credited as RAWG."""
from collections import defaultdict

import pytest

from tests._util import REPO_ROOT  # noqa: F401  (ensures sys.path is set)


def _call_apply_fallback(source, **extra):
    from scraper import hybrid_scraper as hs
    metadata = defaultdict(lambda: None)
    result = {'filled_fields': [], 'sources_used': []}
    sources_data = {}
    hs._apply_fallback(source, {'name': 'x'}, metadata, result, sources_data,
                       1, 'nes', False, **extra)
    return result, sources_data


def test_unknown_fallback_source_raises_and_is_not_credited_as_rawg(monkeypatch):
    from scraper import hybrid_scraper as hs
    called = []
    monkeypatch.setattr(hs, 'apply_rawg_to_metadata', lambda *a, **k: called.append(1))
    with pytest.raises(ValueError, match='bogus'):
        _call_apply_fallback('bogus')
    assert called == []


def test_rawg_fallback_still_applies_and_is_labelled_rawg(monkeypatch):
    from scraper import hybrid_scraper as hs
    called = []
    monkeypatch.setattr(hs, 'apply_rawg_to_metadata', lambda *a, **k: called.append(1))
    monkeypatch.setattr(hs, 'rawg_platform_id', lambda folder: None)
    result, sources_data = _call_apply_fallback('rawg')
    assert called == [1]
    assert result['sources_used'] == ['RAWG']
    assert sources_data == {'rawg': {'name': 'x'}}


def test_media_force_reaches_the_tgdb_applier(monkeypatch):
    from scraper import hybrid_scraper as hs
    seen = {}
    monkeypatch.setattr(hs, 'apply_tgdb_to_metadata',
                        lambda *a, **k: seen.update(k))
    metadata = defaultdict(lambda: None)
    hs._apply_fallback('tgdb', {}, metadata, {'filled_fields': [], 'sources_used': []},
                       {}, 1, 'nes', media_force=True)
    assert seen['media_force'] is True


def test_media_force_reaches_the_esde_media_copy(monkeypatch):
    from scraper import hybrid_scraper as hs
    import scraper.scrape_esde as esde
    seen = {}

    def fake_copy(*a, **kw):
        seen.update(kw)
        return {}
    monkeypatch.setattr(esde, 'copy_esde_media', fake_copy)
    metadata = defaultdict(lambda: None)
    hs._merge_esde(metadata, {}, {'filled_fields': []}, 1, 'nes',
                   media_force=True, fill_only=True)
    assert seen['force_overwrite'] is True
