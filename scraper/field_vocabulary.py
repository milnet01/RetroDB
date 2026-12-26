# =============================================================================
# FIELD VOCABULARY
# =============================================================================
# The values the app allows for its text fields (genre, modes, ratings, ...) and
# the other spellings that collapse to them. One home for the vocabulary, so a
# provider change in scrape_ai.py never touches what normalisation, the
# migrations, field credits and the metadata merger depend on.
#
#   FIELD_SCHEMAS       field -> the allowed values
#   PLATFORM_ALIASES, DIMENSION_ALIASES, RATING_ALIASES
#                       other spellings -> the allowed value
#   ESRB_SPELLINGS      every ESRB spelling -> its code; the AI aliases, the
#                       ScreenScraper parser and
#                       metadata_normalizer.normalize_esrb_rating all use it
#   VALIDATE_FIELDS     fields AI Fill checks even when already filled
#
# scrape_ai still exposes these names (it imports them), so old imports work.
# =============================================================================

from services.game_utils import RATING_COLUMNS

# ESRB spellings (upper case) -> code. Includes KA / K-A, the pre-1998 rating
# replaced by E. "NOT RATED" is not here: it means no rating (None), in the
# normalizer and in the AI table (RATING_ALIASES below).
ESRB_SPELLINGS = {
    'KA': 'E',
    'K-A': 'E',
    'KIDS TO ADULTS': 'E',
    'EVERYONE': 'E',
    'E10': 'E10+',
    'EVERYONE 10+': 'E10+',
    'EVERYONE 10': 'E10+',
    'TEEN': 'T',
    'MATURE': 'M',
    'MATURE 17+': 'M',
    'ADULTS ONLY': 'AO',
    'ADULTS ONLY 18+': 'AO',
    'RATING PENDING': 'RP',
    'EARLY CHILDHOOD': 'EC',
}

