"""PASS-59-612: the Archive Scanner page shares its batch, button and warning logic."""
from pathlib import Path

PAGE = (Path(__file__).resolve().parent.parent / "templates" / "archive_scanner.html").read_text()


def test_batch_m3u_shows_the_skipped_disks_warning():
    batch = PAGE.split("async function processBatchM3U()")[1]
    assert "skippedFilesNote(data.skipped_files)" in batch
    assert "skippedNotes" in batch.split("Batch Complete")[1]


def test_single_and_batch_share_one_skipped_note():
    assert PAGE.count("function skippedFilesNote(") == 1
    assert PAGE.count("these disks stay in the folder") == 1


def test_batch_buttons_enabled_by_one_helper():
    assert PAGE.count("removeButton.disabled =") == 1  # one setter, used by the helper and the reset
    assert PAGE.count("setBatchButtonsDisabled(") == 3  # definition, reset, updateBatchButtons
    assert "function updateBatchButtons()" in PAGE


def test_folder_field_uses_shared_css_and_strips_leading_slashes():
    assert "locked-path-wrapper" in PAGE and "locked-input-wrapper" not in PAGE
    assert ".value.trim().replace(/^[\\\\/]+/, '')" in PAGE
