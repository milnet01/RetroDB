# =============================================================================
# RETRODB - Shared Formatters
# =============================================================================
# Byte-size formatting and system→manufacturer lookup used by analytics,
# template filters, and stats endpoints.
# =============================================================================

from babel.numbers import get_decimal_symbol
from flask_babel import get_locale

from services.system_catalog import SYSTEM_SPECS

# Folders SYSTEM_SPECS has no entry for, each pointing at the one it does.
# Makers are written only there (services/system_catalog.py).
FOLDER_ALIASES = {
    'gamecube': 'gc', '3ds': 'n3ds', 'superfamicom': 'sfc', 'vita': 'psvita',
    'sms': 'mastersystem', '32x': 'sega32x', 'gg': 'gamegear',
    'sg1000': 'sg-1000', 'lynx': 'atarilynx', 'jaguar': 'atarijaguar',
    'coleco': 'colecovision',
}


def get_manufacturer(folder):
    """The maker a system folder groups under on Analytics.

    The first maker `SYSTEM_SPECS` names for the folder, or for the one
    FOLDER_ALIASES sends it to ("NEC / Hudson Soft" groups under NEC).
    """
    if not folder:
        return 'Other'
    folder = folder.lower()
    folder = FOLDER_ALIASES.get(folder, folder)
    maker = (SYSTEM_SPECS.get(folder) or {}).get('manufacturer')
    return maker.split(' / ')[0].strip() if maker else 'Other'


_SIZE_UNITS = ('B', 'KB', 'MB', 'GB', 'TB', 'PB')
# The languages RetroDB speaks that name the units another way.
_LOCAL_SIZE_UNITS = {
    'fr': ('o', 'Ko', 'Mo', 'Go', 'To', 'Po'),
    'ru': ('Б', 'КБ', 'МБ', 'ГБ', 'ТБ', 'ПБ'),
    'uk': ('Б', 'КБ', 'МБ', 'ГБ', 'ТБ', 'ПБ'),
}


def number_style():
    """The reader's decimal mark and size units, English outside a request.
    base.html hands the same to utils.js as window.NUMBER_STYLE."""
    locale = get_locale()
    if locale is None:
        return {'decimal': '.', 'units': _SIZE_UNITS}
    return {'decimal': get_decimal_symbol(locale),
            'units': _LOCAL_SIZE_UNITS.get(locale.language, _SIZE_UNITS)}


def format_size(bytes_size):
    """Format bytes to human readable size, as the reader's language writes it."""
    if bytes_size is None:
        return "Unknown"
    style = number_style()
    *smaller, largest = style['units']
    unit = largest
    for candidate in smaller:
        if bytes_size < 1024:
            unit = candidate
            break
        bytes_size /= 1024
    return f"{bytes_size:.1f}".replace('.', style['decimal']) + f" {unit}"
