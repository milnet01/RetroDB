# =============================================================================
# Pass 59.1-59.9 — destructive-operation regression pins
# =============================================================================
# Every finding here could destroy user data. None of them had a test before,
# which is why all nine survived to a shipped release: the suite stayed green
# across each fix.
#
#   59.1  clear_scraped_data must act on the rows its preview counted
#   59.2  media paths must resolve when IMAGE_PATH and STATIC_PATH are split
#   59.3  bulk edit must not carry a second copy of the appendable-field list
#   59.4  the orphan sweep must not delete a file written during the scan
#   59.5  boxart_3d must be cleared from the DB, not just unlinked
#   59.6  batch_create_m3u must honour delete_archives
#   59.7  the resize job must not upscale its own responsive variants
#   59.9  RAWG screenshots must not collide with the ones already stored
# =============================================================================

import os
import sqlite3

import pytest

from tests._util import read_source, read_module_source, slice_function
from tests.test_pass59_rom_tools import rom_client  # noqa: F401
from tests._versions_util import vdb  # noqa: F401


def _scraped_cols():
    """Every column clear_scraped_data() nulls, read from the module itself so
    this fixture cannot drift out of step with it."""
    from services.game_cleanup import _SCRAPED_FIELDS
    # boxart_3d is named explicitly rather than taken from _SCRAPED_FIELDS:
    # 59.5 is precisely that it was ABSENT from that tuple, so deriving the
    # column list alone would make the table lack it and every test in this
    # module error on the schema instead of failing on the behaviour.
    return tuple(dict.fromkeys(
        tuple(_SCRAPED_FIELDS) + ('boxart_3d', 'scrape_history', 'box_faces')))


@pytest.fixture
def cleanup_db(tmp_path, monkeypatch):
    """A games table holding one scraped row and one never-scraped row."""
    db_path = tmp_path / 'roms.db'
    cols = ', '.join(f"{c} TEXT" for c in _scraped_cols())
    conn = sqlite3.connect(str(db_path))
    try:
        with conn:
            conn.execute(f"""
                CREATE TABLE games (
                    id INTEGER PRIMARY KEY,
                    title TEXT,
                    rom_path TEXT,
                    system_id INTEGER,
                    scraped INTEGER DEFAULT 0,
                    hltb_match_reviewed INTEGER NOT NULL DEFAULT 0,
                    {cols}
                )
            """)
            conn.execute(
                "INSERT INTO games (id, title, rom_path, system_id, scraped, "
                "genre, boxart, boxart_3d) VALUES (1, 'Scraped Game', "
                "'/roms/a.zip', 1, 1, 'Platform', '1_boxart.png', '1_3d.png')"
            )
            conn.execute(
                "INSERT INTO games (id, title, rom_path, system_id, scraped, "
                "genre, boxart) VALUES (2, 'Hand Curated', '/roms/b.zip', 1, 0, "
                "'My Genre', '2_custom.png')"
            )
    finally:
        conn.close()

    import config as _config
    monkeypatch.setattr(_config, 'DB_PATH', str(db_path))
    return db_path


def _row(db_path, game_id):
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        return conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
    finally:
        conn.close()


# -----------------------------------------------------------------------------
# 59.1 — the action must match the preview it is measured against
# -----------------------------------------------------------------------------
class TestClearScrapedDataHonoursScrapedFilter:
    def test_never_scraped_row_is_untouched(self, cleanup_db, monkeypatch):
        import services.game_cleanup as gc
        monkeypatch.setattr(gc, 'reset_game_title_from_filename', lambda *a, **k: None)

        cleared, _ = gc.clear_scraped_data()

        # The dialog promises preview_scraped_data()'s count; the action must
        # not exceed it. One row is scraped, so exactly one row is cleared.
        assert cleared == 1
        curated = _row(cleanup_db, 2)
        assert curated['genre'] == 'My Genre'
        assert curated['boxart'] == '2_custom.png'
        assert curated['scraped'] == 0

    def test_scraped_row_is_cleared(self, cleanup_db, monkeypatch):
        import services.game_cleanup as gc
        monkeypatch.setattr(gc, 'reset_game_title_from_filename', lambda *a, **k: None)

        gc.clear_scraped_data()

        scraped = _row(cleanup_db, 1)
        assert scraped['genre'] is None
        assert scraped['boxart'] is None
        assert scraped['scraped'] == 0

    def test_cleared_count_equals_preview(self, cleanup_db, monkeypatch):
        import services.game_cleanup as gc
        monkeypatch.setattr(gc, 'reset_game_title_from_filename', lambda *a, **k: None)

        promised = gc.preview_scraped_data()
        cleared, _ = gc.clear_scraped_data()
        # Exactly one fixture row is scraped; 0 == 0 must not satisfy this.
        assert promised == 1
        assert cleared == promised

    def test_system_scoped_clear_also_honours_the_filter(self, cleanup_db, monkeypatch):
        import services.game_cleanup as gc
        monkeypatch.setattr(gc, 'reset_game_title_from_filename', lambda *a, **k: None)

        promised = gc.preview_scraped_data(system_id=1)
        cleared, _ = gc.clear_scraped_data(system_id=1)
        assert cleared == promised == 1
        assert _row(cleanup_db, 2)['genre'] == 'My Genre'


