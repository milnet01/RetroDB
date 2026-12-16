"""PASS-59-587 (L10-F03): one apostrophe list and one rule for title_normalizer and
match_scorer. These values were taken from the code before the change, so a
change to the shared rule that moves a match result fails here."""
import pytest

from tests._util import REPO_ROOT  # noqa: F401  (ensures sys.path is set)
from scraper.match_scorer import calculate_title_match_score, canonical_title
from scraper.title_normalizer import normalize_for_matching

# Pinned: what the scorer returned for these titles before the change (the
# scorer used to delete the common marks before normalize_for_matching, so its
# own possessive rule never ran for them).

CANONICAL = {"Mario's Picnic": 'marios picnic',
 'Mario’s Picnic': 'marios picnic',
 'Mario`s Picnic': 'marios picnic',
 'Mario´s Picnic': 'mario s picnic',
 'Marios Picnic': 'marios picnic',
 "Assassin's Creed": 'assassins creed',
 'Assassin’s Creed': 'assassins creed',
 'Assassins Creed': 'assassins creed',
 "Assassin's Creed Rogue": 'assassins creed rogue',
 'Rogue': 'rogue',
 "Conker's Bad Fur Day": 'conkers bad fur day',
 'Conkers Bad Fur Day': 'conkers bad fur day',
 'Tom Clancy’s Splinter Cell': 'tom clancys splinter cell',
 'Splinter Cell': 'splinter cell',
 "Don't Starve": 'dont starve',
 'Dont Starve': 'dont starve',
 "Rock'n Roll Racing": 'rockn roll racing',
 "Pokémon's Quest": 'pokemons quest',
 'It’s a Wonderful World': 'its a wonderful world',
 'Its a Wonderful World': 'its a wonderful world',
 "Dragon's Lair II": 'dragons lair 2',
 'Dragon’s Lair 2': 'dragons lair 2',
 'R.B.I. Baseball 3.5': 'rbi baseball 3.5',
 'RBI Baseball 35': 'rbi baseball 35'}

