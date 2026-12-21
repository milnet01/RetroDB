# HowLongToBeat not answering is not "no match" (PASS-59-408: A09b#5, PF03b#9).

import pytest

from scraper import hltb_lookup, playtime_sources
from tests.test_pass59_209_hltb import _game, db  # noqa: F401 — fixture


def test_a_silent_site_ends_the_ladder_at_the_first_step(monkeypatch):
    calls = []
    monkeypatch.setattr(hltb_lookup, '_search_hltb',
                        lambda *a, **k: calls.append(k) or None)
    result = hltb_lookup.lookup_playtime('Tetris', 'gb', year='1989',
                                         alternate_titles=['Tetoris', 'Tetris DX'])
    assert result is None
    assert len(calls) == 1  # no wider step, no alternate title


def test_a_silent_site_can_be_told_apart_from_no_match(monkeypatch):
    monkeypatch.setattr(hltb_lookup, '_search_hltb', lambda *a, **k: None)
    with pytest.raises(hltb_lookup.HLTBUnavailable):
        hltb_lookup.lookup_playtime('Tetris', 'gb', raise_unavailable=True)
    # A real "nothing found" is still just None.
    monkeypatch.setattr(hltb_lookup, '_search_hltb', lambda *a, **k: [])
    assert hltb_lookup.lookup_playtime('Tetris', 'gb', raise_unavailable=True) is None


def test_a_run_of_silent_answers_ends_the_bulk_job_with_a_message(db, monkeypatch):
    from services.jobs import hltb_bulk
    for name in ('A', 'B', 'C', 'D', 'E'):
        _game(db, name, estimate=None)
    asked = []

    def silent(title, **kw):
        asked.append(title)
        raise hltb_lookup.HLTBUnavailable('down', igdb_failed=True)

    monkeypatch.setattr(playtime_sources, 'lookup_playtime', silent)
    job = hltb_bulk.HLTBBulkLookupJob()
    job.only_missing = True
    job._worker()
    status = job.get_status()
    assert len(asked) == 3
    assert status['no_match'] == 0
    assert 'not answering' in status['error']
    assert status['completed'] is True
