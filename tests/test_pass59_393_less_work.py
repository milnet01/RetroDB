"""PASS-59-393: RetroAchievements Refresh builds a console's candidate list
once, and reads a ROM once for its MD5."""
import hashlib

from services import achievement_linking as al
from services import rom_identity


def test_one_console_list_is_indexed_once_for_many_games(monkeypatch):
    built = []
    real = al._ra_candidates
    monkeypatch.setattr(al, '_ra_candidates', lambda games: built.append(1) or real(games))
    ra_games = [{'ID': 1, 'Title': 'Gran Turismo 3: A-Spec', 'NumAchievements': 5},
                {'ID': 2, 'Title': 'Sonic the Hedgehog', 'NumAchievements': 5}]
    assert al.match_ra_game('Sonic the Hedgehog', '', ra_games)['ID'] == 2
    assert al.match_ra_game('Gran Turismo 3', '', ra_games)['ID'] == 1
    assert al.match_ra_game('Nothing', '', ra_games) is None
    assert len(built) == 1
    # A new list, even an equal one, is indexed afresh.
    al.match_ra_game('Sonic the Hedgehog', '', list(ra_games))
    assert len(built) == 2


def test_md5_reads_a_plain_rom_once(tmp_path, monkeypatch):
    rom = tmp_path / 'game.gb'
    rom.write_bytes(b'x' * 4096)
    crc_reads = []
    real_crc = rom_identity.zlib.crc32
    monkeypatch.setattr(rom_identity.zlib, 'crc32',
                        lambda *a: crc_reads.append(1) or real_crc(*a))
    assert rom_identity.file_md5(str(rom)) == hashlib.md5(b'x' * 4096).hexdigest()
    assert crc_reads == []
    # file_identity still gives the CRC ScreenScraper needs.
    assert rom_identity.file_identity(str(rom))['crc']
