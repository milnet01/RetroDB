"""PASS-59-879: the trademark line names the companies on the page."""
import re

import app
from flask import render_template_string
from services import rembg_worker, upscale_worker
from services.trademark_owners import owners, with_owner


def _notice(names):
    with app.app.test_request_context('/'):
        return render_template_string(
            '{% from "_macros/legal_disclaimer.html" import trademark_notice %}{{ trademark_notice("x", o) }}',
            o=names)


def test_each_company_is_named_once_and_no_company_is_left_out():
    assert owners(['NEC / Hudson Soft', 'NEC Home Electronics', 'Sony', None, '', 'Sony',
                   'Various', 'Various (Edladdin)', 'Third-party makers', 'GoldStar (LG)']) \
        == ['NEC', 'Hudson Soft', 'Sony', 'GoldStar']


def test_a_model_without_owners_gets_the_maker_and_the_shared_entry_stays_as_it_was():
    entry = {'key': 'ps1'}
    assert with_owner(entry, 'Sony')['logos'] == ['Sony']
    assert entry == {'key': 'ps1'}
    named = {'logos': ['Nintendo', 'AMD (ATI)']}
    assert with_owner(named, 'Sony') is named
    assert with_owner(None, 'Sony') is None


def test_a_short_list_is_written_out():
    html = _notice(['Sony', 'Logitech'])
    assert 'including Sony, Logitech.' in html
    assert '<details' not in html


def test_a_long_list_shows_the_best_known_and_the_rest_behind_a_button():
    names = ['Zenith', 'Sega', 'Nintendo'] + [f'Maker {n}' for n in range(12)]
    html = _notice(names)
    line, rest = html.split('<details>')
    assert 'including Nintendo, Sega.' in line
    assert all(re.search(rf'{n}[,<]', rest) for n in names)


def test_a_page_with_no_makers_still_names_companies():
    assert 'including Nintendo, Sony, Sega, Microsoft, Atari.' in _notice([])


def test_the_background_remover_waits_less_than_the_upscaler(monkeypatch):
    seen = []
    monkeypatch.setattr(upscale_worker, 'serve', lambda *a: seen.append(a))
    rembg_worker.child_main([])
    assert seen[0][2] == rembg_worker.IDLE_SECONDS < upscale_worker.IDLE_SECONDS
