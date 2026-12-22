# Tests for services/formatters.py

import pytest

from services.formatters import FOLDER_ALIASES, format_size, get_manufacturer
from services.system_catalog import SYSTEM_SPECS


class TestFormatSize:
    def test_none_returns_unknown(self):
        assert format_size(None) == "Unknown"

    def test_zero_bytes(self):
        assert format_size(0) == "0.0 B"

    def test_bytes_under_kb(self):
        assert format_size(512) == "512.0 B"

    def test_kilobytes(self):
        assert format_size(1024) == "1.0 KB"
        assert format_size(1536) == "1.5 KB"

    def test_megabytes(self):
        assert format_size(1024 * 1024) == "1.0 MB"
        assert format_size(100 * 1024 * 1024) == "100.0 MB"

    def test_gigabytes(self):
        assert format_size(1024 ** 3) == "1.0 GB"
        assert format_size(50 * (1024 ** 3)) == "50.0 GB"

    def test_terabytes(self):
        assert format_size(1024 ** 4) == "1.0 TB"

    def test_petabytes_fallthrough(self):
        # Anything >= 1 PB falls through to the final PB formatting.
        assert format_size(1024 ** 5) == "1.0 PB"
        assert format_size(3 * 1024 ** 5) == "3.0 PB"
        assert format_size(1024 ** 6) == "1024.0 PB"


class TestGetManufacturer:
    @pytest.mark.parametrize("folder, expected", [
        ('nes', 'Nintendo'),
        ('snes', 'Nintendo'),
        ('switch', 'Nintendo'),
        ('gba', 'Nintendo'),
        ('psx', 'Sony'),
        ('ps5', 'Sony'),
        ('psvita', 'Sony'),
        ('genesis', 'Sega'),
        ('saturn', 'Sega'),
        ('dreamcast', 'Sega'),
        ('xbox', 'Microsoft'),
        ('xbox360', 'Microsoft'),
    ])
    def test_known_console_folders(self, folder, expected):
        assert get_manufacturer(folder) == expected

    def test_case_insensitive(self):
        assert get_manufacturer('NES') == 'Nintendo'
        assert get_manufacturer('Xbox360') == 'Microsoft'

    def test_unknown_folder_returns_other(self):
        assert get_manufacturer('not_a_real_system') == 'Other'

    def test_empty_folder_returns_other(self):
        assert get_manufacturer('') == 'Other'
        assert get_manufacturer(None) == 'Other'

    def test_a_folder_alias_only_points_at_the_catalog(self):
        # The catalog is the one place makers are written (PASS-59-578): the
        # table here may only send a folder it lacks to one it has.
        for alias, folder in FOLDER_ALIASES.items():
            assert alias not in SYSTEM_SPECS
            assert folder in SYSTEM_SPECS

    @pytest.mark.parametrize('alias,maker', [
        ('gamecube', 'Nintendo'), ('3ds', 'Nintendo'), ('superfamicom', 'Nintendo'),
        ('vita', 'Sony'), ('sms', 'Sega'), ('32x', 'Sega'), ('gg', 'Sega'),
        ('sg1000', 'Sega'), ('lynx', 'Atari'), ('jaguar', 'Atari'), ('coleco', 'Coleco'),
    ])
    def test_a_folder_alias_has_its_maker(self, alias, maker):
        assert get_manufacturer(alias) == maker

    def test_3do_maker_is_the_one_the_museum_shows(self):
        assert get_manufacturer('3do') == SYSTEM_SPECS['3do']['manufacturer']


@pytest.mark.parametrize('folder,maker', [
    ('sfc', 'Nintendo'), ('n64dd', 'Nintendo'), ('atarilynx', 'Atari'),
    ('atarijaguar', 'Atari'), ('sg-1000', 'Sega'), ('tg-cd', 'NEC'),
    ('nes', 'Nintendo'), ('not-a-console', 'Other'),
])
def test_manufacturer_falls_back_to_system_specs(folder, maker):
    # ES-DE folders the short map lacked were all "Other" on Analytics (PASS-59-249).
    assert get_manufacturer(folder) == maker


def test_arcade_folders_share_one_entry_but_not_one_dict():
    folders = ('arcade', 'mame', 'fbneo', 'consolearcade')
    entries = [SYSTEM_SPECS[f] for f in folders]
    assert all(e == entries[0] for e in entries)
    assert len({id(e) for e in SYSTEM_SPECS.values()}) == len(SYSTEM_SPECS)
