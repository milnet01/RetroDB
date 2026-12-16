"""PASS-59-658: the import, analytics and HLTB review pages keep each fact in
one place (one radar field list, one fetch routine, one search-box style,
one named confidence cutoff)."""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
IMPORTS = (ROOT / 'templates/game_imports.html').read_text(encoding='utf-8')
ANALYTICS = (ROOT / 'templates/analytics.html').read_text(encoding='utf-8')
HLTB = (ROOT / 'templates/hltb_review.html').read_text(encoding='utf-8')


def test_radar_labels_and_values_come_from_one_list():
    assert 'const radarFields = [' in ANALYTICS
    assert 'labels: radarFields.map(' in ANALYTICS
    assert 'data: radarFields.map(' in ANALYTICS
    # No second, position-matched list of the fields.
    assert 'mqData.description ||' not in ANALYTICS
    block = ANALYTICS[ANALYTICS.index('const radarFields = ['):]
    block = block[:block.index('];')]
    assert block.count("['") == 14


def test_hltb_confidence_cutoff_is_named():
    assert 'const HLTB_CONF_HIGH_PCT = 85;' in HLTB
    assert 'conf >= 85' not in HLTB
    assert 'conf >= HLTB_CONF_HIGH_PCT' in HLTB


def test_search_boxes_share_one_class():
    assert IMPORTS.count('class="import-search"') == 4
    assert '.import-search {' in IMPORTS
    assert 'border-radius: var(--radius-sm); color: var(--text-primary); font-size: 0.85rem; min-width: 200px' not in IMPORTS


def test_one_fetch_routine_for_the_three_libraries():
    assert IMPORTS.count('async function fetchLibrary(') == 1
    for name in ('Steam', 'Xbox', 'Psn'):
        body = IMPORTS[IMPORTS.index(f'async function fetch{name}Library()'):]
        body = body[:body.index('\n}\n')]
        assert 'fetchLibrary(' in body
        assert 'overlay.classList' not in body


def test_row_cells_are_built_once():
    start = IMPORTS.index('function renderTable(platform)')
    body = IMPORTS[start:IMPORTS.index('function filterGames(')]
    assert body.count('class="checkbox-cell"') == 1
    assert body.count('status-existing') == 1
