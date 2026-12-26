"""Platform names, one home for every source.

A scrape stores a platform's display name. Two vocabularies feed it: ES-DE
folder names (psx, sfc, gbc) and the names other sources return (Sony
PlayStation, Mega Drive/Genesis).
"""
from scraper.field_vocabulary import PLATFORM_ALIASES
from services.game_utils import PLATFORM_NAME_MAP

# ES-DE folder names the shared table (services.game_utils.PLATFORM_NAME_MAP)
# names the same way: one entry there serves both.
_SHARED_FOLDERS = (
    'psx', 'ps1', 'playstation', 'ps2', 'playstation2', 'ps3', 'playstation3', 'ps4', 'ps5',
    'psp', 'psvita', 'nes', 'famicom', 'fds', 'snes', 'n64', 'gc', 'gamecube', 'wii', 'wiiu',
    'switch', 'gb', 'nds', 'sms', 'genesis', 'megadrive', 'segacd', '32x', 'saturn',
    'dreamcast', 'dc', 'gamegear', 'gg', 'sg-1000', 'xbox', 'xbox360', 'xboxone', 'atari2600',
    'dos', 'pc', 'windows', 'amiga', 'vic20', 'cpc', 'msx', 'msx2', 'spectrum', 'bbcmicro',
    'neogeo', 'ngp', 'ngpc', 'tg16', '3do', 'arcade', 'wonderswan', 'colecovision',
    'intellivision', 'vectrex', 'jaguar', 'lynx',
)

# ES-DE folder names that are not in the shared table, or that a scrape stores
# under a different name than the game page shows (gbc is stored as GBC, shown
# as Game Boy Color). Changing one changes what an ES-DE scrape stores.
_ESDE_ONLY_NAMES = {
    'sfc': 'SNES',
    'superfamicom': 'SNES',
    'gbc': 'GBC',
    'gba': 'GBA',
    'n3ds': '3DS',
    '3ds': '3DS',
    'virtualboy': 'Virtual Boy',
    'mastersystem': 'Master System',
    'md': 'Genesis',
    'sega32x': '32X',
    'sg1000': 'SG-1000',
    'atari5200': 'Atari 5200',
    'atari7800': 'Atari 7800',
    'atarilynx': 'Atari Lynx',
    'atarijaguar': 'Atari Jaguar',
    'atarist': 'Atari ST',
    'atari800': 'Atari 8-bit',
    'atari8bit': 'Atari 8-bit',
    'atarixe': 'Atari 8-bit',
    'atarixl': 'Atari 8-bit',
    'amiga1200': 'Amiga',
    'amiga500': 'Amiga',
    'amigacd32': 'Amiga CD32',
    'c64': 'Commodore 64',
    'commodore64': 'Commodore 64',
    'c128': 'Commodore 128',
    'amstradcpc': 'Amstrad CPC',
    'msxturbor': 'MSX turbo R',
    'zxspectrum': 'ZX Spectrum',
    'bbc': 'BBC Micro',
    'apple2': 'Apple II',
    'appleii': 'Apple II',
    'pc88': 'PC-88',
    'pc98': 'PC-98',
    'x68000': 'X68000',
    'fm7': 'FM-7',
    'fmtowns': 'FM Towns',
    'scummvm': 'ScummVM',
    'neogeoaes': 'Neo Geo',
    'neogeocd': 'Neo Geo CD',
    'pcengine': 'TurboGrafx-16',
    'tg-cd': 'TurboGrafx-CD',
    'pcenginecd': 'TurboGrafx-CD',
    'supergrafx': 'SuperGrafx',
    'mame': 'Arcade',
    'fbneo': 'Arcade',
    'fba': 'Arcade',
    'naomi': 'Arcade',
    'wonderswancolor': 'WonderSwan Color',
    'coleco': 'ColecoVision',
    'odyssey2': 'Odyssey 2',
    'videopac': 'Odyssey 2',
    'channelf': 'Channel F',
    'fairchildchannelf': 'Channel F',
    'jaguarcd': 'Atari Jaguar CD',
    'pokemini': 'Pokemon Mini',
    'supervision': 'Supervision',
    'gamate': 'Gamate',
}

