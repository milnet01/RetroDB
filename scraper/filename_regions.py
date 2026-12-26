"""The region tag in a ROM's file name or a game's title: (USA), (E), (Japan, USA)."""
import re

from services.game_utils import REGION_WORDS

# The first row that matches wins, so a name with two tags takes the one
# listed higher: "Game (Fr) (USA)" reads as USA.
REGION_TAGS = (
    (r'\(USA\)', 'USA'),
    (r'\(US\)', 'USA'),
    (r'\(U\)', 'USA'),
    (r'\(Europe\)', 'Europe'),
    (r'\(EU\)', 'Europe'),
    (r'\(E\)', 'Europe'),
    (r'\(Japan\)', 'Japan'),
    (r'\(JP\)', 'Japan'),
    (r'\(J\)', 'Japan'),
    (r'\(World\)', 'World'),
    (r'\(W\)', 'World'),
    (r'\((?:Fr|France)\)', 'France'),
    (r'\((?:De|Germany)\)', 'Germany'),
    (r'\((?:Es|Spain)\)', 'Spain'),
    (r'\((?:It|Italy)\)', 'Italy'),
    (r'\((?:Br|Brazil)\)', 'Brazil'),
    (r'\((?:K|Korea)\)', 'Korea'),
    (r'\((?:Ch|China)\)', 'China'),
    (r'\(Asia\)', 'Asia'),
    (r'\(PAL\)', 'PAL'),
    (r'\(NTSC\)', 'NTSC'),
    (r'\(USA, Europe\)', 'USA/Europe'),
    (r'\(Japan, USA\)', 'Japan/USA'),
    (r'\(JU\)', 'Japan/USA'),
    (r'\(UE\)', 'USA/Europe'),
)

# Country names the rows above do not list come from the table every other
# region pattern uses, so a new name there is read here too.
_NAMES = {name.lower(): name for name in REGION_WORDS.split('|')}
_NAME = f'(?:{REGION_WORDS})'
_OTHER_NAMES = re.compile(rf'\(({_NAME})\)', re.IGNORECASE)
# Several in one tag, as No-Intro writes them: "(Japan, Europe)".
_SEVERAL = re.compile(rf'\(({_NAME}(?:,\s*{_NAME})+)\)', re.IGNORECASE)


def extract_region_from_filename(filename):
    """The region a file name's tag names, or None. A game title can be given
    too: its parentheses read the same way."""
    if not filename:
        return None
    for pattern, region in REGION_TAGS:
        if re.search(pattern, filename, re.IGNORECASE):
            return region
    found = _OTHER_NAMES.search(filename) or _SEVERAL.search(filename)
    if found:
        return '/'.join(_NAMES[n.strip().lower()] for n in found.group(1).split(','))
    return None