# -----------------------------------------------------------------------------
# 59.5 — boxart_3d was unlinked from disk but left naming the deleted file
# -----------------------------------------------------------------------------
class TestBoxart3dIsClearedFromTheDb:
    def test_boxart_3d_is_nulled(self, cleanup_db, monkeypatch):
        import services.game_cleanup as gc
        monkeypatch.setattr(gc, 'reset_game_title_from_filename', lambda *a, **k: None)

        gc.clear_scraped_data()

        # delete_game_images() unlinks the 3D boxart and its -sm/-md siblings,
        # so leaving the column set is a dangling reference site-wide.
        assert _row(cleanup_db, 1)['boxart_3d'] is None

    def test_boxart_3d_is_declared_scraped(self):
        from services.game_cleanup import _SCRAPED_FIELDS
        assert 'boxart_3d' in _SCRAPED_FIELDS


# -----------------------------------------------------------------------------
# 59.2 — a frozen build splits IMAGE_PATH and STATIC_PATH across two trees
# -----------------------------------------------------------------------------
def _split_layout(tmp_path, monkeypatch):
    """The PyInstaller shape: STATIC_PATH in the read-only bundle, IMAGE_PATH
    beside the launcher. Deliberately NOT nested -- nesting them is what hid
    this defect, since safe_path then accepted every image by accident."""
    import config
    bundle = tmp_path / 'bundle' / 'static'
    data = tmp_path / 'data' / 'static' / 'images'
    monkeypatch.setattr(config, 'STATIC_PATH', str(bundle))
    monkeypatch.setattr(config, 'IMAGE_PATH', str(data))
    monkeypatch.setattr(config, 'VIDEO_PATH', str(data.parent / 'videos'), raising=False)
    for sub in ('boxart', 'boxart_3d', 'screenshots', 'fanart', 'game_logos', 'boxart_back', 'manuals'):
        (data / sub).mkdir(parents=True, exist_ok=True)
    (data.parent / 'videos').mkdir(parents=True, exist_ok=True)
    return bundle, data