FOLDER_PLATFORM_NAMES = {
    **{key: PLATFORM_NAME_MAP[key] for key in _SHARED_FOLDERS},
    **_ESDE_ONLY_NAMES,
}

# Mapping from external scraper names to standardized names
# This handles variations returned by ScreenScraper, IGDB, TGDB, etc.
EXTERNAL_PLATFORM_NAME_MAP = {
    # ScreenScraper variations
    'atari 8bit': 'Atari 8-bit', 'atari8bit': 'Atari 8-bit',
    'atari 800': 'Atari 8-bit', 'atari800': 'Atari 8-bit',
    'atari 400': 'Atari 8-bit', 'atari 130xe': 'Atari 8-bit',
    'atari 65xe': 'Atari 8-bit', 'atari 1200xl': 'Atari 8-bit',
    'atari computers': 'Atari 8-bit',
    # Nintendo
    'nes': 'NES', 'nintendo entertainment system': 'NES',
    'nintendo entertainment system (nes)': 'NES',  # TGDB format
    'famicom': 'NES', 'nintendo famicom': 'NES',
    'famicom disk system': 'Famicom Disk System',
    'super nintendo': 'SNES', 'super famicom': 'SNES', 'super nes': 'SNES',
    'super nintendo (snes)': 'SNES',  # TGDB format
    'super nintendo entertainment system': 'SNES',  # IGDB format
    'nintendo 64': 'Nintendo 64', 'n64': 'Nintendo 64',
    'nintendo gamecube': 'GameCube', 'gamecube': 'GameCube',
    'nintendo wii': 'Wii', 'nintendo wii u': 'Wii U',
    'nintendo switch': 'Switch',
    'nintendo ds': 'Nintendo DS', 'nds': 'Nintendo DS',
    'nintendo 3ds': '3DS', '3ds': '3DS',
    'game boy': 'Game Boy', 'nintendo game boy': 'Game Boy',
    'game boy color': 'GBC', 'nintendo game boy color': 'GBC',
    'game boy advance': 'GBA', 'nintendo game boy advance': 'GBA',
    'virtual boy': 'Virtual Boy', 'nintendo virtual boy': 'Virtual Boy',
    # Sony
    'playstation': 'PlayStation', 'sony playstation': 'PlayStation',
    'playstation 2': 'PlayStation 2', 'ps2': 'PlayStation 2',
    'sony playstation 2': 'PlayStation 2',
    'playstation 3': 'PlayStation 3', 'ps3': 'PlayStation 3',
    'sony playstation 3': 'PlayStation 3',
    'playstation 4': 'PlayStation 4', 'ps4': 'PlayStation 4',
    'sony playstation 4': 'PlayStation 4',
    'playstation 5': 'PlayStation 5', 'ps5': 'PlayStation 5',
    'sony playstation 5': 'PlayStation 5',
    'playstation portable': 'PSP', 'sony playstation portable': 'PSP',
    'playstation vita': 'PS Vita', 'psvita': 'PS Vita',
    'sony playstation vita': 'PS Vita',
    # Sega
    'sega mega drive': 'Genesis', 'mega drive': 'Genesis',
    'sega genesis': 'Genesis',
    'sega mega drive/genesis': 'Genesis',  # IGDB format
    'sega master system': 'Master System',
    'sega master system/mark iii': 'Master System',  # IGDB format
    'sega saturn': 'Saturn', 'sega dreamcast': 'Dreamcast',
    'dreamcast': 'Dreamcast',
    'sega game gear': 'Game Gear', 'game gear': 'Game Gear',
    'sega cd': 'Sega CD',
    'sega 32x': '32X', '32x': '32X',
    'sega sg-1000': 'SG-1000',
    # Microsoft
    'microsoft xbox': 'Xbox', 'xbox': 'Xbox',
    'microsoft xbox 360': 'Xbox 360', 'xbox 360': 'Xbox 360',
    'microsoft xbox one': 'Xbox One', 'xbox one': 'Xbox One',
    # SNK / Neo Geo
    'neo geo': 'Neo Geo', 'neo-geo': 'Neo Geo', 'snk neo geo': 'Neo Geo',
    'neo geo aes': 'Neo Geo',  # IGDB format
    'neo geo cd': 'Neo Geo CD', 'neo-geo cd': 'Neo Geo CD',
    'neo geo pocket': 'Neo Geo Pocket', 'neo geo pocket color': 'Neo Geo Pocket Color',
    # NEC / TurboGrafx
    'turbografx-16': 'TurboGrafx-16', 'turbografx 16': 'TurboGrafx-16',
    'turbografx-16/pc engine': 'TurboGrafx-16',  # IGDB format
    'pc engine': 'TurboGrafx-16', 'nec pc engine': 'TurboGrafx-16',
    'turbografx cd': 'TurboGrafx-CD', 'pc engine cd': 'TurboGrafx-CD',
    'supergrafx': 'SuperGrafx',
    'pc-fx': 'PC-FX',
    # Other consoles
    '3do': '3DO', 'panasonic 3do': '3DO', '3do interactive multiplayer': '3DO',
    'colecovision': 'ColecoVision', 'coleco vision': 'ColecoVision',
    'mattel intellivision': 'Intellivision', 'intellivision': 'Intellivision',
    'vectrex': 'Vectrex', 'gce vectrex': 'Vectrex',
    'wonderswan': 'WonderSwan', 'bandai wonderswan': 'WonderSwan',
    'wonderswan color': 'WonderSwan Color',
    # Computers
    'commodore 64': 'Commodore 64', 'c64': 'Commodore 64',
    'commodore c64/128/max': 'Commodore 64',  # IGDB format
    'amiga': 'Amiga', 'commodore amiga': 'Amiga',
    'amiga cd32': 'Amiga CD32',
    'atari 2600': 'Atari 2600', 'atari vcs': 'Atari 2600',
    'atari 5200': 'Atari 5200', 'atari 7800': 'Atari 7800',
    'atari lynx': 'Atari Lynx', 'atari jaguar': 'Atari Jaguar',
    'atari st': 'Atari ST', 'atari st/ste': 'Atari ST',
    'msx': 'MSX', 'msx2': 'MSX2', 'msx turbo r': 'MSX turbo R',
    'zx spectrum': 'ZX Spectrum', 'sinclair zx spectrum': 'ZX Spectrum',
    'amstrad cpc': 'Amstrad CPC',
    'pc': 'PC', 'dos': 'DOS', 'pc dos': 'DOS', 'ms-dos': 'DOS',
    'windows': 'PC', 'microsoft windows': 'PC',
    'pc-88': 'PC-88', 'pc-98': 'PC-98',
    'x68000': 'X68000', 'sharp x68000': 'X68000',
    'fm towns': 'FM Towns',
    'bbc micro': 'BBC Micro',
    'apple ii': 'Apple II',
    'scummvm': 'ScummVM',
    # Arcade
    'arcade': 'Arcade', 'coin-op': 'Arcade',
}


def esde_platform_name(folder_name):
    """The display name for an ES-DE system folder; an unknown folder is
    shown in capitals."""
    if not folder_name:
        return 'Unknown'
    return FOLDER_PLATFORM_NAMES.get(folder_name.lower().strip(), folder_name.upper())


def normalize_external_platform_name(platform_name):
    """
    Normalize platform names from external scrapers to standard names.
    Use this when processing platforms returned by ScreenScraper, IGDB, TGDB, etc.
    """
    if not platform_name:
        return None
    
    clean_name = platform_name.lower().strip()
    
    # First try exact match in external map
    if clean_name in EXTERNAL_PLATFORM_NAME_MAP:
        return EXTERNAL_PLATFORM_NAME_MAP[clean_name]
    
    # Then try the folder name map
    if clean_name in FOLDER_PLATFORM_NAMES:
        return FOLDER_PLATFORM_NAMES[clean_name]
    
    if clean_name in PLATFORM_ALIASES:
        return PLATFORM_ALIASES[clean_name]

    # An unknown name keeps the source's own capitals
    return platform_name
