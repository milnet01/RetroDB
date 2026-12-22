# =============================================================================
# RETRODB - Shared Formatters
# =============================================================================
# Byte-size formatting and system→manufacturer lookup used by analytics,
# template filters, and stats endpoints.
# =============================================================================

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


def format_size(bytes_size):
    """Format bytes to human readable size."""
    if bytes_size is None:
        return "Unknown"
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if bytes_size < 1024:
            return f"{bytes_size:.1f} {unit}"
        bytes_size /= 1024
    return f"{bytes_size:.1f} PB"
