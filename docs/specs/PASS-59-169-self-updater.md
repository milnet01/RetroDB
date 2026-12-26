<!-- ants-spec-format: 1 -->
# PASS-59-169 — RetroDB updates itself

**Status:** built 2026-10-27 for 3.33.0 (accepted the same day); the check against a real published release is still owed.
**Kind:** implement.
**Source:** ROADMAP PASS-59-169 (user request and decisions 2026-10-27:
check + one-click install, GitHub Releases, source and standalone installs;
no spec review, the implementation is the review).

Layman: RetroDB notices when a new version is out, shows an admin what is
new, and installs it with one click. It downloads the release, checks the
download is exactly the published file, backs up your database, swaps the
program files, restarts, and goes back to the old version by itself if the
new one does not start. Your games, settings, images and logs are never
touched.

## 1. Goal

An admin sees "RetroDB X.Y.Z is available" on the dashboard and in
Settings > System > Updates, with the release notes. **Download** fetches and
verifies the release in the background; **Install and restart** applies it.
After the restart the page reloads on the new version, or, if the new
version did not come up, on the old one with the reason shown. Source
installs (unzipped `RetroDB-vX.Y.Z-<Platform>.zip`) and standalone installs
(PyInstaller `RetroDB-vX.Y.Z-<Platform>[-CPU]-Standalone.zip`) are both
covered, on Linux, Windows and macOS.

## 2. Non-goals

- No unattended install. Checking can be automatic; installing always takes
  an admin's click (user, 2026-10-27).
- No downgrade and no pre-release channel: only published, non-draft,
  non-pre-release releases are considered, and only when newer than the
  running version (§3).