# Schema constraints for validation (values AI must pick from)
FIELD_SCHEMAS = {
    'genre': [
        'Action', 'Action-Adventure', 'Action-Platformer', 'Action-RPG',
        'Adventure', 'Battle-Royale', 'Beat-em-up', 'Board-Card', 'Casual',
        'City-Builder', 'Driving', 'Educational', 'Fighting',
        'First-Person-Shooter', 'Flight', 'Hack-n-Slash', 'Horror',
        'Hunting', 'JRPG', 'Life-Simulation', 'Light-Gun', 'Management',
        'MMORPG', 'Music-Rhythm', 'Party', 'Platformer',
        'Psychological-Horror', 'Puzzle', 'Racing', 'Real-Time Strategy',
        'RPG', 'Shoot-em-up', 'Shooter', 'Simulation', 'Sports', 'Stealth',
        'Strategy', 'Survival', 'Survival-Horror', 'Tower-Defence', 'Trivia',
        'Turn-Based Strategy', 'Vehicular-Combat', 'Visual-Novel',
    ],
    'game_structure': [
        'Hub-Based', 'Immersive-Sim', 'Interactive-Drama', 'Labyrinth',
        'Level-Based', 'Linear', 'Match-Based', 'Metroidvania',
        'Open-World', 'Procedural', 'Roguelike', 'Sandbox', 'Turn-Based',
    ],
    'perspective': [
        'First-Person', 'Isometric', 'Side-Scroller', 'Third-Person',
        'Top-Down', 'Vertical-Scroller',
    ],
    'dimension': [
        '2D', '2.5D', '3D', 'AR (Augmented Reality)',
        'FMV (Full Motion Video)', 'Pseudo-3D', 'VR',
    ],
    'modes': [
        'Asynchronous Multiplayer', 'Cross-Platform Play', 'LAN-System Link',
        'Local Co-op', 'Local Multiplayer', 'MMO', 'Online Co-op',
        'Online Multiplayer', 'Single-Player', 'Split-Screen', 'Versus',
    ],
    'save_type': [
        'Battery-Backed RAM', 'Cartridge-RAM', 'Cassette-Tape', 'Cloud Save',
        'Floppy-Disk', 'Internal Storage', 'Memory Card', 'None', 'Password',
        'Virtual Memory Unit',
    ],
    'other_platforms': [
        # Special
        'Exclusive',
        # PlayStation
        'PlayStation', 'PlayStation 2', 'PlayStation 3', 'PlayStation 4',
        'PlayStation 5', 'PSP', 'PS Vita',
        # Nintendo
        'NES', 'SNES', 'Nintendo 64', 'GameCube', 'Wii', 'Wii U', 'Switch',
        'Game Boy', 'Game Boy Color', 'Game Boy Advance',
        'Nintendo DS', 'Nintendo 3DS', 'Virtual Boy',
        'Famicom Disk System', 'Game & Watch',
        # Sega
        'Master System', 'Genesis', 'Mega Drive', 'Saturn', 'Dreamcast',
        'Sega CD', 'Mega CD', '32X', 'Game Gear', 'SG-1000',
        # Microsoft
        'Xbox', 'Xbox 360', 'Xbox One', 'Xbox Series X', 'Xbox Series S',
        # Atari consoles
        'Atari 2600', 'Atari 5200', 'Atari 7800', 'Atari Lynx',
        'Atari Jaguar', 'Atari Jaguar CD',
        # Atari computers
        'Atari ST', 'Atari 800', 'Atari XE',
        # PC / modern
        'PC', 'DOS', 'Linux', 'Mac', 'Steam', 'iOS', 'Android', 'Stadia',
        # Commodore
        'Amiga', 'Amiga 600', 'Amiga 1200', 'Amiga CD32', 'CDTV',
        'C64', 'VIC-20', 'Commodore Plus/4',
        # British micros
        'Amstrad CPC', 'Amstrad GX4000', 'BBC Micro',
        'Acorn Electron', 'Acorn Archimedes',
        'ZX Spectrum', 'ZX81', 'SAM Coupe', 'Oric',
        # Japanese micros
        'MSX', 'MSX2', 'MSX Turbo R',
        'Sharp X68000', 'Sharp X1',
        'NEC PC-8801', 'NEC PC-9801', 'FM Towns', 'FM-7',
        # Apple
        'Apple II', 'Apple IIGS',
        # Other computers
        'Dragon 32', 'TRS-80', 'TRS-80 CoCo', 'TI-99/4A',
        'Thomson MO/TO', 'Spectravideo',
        # Neo Geo
        'Neo Geo', 'Neo Geo CD', 'Neo Geo Pocket', 'Neo Geo Pocket Color',
        # TurboGrafx / PC Engine
        'TurboGrafx-16', 'TurboGrafx-CD',
        'PC Engine', 'PC Engine CD', 'PC Engine SuperGrafx', 'PC-FX',
        # 3DO / CD-i
        '3DO', 'CD-i',
        # Other consoles
        'ColecoVision', 'Intellivision', 'Vectrex',
        'Odyssey 2', 'Videopac', 'Channel F', 'Bally Astrocade',
        # Handhelds
        'N-Gage', 'WonderSwan', 'WonderSwan Color',
        'Watara Supervision', 'Game.com', 'Pokemon Mini',
        # Arcade
        'Arcade',
    ],
    'campaign': ['Yes', 'No'],
    'esrb_rating': ['EC', 'E', 'E10+', 'T', 'M', 'AO', 'RP'],
    'pegi_rating': ['PEGI 3', 'PEGI 7', 'PEGI 12', 'PEGI 16', 'PEGI 18'],
    'cero_rating': ['A', 'B', 'C', 'D', 'Z'],
    'usk_rating': ['0', '6', '12', '16', '18'],
    'acb_rating': ['G', 'PG', 'M', 'MA15+', 'R18+'],
    'fpb_rating': ['A', 'PG', '7-9 PG', '10', '10-12 PG', '13', '16', '18'],
    'grac_rating': ['ALL', '12', '15', '18'],
    'classind_rating': ['L', '10', '12', '14', '16', '18'],
    'china_rating': ['8+', '12+', '16+'],
}

