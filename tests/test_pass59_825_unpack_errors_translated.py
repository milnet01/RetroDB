"""PASS-59-825: the errors from unpacking and cleaning an archive are translatable.

The translator is faked with a marker, so a message that skips it shows plain.
"""
import flask_babel
import pytest

import scraper.rom_tools as rt


@pytest.fixture
def marked(monkeypatch):
    """gettext returns «msgid», with the placeholders filled in."""
    monkeypatch.setattr(flask_babel, 'gettext',
                        lambda s, **kw: '«' + (s % kw if kw else s) + '»')


def _scanner():
    return rt.ArchiveScanner(rt.ROMToolsConfig())


def test_why_an_unpack_was_stopped_is_translated(marked, tmp_path):
    result = rt._run_extract(['sleep', '30'], tmp_path, max_bytes=10**9, timeout=1)
    assert result.stderr == '«nothing was unpacked for 1 seconds»'


def test_a_failed_extraction_is_translated(marked, tmp_path, monkeypatch):
    path = tmp_path / 'Game.7z'
    path.write_bytes(b'x')
    monkeypatch.setattr(rt.ArchiveScanner, '_list_archive_contents', lambda self, _p: ['Game.sfc'])
    monkeypatch.setattr(rt, '_run_extract', lambda *_a, **_k: type(
        'R', (), {'returncode': 2, 'stdout': '', 'stderr': 'boom'})())
    result = _scanner().create_m3u_playlist(str(path))
    assert result['error'] == '«Extraction failed: boom»'


def test_the_create_and_remove_refusals_are_translated(marked, tmp_path):
    missing = str(tmp_path / 'Gone.zip')
    assert _scanner().create_m3u_playlist(missing)['error'] == f'«Archive not found: {missing}»'
    rar = tmp_path / 'Game.rar'
    rar.write_bytes(b'x')
    assert _scanner().remove_files_from_archive(str(rar), ['a'])['error'].startswith('«')


def test_the_messages_stay_plain_without_a_flask_app(tmp_path):
    result = _scanner().create_m3u_playlist(str(tmp_path / 'Game.txt'))
    assert result['success'] is False and result['error']