- Git checkouts are never updated (`git pull` is the developer's tool), and
  neither is an install run under LocalWebServerManager (`LWSM_MANAGED=1`)
  or as a systemd service (`services/updater.py::_is_systemd_service`), whose
  manager restarts the process itself and would race the swap; systemd also
  kills the helper with the service. All still see the notice and a download
  link.

## 3. Where updates come from

`GET https://api.github.com/repos/milnet01/RetroDB/releases`
(`services/updater.py::RELEASES_URL`), the newest releases first. Draft
releases are invisible to anyone without write access, so the maintainer's
existing "review the draft, then publish" step is also the switch that
offers an update to users. The tag is `vX.Y.Z`; versions compare as integer
tuples.

**Web and desktop lines** (PASS-59-271, user 2026-11-09). 4.0.0 is the last
web version, and its fixes are 4.0.x. The desktop and Android app
(PASS-59-270) ships in pieces as 4.1.0, 4.2.0 and on, then 5.0.0.
A release whose major.minor is at most `WEB_LAST_LINE` (4.0) is a web
update: the newest one is offered and installed as below. The newest
release at 4.1.0 or later is the desktop app: status reports it as
`desktop` (version and release page), and the web app links to it and never
installs it. A web fix published after a desktop release is still found,
because the list is read page by page until it holds a web release, not only
GitHub's "latest".

The asset for this install:

| Install | Asset | Checksum | Signature |
|---|---|---|---|
| source | `RetroDB-v{V}-{Platform}.zip` | its line in `SHA256SUMS.txt` | `<asset>.cosign.bundle` |
| standalone | `RetroDB-v{V}-{Platform}-Standalone.zip`, else `RetroDB-v{V}-{Platform}-CPU-Standalone.zip`; a CPU-only build (a `CPU-BUILD` file beside the executable) tries the CPU asset first | `<asset>.sha256` | `<asset>.cosign.bundle` |

`{Platform}` is `Linux`, `macOS` or `Windows`. A download URL must start
with `https://github.com/milnet01/RetroDB/releases/download/`; GitHub then
redirects to its file host, which `requests` follows. A release without a
matching asset, checksum or signature is shown as available but not
installable.

**Checking.** On demand (Check now) and, unless `update_check_auto` is off,
at most once every 24 hours, started in the background by an admin's
dashboard or Settings visit. The result is kept in memory and in
`data/update_check.json`, so a restart does not re-query. A failed check
records its error and keeps the releases already known. Unauthenticated
GitHub API use allows 60 requests an hour per address; one a day is far
below it.

## 4. Download and verify (old version, background job)

`services/updater.py::UpdateJob`, one at a time, admin only.

1. Clear `<BASE_DIR>/.update/download` and `.update/staging` from any
   earlier attempt.
2. Stream the asset to `.update/download/`, refusing more than 3 GiB, and
   hash it as it arrives. Fetch the checksum file (at most 64 KiB) and take
   the line naming the asset. A mismatch deletes the file and stops.
   Then fetch the signature bundle (at most 256 KiB) and check it with the
   `sigstore` package (`verify_signature`): the signer must be
   `release.yml` on tag `v{V}` of this repository
   (`signer_identity`), issued by GitHub Actions. The check takes the file's
   SHA-256, not its bytes. A missing package, a bad
   bundle or another signer deletes the file and stops (PASS-59-170).
3. Extract into `.update/staging/`. Every member name must stay inside the
   staging folder (no absolute paths, no `..`), symlink members are refused,
   and Unix permission bits from the zip are restored (`& 0o755`) so the
   standalone binary, its libraries and `start.sh` stay executable. Total
   unpacked size is capped at 8 GiB.
4. The zip holds one top folder (`RetroDB-v{V}` or
   `RetroDB-v{V}[-CPU]-Standalone`); that folder is the new tree. It must
   hold `app.py` and a `config.example.py` whose `APP_VERSION` is `{V}`
   (source), or the `retrodb` / `retrodb.exe` program and `_internal/`
   (standalone).
5. State becomes `ready`. Nothing in the install has changed yet.

## 5. Install (old version hands over to the new version's helper)

`POST /api/updates/install`, admin only, state `ready`:

1. Name the database copy
   `database/backups/pre_update_<from>_to_<to>_<stamp>.db` (`db_backup`).
   The helper writes it once this process has stopped (§5.2), so it holds
   what the job drain saves. The newest four `pre_update_*` copies already
   there are kept and older ones deleted.
2. Write `.update/plan.json` (§5.1).
3. Start the **new** version's helper, detached from this process:
   source `python <staging>/updater_apply.py <plan>`, standalone
   `<staging>/retrodb[.exe] --apply-update <plan>`. Running the new
   version's helper means the update protocol is always the newest one, and
   on Windows nothing needs to replace a running program.
4. Answer the request, then shut down exactly as `/api/shutdown` does
   (drain jobs, SIGTERM). The drain runs before the signal, because on
   Windows the signal ends the process at once.

The browser shows "Restarting…" and polls `/health` until it reports a
version, then reloads.

### 5.1 Plan file

```json
{"plan_version": 1, "kind": "source|standalone",
 "from_version": "3.33.0", "to_version": "3.34.0",
 "install_dir": "...", "rollback_dir": "...",
 "staging_root": "<BASE_DIR>/.update/staging",
 "staging_dir": "<staging_root>/<the zip's top folder>",
 "download_dir": "<BASE_DIR>/.update/download",
 "pid": 1234, "port": 5000, "host": "0.0.0.0",
 "restart_argv": ["..."], "restart_cwd": "...",
 "db_path": "...", "db_backup": "...",
 "status_path": "<BASE_DIR>/data/update_status.json",
 "log_path": "<BASE_DIR>/logs/update.log"}
```

### 5.2 The helper (`updater_apply.py`, standard library only)

`app.py` hands `--apply-update` to it before importing anything else, so
the standalone binary can run it without starting a server or touching the
database. A plan whose version it does not know, or that lacks a key it
needs, writes `{"result": "failed", ...}` and restarts the old version.

1. Wait up to 120 s for `pid` to exit. Then copy the database to
   `db_backup` with SQLite's backup API, owner-only and integrity-checked;
   a failed copy or a missing database changes nothing and restarts the old
   version. A relative `db_path` or `db_backup` is read from `restart_cwd`.
2. Swap. `rollback_dir/swap-journal.json` first names the plan and every
   file the swap will touch, with its size and time. Every new file is then
   copied beside the old one as `<name>.update-new`, and only then are the
   old ones moved away and the new ones renamed in, `updater_apply.py` and
   `app.py` first. A move to another drive (a linked `static/images`) is a
   copy, then a delete. The journal goes once the files and packages are
   whole, before the new version starts (**interrupted**, below). A
   `rollback_dir` that already holds a journal is undone before it is
   emptied, keeping the live database; when that fails, nothing changes.
   - **standalone:** move the old `_internal/` and every top-level file the
     new tree also has (program, start script, `install-launcher.sh`,
     `packaging/`) into `rollback_dir`. The new ones are copied, not moved:
     the helper is itself running from the staging tree.
   - **source:** for every file in the new tree, move the existing file (if
     any) into `rollback_dir` and put the new one in; a file the journal
     gives no size for is new. Files the previous update installed
     (`.update/manifest.json`) that the new version no longer has are moved to `rollback_dir` too.
     Afterwards write the new manifest.
   - **`config.py`** is rebuilt from the new `config.example.py`, keeping
     each key of `updater_apply.USER_CONFIG_KEYS` the old file set (one the
     example has no line for is appended) and the old file's permissions; the
     archive's own `config.py` is never used.
   - **Never written, whatever the archive holds:** `database/`, `logs/`,
     `.update/`, `data/settings.json`, `data/scraper_settings.json`, `data/rom_tools_config.json`,
     `data/psn_tokens.json`, `data/xbox_tokens.json`, `data/.secret_key`,
     and every file under `static/images/` and `static/videos/` that the
     new tree does not itself ship.
   - **The user's files inside the bundle** (`updater_apply.MISPLACED`):
     older standalones saved videos in `_internal/static/videos/` and ROM
     Tools settings in `_internal/data/rom_tools_config.json`. Before the
     swap, the helper hard-links them to the same path beside the program, from the installed `_internal/` and from every earlier rollback
     folder, newest first, never over a file already there (moved or copied
     where the drive has no hard links). Step 7 undoes it. A standalone start
     does the same for a version unpacked by hand
     (`recover_misplaced`), looking in the rollback folders once
     (`.update/misplaced-recovered`).
3. **source only:** when `requirements.lock` changed, run the new tree's
   `installer_core.pip_install(select_pip_args(...))` with the install's own
   Python, passing `system_ok=True` where that `pip_install` takes it: an
   install already in a system Python that forbids pip installs keeps
   updating there. A failure rolls back.
4. Start `restart_argv` in `restart_cwd`, detached, with
   `RETRODB_OPEN_BROWSER=0` (the open tab reloads itself), output appended
   to `log_path`.
5. Poll `http://<host>:<port>/health` (`host` is the plan's server address; a wildcard or `localhost` is probed as `127.0.0.1`, `::` as `::1`) for up to 180 s (the standalone
   warms its upscaler first). Success is a 200 whose `version` is
   `to_version`.
6. **Success:** write `status_path` `{"result": "updated", ...}`, delete the
   download, and on Linux/macOS the staging tree. `rollback_dir` stays until
   the next update, for a manual revert; every other `rollback-*` folder
   beside it is deleted, unless it holds a user's file that could not be
   carried out.
7. **Failure** (swap error, dependency install error, no healthy start):
   stop the new process, put every recorded file back, remove files the
   update added, reinstall the old `requirements.lock` if step 3 ran,
   restore the database from `db_backup` (copying beside
   it, then moving `-wal` / `-shm` away and renaming over it; a failure at
   any step leaves the live database and its `-wal` as they were) if the
   new version was started, write
   `{"result": "rolled_back", "reason": ...}`, then start the old version the
   same way. When a file, the packages or
   the database could not be put back, `not_restored` lists them and
   `reason` names the first three.

**Interrupted** (a power cut, the helper killed). While the helper is putting
files back, the journal's phase is `undoing`. A source start whose
`.update/rollback-*` holds a journal, with its helper gone, undoes the swap
the way step 7 does, the database too if the new version had started, writes
`rolled_back`, and starts again from the old files, once per launch (`recover_at_start`,
called at the top of `app.py`). Files replaced by hand since are left alone.
A standalone cannot run this from its own bundle: its next update undoes it.
An undo that could not put every file back leaves its journal as
`incomplete`, which only the next update tries again.

On the next status request the old/new app reads `status_path` once,
shows the outcome to the admin, and removes leftovers the helper could not
(the Windows staging tree) once the helper's process is gone. A `failed`
result read while the job is still `installing` returns the job to idle.

## 6. API (admin only)

| Route | Does |
|---|---|
| `GET /api/updates/status` | current version, newest web release (version, notes, page URL, published date), `desktop` (newest desktop release's version and page URL, or null; §3), `available`, `can_install` + `reason`, job state and progress, last result. Starts a background check when the cached one is over 24 h old and `update_check_auto` is on. |
| `POST /api/updates/check` | check now |
| `POST /api/updates/download` | start §4 |
| `POST /api/updates/install` | §5 |
| `POST /api/updates/dismiss` | forget the last install's result: deletes `data/update_status.json` (`updater.dismiss_result`). `static/js/updates.js` calls it when the user presses OK on the result message. |

Errors are the usual `error(...)` envelope (`docs/specs/api-contracts.md`).
Release notes are GitHub's release body, shown as plain text.

## 7. Threat model

HTTPS to GitHub plus the checksum published with the release stop a
truncated, corrupted or CDN-substituted file. The cosign keyless signature
binds the file to `release.yml` running on the release's own tag, so files
and checksums swapped together on a published release are refused too.
Someone who can push a tag and run the workflow can still sign a release;
that is the same trust as pushing code.

`release.yml` signs every zip, standalone ones included, and stops a manual
dispatch not started on the release tag, because the certificate names the
ref the run started from. `release-standalone.sh` dispatches with
`--ref <tag>`.

Only admins can check, download or install. The URL prefix check keeps the
updater on the RetroDB release host. Archive extraction refuses path escape
and symlinks.

## 8. Settings

`update_check_auto` (bool, default on): the daily background check.
Settings > System > Updates has the toggle.

## 9. Verification

- Unit: version comparison, asset choice per install kind and platform
  (no signature bundle, no install), checksum parsing, a real release
  file and bundle verified offline (passes; a changed byte or another
  signer is refused), a download failing its signature leaving nothing, URL prefix check, extraction refusing `..`, absolute
  paths and symlinks and keeping executable bits, the protected-path list.
- Helper end to end with a fake install: a tiny server script stands in for
  the app and answers `/health` with its version. Covers success, a new
  version that never becomes healthy (rollback restores files, removes added
  files, restores the database and restarts the old one), and the manifest
  removing files a later version dropped. An exit before the swap (an
  unknown plan version, a missing plan key, a folder that cannot be made)
  restarts the old version too (`_restart_old`, PASS-59-244). A standalone
  keeps the videos of its old bundle, and a rollback gives them back
  (`tests/test_pass59_834_video_root.py`). An interrupted swap or rollback, a
  retry after one, files on another drive and an undo that fails in part
  (`tests/test_pass59_845_updater.py`).
- Routes: admin-only, state machine refusals.