class TestMediaPathsResolveOnASplitLayout:
    def test_existing_boxart_is_not_reported_missing(self, tmp_path, monkeypatch):
        _bundle, data = _split_layout(tmp_path, monkeypatch)
        (data / 'boxart' / '1_boxart.png').write_bytes(b'x')

        from services.media_cleanup import find_missing_media_refs
        game = {'id': 1, 'title': 'Sonic', 'boxart': '1_boxart.png',
                'boxart_3d': '', 'screenshots': '', 'fanart': '', 'game_logo': '', 'boxart_back': '',
                'video': '', 'manual': ''}
        affected, _guarded = find_missing_media_refs([game])

        # Before the fix every image resolved to None and the whole library
        # was reported missing, so "clear missing media references" NULLed
        # every media column in one click.
        assert affected == []

    def test_resolver_accepts_an_image_under_image_path(self, tmp_path, monkeypatch):
        _bundle, data = _split_layout(tmp_path, monkeypatch)
        (data / 'boxart' / '1_boxart.png').write_bytes(b'x')

        from services.game_media_service import resolve_media_path
        resolved = resolve_media_path('1_boxart.png', 'boxart')
        assert resolved is not None
        assert os.path.exists(resolved)

    def test_traversal_is_still_refused(self, tmp_path, monkeypatch):
        _split_layout(tmp_path, monkeypatch)
        from services.game_media_service import resolve_media_path
        assert resolve_media_path('../../../etc/passwd', 'boxart') is None

    # 59.72 — a container-relative value ("images/boxart/x") names a file in
    # the writable tree, the same form find_orphaned_media computes against
    # the parent of IMAGE_PATH. Joined to STATIC_PATH it pointed into the
    # bundle, so the file read as missing and could be cleared.
    def test_container_relative_boxart_is_not_reported_missing(self, tmp_path, monkeypatch):
        _bundle, data = _split_layout(tmp_path, monkeypatch)
        (data / 'boxart' / '1_boxart.png').write_bytes(b'x')

        from services.media_cleanup import find_missing_media_refs
        game = {'id': 1, 'title': 'Sonic', 'boxart': 'images/boxart/1_boxart.png',
                'boxart_3d': '', 'screenshots': '/images/screenshots/1_s.png',
                'fanart': '', 'game_logo': '', 'boxart_back': '', 'video': '', 'manual': ''}
        (data / 'screenshots' / '1_s.png').write_bytes(b'x')
        affected, _guarded = find_missing_media_refs([game])
        assert affected == []

    def test_resolver_accepts_a_container_relative_image(self, tmp_path, monkeypatch):
        _bundle, data = _split_layout(tmp_path, monkeypatch)
        (data / 'boxart' / '1_boxart.png').write_bytes(b'x')

        from services.game_media_service import resolve_media_path
        resolved = resolve_media_path('images/boxart/1_boxart.png', 'boxart')
        assert resolved == str(data / 'boxart' / '1_boxart.png')

    def test_container_relative_traversal_is_refused(self, tmp_path, monkeypatch):
        _split_layout(tmp_path, monkeypatch)
        from services.game_media_service import resolve_media_path
        from services.media_cleanup import _resolve_media_path
        assert resolve_media_path('images/../../../etc/passwd', 'boxart') is None
        assert _resolve_media_path('images/../../../etc/passwd', '/unused', 'images/') is None


# -----------------------------------------------------------------------------
# 59.4 — a file written DURING the scan must survive the sweep
# -----------------------------------------------------------------------------
class TestOrphanSweepDeleteTimeGuard:
    def test_file_written_during_the_scan_is_not_deleted(self, tmp_path, monkeypatch):
        _bundle, data = _split_layout(tmp_path, monkeypatch)
        victim = data / 'boxart' / 'fresh.png'
        victim.write_bytes(b'x')

        scan_started_at = os.stat(victim).st_mtime - 5  # scan began before the write

        from services.media_cleanup import clean_orphaned_files
        # scan_mtime EQUALS the current mtime -- the exact shape the old guard
        # missed, because it compared current-vs-recorded rather than against
        # the scan start. docs/specs/image-pipeline.md §10 item 3 states the
        # rule as `stat.st_mtime <= scan_started_at`.
        deleted, _errors, _freed = clean_orphaned_files([{
            'path': str(victim),
            'mtime': os.stat(victim).st_mtime,
            'scan_started_at': scan_started_at,
        }])

        assert victim.exists(), "a file written during the scan was deleted"
        assert deleted == 0

    def test_genuinely_old_orphan_is_still_deleted(self, tmp_path, monkeypatch):
        _bundle, data = _split_layout(tmp_path, monkeypatch)
        stale = data / 'boxart' / 'stale.png'
        stale.write_bytes(b'x')
        old = os.stat(stale).st_mtime
        os.utime(stale, (old - 100, old - 100))

        from services.media_cleanup import clean_orphaned_files
        deleted, _errors, _freed = clean_orphaned_files([{
            'path': str(stale),
            'mtime': os.stat(stale).st_mtime,
            'scan_started_at': old,  # scan began after the file was last written
        }])

        assert not stale.exists()
        assert deleted == 1


