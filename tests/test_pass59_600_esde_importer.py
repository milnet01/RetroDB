"""PASS-59-600: the ES-DE importer's helpers stand alone, and one list names
where ES-DE keeps its folders."""
import os

import pytest

from scraper import scrape_esde


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv('HOME', str(tmp_path))
    monkeypatch.setattr(scrape_esde, '_get_esde_media_path', lambda: '')
    monkeypatch.setattr(scrape_esde, '_get_esde_gamelists_path', lambda: '')
    monkeypatch.setattr(scrape_esde, '_get_rom_path', lambda: '')
    return tmp_path


def test_copy_esde_media_defines_no_functions_inside_itself():
    nested = [c for c in scrape_esde.copy_esde_media.__code__.co_consts if hasattr(c, 'co_code')]
    assert nested == []


def test_one_list_names_the_es_de_folders():
    folders = scrape_esde._esde_data_folders()
    assert len(folders) == len(set(folders))
    assert folders[-1].endswith(os.path.join('AppData', 'Roaming', 'ES-DE'))


def test_media_base_search_includes_the_windows_folder(home):
    media = home / 'AppData' / 'Roaming' / 'ES-DE' / 'downloaded_media' / 'nes'
    media.mkdir(parents=True)
    assert scrape_esde._find_esde_media_base('nes', '', None) == str(media)


def test_gamelist_search_uses_the_same_folders(home):
    xml = home / 'AppData' / 'Roaming' / 'ES-DE' / 'gamelists' / 'nes' / 'gamelist.xml'
    xml.parent.mkdir(parents=True)
    xml.write_text('<gameList/>')
    assert scrape_esde.find_gamelist_xml('nes') == str(xml)


@pytest.fixture
def library(tmp_path, monkeypatch):
    gamelists = tmp_path / 'gamelists' / 'nes'
    gamelists.mkdir(parents=True)
    outside = tmp_path / 'outside'
    outside.mkdir()
    monkeypatch.setattr(scrape_esde, '_get_esde_media_path', lambda: '')
    monkeypatch.setattr(scrape_esde, '_get_rom_path', lambda: '')
    return gamelists, outside


def _resolve(path, gamelists):
    return scrape_esde._resolve_media_path(path, str(gamelists), None, None, 'nes')


def test_a_media_path_inside_the_gamelist_folder_is_found(library):
    gamelists, _ = library
    (gamelists / 'a.png').write_bytes(b'x')
    assert os.path.samefile(_resolve('./a.png', gamelists), gamelists / 'a.png')


def test_a_hidden_name_keeps_its_dot(library):
    gamelists, _ = library
    (gamelists / '.hidden.png').write_bytes(b'x')
    assert os.path.samefile(_resolve('./.hidden.png', gamelists), gamelists / '.hidden.png')
    assert os.path.samefile(_resolve('.hidden.png', gamelists), gamelists / '.hidden.png')


def test_the_guard_refuses_paths_outside_the_allowed_folders(library):
    gamelists, outside = library
    secret = outside / 'secret.png'
    secret.write_bytes(b'x')
    assert _resolve(str(secret), gamelists) is None
    assert _resolve('../../outside/secret.png', gamelists) is None
    assert _resolve('', gamelists) is None


def test_the_guard_follows_a_link_out_of_the_folder(library):
    gamelists, outside = library
    (outside / 'secret.png').write_bytes(b'x')
    (gamelists / 'link.png').symlink_to(outside / 'secret.png')
    assert _resolve('./link.png', gamelists) is None


def test_copy_media_refuses_a_file_type_the_folder_does_not_serve(tmp_path, monkeypatch):
    monkeypatch.setattr(scrape_esde, 'IMAGE_PATH', str(tmp_path))
    page = tmp_path / 'x.html'
    page.write_text('<script>')
    assert scrape_esde._copy_media(7, str(page), 'boxart', 'esde_cover') is None
    assert not (tmp_path / 'boxart').exists()
