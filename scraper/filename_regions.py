"""The region tag in a ROM's file name or a game's title: (USA), (E), (Japan, USA)."""
import re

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


def extract_region_from_filename(filename):
    """The region a file name's tag names, or None. A game title can be given
    too: its parentheses read the same way."""
    if not filename:
        return None
    for pattern, region in REGION_TAGS:
        if re.search(pattern, filename, re.IGNORECASE):
            return region
    return None
