"""PASS-59-597: the allowed-values vocabulary and the ESRB spellings have one home."""
import inspect

import pytest

from scraper import field_vocabulary, metadata_normalizer, scrape_ai, scrape_screenscraper


def test_vocabulary_lives_in_field_vocabulary_and_scrape_ai_reexports_it():
    for name in ('FIELD_SCHEMAS', 'PLATFORM_ALIASES', 'DIMENSION_ALIASES',
                 'RATING_ALIASES', 'VALIDATE_FIELDS'):
        assert getattr(scrape_ai, name) is getattr(field_vocabulary, name)
    source = inspect.getsource(scrape_ai)
    assert 'FIELD_SCHEMAS = {' not in source
    assert 'VALIDATE_FIELDS = {' not in source


def test_app_modules_import_the_vocabulary_from_its_home():
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    for rel in ('services/normalization.py', 'services/field_sources.py',
                'services/ai_fill.py'):
        text = (root / rel).read_text(encoding='utf-8')
        assert 'from scraper.scrape_ai import FIELD_SCHEMAS' not in text
        assert 'from scraper.scrape_ai import VALIDATE_FIELDS' not in text


SPELLINGS = ['Everyone', 'Everyone 10+', 'E10', 'Teen', 'Mature', 'Mature 17+', 'Adults Only',
             'Rating Pending', 'Early Childhood', 'KA', 'K-A', 'Kids to Adults']


def _screenscraper_esrb(text):
    jeu = {'classifications': [{'type': 'ESRB', 'text': text}]}
    return scrape_screenscraper.parse_game_data(jeu)['esrb_rating']


@pytest.mark.parametrize('spelling', SPELLINGS)
def test_every_source_maps_an_esrb_spelling_the_same_way(spelling):
    from_normalizer = metadata_normalizer.normalize_esrb_rating(spelling)
    from_ai = scrape_ai.RATING_ALIASES['esrb_rating'][spelling.lower()]
    from_screenscraper = _screenscraper_esrb(spelling)
    assert from_normalizer == from_ai == from_screenscraper
    assert from_normalizer in scrape_ai.FIELD_SCHEMAS['esrb_rating']


def test_screenscraper_keeps_a_code_it_does_not_know_and_a_known_code():
    assert _screenscraper_esrb('e10+') == 'E10+'
    assert _screenscraper_esrb('E') == 'E'
    assert _screenscraper_esrb(' something new ') == 'SOMETHING NEW'


@pytest.mark.parametrize('spelling', ['not rated', 'Not Rated', 'unrated', 'UNRATED'])
def test_not_rated_means_no_rating_everywhere(spelling):
    if spelling.lower() == 'not rated':
        assert metadata_normalizer.normalize_esrb_rating(spelling.upper()) is None
    assert scrape_ai.RATING_ALIASES['esrb_rating'][spelling.lower()] is None
    assert scrape_ai._validate_field('esrb_rating', spelling) == ''


def test_rating_pending_is_still_rp():
    assert scrape_ai.RATING_ALIASES['esrb_rating']['rating pending'] == 'RP'


def test_score_instruction_does_not_give_a_second_source_order():
    prompt = scrape_ai._build_prompt('Zelda', 'NES', ['critic_score', 'user_score'])
    assert prompt.count('OpenCritic, GameRankings') == 1
    assert 'Prefer Metacritic, OpenCritic, and GameFAQs' not in prompt
    assert "each field's own instruction" in prompt


def test_prompt_cleaner_turns_double_quotes_into_single():
    assert scrape_ai._sanitize_prompt_input('The "Best" Game') == "The 'Best' Game"