# Aliases for platform names AI may return in non-canonical form
PLATFORM_ALIASES = {
    # PlayStation
    'ps1': 'PlayStation', 'psx': 'PlayStation', 'playstation 1': 'PlayStation',
    'ps2': 'PlayStation 2', 'ps3': 'PlayStation 3', 'ps4': 'PlayStation 4',
    'ps5': 'PlayStation 5', 'playstation portable': 'PSP',
    'playstation vita': 'PS Vita', 'ps vita': 'PS Vita', 'psvita': 'PS Vita',
    'sony playstation': 'PlayStation', 'sony playstation 2': 'PlayStation 2',
    'sony playstation 3': 'PlayStation 3', 'sony playstation 4': 'PlayStation 4',
    'sony playstation 5': 'PlayStation 5',
    # Nintendo
    'nintendo entertainment system': 'NES', 'famicom': 'NES',
    'super nintendo': 'SNES', 'super nintendo entertainment system': 'SNES',
    'super famicom': 'SNES', 'n64': 'Nintendo 64', 'gc': 'GameCube',
    'nintendo gamecube': 'GameCube', 'nintendo wii': 'Wii',
    'wiiu': 'Wii U', 'nintendo switch': 'Switch',
    'gameboy': 'Game Boy', 'gb': 'Game Boy',
    'gbc': 'Game Boy Color', 'gba': 'Game Boy Advance',
    'nds': 'Nintendo DS', 'ds': 'Nintendo DS', '3ds': 'Nintendo 3DS',
    'fds': 'Famicom Disk System',
    # Sega
    'sega genesis': 'Genesis', 'sega mega drive': 'Mega Drive',
    'megadrive': 'Mega Drive', 'sega master system': 'Master System',
    'sms': 'Master System', 'sega saturn': 'Saturn',
    'sega dreamcast': 'Dreamcast', 'dc': 'Dreamcast',
    'segacd': 'Sega CD', 'megacd': 'Mega CD',
    'sega 32x': '32X', 'sega game gear': 'Game Gear',
    'gamegear': 'Game Gear', 'gg': 'Game Gear',
    'sega sg-1000': 'SG-1000',
    # Microsoft
    'microsoft xbox': 'Xbox', 'xbox360': 'Xbox 360',
    'xboxone': 'Xbox One', 'xbox series x/s': 'Xbox Series X',
    # Atari
    'atari 400': 'Atari 800',
    # PC
    'windows': 'PC', 'microsoft windows': 'PC', 'ibm pc': 'PC',
    'ms-dos': 'DOS', 'macos': 'Mac', 'macintosh': 'Mac',
    # IGDB's names for what the other sections call something else
    'pc (microsoft windows)': 'PC', 'atari 8-bit': 'Atari 800', 'atari st/ste': 'Atari ST',
    'bbc microcomputer system': 'BBC Micro', 'commodore c64/128/max': 'C64',
    'dragon 32/64': 'Dragon 32', 'family computer': 'NES',
    'family computer disk system': 'Famicom Disk System', 'google stadia': 'Stadia',
    'odyssey 2 / videopac g7000': 'Odyssey 2', 'pc-8800 series': 'NEC PC-8801',
    'pc-9800 series': 'NEC PC-9801', 'pokémon mini': 'Pokemon Mini',
    'sega master system/mark iii': 'Master System', 'sega mega drive/genesis': 'Mega Drive',
    'texas instruments ti-99': 'TI-99/4A', 'thomson mo5': 'Thomson MO/TO',
    'turbografx-16/pc engine': 'TurboGrafx-16', 'turbografx-16/pc engine cd': 'TurboGrafx-CD',
    'watara/quickshot supervision': 'Watara Supervision', 'xbox series x|s': 'Xbox Series X',
    'apple macintosh': 'Mac',
    # Commodore
    'commodore 64': 'C64', 'commodore amiga': 'Amiga',
    'commodore vic-20': 'VIC-20', 'vic20': 'VIC-20',
    'amiga cd32': 'Amiga CD32', 'commodore amiga cd32': 'Amiga CD32',
    'commodore cdtv': 'CDTV',
    # British micros
    'cpc': 'Amstrad CPC', 'sinclair zx spectrum': 'ZX Spectrum',
    'spectrum': 'ZX Spectrum', 'sinclair zx81': 'ZX81',
    'bbcmicro': 'BBC Micro', 'sam coupé': 'SAM Coupe',
    # Japanese micros
    'msx1': 'MSX', 'x68000': 'Sharp X68000', 'x1': 'Sharp X1',
    'pc-8801': 'NEC PC-8801', 'pc88': 'NEC PC-8801',
    'pc-9801': 'NEC PC-9801', 'pc98': 'NEC PC-9801',
    'fm towns': 'FM Towns', 'fujitsu fm-7': 'FM-7',
    # TurboGrafx
    'tg16': 'TurboGrafx-16', 'turbografx16': 'TurboGrafx-16',
    'turbografx-cd': 'TurboGrafx-CD',
    'pc engine cd-rom': 'PC Engine CD', 'pcfx': 'PC-FX',
    # Neo Geo
    'neogeo': 'Neo Geo', 'snk neo geo': 'Neo Geo',
    'neo geo aes': 'Neo Geo', 'neo geo mvs': 'Neo Geo',
    'ngp': 'Neo Geo Pocket', 'ngpc': 'Neo Geo Pocket Color',
    # Other
    '3do interactive multiplayer': '3DO', 'philips cd-i': 'CD-i',
    'coleco vision': 'ColecoVision', 'mattel intellivision': 'Intellivision',
    'fairchild channel f': 'Channel F',
    'magnavox odyssey 2': 'Odyssey 2', 'philips videopac': 'Videopac',
    'nokia n-gage': 'N-Gage', 'n-gage': 'N-Gage',
    'bandai wonderswan': 'WonderSwan', 'wonderswan color': 'WonderSwan Color',
    'game and watch': 'Game & Watch',
    'dragon32': 'Dragon 32', 'trs-80 color computer': 'TRS-80 CoCo',
    'coco': 'TRS-80 CoCo', 'ti-99': 'TI-99/4A',
    'texas instruments ti-99/4a': 'TI-99/4A',
}

