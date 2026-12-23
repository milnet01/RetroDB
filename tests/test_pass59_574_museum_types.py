"""PASS-59-574: the museum takes its arcade boards from SYSTEM_TYPE_MAP, and
the gallery's wings cover every kind that map can give."""
import pytest


@pytest.mark.parametrize('folder', ['naomi', 'naomi2', 'naomigd', 'stv', 'model1', 'model2',
                                    'atomiswave', 'cps2', 'triforce'])
def test_an_arcade_board_is_arcade(folder):
    from routes.museum import _generation_of, _get_system_type
    assert _get_system_type(folder) == 'Arcade'
    assert _generation_of(folder) == 'Arcade'


@pytest.mark.parametrize('folder, kind, generation', [
    ('neogeoaes', 'Console', 'Other'),
    ('sega', 'Console', 'Other'),
    ('vpinball', 'Computer', 'Computers'),
])
def test_what_is_not_an_arcade_board_stays_out_of_arcade(folder, kind, generation):
    from routes.museum import _generation_of, _get_system_type
    assert (_get_system_type(folder), _generation_of(folder)) == (kind, generation)


def test_the_gallery_has_a_wing_for_every_kind(admin_test_client, monkeypatch):
    import routes.museum as museum
    from services.game_utils import SYSTEM_TYPE_MAP
    kinds = sorted(set(SYSTEM_TYPE_MAP.values()))
    entry = dict(id=1, folder='x', manufacturer='', released='', summary='', hw_image=None,
                 game_count=1, has_content=True, tone=0, sort_year=1, first_year=None,
                 discontinued=None, generation='Other', units_sold=None, launch_price=None,
                 rival=None, cpu_mhz=None, ram_kb=None)
    monkeypatch.setattr(museum, '_museum_entries', lambda db: [
        dict(entry, id=i, name=f'Wing {kind}', system_type=kind) for i, kind in enumerate(kinds, 1)])
    client, _csrf = admin_test_client()
    html = client.get('/museum?view=gallery').get_data(as_text=True)
    assert html.count('data-museum-group') == len(kinds)
    # and the type filter above the wall offers the same kinds
    for kind in kinds:
        assert f'<option value="{kind}">' in html
