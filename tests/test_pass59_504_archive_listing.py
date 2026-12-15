"""PASS-59-504: the real archive listing parser, with only the 7z / unrar program faked."""
import zipfile

from scraper.rom_tools import ArchiveScanner, ROMToolsConfig


def _scanner():
    return ArchiveScanner(ROMToolsConfig())


def _fake_run(monkeypatch, stdout):
    import scraper.rom_tools as rt
    monkeypatch.setattr(rt.subprocess, 'run',
                        lambda *_a, **_k: type('R', (), {'returncode': 0, 'stdout': stdout, 'stderr': ''})())


def test_a_zip_lists_its_files_but_not_its_folders(tmp_path):
    path = tmp_path / 'Game.zip'
    with zipfile.ZipFile(path, 'w') as zf:
        zf.writestr('Game.bin', b'12345')
        zf.writestr('docs/', b'')
        zf.writestr('docs/readme.txt', b'hi')
    result = _scanner().get_archive_contents_detailed(str(path))
    assert result['success'] is True
    assert {f['name']: f['size'] for f in result['files']} == {'Game.bin': 5, 'docs/readme.txt': 2}


def test_a_7z_listing_skips_the_archive_itself_and_folders(tmp_path, monkeypatch):
    path = tmp_path / 'Game.7z'
    path.write_bytes(b'x')
    _fake_run(monkeypatch, "\n".join([
        f'Path = {path}', 'Type = 7z', '',
        '----------',
        'Path = Game.bin', 'Folder = -', 'Size = 100', 'Packed Size = 40', '',
        'Path = docs', 'Folder = +', 'Size = 0', '',
        'Path = docs/readme.txt', 'Folder = -', 'Size = 7', 'Packed Size = 5', '']))
    result = _scanner().get_archive_contents_detailed(str(path))
    assert result['success'] is True
    assert [(f['name'], f['size']) for f in result['files']] == [('Game.bin', 100), ('docs/readme.txt', 7)]


def test_a_rar_listing_reads_every_name_and_size(tmp_path, monkeypatch):
    path = tmp_path / 'Game.rar'
    path.write_bytes(b'x')
    _fake_run(monkeypatch, "\n".join([
        ' Name: Game.bin', ' Size: 100', ' Packed size: 40', '',
        ' Name: readme.txt', ' Size: 7', ' Packed size: 5']))
    result = _scanner().get_archive_contents_detailed(str(path))
    assert [(f['name'], f['size'], f['compressed']) for f in result['files']] == [
        ('Game.bin', 100, 40), ('readme.txt', 7, 5)]


def test_an_unknown_archive_type_is_refused(tmp_path):
    result = _scanner().get_archive_contents_detailed(str(tmp_path / 'Game.txt'))
    assert result['success'] is False