# Aliases for dimension short forms AI may return
DIMENSION_ALIASES = {
    'ar': 'AR (Augmented Reality)',
    'augmented reality': 'AR (Augmented Reality)',
    'fmv': 'FMV (Full Motion Video)',
    'full motion video': 'FMV (Full Motion Video)',
    'vr': 'VR',
    'pseudo-3d': 'Pseudo-3D',
    'pseudo 3d': 'Pseudo-3D',
}

# Aliases for rating values AI may return in non-canonical form
RATING_ALIASES: dict[str, dict[str, str | None]] = {
    # None means "no rating": the AI answer is dropped. Only "rating pending"
    # is RP.
    'esrb_rating': {
        **{spelling.lower(): code for spelling, code in ESRB_SPELLINGS.items()},
        'not rated': None,
        'unrated': None,
    },
    'pegi_rating': {
        '3': 'PEGI 3', 'pegi3': 'PEGI 3',
        '7': 'PEGI 7', 'pegi7': 'PEGI 7',
        '12': 'PEGI 12', 'pegi12': 'PEGI 12',
        '16': 'PEGI 16', 'pegi16': 'PEGI 16',
        '18': 'PEGI 18', 'pegi18': 'PEGI 18',
    },
    'cero_rating': {
        'all ages': 'A', 'cero a': 'A',
        'cero b': 'B', '12+': 'B',
        'cero c': 'C', '15+': 'C',
        'cero d': 'D', '17+': 'D',
        'cero z': 'Z', '18+': 'Z',
    },
    'usk_rating': {
        'usk 0': '0', 'approved without age restriction': '0',
        'usk 6': '6',
        'usk 12': '12',
        'usk 16': '16',
        'usk 18': '18', 'no youth admitted': '18',
    },
    'acb_rating': {
        'general': 'G',
        'parental guidance': 'PG',
        'mature': 'M',
        'ma 15+': 'MA15+', 'ma15': 'MA15+', 'mature accompanied': 'MA15+',
        'r 18+': 'R18+', 'r18': 'R18+', 'restricted': 'R18+',
    },
    'fpb_rating': {
        'all': 'A', 'all ages': 'A',
        'parental guidance': 'PG',
        '7-9pg': '7-9 PG', '7-9': '7-9 PG',
        '10-12pg': '10-12 PG', '10-12': '10-12 PG',
    },
    'grac_rating': {
        'all': 'ALL', 'all ages': 'ALL',
        'grac all': 'ALL',
        'grac 12': '12',
        'grac 15': '15',
        'grac 18': '18',
    },
    'classind_rating': {
        'livre': 'L', 'free': 'L', 'general audiences': 'L',
        'classind l': 'L',
        'classind 10': '10',
        'classind 12': '12',
        'classind 14': '14',
        'classind 16': '16',
        'classind 18': '18',
    },
    'china_rating': {
        '8+': '8+', '8': '8+', 'china 8+': '8+', 'cadpa 8+': '8+',
        '12+': '12+', '12': '12+', 'china 12+': '12+', 'cadpa 12+': '12+',
        '16+': '16+', '16': '16+', 'china 16+': '16+', 'cadpa 16+': '16+',
    },
}

# Fields that AI Fill should validate even when already populated.
# Schema-constrained fields are checked against schema; accuracy-critical
# fields are verified for correctness.
VALIDATE_FIELDS = {
    'genre', 'modes', 'game_structure', 'perspective', 'dimension',
    'save_type', 'campaign', 'players', 'edition', 'other_platforms',
    'publisher', 'developer', *RATING_COLUMNS,
}