# -----------------------------------------------------------------------------
# 59.3 / 59.7 / 59.9 — pins on code that is inline in a long method or in JS
# -----------------------------------------------------------------------------
class TestBulkEditHasNoSecondFieldList:
    def test_client_does_not_carry_its_own_appendable_list(self):
        src = read_source('static/js/bulk-edit.js')
        # The server (routes/games.py) is the authority and re-validates every
        # field. A second copy here drifted and silently lost 'perspective'
        # and 'dimension', so ticking Append REPLACED them instead.
        assert 'APPENDABLE_FIELDS' not in src

    @pytest.mark.parametrize('field', ['region', 'players', 'modes', 'campaign',
                                       'esrb_rating'])
    def test_server_refuses_append_on_a_field_it_does_not_append(
            self, rom_client, vdb, field):  # noqa: F811
        # Behavioural, not a source pin: the server is the authority on which
        # fields can be appended to, so ask it.
        post, _roms = rom_client
        gid = vdb.game('Game')
        value = 2 if field == 'players' else 'Europe'
        resp = post('/api/games/bulk-edit', {
            'game_ids': [gid], 'fields': {field: value},
            'field_modes': {field: 'append'}})
        assert resp.status_code == 400, resp.get_json()

    def test_modal_toggles_are_all_server_appendable(self):
        import re
        modal = read_source('templates/_bulk_edit_modal.html')
        server = read_source('routes/games.py')
        listed = re.search(r"appendable_fields = \[(.*?)\]", server, re.S).group(1)
        allowed = set(re.findall(r"'([a-z_]+)'", listed))
        # Each switch is one append_toggle('field', ...) call (L30-F13).
        rendered = set(re.findall(r"\{\{ append_toggle\('([a-z_]+)'", modal))
        assert rendered, "no append toggles found -- selector drifted"
        assert rendered <= allowed, (
            f"modal offers Append for fields the server will not append: "
            f"{sorted(rendered - allowed)}"
        )


class TestResizeJobSkipsItsOwnVariants:
    def test_variant_suffixes_are_excluded_from_the_file_list(self):
        import services.jobs.image_resize as mod
        src = slice_function(read_module_source(mod), '_worker')
        assert '_RESPONSIVE_VARIANTS.get(img_type' in src
        assert 'stem.endswith(variant_suffixes)' in src

    def test_suffixes_are_not_a_second_hardcoded_copy(self):
        import services.jobs.image_resize as mod
        src = read_module_source(mod)
        assert "'-sm'" not in src and '"-sm"' not in src, (
            "hardcoded variant suffix -- derive it from _RESPONSIVE_VARIANTS "
            "so the two cannot drift"
        )


class TestRawgScreenshotsDoNotCollide:
    def test_rawg_loop_offsets_and_skips_existing(self):
        import scraper.metadata_merger as mod
        src = slice_function(read_module_source(mod), 'apply_rawg_to_metadata')
        # Mirrors the IGDB / TGDB / ScreenScraper loops. Fixed indices meant a
        # re-scrape overwrote a stored screenshot, dedup then deleted it as a
        # duplicate of itself, and the name stayed in games.screenshots.
        assert 'start_num = _shot_start(existing_ss, 1)' in src
        assert '_rawg_ss{start_num + i}' in src
        # The skip itself lives in the loop every source shares (PASS-59-589).
        assert '_fetch_new_screenshots(' in src
        assert '_skip_screenshot(filename, local_path, existing, relisted)' in slice_function(
            read_module_source(mod), '_fetch_new_screenshots')


class TestBatchM3uHonoursDeleteArchives:
    """Behaviour: batch_create_m3u runs with a stub create_m3u_playlist and
    the test reads what it was asked and what the batch reports."""

    @staticmethod
    def _tools(tmp_path, calls, moved):
        import scraper.rom_tools as mod
        tools = mod.ArchiveScanner(mod.ROMToolsConfig())
        archive = tmp_path / 'game.zip'
        archive.write_bytes(b'x')

        def fake(path, move_to_staging=True, staging_folder=None):
            calls.append((path, move_to_staging, staging_folder))
            out = {'success': True, 'm3u_path': 'x.m3u', 'file_count': 2}
            if moved and move_to_staging:
                out.update(archive_moved=True, moved_to='staged/game.zip')
            return out
        tools.create_m3u_playlist = fake
        return tools, str(archive)

    def test_originals_stay_when_delete_archives_is_off(self, tmp_path):
        calls = []
        tools, archive = self._tools(tmp_path, calls, moved=True)
        res = tools.batch_create_m3u([archive], delete_archives=False)
        assert calls == [(archive, False, None)]
        assert res['moved_archives'] == 0
        assert (tmp_path / 'game.zip').exists()

    def test_move_flag_and_folder_are_passed_through(self, tmp_path):
        calls = []
        tools, archive = self._tools(tmp_path, calls, moved=True)
        staging = str(tmp_path / 'stage')
        res = tools.batch_create_m3u([archive], delete_archives=True,
                                     staging_folder=staging)
        assert calls == [(archive, True, staging)]
        assert res['moved_archives'] == 1
        assert res['details'][0]['moved'] is True
        # The batch does not move the file a second time itself.
        assert (tmp_path / 'game.zip').exists()