SCORES = [("Mario's Picnic", "Mario's Picnic", 350),
 ("Mario's Picnic", 'Mario’s Picnic', 300),
 ("Mario's Picnic", 'Mario`s Picnic', 300),
 ("Mario's Picnic", 'Mario´s Picnic', 18),
 ("Mario's Picnic", 'Marios Picnic', 300),
 ("Mario's Picnic", "Assassin's Creed", 0),
 ("Mario's Picnic", 'Assassin’s Creed', 0),
 ("Mario's Picnic", 'Assassins Creed', 0),
 ("Mario's Picnic", "Assassin's Creed Rogue", 0),
 ("Mario's Picnic", 'Rogue', 0),
 ('Mario’s Picnic', "Mario's Picnic", 300),
 ('Mario’s Picnic', 'Mario’s Picnic', 350),
 ('Mario’s Picnic', 'Mario`s Picnic', 300),
 ('Mario’s Picnic', 'Mario´s Picnic', 18),
 ('Mario’s Picnic', 'Marios Picnic', 300),
 ('Mario’s Picnic', "Assassin's Creed", 0),
 ('Mario’s Picnic', 'Assassin’s Creed', 0),
 ('Mario’s Picnic', 'Assassins Creed', 0),
 ('Mario’s Picnic', "Assassin's Creed Rogue", 0),
 ('Mario’s Picnic', 'Rogue', 0),
 ('Mario`s Picnic', "Mario's Picnic", 300),
 ('Mario`s Picnic', 'Mario’s Picnic', 300),
 ('Mario`s Picnic', 'Mario`s Picnic', 350),
 ('Mario`s Picnic', 'Mario´s Picnic', 18),
 ('Mario`s Picnic', 'Marios Picnic', 300),
 ('Mario`s Picnic', "Assassin's Creed", 0),
 ('Mario`s Picnic', 'Assassin’s Creed', 0),
 ('Mario`s Picnic', 'Assassins Creed', 0),
 ('Mario`s Picnic', "Assassin's Creed Rogue", 0),
 ('Mario`s Picnic', 'Rogue', 0),
 ('Mario´s Picnic', "Mario's Picnic", 25),
 ('Mario´s Picnic', 'Mario’s Picnic', 25),
 ('Mario´s Picnic', 'Mario`s Picnic', 25),
 ('Mario´s Picnic', 'Mario´s Picnic', 350),
 ('Mario´s Picnic', 'Marios Picnic', 25),
 ('Mario´s Picnic', "Assassin's Creed", 0),
 ('Mario´s Picnic', 'Assassin’s Creed', 0),
 ('Mario´s Picnic', 'Assassins Creed', 0),
 ('Mario´s Picnic', "Assassin's Creed Rogue", 0),
 ('Mario´s Picnic', 'Rogue', 0),
 ('Marios Picnic', "Mario's Picnic", 300),
 ('Marios Picnic', 'Mario’s Picnic', 300),
 ('Marios Picnic', 'Mario`s Picnic', 300),
 ('Marios Picnic', 'Mario´s Picnic', 18),
 ('Marios Picnic', 'Marios Picnic', 350),
 ('Marios Picnic', "Assassin's Creed", 0),
 ('Marios Picnic', 'Assassin’s Creed', 0),
 ('Marios Picnic', 'Assassins Creed', 0),
 ('Marios Picnic', "Assassin's Creed Rogue", 0),
 ('Marios Picnic', 'Rogue', 0),
 ("Assassin's Creed", "Mario's Picnic", 0),
 ("Assassin's Creed", 'Mario’s Picnic', 0),
 ("Assassin's Creed", 'Mario`s Picnic', 0),
 ("Assassin's Creed", 'Mario´s Picnic', 0),
 ("Assassin's Creed", 'Marios Picnic', 0),
 ("Assassin's Creed", "Assassin's Creed", 350),
 ("Assassin's Creed", 'Assassin’s Creed', 300),
 ("Assassin's Creed", 'Assassins Creed', 300),
 ("Assassin's Creed", "Assassin's Creed Rogue", 92),
 ("Assassin's Creed", 'Rogue', 0),
 ('Assassin’s Creed', "Mario's Picnic", 0),
 ('Assassin’s Creed', 'Mario’s Picnic', 0),
 ('Assassin’s Creed', 'Mario`s Picnic', 0),
 ('Assassin’s Creed', 'Mario´s Picnic', 0),
 ('Assassin’s Creed', 'Marios Picnic', 0),
 ('Assassin’s Creed', "Assassin's Creed", 300),
 ('Assassin’s Creed', 'Assassin’s Creed', 350),
 ('Assassin’s Creed', 'Assassins Creed', 300),
 ('Assassin’s Creed', "Assassin's Creed Rogue", 92),
 ('Assassin’s Creed', 'Rogue', 0),
 ('Assassins Creed', "Mario's Picnic", 0),
 ('Assassins Creed', 'Mario’s Picnic', 0),
 ('Assassins Creed', 'Mario`s Picnic', 0),
 ('Assassins Creed', 'Mario´s Picnic', 0),
 ('Assassins Creed', 'Marios Picnic', 0),
 ('Assassins Creed', "Assassin's Creed", 300),
 ('Assassins Creed', 'Assassin’s Creed', 300),
 ('Assassins Creed', 'Assassins Creed', 350),
 ('Assassins Creed', "Assassin's Creed Rogue", 92),
 ('Assassins Creed', 'Rogue', 0),
 ("Assassin's Creed Rogue", "Mario's Picnic", 0),
 ("Assassin's Creed Rogue", 'Mario’s Picnic', 0),
 ("Assassin's Creed Rogue", 'Mario`s Picnic', 0),
 ("Assassin's Creed Rogue", 'Mario´s Picnic', 0),
 ("Assassin's Creed Rogue", 'Marios Picnic', 0),
 ("Assassin's Creed Rogue", "Assassin's Creed", 159),
 ("Assassin's Creed Rogue", 'Assassin’s Creed', 159),
 ("Assassin's Creed Rogue", 'Assassins Creed', 159),
 ("Assassin's Creed Rogue", "Assassin's Creed Rogue", 350),
 ("Assassin's Creed Rogue", 'Rogue', 79),
 ('Rogue', "Mario's Picnic", 0),
 ('Rogue', 'Mario’s Picnic', 0),
 ('Rogue', 'Mario`s Picnic', 0),
 ('Rogue', 'Mario´s Picnic', 0),
 ('Rogue', 'Marios Picnic', 0),
 ('Rogue', "Assassin's Creed", 0),
 ('Rogue', 'Assassin’s Creed', 0),
 ('Rogue', 'Assassins Creed', 0),
 ('Rogue', "Assassin's Creed Rogue", 33),
 ('Rogue', 'Rogue', 350),
 ("Conker's Bad Fur Day", 'Conkers Bad Fur Day', 300),
 ('Conkers Bad Fur Day', 'Tom Clancy’s Splinter Cell', 0),
 ('Tom Clancy’s Splinter Cell', 'Splinter Cell', 120),
 ('Splinter Cell', "Don't Starve", 0),
 ("Don't Starve", 'Dont Starve', 300),
 ('Dont Starve', "Rock'n Roll Racing", 0),
 ("Rock'n Roll Racing", "Pokémon's Quest", 0),
 ("Pokémon's Quest", 'It’s a Wonderful World', 0),
 ('It’s a Wonderful World', 'Its a Wonderful World', 300),
 ('Its a Wonderful World', "Dragon's Lair II", 0),
 ("Dragon's Lair II", 'Dragon’s Lair 2', 300),
 ('Dragon’s Lair 2', 'R.B.I. Baseball 3.5', 0),
 ('R.B.I. Baseball 3.5', 'RBI Baseball 35', 40),
 ("Mario's Picnic", 'Mario', 0),
 ("Assassin's Creed", 'Rogue', 0)]


@pytest.mark.parametrize("title,expected", CANONICAL.items())
def test_canonical_title_unchanged(title, expected):
    assert canonical_title(title) == expected


@pytest.mark.parametrize("a,b,expected", SCORES)
def test_title_match_score_unchanged(a, b, expected):
    assert calculate_title_match_score(a, b) == expected


def test_every_apostrophe_variant_is_dropped_the_same_way():
    """One rule: an apostrophe of any listed kind is deleted, so a possessive
    keeps its s ("Mario's" is "marios") whichever mark the data uses."""
    from scraper.title_normalizer import APOSTROPHES
    # Before this change a direct call stripped the s for these, and kept it
    # only when the scorer had already deleted the mark.
    for mark in APOSTROPHES:
        assert normalize_for_matching("Mario" + mark + "s Picnic") == "marios picnic"
    # The scorer reads the three marks that survive its accent step the same way.
    for mark in "'’`":
        assert calculate_title_match_score("Mario" + mark + "s Picnic", "Mario's Picnic") >= 300
