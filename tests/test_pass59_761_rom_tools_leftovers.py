"""PASS-59-761: one unwanted-file default, one archive listing, no unread settings."""
import zipfile

import scraper.rom_tools as rt

UNREAD = ('output_path', 'archive_types', 'verify_integrity', 'generate_m3u',
          'remove_unwanted')


def _scanner():
    return rt.ArchiveScanner(rt.ROMToolsConfig())


def test_the_scanner_and_the_settings_share_one_unwanted_default():
    from routes import tools
    assert tools.rom_tools_defaults()['unwanted_patterns'] == list(rt.DEFAULT_UNWANTED_PATTERNS)


def test_the_default_spares_a_file_named_release():
    # "release.*" would take a game's own file of that name.
    names = ['Release.bin', 'readme.sfc', 'info.nfo', 'cover.PNG']
    assert _scanner()._find_unwanted_files(names) == ['info.nfo', 'cover.PNG']


def test_the_defaults_hold_no_unread_setting():
    from routes import tools
    assert not set(UNREAD) & set(tools.rom_tools_defaults())
    assert not set(UNREAD) & set(rt.ROMToolsConfig().to_dict())


def test_both_listings_agree_and_leave_out_folders(tmp_path):
    path = tmp_path / 'Game.zip'
    with zipfile.ZipFile(path, 'w') as zf:
        zf.writestr('docs/', b'')
        zf.writestr('docs/readme.txt', b'hi')
        zf.writestr('Game.bin', b'x')
    detailed = [f['name'] for f in _scanner().get_archive_contents_detailed(str(path))['files']]
    assert detailed == ['docs/readme.txt', 'Game.bin']
    assert _scanner()._list_archive_contents(path) == detailed


def test_an_unreadable_archive_is_an_error_not_an_empty_one(tmp_path):
    path = tmp_path / 'Game.zip'
    path.write_bytes(b'not a zip')
    assert _scanner().get_archive_contents_detailed(str(path))['success'] is False
    assert _scanner().clean_archive(str(path))['success'] is False


def test_a_utf8_name_without_the_zip_flag_is_read_as_utf8(tmp_path):
    # Some zippers write UTF-8 names without saying so; zipfile reads them as cp437.
    path = tmp_path / 'Game.zip'
    with zipfile.ZipFile(path, 'w') as zf:
        zf.writestr('Pokemon.cue', b'FILE "x.bin" BINARY\n')
    path.write_bytes(path.read_bytes().replace(b'Pokemon', 'Pokéon'.encode()))
    name = 'Pokéon.cue'
    assert _scanner()._list_archive_contents(path) == [name]
    assert _scanner()._read_member_text(path, name).startswith('FILE')
