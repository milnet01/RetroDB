"""PASS-59-805: a shared credit such as "NEC / Hudson Soft" belongs to its first maker."""
from services import museum_views as mv


def _e(id_, maker, start=1987, end=1994):
    return {'id': id_, 'name': str(id_), 'manufacturer': maker,
            'first_year': start, 'discontinued': end}


def test_a_shared_credit_gets_the_lead_makers_colour():
    entries = mv.add_maker_tones([_e(1, 'Atari'), _e(2, 'NEC'), _e(3, 'NEC / Hudson Soft'),
                                  _e(4, 'Sega')])
    assert [e['tone'] for e in entries] == [0, 1, 1, 2]


def test_the_chart_legend_lists_the_lead_maker_once():
    entries = mv.add_maker_tones([_e(1, 'NEC / Hudson Soft'), _e(2, 'NEC'), _e(3, 'Sega')])
    assert mv.lifespan_chart(entries)['makers'] == [('NEC', 0), ('Sega', 1)]


def test_the_hall_legend_renders_a_shared_credit():
    from flask import render_template
    import app as app_module
    entries = mv.add_maker_tones([_e(1, 'NEC / Hudson Soft')])
    with app_module.app.test_request_context('/museum/hall'):
        html = render_template('museum/hall.html', entries=entries,
                               chart=mv.lifespan_chart(entries), generations=[],
                               museum_view='hall', wings=[], letters=[], families=[],
                               total_systems=1, content_count=0)
    assert '<i class="museum-tone-0" aria-hidden="true"></i>NEC</li>' in html
