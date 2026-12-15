# =============================================================================
# Pass 52 — accessibility: aria-live announcements for long-running job progress
# =============================================================================
# Regression pins for Pass 52.2. Screen-reader users previously heard nothing
# between a job's "start" and "done" — the unified toast controller updated the
# progress DOM (counts, percent, current item) silently. Pass 52.2 speaks
# throttled milestones + a forced completion line through a dedicated,
# visually-hidden aria-live region.
#
# Templates/JS aren't executed by pytest, so these are source-level + catalog
# checks that keep the wiring (and its translations) in place. Slices are scoped
# to the relevant function bodies so a stray mention elsewhere can't satisfy a
# check (test-audit hardening pattern, cf. test_pass35_36_hardening.py:313).
# =============================================================================

import glob
import os
import re

from tests._util import REPO_ROOT, read_source

PROGRESS_MSGID = "{job}: {current} of {total} ({percent}%)"
PLACEHOLDERS = ("{job}", "{current}", "{total}", "{percent}")


def _human_locales():
    """Every shipped catalog locale except `eo`, the generated pseudolocale.

    Derived from what is on disk rather than restated. This was a hardcoded
    9-tuple, while docs/specs/i18n.md §9 lists 20 human-translation locales —
    so the eleven languages Pass 56 added escaped the translated-content pin
    entirely, and so would the next language pack (Pass 57.7 item 1).
    """
    pattern = os.path.join(REPO_ROOT, "translations", "*", "LC_MESSAGES",
                           "messages.po")
    locales = sorted(
        os.path.basename(os.path.dirname(os.path.dirname(path)))
        for path in glob.glob(pattern)
    )
    human = tuple(loc for loc in locales if loc != "eo")
    # A glob that matched nothing would make every loop below vacuous rather
    # than red — the exact failure mode this derivation exists to remove.
    # Floor is the Pass 43.5/43.6 set (9); the set only ever grows.
    assert len(human) >= 9, f"expected the shipped catalog set, found {human}"
    return human


HUMAN_LOCALES = _human_locales()


def _po_entry(po_path, msgid):
    """(msgstr, flags) of one single-line msgid in a .po file, or (None, ()).

    Reads only that entry instead of parsing the whole catalog: babel's
    read_po over every locale made this test slow, and one message is all it
    needs. Handles a msgstr continued over several quoted lines.
    """
    with open(po_path, encoding="utf-8") as f:
        lines = f.read().splitlines()
    try:
        at = lines.index(f'msgid "{msgid}"')
    except ValueError:
        return None, ()
    flags = []
    i = at - 1
    while i >= 0 and lines[i].startswith("#"):
        if lines[i].startswith("#,"):
            flags += [x.strip() for x in lines[i][2:].split(",")]
        i -= 1
    assert lines[at + 1].startswith("msgstr "), f"{po_path}: unexpected layout"
    parts = [lines[at + 1][len("msgstr "):]]
    j = at + 2
    while j < len(lines) and lines[j].startswith('"'):
        parts.append(lines[j])
        j += 1
    msgstr = "".join(p[1:-1] for p in parts)
    return msgstr.replace('\\"', '"').replace("\\\\", "\\"), tuple(flags)


def _slice(src, start_marker, end_marker):
    start = src.index(start_marker)
    end = src.index(end_marker, start)
    return src[start:end]


def test_announce_region_defined_in_utils():
    """utils.js exposes Notifications.announce() backed by a hidden polite region."""
    src = read_source(os.path.join("static", "js", "utils.js"))
    # Scope to the announce() method body (last method in the Notifications
    # object) so an unrelated mention can't satisfy the check.
    body = _slice(src, "announce(message,", "\n};")
    assert "a11y-progress-announce" in body, "dedicated live-region id missing"
    assert "visually-hidden" in body, "region must reuse the sr-only utility class"
    assert "'aria-live'" in body and "'polite'" in body, "region must be aria-live=polite"
    # The guard itself: skip when not forced and the last spoken update is
    # recent. Naming the parameter and the constant is not the same thing.
    assert re.search(
        r"if \(!force && now - this\._lastAnnounceAt < this\.ANNOUNCE_THROTTLE_MS\) return;\s*"
        r"this\._lastAnnounceAt = now;", body), "throttle guard missing or changed"
    interval = re.search(r"ANNOUNCE_THROTTLE_MS:\s*(\d+)", src)
    assert interval and int(interval.group(1)) >= 1000, "throttle must be a second or more"


def test_toast_controller_announces_progress_and_completion():
    """The unified toast controller drives the announcer from its progress path."""
    src = read_source(os.path.join("static", "js", "toast-controller.js"))
    body = _slice(src, "updateActiveToastContent(toast", "hideActiveToast(type)")
    assert body.count("Notifications.announce(") >= 2, "expected running + completion announce"
    assert "{ force: true }" in body, "completion announce must be forced past the throttle"
    assert PROGRESS_MSGID in body, "running-progress line must be wrapped in t() with the msgid"


def test_progress_msgid_registered_in_js_manifest_and_pot():
    """build_js.py must have carried the new t() literal into the JS manifest + catalog."""
    manifest = read_source(os.path.join("services", "js_i18n_strings.py"))
    assert PROGRESS_MSGID in manifest, "run `python3 build_js.py` — msgid not in JS manifest"
    pot = read_source("messages.pot")
    assert PROGRESS_MSGID in pot, "re-run the pybabel extract — msgid not in messages.pot"


def test_progress_msgid_translated_in_every_human_locale():
    """Each shipped locale translates the announcement (not fuzzy, placeholders intact)."""
    for loc in HUMAN_LOCALES:
        po_path = os.path.join(REPO_ROOT, "translations", loc, "LC_MESSAGES", "messages.po")
        msgstr, flags = _po_entry(po_path, PROGRESS_MSGID)
        assert msgstr is not None, f"{loc}: msgid absent from catalog"
        assert msgstr, f"{loc}: untranslated (would fall back to English)"
        assert "fuzzy" not in flags, f"{loc}: still fuzzy — pybabel compile drops it"
        for placeholder in PLACEHOLDERS:
            assert placeholder in msgstr, f"{loc}: translation dropped {placeholder}"
