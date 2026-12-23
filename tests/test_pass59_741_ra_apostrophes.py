"""PASS-59-741: RetroAchievements matching reads the one shared apostrophe list.

Pins what each variant matches as, so sharing the list changes no link."""
import pytest

from scraper.title_normalizer import APOSTROPHES
from services.achievement_linking import normalize_for_ra_match

# Includes the acute accent, which NFKD would split into a space and a
# combining mark if the apostrophes were folded after it.
@pytest.mark.parametrize('mark', list(APOSTROPHES))
def test_every_shared_apostrophe_is_a_possessive(mark):
    assert normalize_for_ra_match(f'Assassin{mark}s Creed') == 'assassin creed'
