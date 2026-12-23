"""PASS-59-741: RetroAchievements matching reads the one shared apostrophe list.

Pins what each variant matches as, so sharing the list changes no link."""
import pytest

from scraper.title_normalizer import APOSTROPHES
from services.achievement_linking import normalize_for_ra_match

# The acute accent (chr 180) decomposes into a space before the apostrophe rule
# runs, so its possessive is not trimmed. Pinned as it is today.
ACUTE = chr(180)


@pytest.mark.parametrize('mark', [c for c in APOSTROPHES if c != ACUTE])
def test_every_shared_apostrophe_is_a_possessive(mark):
    assert normalize_for_ra_match(f'Assassin{mark}s Creed') == 'assassin creed'


def test_the_acute_accent_keeps_its_s():
    assert normalize_for_ra_match(f'Assassin{ACUTE}s Creed') == 'assassin s creed'
