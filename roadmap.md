<!-- ants-roadmap-format: 1 -->

<!-- Generated from the Ants Terminal roadmap store. Edit it with roadmap_log; hand edits are discarded by the next write. -->
<!-- ants-roadmap-id-high-water: PASS-12=5 PASS-14=2 PASS-2=9 PASS-38=8 PASS-39=12 PASS-40=16 PASS-41=14 PASS-42=9 PASS-43=6 PASS-45=20 PASS-46=3 PASS-47=6 PASS-48=5 PASS-49=9 PASS-50=4 PASS-51=2 PASS-52=3 PASS-53=13 PASS-54=2 PASS-55=4 PASS-56=2 PASS-57=10 PASS-58=6 PASS-59=880 PASS-60=6 -->

# RetroDB Roadmap

Tracking file for refactoring, security, performance, and quality work
identified in successive reviews (2026-04-21 onwards). Items are ordered so
that earlier passes establish the patterns used by later ones (service-layer
carve-outs, response helpers, etc.).

> **Find an item:** every item starts with its id in brackets, so `grep -n "PASS-59-113" roadmap.md` finds it. For history use `git log --grep "PASS-59-113"`.

## Table of contents

Open work, by the version it ships in:

- [4.0.0 — The last big web version](#400--the-last-big-web-version) — the PASS-59-113 plan and every fix before release
- [4.0.x — Fixes and new features for the web version](#40x--fixes-and-new-features-for-the-web-version) — the web version after 4.0.0
- [Desktop milestone 1 — browse and play](#desktop-milestone-1--browse-and-play) — the native app's first stage
- [Desktop milestone 2 — edit and scrape](#desktop-milestone-2--edit-and-scrape)
- [Desktop milestone 3 — tools, cheats and statistics](#desktop-milestone-3--tools-cheats-and-statistics)
- [Desktop milestone 4 — looks and languages](#desktop-milestone-4--looks-and-languages)
- [Desktop milestone 5 — the Android app](#desktop-milestone-5--the-android-app)
- [5.0.0 — The desktop app release](#500--the-desktop-app-release) — the desktop app ships once, when finished
- [Ideas, not planned](#ideas-not-planned) — considered or dropped

Reference:

- [Done index](#done-index) — landed passes up to 3.6.x, by version
- [Scope notes — considered and dropped](#scope-notes--considered-and-dropped)
- [Audit hygiene](#audit-hygiene)
- [Periodic Independent Review](#periodic-independent-review) — cadence and procedure for the multi-agent audit
- [Notes](#notes) — standing conventions for working this file

Finished items from released versions are in `docs/roadmap/`, one file
per minor version (for example `docs/roadmap/3.5.md`). Finished items
whose version is not known are in `docs/roadmap/unversioned.md`. The notes from the old "Active" section are in
[docs/history/roadmap-old-active-notes.md](docs/history/roadmap-old-active-notes.md).

## 4.0.0 — The last big web version

Everything in the PASS-59-113 plan, every fix the reviews found, and the work finished since 3.35.4. The web version stays downloadable after the desktop app ships, and keeps getting 4.0.x updates.

- 📋 [PASS-59-113] **v4.0.0 release plan: what ships before the major bump (HIGH, L)**
  - **Why**: the user set the v4.0.0 scope on 2026-10-17. v4.0.0 ships when
    every theme below is done; then the trailer is remade (PASS-59-112).
  - **Order**: items stay filed where they are; work them in this order.
    1. Known serious bugs: PASS-59-50, PASS-59-51, PASS-59-52, PASS-59-56,
       PASS-59-57, PASS-59-67, PASS-59-69.
    2. Achievements you trust: PASS-59-110, PASS-59-58, PASS-59-111.
    3. One game, many versions: PASS-59-106, then PASS-59-107.
    4. Play out of the box: PASS-59-91 (remaining stages), PASS-59-81.
    5. Easier everyday use: PASS-53-1, PASS-53-2, PASS-53-7, PASS-53-8,
       PASS-53-10, PASS-53-11; then PASS-59-159 (AI official names,
       added by the user 2026-10-23).
    5a. Play in RetroDB's own RetroArch (user, 2026-10-23: v4.0.0 needs
       something bigger): PASS-59-139 (ship RetroArch, or at least a
       download link, set up next to RetroDB with its own settings
       folder), then PASS-59-155 (cheats).
    5b. Turnable 3D box art (user, 2026-10-23): PASS-59-142 (import
       Slipcase box faces), then PASS-59-143 (the 3D viewer), then PASS-59-231
       (real case shape, added by the user 2026-11-03; waits for
       Slipcase's SLIP-0125 spec).
    5c. Scraper data, complete and correct (user, 2026-10-23): PASS-59-162
       investigation done 2026-10-31; the user chose every group for
       v4.0.0, in this order: PASS-59-201 to PASS-59-214 (wrong data),
       PASS-59-215 (service limits), PASS-59-216 and PASS-59-217 (extra
       data, identifying by file), PASS-59-218 (Steam and Xbox), then PASS-59-224 (game logos, added by the user 2026-11-02).
       PASS-59-219 (leftovers) goes alongside. PASS-59-161 (screenshots
       true to their system) ships in this step.
    6. Stricter browser security: PASS-60-1, after the template changes
       above, so inline scripts move once.
    7. Fully translated: PASS-52-1, PASS-59-109, PASS-57-6, PASS-59-93,
       PASS-59-61, PASS-59-62, PASS-59-115; last, once every new string has landed.
    8. Full code review, the last thing done before v4.0.0 (user,
       2026-10-17): the 14-agent audit (CLAUDE.md Periodic Independent
       Review), run once everything above has shipped.
    9. Fix everything the review finds, translating any new strings the
       fixes add.
    10. Release v4.0.0, then PASS-59-112.
  - **Status**: todo. Lanes: release.
  - **Source**: user, 2026-10-17.
  - **Progress** (2026-11-02): Xbox held (user, 2026-11-02): the Azure portal refuses a personal
    account with "The ability to create applications outside of a
    directory has been deprecated". A directory needs an Azure sign-up or
    the M365 Developer Program, and a February 2026 Microsoft Q&A reply
    says XboxLive.signin needs Xbox developer enrolment; a hobby plugin
    guide says otherwise. Nothing tested. So PASS-59-162's findings X1 to
    X7 stay unconfirmed, and Xbox goes out with v4.0.0 untested. Settings
    now says this.
  - **Progress** (2026-11-04): step 8 done. 15 lanes ran (the 14-lane
    partition was stale); raw reports in
    `docs/reviews/2026-11-04-independent-audit.md`. Step 9 is these
    passes, in this order: data safety PASS-59-237, PASS-59-238,
    PASS-59-239, PASS-59-240; silent failures PASS-59-241; user edits
    PASS-59-242; jobs PASS-59-243; updates PASS-59-244; access
    PASS-59-245; translation PASS-59-246; scrapers PASS-59-247;
    hardening PASS-59-248; small fixes PASS-59-249; docs PASS-59-250;
    the second-look review PASS-59-251 last. PASS-59-252 (Slipcase
    recess keys) goes with PASS-59-231.
  - **Progress** (2026-11-09): PASS-59-271 joins step 9 (user,
    2026-11-09): 4.0.0 is the last web version, and its updater must
    know a desktop release before it ships.

  ---
  Progress (2026-12-07): step 8 re-run as the full-codebase review (raw
  reports in `.review-reports/2026-12-07/`, gitignored). Step 9 begins
  with security and data loss: PASS-59-360 to PASS-59-365 (security),
  PASS-59-366 to PASS-59-373 (data loss), PASS-59-374 (tests touching
  real files) and PASS-59-375 (ESLint, blocks pushing). Other bugs,
  tests and readability findings are filed in later sessions.
  Progress (2026-12-07, session 2): the rest of review-code (bug and
  performance lanes, 450 real findings) is filed as PASS-59-376 to
  PASS-59-462, by area; 17 joined PASS-59-278 and PASS-59-279; 6 were
  false. Tests, readability and the smaller reports follow.
  Progress (2026-12-07, session 2): review-tests, review-readme,
  review-ledger, check-doc-facts and check-code are filed as PASS-59-463
  to PASS-59-517.
  Progress (2026-12-07, session 3): review-readability and the rest of
  verify-delivery are filed as PASS-59-518 to PASS-59-676 (1,067
  findings: 949 in new items, 97 joined earlier items, 16 duplicates,
  4 false, 1 with nothing to check). Next: 70 fix batches by area,
  one per session, in the order in
  `.review-reports/2026-12-07/fix-batches.md` (local only).
  2026-12-14: the step 1 to 4 ids with no bullet of their own shipped
  per their commits: PASS-59-50 (3dea8776), 51 (7376af5d), 52
  (410405cd), 56 (51eed2d1), 57 (ef184123), 67 (c96f085b), 69
  (0017ac71), 110 (10b2f151), 58 (97f3bc37), 107 (ba6cc9e6), 139
  (34abde0e).
  **Layman:** The list of what must be finished before RetroDB 4.0.0 is released.
  Kind: implement.
  Lanes: release.

- ✅ [PASS-52-1] **Translate JS-driven toasts / dialogs — the last i18n seam (I18N, M)**
  - **Status**: in-progress (raises the priority of the Pass 49.x deferral now that
    v3.14.0 ships ten UI locales, two of them Chinese).
  - **Problem**: the UI catalogs cover templates and Python, but user-facing
    strings emitted from JavaScript — `showNotification()` / `showConfirm()` /
    `showModal()` toast + dialog copy — are largely hard-coded English string
    literals. ~365 such call-sites exist across the templates; the Pass 49.x
    deferral estimated ~138 literal strings (~20 templates) can't currently route
    through gettext. Result: a fully-translated interface that still pops up
    English "Saved" / "Are you sure?" / "Scrape complete" messages. Each new locale
    (now Simplified + Traditional Chinese) makes the seam more visible.
  - **Plan** (per `docs/specs/i18n.md` §6): the JS translation path is `t('...')`
    with **string literals only**; `python3 build_js.py` regenerates
    `services/js_i18n_strings.py` (the runtime manifest + `_()` bridge anchors that
    carry JS msgids into the catalog via the Python extractor — there is no
    `[javascript:]` babel mapping). Sweep the inline `<script>` blocks + bundled
    JS, wrap the literal user-facing strings in `t()`, rebuild JS, run the
    `pybabel extract`/`update` + `gen_pseudolocale` + `compile` chain, translate
    the new msgids across all ten locales, and gate with
    `scripts/check_i18n_fresh.py`. Respect the §7 canonical multi-value exclusions
    — never wrap genre/perspective/dimension/modes/game_structure values.
  - **Est.**: M — mechanical sweep, but ~138 strings × 10 locales plus a
    build + catalog round-trip. Supersedes the Pass 49.x inline-`<script>` deferral.
  - **Progress** (2026-11-03, commit e1769b3): pop-up text wrapped in 34
    templates and four static/js files. Templates use `{{ _('...')|tojson }}`
    (PASS-49-6's choice); `t()` only fills in values there. Screenshot
    Review and the game page called `t('...')` in a template, which is never
    collected; fixed. Guard: `tests/test_js_popup_strings.py`. Walked on
    :5001 in the pseudolocale: 26 pages, no script errors.
    **Still owed**: translating the new strings into the 20 locales, in the
    v4.0.0 end batch (PASS-59-113 step 7). Not wrapped: button labels and
    other non-pop-up text set from JS.
  When the end batch translates "No results found. Try a different
  search term.", also replace that quoted message (an h4 in the
  troubleshooting section) in each templates/help.<lc>.html with the new
  msgstr.
  Waiting-on (2026-12-14): PASS-59-113 step 7, the end-of-4.0.0
  translation batch, which translates these strings into the 20 locales.
  Shipped 2026-12-26 (1b20c03f): every pop-up string is translated in all 20
  languages, and each manual quotes the "No results found" message as the
  app shows it.
  **Layman:** Pop-up messages and dialogs show in your own language, not English.
  Kind: implement.

- ✅ [PASS-59-111] **Make renewing the PSN sign-in painless (MEDIUM, M)**
  - **Target**: the PSN setup in `templates/_settings_tabs/account.html`
    (NPSSO wizard, Copy NPSSO bookmarklet, paste auto-detect) and
    `services/jobs/psn_keepalive.py`, which renews a live session daily but
    only while RetroDB runs.
  - **Why**: the user wants renewing the token to be as easy as possible.
    A session left alone for about two months while RetroDB is off expires,
    and the user goes through the whole wizard again.
  - **Plan**: first walk the flow end to end as a new user (`verify-delivery`),
    starting with the PASS-59-71 rotation, and list every rough step. Then fix
    what the walk finds. No design until the walk is done.
  - **Status**: todo. Lanes: psn, ui.
  - **Source**: user, 2026-10-17.
  - **Idea** (user, 2026-10-22): open Sony's sign-in from RetroDB and
    collect the token automatically once the user has signed in. Not yet
    tested against Sony's site: a sign-in page shown inside RetroDB likely
    fails, since login pages usually refuse to be framed and a page cannot
    read another site's cookies. Two shapes that can work: guided paste
    (buttons open Sony's sign-in, then its token page, and the user pastes
    the one-line reply whole), or a browser window RetroDB drives, which
    only works on the machine running RetroDB and may meet Sony's bot
    checks. Try guided paste first, during this item's walk.
  - **Progress** (2026-11-03): walk started with the PASS-59-71
    rotation. Found and fixed (commit 5d37d4a): a new token went unused
    while the cached session lived, and Save & Test reported the old
    session as working. Rough steps seen so far, not fixed: Paste &
    Detect raises Brave's clipboard permission prompt; the wizard's
    messages in `psnQuickSaveAndTest` (templates/settings.html) are
    English-only; the steps never say to sign out first, which a
    rotation needs.
  - **Correction and finding** (2026-11-03, from the log): the user's
    first Save & Test at 20:13 signed in via the NPSSO; signing out of
    Sony had already killed the cached session, so the fallback ran.
    Commit 5d37d4a's message is wrong to call that a passing old
    session; the flaw it fixes is real only while the old session still
    works. **Sony's refresh token now lasts 10 days**
    (`refresh_token_expires_in` 863999, seen twice today), not about
    two months, and using it does not move its expiry. A lapsed session
    re-signs from the NPSSO on the next request, but the keep-alive never
    falls back to the NPSSO (INV-9). So the Settings banner counts down a
    10-day session the user need not act on. Next: show what the user
    must act on (the NPSSO's own expiry, which Sony does not report),
    and reword the banner. The comment "valid ~2 months" in
    `create_psn_client` and trophies spec §4.5 assume the old lifetime.
  - **Fixed** (2026-11-03, user chose both designs): the Settings banner
    no longer counts down Sony's 10-day session. It is green while a
    session is cached and red only once Sony refuses the saved NPSSO,
    which `create_psn_client` now records as `npsso_refused_at`; the
    dashboard notice shows only that refusal. Paste here focuses the box
    for Ctrl+V instead of reading the clipboard. Step 1 says to sign out
    first when replacing a working token. `psnQuickSaveAndTest` and its
    neighbours are translatable. The stale "two months" text in
    `create_psn_client`, trophies spec §4.5, the help page and the
    keep-alive header is corrected. Walked headless at 1280 and 375 px on
    a scratch DB, with Sony's replies faked. Still open: the server's own
    sign-in error ("PSN authentication failed...") is English-only; the
    guided-paste idea; translations of the new strings and of the two help
    paragraphs (step 7).

  ---
  Progress (2026-12-26): the bulk refresh's progress line and errors are in
  the reader's language too (547aee57), and the server's sign-in error
  already was. Left: one real sign-in by the user, to judge how it feels.
  Closed 2026-12-30 (user): the sign-in works; any trouble at the next
  renewal is reported then as a new item.
  **Layman:** Renewing your PlayStation Network sign-in takes a few clicks instead of a hunt for a token.
  Kind: implement.
  Lanes: psn, ui.

- ✅ [PASS-59-155] **Cheats for games played in the player, and later the standalone emulators (MEDIUM, M).**
  - **Status**: in-progress
  - **Ask** (user, 2026-10-22): handle cheats for the emulators, worked
    out with the RetroArch fork session.
  - **Player mechanism** (retroarch-a4, from local/fixes-2026-09 source):
    no CLI flag. At content load `command_event_init_cheats` (command.c)
    loads `<cheat_database_path>/<core library_name>/<rom basename>.cht`
    (`cheat_manager_get_game_specific_filename`, cheat_manager.c) and
    applies it only when `apply_cheats_after_load = "true"` (default
    false). So the appended cfg layer carries those two keys and RetroDB
    writes the `.cht`; no fork change. The folder is the core's display
    name (e.g. `Snes9x`), not its file name.
  - **Format**: `cheats = N` is required (0 or missing fails the load);
    per cheat `cheatN_desc`, `cheatN_code`, `cheatN_enable`, plus optional
    handler and memory-search keys.
  - **Write-back**: on exit `event_save_files` (save.c) rewrites that
    `.cht` with every cheat's on/off state, so the file is the player's
    after a launch. RetroDB copies (never symlinks) and reads state back.
  - **Source**: libretro-database `cht/` is per system, named by title;
    RetroArch matches nothing, so RetroDB must match game to file. Pack
    layout unverified; check `assets/frontend/cheats.zip`.
  - **Limits**: handler 0 cheats need the core's `retro_cheat_set`; cores
    that stub it ignore them silently (which ones: unverified). Netplay and
    BSV replay skip cheats. An applied cheat pauses RetroAchievements
    hardcore for the session (`cheat_manager_pause_cheevos`), so the page
    warns rather than greys out. The slim build (RETR-0004) must keep
    HAVE_CHEATS.
  - **Open**: standalone emulators (DuckStation, PCSX2, PPSSPP, Dolphin)
    each have their own cheat format; not researched. Whether this needs
    a spec: likely yes (a contract with the fork, new UI, a download).
  - **In v4.0.0** (user, 2026-10-23), after PASS-59-139 (PASS-59-113
    step 5a).
  - **Scope** (user, 2026-10-23): cheats must also work for DuckStation
    and PCSX2 in v4.0.0, not later. The user has many cheat files
    downloaded already (ask where before starting); more need online
    research for sources. The cheat engine may be an additional download.
    RPCS3 cheats are game patches (patch.yml), far more complex; the user
    is unsure how to handle them, so research before deciding — not
    committed to v4.0.0.
  - **Cheat sources** (user, 2026-10-23): use all of these as the
    existing collection: `/mnt/Emulators/Cheats` (PSP / PPSSPP),
    `/mnt/Emulators/Sony_PlayStation_2/Cheats` (PCSX2 collection and
    tools), `/mnt/Emulators/Sony_PlayStation_1/DuckStation/cheats`,
    `/mnt/Emulators/retroarch-config/cheats` and
    `/mnt/Emulators/.harvested_cheats`.
  - **Design answers** (user, 2026-10-23): v4.0.0 covers the player,
    DuckStation and PCSX2 only; PPSSPP and RPCS3 become later items.
    Sources: RetroDB downloads the free public packs on request (the
    libretro cheat pack, the PCSX2 community collection) and can import
    the user's own folders. Import copies into RetroDB's data folder once;
    originals are never touched; re-run to pick up new files. The game
    page lists each cheat with its own on/off switch, and RetroDB sets up
    the emulator before launch.
    - **Found** (2026-10-23): `games.disc_serial` / `disc_crc` already
    exist (migration 018); `standalone_settings.apply_for_launch` is the
    pre-launch hook; the player knows only the core id, not the display
    name RetroArch uses for the `.cht` folder. Serials are filled only for
    standalone launches today. Existing PCSX2 files are named
    `SERIAL_CRC.pnach` or `CRC.pnach`; DuckStation's are `SERIAL.cht`.
  - **Built** (2026-10-29, in the open 3.34.0): `services/cheats.py`,
    `routes/cheats.py`, the game page's Cheats panel and Settings >
    Emulators' Cheats section, per the spec (fold-back in its loop
    log). Tests: `tests/test_cheats_*.py`. Browser walk on :5001 with a
    scratch DB: Bully (PS2) listed its PCSX2 cheats, a save wrote
    `[Cheats] Enable` (file restored after), the PCSX2 pack downloaded.
    **Still owed**: the manual run in the player, DuckStation and PCSX2
    (spec §7), and §14's question on RetroArch's exit rewrite.
  - **Progress** (2026-11-03): the user ran cheats in the player,
    DuckStation and PCSX2 in the last week of October and says they
    work. Still open: spec §14 (does RetroArch's exit rewrite of the
    `.cht` keep cheats it could not apply).

  ---
  2026-12-14: cheats in the player, DuckStation and PCSX2 are built and
  user-tested (spec says built). Only spec §14 (does RetroArch's exit
  rewrite keep cheats it could not apply) is open; PPSSPP and RPCS3 are
  later items.
  Closed 2026-12-26: spec §14 was answered on 2026-11-04 from
  RetroArch's source, and cheat_manager.c of 1.22.2, the version RetroDB
  installs, writes the whole loaded list back too. PPSSPP and RPCS3
  cheats are PASS-59-171 and PASS-59-172.
  **Layman:** Turn cheats on for a game before you play it.
  Kind: implement.

- ✅ [PASS-59-161] **Screenshots must come from the game's own system, never another platform's version (FEATURE, M).**
  - **Status**: in-progress
  - **Request** (user, 2026-10-23): screenshots shown for a system must be
    true to that system. Seen: screenshots from a more colourful system
    attached to ZX Spectrum games. The user knows ZX Spectrum and C64
    graphics well and will judge the result.
  - **Likely cause** (read 2026-10-23): IGDB (scraper/scrape_igdb.py,
    `screenshots.url`) and RAWG (scraper/scrape_rawg.py,
    `games/{id}/screenshots`) return screenshots per game, not per
    platform, so a multi-platform game gets every version's pictures.
    ScreenScraper (per ROM system), TheGamesDB (per-platform entries) and
    ES-DE (local files) are tied to one platform.
  - **Plan**:
    1. Take screenshots only from platform-tied sources (ScreenScraper,
       TheGamesDB, ES-DE). Use IGDB/RAWG shots only when that game exists
       on this one platform alone.
    2. A check for fixed-palette systems: every pixel of a real shot
       falls near the system's own palette (ZX Spectrum 15 colours with
       its attribute-cell limit, C64 16, Game Boy 4 shades, and so on)
       and the image has the system's native shape (ZX 256x192 plus
       border, C64 320x200 plus border). A shot that fails is refused.
    3. A review screen for screenshots already in the library that fail
       the check, with remove: the user decides, nothing is deleted
       silently.
  - **Verify**: re-scrape a ZX Spectrum game also released on C64 and
    Amiga: only Spectrum screenshots land; a C64 shot fed to the check is
    refused; the review screen lists existing wrong shots.
  - **Source**: user, 2026-10-23.
  - **Progress** (2026-10-30): Plan step 1 built 2026-10-30, in the open 3.34.1:
    `base_scraper.on_one_platform` gates IGDB and RAWG screenshots on the
    game listing exactly one platform. Tests:
    `tests/test_pass59_161_screenshots_own_system.py`,
    `tests/test_scrape_fill_only.py`. Not run against the live IGDB or
    RAWG services. Screenshots already in a library are unchanged. Steps 2
    (the palette check) and 3 (the review screen) are still to do; the
    user judges the palette results on ZX Spectrum and C64.
  - **Progress** (2026-10-31): **Progress** (2026-10-31): Plan steps 2 and 3 built, in the open 3.34.1, with step 2 changed by a survey. Measured on stored shots: all ZX Spectrum, all Game Boy, a sample of C64. Exact palettes wrongly flag real games, because emulators show colours differently and stored shots are lossy and upscaled.
    User decisions 2026-10-31: refuse a new shot only when certain; review list covers ZX Spectrum, C64 and Game Boy.
    Built: `services/screenshot_fit.py` refuses an unscaled lossless original with far more exact colours than the machine shows, before finalizing. ScreenScraper, TheGamesDB, IGDB and RAWG downloads go through it; ES-DE copies and manual uploads do not. ROM Tools > Screenshot Review ranks stored shots by how badly they fit the machine's colour count; only an editor's Remove deletes. Tests: `tests/test_pass59_161_screenshot_fit.py`. Page walked on a scratch copy.
    Limits: the ranking is uneven. It worked best on Game Boy, was mixed on C64, and on ZX Spectrum real OutRun shots ranked above wrong ones while orange Duggy shots ranked low. A shot judged real is listed again on the next scan.
    Still to do: try the refusal on real downloads (originals are not kept, so the rule has only met test pictures); the user judges the ZX Spectrum and C64 results.
  - **Progress** (2026-10-31): **Plan step 1 narrowed** (2026-10-31, user decision): the rule cut
    multi-platform games to 1 or 2 shots (scrape of 2026-10-30: Colin
    McRae Rally 3, 04 and 2005, Burn Zombie Burn! got no IGDB or RAWG
    shots). It now applies only to 8-bit and 16-bit systems,
    `screenshot_fit.EIGHT_AND_SIXTEEN_BIT`; other systems take IGDB and
    RAWG shots again and may show another version's pictures. Arcade
    folders are left out. Games scraped under the wider rule need
    re-scraping to get the shots back.
  - **Progress** (2026-10-31): **Refusal narrowed to Game Boy** (2026-10-31): tested on ES-DE's
    original files, in `downloaded_media` under
    `/mnt/Emulators/Multi-System/ES-DE`. The rule as first shipped would
    have refused 113 of 314 countable C64 originals and 29 of 145 ZX
    Spectrum ones, and the samples viewed were nearly all real shots: real
    originals hold up to thousands of colours. A redraw-fit test on the
    same originals overlaps Mega Drive, SNES, NES and Game Boy Color
    shots, so no certain test exists there yet. Game Boy separates: real
    originals hold 4 shades. No refusal had been logged before the change.
    This corrects the earlier note that the rule had met no originals.

  ---
  Waiting-on (2026-12-14): the user's judgement of the ZX Spectrum and
  C64 results, and a refusal seen on a real download. Nothing else is
  left to build.
  User asked 2026-12-23 where to see the shots: ROM Tools > Screenshot
  Review (/tools/screenshot-review). Their judgement is still to come.
  2026-12-30 (user): will look through Screenshot Review first; stays
  open.
  Closed 2026-12-30 (user): looked through Screenshot Review, "Done, good
  work". A refusal on a real download has still not been seen.
  **Layman:** A game's screenshots come from its own console, not from a version on another console.
  Kind: implement.

- ✅ [PASS-59-261] **Xbox import signs in with a free OpenXBL key, not an Azure app (feature, M).**
  - **Status**: in-progress
  - **Why**: the user tried to link Xbox and was asked for an Azure
    account (2026-11-05). Microsoft app registration needs an Azure
    account since June 2024. The current redirect is built from
    `request.host_url` (`routes/platform_import.py`), and Microsoft only
    accepts http redirects to localhost, so LAN installs cannot sign in.
  - **Decided** (user, 2026-11-05): OpenXBL per-user free key
    (https://xbl.io, 150 requests an hour, no card). A shipped public
    client with device-code sign-in stays a later option. Borrowing
    Microsoft's own Xbox app id was rejected (impersonation).
  - **Do**: a per-user OpenXBL key in Profile, stored like other platform
    tokens; library and achievements through the OpenXBL API, paced under
    `service_limits`; remove the client id and secret settings and the
    OAuth routes. Carries PASS-59-218's X1 to X7.
  - **Source**: research 2026-11-05 (Home Assistant, xbox-webapi-python,
    Microsoft Entra docs, xbl.io pricing).
  - Carried from PASS-59-249 group E (audit 2026-11-04, 2026-11-06): the
    OpenXBL rewrite must not repeat three lows in the code it replaces.
    `XBOX_PLATFORM_MAP` has no `PC` device, so PC titles may file as Xbox
    One; Xbox 360 achievements read with contract 2 may come back empty
    and count as 0/0; title history stops at 1000 and returns a partial
    list on errors with no warning (`scraper/scrape_xbox.py`). Not fixed
    in place: that code goes with this item.
  - **Progress** (2026-11-09): **Progress** (2026-11-09): built in the open 4.0.0 (commits cea95e44,
    ee45243f). Per-user OpenXBL key in Settings > My Profile
    (`/api/xbox/key` saves only a key OpenXBL accepts; the key is never
    sent back); client id/secret settings, setup guide and OAuth routes
    removed; migration 042 drops old sign-in rows. X1-X6 fixed, X7 gone
    with OAuth. A 429 is never retried and stops that key for the hour;
    the bulk sync takes never-synced games first. Tests:
    `tests/test_xbox_openxbl.py`; headless walk at 1400 and 375 px on a
    scratch DB. **Still owed**: one real OpenXBL key, to confirm the base
    URL (`https://api.xbl.io/v2`) and the reply shapes, which are
    Microsoft's and not yet seen through OpenXBL.

  ---
  **Done** (2026-11-16, a638ecdb): tested with the user's real OpenXBL
  key. Replies come wrapped in {"content", "code"}, and modern
  achievements use /achievements/player/{xuid}/{titleId}; both fixed.
  Live import: 2 games, 17 of 56 achievements and 300 of 1250
  gamerscore, matching OpenXBL's title summary. The Xbox 360
  achievements path is unconfirmed: the account has no 360 titles.
  **Layman:** Xbox import works with a free key from OpenXBL instead of a Microsoft developer account.
  Kind: implement.

- ✅ [PASS-59-227] **MAME games show their real names, and scrape by them, with the file names left alone (enhancement, M).**
  - **Target**: `games.title` for the MAME system comes from MAME's own list: the set name (`dyger`) to its description (`Dyger (Korea set 1)`), year and manufacturer. `rom_path` never changes. Scrapers then search by the real name.
  - **Why**: 6,291 MAME rows are titled by short name and 2 are scraped (2026-11-02), so a scrape searches for `dyger` or `peps0275`. Hold them out of the bulk Fill Missing until this lands.
  - **Data** (MAME Curator session, measured 2026-11-02): the title from the 0.284 non-merged DAT, which holds all 6,291 zips; other fields from `listxml-0.287.xml`, joined by set name, which lacks 10 of them. Keep the full description, since 627 zips share a base title. A shipped feature needs the user to point at their own file; RetroDB cannot assume these paths.
  - **Sources**: arcadeDB is keyed by set name; libretro-thumbnails by description. ScreenScraper's romnom with a set's zip name is untested. Read each one's terms first.
  - **Open**: gambling, slot, handheld, computer, tabletop and board-game sets per catver.ini, and BIOS sets, are in the same folder. Whether they show is the user's call.
  - **Status**: todo. Lanes: scraper, services.
  - **Source**: user, 2026-11-02.
  - **Progress** (2026-11-02): Built 2026-11-02: naming tool, category filter, BIOS hidden, search by
    title, ScreenScraper lookup by zip name, reports refuse a rename.
    Still to do when worthwhile: arcadeDB and libretro-thumbnails as
    sources, after reading their terms. A scrape of a named game through
    every source has not been run.

  ---
  2026-12-26: terms read; neither source is built. ArcadeDB asks to be
  told before an app uses it, and its site licence is non-commercial,
  which may not fit an app that takes donations. libretro-thumbnails
  states no licence or terms for apps; an open request asking permission
  has no reply. Needs the user: write to both, or drop this part.
  Closed 2026-12-26 (user): the naming tool, category filter, BIOS hiding
  and lookups are in. ArcadeDB and libretro-thumbnails are dropped: neither
  gives permission an app like this can rely on.
  **Layman:** Arcade games show their real names and are looked up by them, while their files keep the names MAME needs.
  Kind: implement.
  Lanes: scraper, services.

- ✅ [PASS-59-252] **The box viewer reads Slipcase's two new finger-recess keys (enhancement, S).**
  - **Status**: todo
  - **Why**: the Slipcase session, 2026-11-04 (SLIP-0130, Slipcase commit
    4de187b, SLIP-0125 § 4.1 amended). Box file version stays 1.
  - **Keys** in `shape`:
    - `recess_end_radius_mm`: 0 square ends; half `recess_height_mm` round
      (missing means half, the old look); at most half.
    - `recess_offset_mm`: slot middle above the opening side's middle,
      negative below; missing 0. Limit: `recess_length_mm + 2*|offset| <
      height_mm - 2*max(corner_radius_mm, lip_width_mm)`.
    - A shape breaking either limit is ignored whole.
  - Ignoring the keys still draws a round, centred slot, so nothing breaks
    today. Xbox One and Series X cases are newly shaped.
  - **Source**: Slipcase session, 2026-11-04.

  ---
  Shipped 2026-11-12 (a989bf48). Importer and viewer read both keys;
  the viewer matches Slipcase's box_patches to 0 mm on four slot shapes.
  Not run: an import of a real Xbox box file from Slipcase.
  **Layman:** The 3D box viewer reads two new settings from Slipcase for the finger hole in a case.
  Kind: implement.

- ✅ [PASS-59-170] **Verify release signatures before an update installs (SECURITY, M).**
  - **Status**: todo
  - **Why**: PASS-59-169 checks downloads against the SHA-256 file
    published in the same release, which catches corruption and a
    swapped file on the way, but not a release whose files and checksums
    were both replaced. `release.yml` already signs every zip with cosign
    (keyless, GitHub OIDC); checking that signature would tie a download
    to the repository's own release workflow.
  - **Do**: verify the `.cosign.bundle` beside each asset (the `sigstore`
    package, identity = this repository's `release.yml` on a `v*` tag)
    before unpacking; the standalone `-Standalone.zip` assets need
    signing in the `build-standalone` job first.
  - **Verify**: a tampered zip with a matching checksum file is refused.

  ---
  Done 2026-11-20 (4.0.0). updater.verify_signature checks each zip's
  .cosign.bundle (sigstore) for release.yml on tag v{V}; pick_asset
  offers no download without one. Found: dispatched releases were
  signed as refs/heads/main, so release-standalone.sh now dispatches
  with --ref <tag> and release.yml refuses a dispatch from a branch.
  Standalone zips are signed too; retrodb.spec bundles sigstore's
  trust root. Tested on v3.35.4's real SHA256SUMS.txt + bundle
  (tests/fixtures/updater), offline, and in a PyInstaller probe build.
  Not yet seen end to end: a real 4.0.x release signed on its tag.
  **Layman:** An update is checked for a genuine signature before it installs.
  Kind: implement.

- ✅ [PASS-59-174] **A failed update rolls back packages and keeps writes made after its backup (MEDIUM, M).**
  - **Why**: `updater_apply.py::install_dependencies` runs pip into the
    shared interpreter before the health check, and rollback never
    reverts it, so old code can restart against upgraded packages. The
    pre-update DB backup (`services/updater.py::install`) is taken
    before the job drain, and rollback restores it even when the new
    version never opened the DB, losing writes made in between.
  - `services/updater.py::UpdateJob._download` and `host_platform()`
    duplicate `services/player_install.py`'s capped download and host
    detection.
  - **Status**: todo. Lanes: updater.
  - **Source**: code review of PR #23, 2026-10-29.

  ---
  **Done** (2026-11-20, in the open 4.0.0): the helper copies the
  database after the old process exits (`updater_apply.backup_database`),
  restores it only when the new version was started, and on rollback
  reinstalls the old `requirements.lock` when the update changed it.
  `services/updater.py` now only names the copy's path. Tests in
  `tests/test_updater.py` (rollback keeps late writes, rollback puts old
  packages back), both seen red first. Packages only the new lockfile
  added stay installed, unused. Not shared with `player_install`: the
  two downloads differ in cap, progress and error type, and
  `player_install.host()` also requires x86_64, so one helper would need
  options for every difference.
  **Layman:** If an update fails, RetroDB goes back to how it was without losing anything saved since.
  Kind: implement.
  Lanes: updater.

- ✅ [PASS-59-275] **Keyboard and screen readers: the remaining controls with no focus or no name (accessibility, M).**
  - **Status**: todo
  - **Source**: PASS-59-251 review 2026-11-09.
  - **After**: PASS-59-274, which adds the standard these follow.
  - **Before fixing**: confirm each claim, and its fix, against current source. Full text: off-repo `triage-2026-11-10/ledger.json` beside the review reports.
  - **Findings**:
  - M `static/css/pages/game-list.css:155-158`: Checked scrape-mode toggle's box-shadow beats the focus rule, so focusing the default-checked toggle…
  - M `static/css/pages/game-list.css:392; pages.css:2366-2376`: Search clear button and museum controller image actions are opacity 0, so Tab lands on invisible…
  - M `static/js/all-games-controller.js:1188,1191,1197,1202,1206`: Filter-tag remove × is a span with no focus or name, so keyboard users cannot drop a single filter value.
  - M `static/js/all-games-controller.js:757`: Bulk-select checkbox has no label, so screen readers announce 'checkbox' with no game name.
  - M `static/js/all-games-controller.js:865-878,897`: Source and Rating filter options are divs, unlike the generic button form, so keyboard users cannot pick…
  - M `static/js/game-modals.js:1370-1376`: Tag remove × in quick edit is a <span> with no tabindex, role or name, so keyboard and screen-reader…
  - M `templates/_settings_tabs/account.html:20,52,60`: Avatar wrapper, avatar choices and upload zone are unfocusable clickable divs, so the avatar cannot be…
  - M `templates/_settings_tabs/library.html:64-119`: Theme radiogroup options are divs with no role=radio, tabindex or aria-checked, so themes cannot be…
  - M `templates/_modals/edit_modal.html:458`: Label for='edit_emulator_override' names a non-existent id, so the Emulator override select has no…
  - M `templates/game_detail.html:2198-2200,2220`: Screenshot delete button is shown only on hover, so keyboard and touch users land on or miss an…
  - M `templates/settings.html:1576,1586,3041,3433,3228,1953`: Naming-builder, remove controls, controller expander and bonus-disc parent picker are spans/divs…
  - M `templates/steam_achievements.html:72; xbox_achievements.html:72…`: Game search inputs and progress filter selects have no label or aria-label; placeholder is not an…
  - M `templates/wishlist.html:552-558,586`: While anything is scraping, every wishlist card is rebuilt every 3 s, dropping keyboard focus to <body>.
  - Low: static/js/utils.js:1130; static/js/global-search.js:125-129; static/js/apply-progress.js:50-75…; templates/changelog.html (Load More script); static/js/game-modals.js:548,1215; templates/game_detail.html:4113 (and other tag renderers); templates/game_detail.html:598-602; static/js/all-games-controller.js:1276-1278; templates/setup.html:35; templates/login.html:251…; templates/rom_tools_settings.html:462,501; templates/archive_scanner.html:1285-1286,1350; templates/archive_scanner.html:1312,1366,1597; templates/achievements_system.html:158; templates/reports.html:359-447; templates/reports.html:966,967,1086,1087…; templates/analytics.html (chart canvases); templates/dashboard.html:29,37; modals.css:97-107,184-187; buttons.css:27-31,164-167…; static/css/features/manual-reader.css:50-53
  - Open questions (answer first): static/js/main.js:861-864; static/js/utils.js:549; templates/base.html:707; static/js/toast-controller.js:1052; static/js/game-modals.js (_createTag); templates/base.html (showConfirm)…; docs/RETRODB_DESIGN_STANDARDS.md §11; ModalFocusTrap; templates/archive_scanner.html (archive and…; templates/logs.html (level/view/filter/category toggle…; templates/psn_trophies.html (platform buttons); templates/psn_trophies.html (syncTrophies, startBulkRefresh); templates/reports.html (batchRenameModal onescape); templates/systems.html:26-41; pages.css:915,929; _tab_bar.html:29-31; reports.html:287-296

  ---
  Shipped 2026-11-22 (commits 49510d98, 1ef0cdfe; in the open 4.0.0
  entry). The off-repo ledger.json was gone, so the roadmap summaries
  were confirmed against source; open-question text was rebuilt from the
  cited code. Fixed: M2a, M4, M9, M10, M12, M13 and every Low but two;
  same controls fixed on other pages (row tick boxes, every symbol-only
  button). Dismissed as fixed by PASS-59-274: M1, M2b, M3, M5, M6, M7,
  M8, M11. Dismissed as sound: archive modal, the focus-ring CSS rules,
  folder browser and confirm dialog roles, scroll observer (dead code),
  _tab_bar.html (no such file), dashboard banner role. Queued: reports
  empty-state English strings, on PASS-59-278. §11 gained role=button,
  symbol-button and DOM.keepFocus lines. Proof in headless Chrome: 13
  keyboard checks 0/13 old, 13/13 new; accessibility-tree scan of 29
  pages. Not run in a browser: PSN sync announcements (need PSN sign-in).
  New aria-label strings untranslated in the catalogs.
  **Layman:** The last buttons a keyboard can't reach, or a screen reader can't name, get fixed.
  Kind: implement.

- ✅ [PASS-59-278] **Translate the page scripts still in English: Lists, settings, achievements, trophies, reports, dashboard (i18n, L).**
  - **Status**: todo
  - **Source**: PASS-59-251 review 2026-11-09.
  - **Do**: wrap per CLAUDE.md step 8 and `docs/specs/i18n.md` §6; regenerate the catalogs.
  - **Follows**: PASS-59-246 (shipped). Number formats are PASS-59-256.
  - **Before fixing**: confirm each claim, and its fix, against current source. Full text: off-repo `triage-2026-11-10/ledger.json` beside the review reports.
  - **Findings**:
  - H `templates/lists.html:4-79,339,354,358-359,369-370,391-392`: The Lists page is almost wholly untranslated (title, placeholders, modal labels, English plural logic)…
  - M `static/css/components/tags.css:223`: CSS content 'None selected' is English text that can never be translated; it shows in the edit modal's…
  - M `static/js/bulk-edit.js:81,109,137,165`: Bulk-edit genre/structure/perspective/dimension options show canonical English instead of tField labels.
  - M `static/js/game-modals.js:1406-1408,1487-1489,1568-1570,1893-1895,1975-…`: Quick-edit dropdown options show raw canonical English and placeholders/optgroup labels are hardcoded…
  - M `static/js/toast-controller.js:1055,1125,1237,795-800,1361`: Job names are English literals outside t() and are concatenated with translated fragments, which i18n §6…
  - M `templates/_settings_tabs/scraping.html, system.html, library.html…`: Large blocks of settings, login and password-change text and role names are hardcoded English, not…
  - M `templates/achievements_system.html, achievement_game.html…`: Many script and markup strings on achievement pages are hardcoded English, including relative-time text…
  - M `templates/base.html:578-579,596,599,628,635,637,642-643,649`: Folder-browser strings in a template script stay English in every locale, and counts skip formatNumber.
  - M `templates/collector_trophies.html:99`: earned_at UTC string cut to 10 chars, so users outside UTC see the wrong day near midnight.
  - M `templates/dashboard.html:1146,1288,1292,1300,1310,1317,1336,1339`: Dashboard script strings are hardcoded English with English-only plurals, overwriting translated banner…
  - M `templates/duplicate_finder.html, screenshot_dedup.html…`: Many user-facing strings on maintenance pages are hardcoded English, including an English-only plural.
  - M `templates/game_detail.html:4021-6032 (many, listed in report)`: Many hardcoded English strings in the inline script: rename errors, placeholders, optgroups…
  - M `templates/game_detail.html:5707,5750-5763,5977`: JS overwrites server-translated labels (Lookup HLTB, HLTB labels, Screenshots heading) with English…
  - M `templates/game_imports.html:928`: Dates use a hardcoded en-US locale ('Mar 15, 2024') instead of the required YYYY-MM-DD via DateUtils.
  - M `templates/psn_trophies.html, psn_trophy_detail.html…`: Many script strings on trophy pages are hardcoded English, some overwriting translated labels after one…
  - M `templates/reports.html (many lines)…`: Report and export script strings are hardcoded English, permanently replacing translated button labels…
  - M `templates/settings.html:1307-4889 (many, listed in report)`: Large blocks of user-facing English in the settings script never go through {{ _()|tojson }}.
  - M `templates/systems.html:727,734-744,776,780,783,917`: Systems page script strings (spec labels, empty text, 'Showing X of Y') are hardcoded English.
  - M `templates/xbox_achievement_game.html:104,212…`: UTC ISO strings cut at 16 chars show a literal 'T' in UTC, ignoring user timezone and the date format…

  ---
  From PASS-59-275 (2026-11-22): templates/reports.html builds its
  naming and mismatch empty-state messages in English in the page script;
  wrap them with {{ _()|tojson }}. Also: the two 4.0.0 changelog lines
  added that day name Reports, Logs, Analytics and Delete in each locale
  file with a helper's own wording; match them to the UI catalog names.
  - **Found 2026-11-23**: in every locale's catalog, msgid "Build 3D
  Boxes" is translated as just "3D box" (de "3D-Verpackung", fr "Boîte
  3D", ja "3Dボックス"), so the ROM Tools button names the wrong thing. The
  changelogs already use the right name (e.g. de "3D-Boxen bauen"); fix
  the catalog to match.
  Review 2026-12-07 (review-code) found more strings this item covers:
  B05a#7, B05b#9, B06#6, B07#4, B07#5, B07#6, B08#6, B08#7, B09#27,
  B09#29, B10a#4, B10a#5. Details in
  .review-reports/2026-12-07/close-findings-review-code-bugs-perf.json
  (local only).
  Also still English on 2026-12-23: some text in
  templates/psn_trophies.html, templates/game_detail.html and
  templates/local_trophies.html.
  Shipped 2026-12-26 (18ab91c4, 1b20c03f): page titles, the Lists page,
  script messages, collector trophies, museum generations, system types,
  roles and play times are translated into all 20 languages. Checked in the
  test language and in French at 1440 and 375 px. Product and service names
  stay as they are.
  **Layman:** The Lists, Settings, achievements, trophies, reports and dashboard pages show in your language.
  Kind: implement.

- ✅ [PASS-59-279] **Translation follow-ups: small untranslated strings, plurals and dates (i18n, S).**
  - **Status**: todo
  - **Source**: PASS-59-251 review 2026-11-09.
  - **After**: PASS-59-278.
  - **Before fixing**: confirm each claim, and its fix, against current source. Full text: off-repo `triage-2026-11-10/ledger.json` beside the review reports.
  - **Findings**:
  - Low: static/js/utils.js:885-888,643,60; static/js/main.js:1501,1623; static/js/main.js:1660; static/js/utils.js:860; static/js/updates.js:37; templates/_macros/breadcrumb.html:15…; static/js/game-modals.js:2330,137,384,391,2238-2239…; templates/game_detail.html:46; templates/game_detail.html:265; static/js/all-games-controller.js:706-710,715,720…; templates/all_games.html:155…; templates/museum.html (since split into templates/museum/):4,11,37-39,131…; templates/lists.html:487-494…; templates/settings.html:2643,5073,2641-2647; templates/archive_scanner.html, chd_verify.html…; templates/archive_scanner.html:1304,1279; templates/game_imports.html:838; templates/achievements_system.html:16-24,88,104,297,342,469…; templates/local_trophy_detail.html:261,299; templates/psn_trophy_detail.html:6,195…; templates/psn_trophies.html:132-141; templates/analytics.html:2691,2748,2735,2810; templates/systems.html:11; templates/dashboard.html:236,300; templates/systems.html:78; install.py; install_gui.py:45-54; routes/launch_settings.py:65-91…
  - Open questions (answer first): templates/game_detail.html:46; docs/specs/i18n.md §6; templates/_bulk_edit_modal.html:30; static/js/emulators-settings.js:644; templates/chd_converter.html:75; templates/achievements_system.html:421; templates/dashboard.html:303; templates/systems.html:83; docs/specs/i18n.md; docs/specs/i18n.md

  ---
  Review 2026-12-07 (review-code) found more strings this item covers:
  B05a#8, B07#7, B07#8, B09#24, B09#26. Details in
  .review-reports/2026-12-07/close-findings-review-code-bugs-perf.json
  (local only).
  Shipped 2026-12-26 (5e3140af, 1b20c03f). The November list was checked
  again in today's source: most was already done. Fixed: the split Systems
  title, script dates that followed the browser's language, the Analytics
  exports and the RetroArch check. The installers stay English: they run
  before RetroDB and its translations are installed.
  **Layman:** Small leftover English words, plurals and dates get translated.
  Kind: implement.

- ✅ [PASS-59-280] **Python: emulator setup on Windows and macOS, installer safety, and the GPU helpers (audit-fix, M).**
  - **Status**: todo
  - **Source**: PASS-59-251 review 2026-11-09.
  - **Before fixing**: confirm each claim, and its fix, against current source. Full text: off-repo `triage-2026-11-10/ledger.json` beside the review reports.
  - **Findings**:
  - H `services/upscale_worker.py:38,120,140-148; services/rembg_worker.py:96`: The 600s watchdog counts a slow first model download as a crash, so on slower links background removal…
  - M `install.py:149; install_gui.py:435`: Fallback Pillow install is unpinned and unhashed, bypassing the --require-hashes lock exactly when the…
  - M `install.py:166; install_gui.py:457`: copy2 gives config.py, scraper settings and PSN credentials file 0644, readable by every local user.
  - M `install_gui.py:586; install.py:249`: Installer opens/prints a hard-coded localhost:5000 after 2.5s, ignoring the saved port and slow first…
  - M `installer_core.py:135-137`: Installer silently retries with --break-system-packages, installing pinned packages into the distro…
  - M `installer_core.py:52; start.bat:23`: MIN_PYTHON (3,8) passes interpreters the dependencies can't install on, giving a pip resolver error…
  - M `routes/emulators.py:246-259`: Clearing is_default runs outside a transaction with unvalidated ids; a failed upsert leaves the system…
  - M `routes/launch_settings.py:28-38,129-136,163,167-169…`: Emulator Detect uses Linux-only paths and file patterns, so it finds nothing on Windows (.exe) or macOS…
  - M `services/disc_files.py:19,89,96`: Playlist rewrite is in place: a failed read writes an empty .m3u, and non-UTF-8 disc names are corrupted…
  - M `services/disc_files.py:36`: Absolute or ../ track names in .cue/.gdi escape the sheet folder, so CHD conversion can delete files…
  - M `services/emulator_adapters.py:65-81`: DuckStation and PCSX2 data-folder lists are Linux-only, so per-game settings and BIOS status never work…
  - M `services/rembg_worker.py:77-79`: ROCm provider is used without the spec's /dev/kfd R/W check, so AMD users outside the render group lose…
  - M `services/rembg_worker.py:99-106`: Any rembg error, even a non-image upload, is treated as GPU failure, switching to CPU for good and…
  - M `services/upscale_worker.py:167-171`: One failed first model download marks AI upscaling unavailable until restart; jobs silently fall back to…
  - Low: install.py:162-166; install_gui.py:453-457; install_gui.py:576-581; install_gui.py:553-558; install_gui.py:245; install_gui.py:339-341; installer_core.py:69-81; install.py:23-25; .gitleaks.toml; routes/emulators.py:110,113-114,146-147,152; services/player_cores.py:378-383,429-432; services/player_cores.py:470-476; services/launcher/local.py:64-75; routes/emulators.py:258-259; services/emulator_seeder.py:59-69; services/player_cores.py:191-205; services/upscale_worker.py:132,136-137,150-156; services/upscale_worker.py:232-240; services/upscale_worker.py:197-198
  - Open questions (answer first): install.py; install_gui.py; installer_core.py; requirements.lock; routes/launch_settings.py; services/player_cores.py:401; services/standalone_settings.py (write_lines, _target); routes/emulators.py; services/upscale_worker.py:167-171; services/upscale_worker.py:120,140-148; services/upscale_worker.py:211-213,245; services/upscale_worker.py (Popen pipes)

  ---
  Progress 2026-11-20: GPU-helper group done. H watchdog vs slow first
  download (helpers send 'wait' during a model download, each restarts
  CALL_TIMEOUT); M rembg ROCm without /dev/kfd check; M rembg any error
  went CPU for good (non-pictures refused first); M upscale
  'unavailable' until restart (retried after RETRY_SECONDS). Low:
  serve() no longer dies on a reply to a server that has gone. Left:
  installer, emulator routes, launch_settings, emulator_adapters,
  disc_files findings, and the other Lows. The off-repo ledger.json was
  not found; findings are checked against source.
  Progress 2026-11-20 (2): disc_files done (.cue/.gdi tracks must
  resolve inside the sheet's folder; .m3u rewrite skips an unreadable
  playlist, keeps undecodable bytes, writes via temp + swap).
  routes/emulators.py is_default: ids checked first (400/404), clear +
  upsert in one transaction. emulator_adapters: DuckStation and PCSX2
  Windows/macOS data dirs from their sources, Linux DuckStation follows
  XDG_CONFIG_HOME, settings.ini beside it is portable (spec PASS-59-91
  section 4.1 amended). Left: Detect on Windows/macOS (routes/
  launch_settings.py: .exe/.app names, per-OS default scan folders,
  RetroArch probe), installer findings, the other Lows.
  Progress 2026-11-20 (3), closed. Installer: a PEP 668 system
  Python gets RetroDB's own .venv (user's choice 2026-11-20); no silent
  --break-system-packages except for the updater on an install already
  in a system Python; start.sh/.command/.bat use .venv; setup.sh adds
  python3-venv on Debian; settings templates copied 0600 without
  following links; Pillow only from the lock; the real port shown; the
  GUI lets app.py open the browser and reports a failed start; Exit asks
  mid-install; openSUSE detected; Windows console colours. MIN_PYTHON
  was already 3.12. Lows: emulator PUT and mapping re-save keep unsent
  fields; launcher entries registered whole (on_exit race); seeder adds
  no second default; core record locked + swapped in; failed shader
  swap restores the old pack; a core list with no cores is retried in
  5 min; ended helper's pipes closed; .venv out of gitleaks scope.
  Checked and left: index fetch under its lock (dedupes on purpose),
  the upscale crash ladder and log rotation (no defect found; the
  review's own text was lost). Installer run on this openSUSE (protected
  Python) and on the Windows PC; GUI driven under Xvfb. Not run: macOS.
  **Layman:** Fixes for emulator setup on Windows and macOS, the installer, and the image helpers that use the graphics card.
  Kind: implement.

- ✅ [PASS-59-281] **Text contrast and brand colours: raise --text-muted, and name the brand colours (accessibility, M).**
  - **Status**: todo
  - **Source**: PASS-59-251 review 2026-11-09.
  - **User decisions 2026-11-10**: (1) raise `--text-muted` in the six failing themes and drop the "documented acceptable" note in `docs/theme_contrast.md`; (3) brand colours (Steam, Xbox, PSN, rating boards, system badges) become named tokens, with a written exemption from "no hard-coded colours".
  - **Then**: rerun `scripts/audit_contrast.py`. Fixed cyan is PASS-59-255.
  - **Before fixing**: confirm each claim, and its fix, against current source. Full text: off-repo `triage-2026-11-10/ledger.json` beside the review reports.
  - **Findings**:
  - H `static/css/core/variables.css:41; themes.css:46,148,249,352,559`: --text-muted is under 4.5:1 in six themes incl. the default, on small hints, placeholders, nav titles…
  - H `trophies.css:633,704-707,750; hltb.css:189; game-modals.css:380…`: --text-muted (~3.6:1) and --neon-gray (~3.7:1) are used for small informative text, failing 4.5:1 on the…
  - M `game-list.css:1057-1060; settings.html:888-891`: White text on PEGI green (~2.0:1) and grey 'unknown' system badge (~3.6:1) fail 4.5:1 for small text.
  - M `game_detail.html:3912-3914,3926-3928; game-modals.css:226-227`: White on cyan rename button (~1.9:1), white on orange RA badge (~2.2-3.2:1) and error text (~3.6:1) fail…
  - Low: themes.css (Christian); cards.css:280; utilities.css:158…; game-list.css:1384-1388; pages.css:589-594,1274-1277
  - Open questions (answer first): static/css/components/badges.css:116-246; static/css/core/variables.css:41; game-list.css:1086-1179,1288-1320,1464-1555; core/variables.css (--text-muted, --neon-gray); game_detail.html:1232-1266,2058-2061,2090-2093

  ---
  **Done** (2026-11-22): --text-muted and --neon-gray raised in all seven
  themes; the audit has no NOTE status, checks both greys on three
  backgrounds and exits 1 on a FAIL (0 FAIL). Brand colours are named
  tokens in variables.css, exemption in design standards §2. Console
  badges name one colour each, text lifted 30% toward white. System-type
  badge colours live once in badges.css. PEGI card badge, rename button
  and RA badge take dark text; Cathedral's red raised to #d07272.
  **Not confirmed**: the Low items in cards.css, utilities.css (gone),
  game-list.css and pages.css, since the triage ledger was not found
  and their line numbers had moved. PS platform badges still differ
  across three files: PASS-59-282.
  **Layman:** Faint grey text becomes easier to read in every theme.
  Kind: implement.

- ✅ [PASS-59-282] **Layout: phone gaps, hidden sticky headers and duplicated CSS (ux, M).**
  - **Status**: done 2026-11-23
  - **Source**: PASS-59-251 review 2026-11-09.
  - **Check**: desktop and 375px after each fix.
  - **Before fixing**: confirm each claim, and its fix, against current source. Full text: off-repo `triage-2026-11-10/ledger.json` beside the review reports.
  - **Findings**:
  - H `templates/systems.html:1017-1019,589-596`: Masonry inline grid-row styles override the <=480px auto-rows rule, adding thousands of px of empty…
  - M `pages.css:1489-1569; game-list.css:796-866`: .alphabet-nav exists in two drifted copies, so library pages get a mix of both and other pages a…
  - M `static/css/components/tables.css:86-88`: Sticky table headers use top:0, so between 601 and 992px they stick under the fixed phone header and are…
  - M `static/css/pages/game-list.css:807`: A-Z strip assumes the filter bar is <=80px; at <=768px the bar wraps taller and the strip likely slides…
  - M `static/css/pages/pages.css:1076`: Unscoped .tag rule under detail-page styles overrides the tags component on every page.
  - M `templates/game_detail.html:2897-2898`: Scrape modal overlay offsets by the 260px sidebar width, so with a collapsed sidebar a ~190px strip…
  - M `templates/game_detail.html:983-3938`: Game page inline <style> redeclares many external classes (.hltb-*, .game-hero, .stat-value, .modal…
  - Low: static/js/utils.js:967-970; static/js/main.js:153; static/js/theme.js:189; templates/changelog.html (.version-badge); templates/game_detail.html:4470; templates/tags.html:142,54; templates/wishlist.html:623; templates/lists.html:262,209…; templates/rom_tools_settings.html:192-193,197…; static/js/log-viewer.js:284; templates/logs.html:508-513; templates/logs.html:470; templates/screenshot_dedup.html:149-151; templates/analytics.html:2477; templates/systems.html:621,642-643…; static/css/core/typography.css:7; responsive.css:122; forms.css:383-387; static/css/pages/game-list.css:1097,1114,1156; static/css/pages/game-list.css:319,316; settings.html:156-168,400-410,527-530; static/css/pages/game-list.css:877; static/css/pages/pages.css:2097; game_detail.html:2181 vs 2874/2880; 1698 vs 2474; 1715 vs…; trophies.css:220-233; filters.css:198-207; game-modals.css:375-383; game_detail.html:1925
  - Open questions (answer first): templates/game_detail.html:64; static/css pages.css:2092-2101; templates/settings.html (~958, .confirm-modal-message); templates/archive_scanner.html:346; templates/achievements_system.html:690,743,774; templates/achievement_game.html:391-394; templates/analytics.html:1529-1530; static/css/components/tables.css:86-88; pages.css:1778; typography.css:111; game-cards.css:248; stat-boxes.css:47; achievements.css:16…

  ---
  2026-11-11 (user): also on a 375px phone the Settings page overflows
  sideways; a `.detail-value` span is wider than the screen.
  2026-11-12 (PASS-59-179 walk, German, 375px): Settings > System card
  heading "📋 PROTOKOLLEINSTELLUNGEN" (`h2.card-title`) ends 3px past the
  screen; a long one-word title has no wrap rule.
  2026-11-22, first run (close-findings, phone gaps and CSS copies):
  - Fixed H systems.html masonry: layoutSystemMasonry clears its inline
    rows, then counts columns; one column returns. Re-runs on resize.
    375px grid: old code 412920px tall, now 17515px; 1400 -> 375 -> 1400
    gives 5690 / 17415 / 5690.
  - Fixed M .alphabet-nav: game-list.css copy deleted (pages.css loads
    after it and already won); its .alphabet-all rule moved to pages.css.
    No visual change.
  - Fixed M unscoped .tag: now :where(.quick-tags) .tag in pages.css.
  - Fixed 2026-11-12 card-title: .card-title wraps long words. German
    "Protokolleinstellungen" at 375px: right edge 378 -> 318.
  - Dismissed M game-list.css:807 A-Z strip: all-games-controller sets
    its top from the filter bar's measured height; the 80px was dead CSS.
  - Dismissed M scrape modal 260px offset: .scrape-modal is inset:0 now.
  - Dismissed 2026-11-11 Settings .detail-value: no element past 375px on
    any Settings tab, de and en (DB path already has overflow-wrap).
  - Still open M tables.css sticky th top:0. Hazard: many data-tables sit
    in their own scroll or overflow box (reports, analytics, imports,
    archive scanner, multi-disc, page-box at <=600px), where
    top:var(--sticky-top) would push the header down inside the table.
    - Still open: the Low list and the open questions. The off-repo
      ledger is gone (not found on any drive 2026-11-22). User,
      2026-11-22: check each cited spot, fix clear faults, close the rest
      as "wording lost". Cites are as of commit 2643a346; read them there
      with git show, then find the same code now.
    2026-11-22, second run (game page style copies):
    - Fixed M game_detail.html inline copies: 18 rules and 152 lines that
      repeated shared CSS removed; the block keeps only where the game
      page differs from the trophy-page layout. pages.css's copy of the
      hltb.css search box and button removed. Computed styles of three
      game pages and one achievement page, 1400 and 375px, pop-ups open
      and shut, match before and after.
  2026-11-23, third run (Low list and open questions, each cite read
  at 2643a346 and found in the current tree):
  - Fixed: 14 script scrolls asked for 'smooth' and so ignored reduced
    motion (the CSS rule cannot stop them); they now use scrollMotion()
    in utils.js. Checked headless: 'auto' under reduce, else 'smooth'.
  - Fixed: dead Google Fonts @import in typography.css (after other
    rules, and CSP font-src 'self'); unused .psn-sort-* rules in
    trophies.css, filters.css and responsive.css; identical copies of
    .section-title (rom_tools_settings.html) and .form-group
    (lists.html); fixed colours of the Systems filter boxes now theme
    variables. Computed styles of five pages, 1400 and 375px: only the
    Systems filter boxes changed.
  - Dismissed, measured at 375px with no sideways overflow: lightbox
    hint (232px), .form-row, achievement link, confirm modal.
  - Dismissed, no fault now: logs.html:508, game-list.css badges and
    glow, pages.css museum-nav (JS sets top), archive_scanner z-index,
    game_detail.html:64 and the .game-boxart-image copies,
    stat-boxes/game-cards grids.
  - Dismissed, wording lost: log-viewer.js:284, settings.html:156 and
    527, lists.html:209, responsive.css:122, game-list.css:877,
    achievements.css:16, game_detail.html:1715.
  - Queued: fixed colours to PASS-59-255; contrast, drifted copies and
    an opacity-only cue to PASS-59-330.
  - Still open: tables.css sticky th. Measured: only Help's tables and
    the Settings users table sit in the page; every other data-table
    is in its own scroll box, where top:0 is right. Those two stick
    under the page's own sticky menu at every width. Needs the user's
    choice.
  2026-11-23: sticky th closed. User chose: the page-level tables
  (Help, Settings users) scroll; tables.css sets them position:static.
  All other data-tables keep sticky top:0 in their own scroll box.
  Measured headless at 800 and 375px: only those two changed. Every
  finding on this pass now has a disposition.
  **Layman:** Fixes for empty gaps and hidden headers on phones, and for duplicated page styles.
  Kind: implement.

- ✅ [PASS-59-287] **Docs and comments the review found out of step with the code (doc-fix, S).**
  - **Status**: todo
  - **Source**: PASS-59-251 review 2026-11-09.
  - **Before fixing**: confirm each claim, and its fix, against current source. Full text: off-repo `triage-2026-11-10/ledger.json` beside the review reports.
  - **Findings**:
  - Low: static/js/utils.js:74; services/template_filters.py:38; static/js/theme.js:141; templates/base.html:17-19; static/js/main.js:1362; static/js/all-games-controller.js:1615; templates/settings.html:1075,1114; docs/specs/rom-tools.md §4.3-4.4; routes/tools.py:412-421; static/js/achievements.js; templates/help.html:731,872,900-915,988,1377; templates/help.html:360,373; templates/help.html:1818; docs/RETRODB_DESIGN_STANDARDS.md §8; .claude/rules/distribution.md; .semgrep.yml:35,106,109,118
  - Open questions (answer first): static/js/utils.js:280-284; docs/reviews/2026-11-04-independent-audit.md; roadmap.md; static/js/toast-controller.js…; static/js/toast-controller.js:1397,1400; templates/game_detail.html:5027-5134; templates/help.html:1869,121,1695; templates/help.html:233,511,561; docs/RETRODB_DESIGN_STANDARDS.md §8,§20…; .semgrep.yml

  ---
  Shipped 2026-11-15. All 22 findings closed: 18 fixed, 3 dismissed, 1 queued.
  - Fixed: help manual in English and all 20 locales (rating counts dropped and CADPA added, Continue Playing, offline banner, chmod advice, Settings tabs). Also themes.md §4/§5, rom-tools.md §4.3/§4.4, design standards §8/§14/§18/§20, distribution.md source install, and scrapers.md's rating count. Dead code removed with its pin tests: escAttr, Storage.clearAll, .notification.active, the onclick subnav matches, and the RA pause cases. Unused static/css/main.css deleted. .semgrep.yml waivers re-anchored by symbol from a fresh unwaived run, and the three excludes that fire nowhere were removed.
  - Dismissed: the lane-independence note (not a defect); achievements.js (loaded again since PASS-59-277); the default admin password (both help passages are true).
  - Queued: the dead bulk-scrape conflict code, as PASS-59-306.
  **Layman:** Help pages and code notes that no longer match the app get corrected.
  Kind: implement.

- ✅ [PASS-59-289] **Tests: clean up shared test state, and keep the player profile out of reach (test, M).**
  - **Status**: todo
  - **Source**: PASS-59-251 review 2026-11-09.
  - **User decision 2026-11-10**: the player-profile gap (H) tightens the shipped PASS-59-239 isolation work.
  - **Related**: the Steam-key flake fixed 2026-11-09 was this class.
  - **Before fixing**: confirm each claim, and its fix, against current source. Full text: off-repo `triage-2026-11-10/ledger.json` beside the review reports.
  - **Findings**:
  - H `tests/test_player_cores.py:73`: Player profile isolation rests on a config.BASE_DIR monkeypatch alone (also player_install:31…
  - M `tests/test_etag_and_gzip.py:111`: Clears force_password_change on seeded admin id 1 in the shared DB on every run and never…
  - M `tests/test_log_redactor.py:118`: Strips SecretRedactor from the root logger (also :155) and never restores it for later tests…
  - M `tests/test_mame_names.py:167`: Fixture leaks a 'mame' systems row, and the job's counts depend on no other test leaving…
  - M `tests/test_observability.py:112`: factory_snapshot restores the record factory but not _request_id_installed, so request_id…
  - M `tests/test_pass46_frozen_paths.py:171`: reloaded_app restores only app and config; modules first imported in the reload (e.g.…
  - M `tests/test_pass54_media_integrity.py:136`: clear_missing_media_refs sweeps every row in the shared DB, so leftover rows break the count…
  - M `tests/test_pass59_118_trophies.py:75`: Inserts users row id 2 ('other-stub') and the finally never deletes it; it stays in the shared…
  - M `tests/test_pass59_133_keep_media.py:10`: Relies on conftest's shared IMAGE_PATH/screenshots being empty; a leftover file flips the…
  - M `tests/test_pass59_248_hardening.py:21`: _make_user commits admin users and user_settings rows to the shared DB and never deletes them…
  - M `tests/test_pass59_249_gpu_env.py:42`: delenv(raising=False) on an absent var records no restore, so the 10.3.0 set by the code leaks…
  - M `tests/test_pass59_268_ra_queue.py:60`: Fixture clears ra_queue _items but leaves the watcher thread alive, so it can call…
  - M `tests/test_password_floor.py:52`: Posting /api/setup renames the shared seeded admin to 'boss' and changes its password; nothing…
  - Low: tests/test_bulk_scrape_race.py:115; tests/test_fresh_install_schema.py:102; tests/test_pass45_security.py:1897; tests/test_pass59_118_trophies.py:157; tests/test_pass59_119_rom_tools.py:91; tests/test_pass59_241_silent_failures.py:97; tests/test_pass59_240_secrets.py:46; tests/test_pass59_238_media.py:79; tests/test_pass59_frontend.py:243; tests/test_psn_new_npsso.py:25; tests/test_rpcs3_compat.py:24; tests/test_shutdown_route.py:64
  - Open questions (answer first): tests/_versions_util.py; tests/test_etag_and_gzip.py:111; tests/test_fresh_install_schema.py; tests/test_log_redactor.py:118; tests/test_log_redactor.py:118; tests/test_observability.py:112; tests/test_observability.py:112; tests/test_pass38_region_helper.py:51; tests/test_pass41_security.py:667; tests/test_pass46_frozen_paths.py:171; tests/test_pass46_frozen_paths.py:171; tests/test_pass46_frozen_paths.py:1; tests/test_pass59_133_keep_media.py:10; tests/test_pass59_rom_tools.py:174; tests/test_pass59_118_trophies.py:135; tests/test_pass59_133_keep_media.py:10; tests/test_pass59_206_canonical_labels.py:1; tests/_versions_util.py:1; tests/test_pass59_249_gpu_env.py:42; tests/test_pass59_248_hardening.py:21; tests/test_pass59_268_ra_queue.py:60; tests/test_pass59_268_ra_queue.py:60; tests/test_password_floor.py:52; tests/test_player_launch.py:36; tests/test_psn_new_npsso.py:25; tests/test_player_cores.py:73; tests/test_pass59_rom_tools.py:175; tests/test_scan_library_rom_path.py:215

  ---
  Done 2026-11-24, tests only. Fixed: player profile isolation
  (profile_dir and _user_system_dir moved to tmp_path in
  test_player_cores and test_player_install), and the M findings in
  log_redactor, mame_names, observability, pass46_frozen_paths,
  pass54_media_integrity, pass59_118_trophies, 133_keep_media,
  248_hardening, 249_gpu_env, 268_ra_queue, password_floor. Dismissed:
  test_etag_and_gzip.py no longer touches force_password_change. The Low
  and open-question rows list only file:line; their text lived in the
  off-repo ledger, now gone, so they are closed with no finding left to
  act on. Full suite 4591 passed.
  **Layman:** Tests clean up after themselves so one test can't change another's result.
  Kind: implement.

- ✅ [PASS-59-291] **Tests that check too little to catch the bug they are named for (test, M).**
  - **Status**: todo
  - **Source**: PASS-59-251 review 2026-11-09.
  - **After**: PASS-59-290.
  - **Before fixing**: confirm each claim, and its fix, against current source. Full text: off-repo `triage-2026-11-10/ledger.json` beside the review reports.
  - **Findings**:
  - M `tests/test_auth_hardening.py:142`: Nothing checks the planted session key is gone, and the refused login never…
  - M `tests/test_auth_hardening.py:395`: Only checks words before the token survive; a redactor that wipes every long…
  - M `tests/test_emulator_autodetect.py:297`: _walk_appimages sorts dirnames, so both mine_first cases walk the same order; the…
  - M `tests/test_fresh_install_schema.py:99`: Runs its own copy of the upsert SQL, so a regression in the routes/trophies.py…
  - M `tests/test_graceful_shutdown.py:18`: _SINGLETON_NAMES omits museum_images_job and ai_fill_bulk_job, so their cancel is…
  - M `tests/test_hltb_alt_titles.py:160`: lookup_playtime returns None on any exception, so 'result is None' (also :99)…
  - M `tests/test_input_hardening_app.py:59`: Named for rate limits but only asserts three view functions exist; removing every…
  - M `tests/test_input_hardening_museum.py:60`: Sends no upload; compares two config constants, so the route could stop checking…
  - M `tests/test_metadata_merger.py:420`: assert meta['genre'] passes for any non-empty value, including the char-iteration…
  - M `tests/test_observability.py:207`: SLOW_REQUEST_MS=0 returns before the probe exemption is checked, so deleting the…
  - M `tests/test_official_names.py:174`: Asserts only title != LOCKED_NAME; a Reset that blanks the title or restores the…
  - M `tests/test_pass35_36_hardening.py:90`: Checks init_database's pragma, but FK pragma is per-connection; deleting get_db's…
  - M `tests/test_pass38_region_helper.py:63`: The first match is also the first part, so the test passes with region matching…
  - M `tests/test_pass39_supply_chain.py:76`: Compares total pin and hash counts, so one unhashed pin passes; marker-bearing…
  - M `tests/test_pass45_security.py:839`: Image.MAX_IMAGE_PIXELS is one Pillow-wide global, so neither test can tell which…
  - M `tests/test_pass48_media_cleanup.py:85`: No -sm/-md fanart files exist, so wrongly deleting fanart variants would still…
  - M `tests/test_pass59_119_rom_tools.py:204`: Proves a paused task stops by sleeping 0.3 s; a slow worker passes on broken…
  - M `tests/test_pass59_216_extra_data.py:235`: Return of queue_stored_suspects() is ignored; if nothing is queued, approve_all…
  - M `tests/test_pass59_217_identify_by_file.py:42`: Checks for escaped.bin in tmp_path.parent, where a ../../ escape cannot land; the…
  - M `tests/test_pass59_237_disc_files.py:114`: deleted == 0 can come from 'not in scan results' or the playlist guard; groups…
  - M `tests/test_pass59_237_disc_files.py:64`: Poll gives up after ~4 s without failing and returns empty groups, so the…
  - M `tests/test_pass59_247_scrapers.py:179`: Assertion only inside the loop; an empty suggest_groups result passes, so 'kept…
  - M `tests/test_pass59_auth_api.py:125`: Forced-change form check accepts any 200 page with '<form' or 'password', so it…
  - M `tests/test_pass59_auth_api.py:57`: 'still masks unexpected errors' checks only status 500; a regression leaking…
  - M `tests/test_pass59_rom_tools_js.py:30`: Node catch swallows any load-time error except 't is not defined', so an early…
  - M `tests/test_rembg_worker.py:97`: Compares against prior 'rembg' in sys.modules; if an earlier test imported rembg…
  - M `tests/test_review_fixes_gamepage.py:109`: Response unchecked and no record that the injected failing() raised; assertions…
  - M `tests/test_routes_launch.py:173`: Override 'unchanged' is also what an unprocessed POST shows; the only co-field…
  - M `tests/test_server_port.py:183`: Both sides resolve to default 5000 from inherited temp settings, so a CLI…

  ---
  Done 2026-11-24, tests only: all 28 findings strengthened (see
  commit). Not proven red one by one; full suite 4591 passed. Production
  gap found: request_shutdown omits box_build_job, filed as PASS-59-335.
  **Layman:** Tests that check too little to catch their bug get stronger checks.
  Kind: implement.

- ✅ [PASS-59-292] **Tests: check behaviour instead of source text, and stop depending on the working folder (test, M).**
  - **Status**: todo
  - **Source**: PASS-59-251 review 2026-11-09.
  - **Before fixing**: confirm each claim, and its fix, against current source. Full text: off-repo `triage-2026-11-10/ledger.json` beside the review reports.
  - **Findings**:
  - H `tests/test_pass40_9_16_security.py:386`: Source window around 'Cleared' includes a comment holding 'AND ' and ' = ?', so the check is always true.
  - M `tests/test_auth_hardening.py:82`: A negative string match on one spacing of 'password_hash = None' stands in for checking non-admins get…
  - M `tests/test_pass37_a11y.py:215`: The <h4> guard reads only the settings.html shell; tab content moved to _settings_tabs partials is…
  - M `tests/test_pass38_template_macros.py:208`: Scans only settings.html; a raw tab-subnav class re-added in a _settings_tabs partial is not caught.
  - M `tests/test_pass41_security.py:1561`: Claim that api_track_view no longer writes games.last_viewed is checked only by a comment marker in…
  - M `tests/test_pass41_security.py:317`: Two tests check only that 'get_request_db' appears in the file; the import satisfies it, so reverting…
  - M `tests/test_pass45_security.py:904`: Computes open_count but never compares it; extra Image.open sites with no bomb catch pass if four…
  - M `tests/test_pass59_208_wrong_game.py:247`: Checks only that the DEFAULT_SCRAPER_PRIORITY name appears in four files; its value (rawg last) is never…
  - M `tests/test_pass59_245_focus.py:22`: Globs at :22 and :55 are CWD-relative; from outside the repo root they match nothing and pass; CSS glob…
  - M `tests/test_pass59_destructive_ops.py:337`: Claims batch_create_m3u honours delete_archives but only checks a substring in its source; dead or…
  - M `tests/test_pass59_packaging.py:62`: Positive checks (also :105, :179, :423) search raw source incl. comments; a comment naming the call…
  - M `tests/test_sidebar_nav.py:91`: Greps the template for the tabs macro call; passes inside a comment or dead branch and never checks the…
  - M `tests/test_units_sold.py:44`: Two tests check SQL/name substrings in source for fill-only and integer storage; comments or dead code…
  - Low: tests/test_ai_fill_bulk.py:192; tests/test_input_hardening_uploads.py:38; tests/test_mame_names.py:240; tests/test_modal_plain_text.py:50; tests/test_pass29_frontend.py:47; tests/test_pass39_supply_chain.py:247; tests/test_pass35_36_hardening.py:328; tests/test_pass41_security.py:1731; tests/test_pass45_security.py:2427; tests/test_pass45_security.py:795; tests/test_pass59_258_a11y.py:15; tests/test_pass59_scrapers.py:87; tests/test_release_dates.py:58; tests/test_scraper_settings_cache.py:105; tests/test_sidebar_nav.py:92
  - Open questions (answer first): tests/test_ai_fill_bulk.py:192; tests/test_pass35_36_hardening.py:290; tests/test_pass40_9_16_security.py:386; tests/test_pass59_scrapers.py:87; tests/test_units_sold.py:44

  ---
  Done 2026-11-24, tests only. Source checks became behaviour tests or
  AST checks (pass40_9_16:386 H, auth_hardening:82, pass41 track-view
  and get_request_db, pass45 bomb catches, destructive_ops, sidebar_nav,
  units_sold, release_dates); settings scans cover the _settings_tabs
  partials; cwd-relative paths made absolute. Kept as source checks,
  with reasons: JS checks (no JS runtime in the suite) and a few
  marginal ones (scraper_settings_cache:105, pass41:1731,
  pass45:795/2427, pass39 workflow, input_hardening_uploads:38). Open
  questions answered from source. Full suite 4591 passed.
  **Layman:** Tests check what the app does, not how its code is written.
  Kind: implement.

- ✅ [PASS-59-293] **Tests: fixed waits, slow waits and other test hygiene (test, S).**
  - **Status**: todo
  - **Source**: PASS-59-251 review 2026-11-09.
  - **Related**: PASS-59-221 holds the two slowest tests.
  - **Before fixing**: confirm each claim, and its fix, against current source. Full text: off-repo `triage-2026-11-10/ledger.json` beside the review reports.
  - **Findings**:
  - M `tests/test_bulk_scrape_race.py:225`: A fixed 0.3 s wait before asserting one live worker can fail falsely under load and miss a late…
  - M `tests/test_emulator_autodetect.py:160`: fake_home moves only $HOME, so a system-wide Flatpak under /var/lib/flatpak changes results at :160…
  - M `tests/test_i18n_longform.py:58`: Three tests (:58, :69, :90) each re-parse every changelog YAML, about 9.7 s together.
  - M `tests/test_pass59_132_parallel_fallbacks.py:53`: Finish order rests on a 0.2 s sleep and a 2 s Barrier timeout; under -n 4 load the order flips or the…
  - M `tests/test_pass59_243_jobs.py:81`: Fixed 0.3 s wait assumes the old worker reached its pause; under load it fails without a regression or…
  - M `tests/test_pass59_268_ra_queue.py:133`: time.sleep(2.5) costs 2.5 s and buys nothing; the property is already proven and the negative assert…
  - M `tests/test_pass59_268_ra_queue.py:94`: Waits out the real POLL_SECONDS = 2 (2.01 s measured) though _watch reads the global each loop.
  - Low: tests/test_auth_hardening.py:410; tests/test_game_logo.py:133; tests/test_launcher_local.py:169; tests/test_migrations.py:320; tests/test_pass38_region_helper.py:71; tests/test_pass59_244_recover.py:13; tests/test_pass59_249_database.py:121; tests/test_pass59_auth_api.py:155; tests/test_pass59_frontend.py:271; tests/test_rembg_worker.py:119; tests/test_rembg_worker.py:128; tests/test_shutdown_route.py:142; tests/test_updater.py:297; tests/test_xbox_openxbl.py:231
  - Open questions (answer first): tests/test_emulator_autodetect.py:160; tests/_bulk_scrape_fixtures.py; tests/test_game_logo.py:133; tests/test_migrations.py:320; tests/test_museum_job.py; tests/test_pass59_161_screenshot_fit.py:21; tests/test_pass59_243_jobs.py:81; tests/test_pass59_auth_api.py:155; tests/test_pass59_trophy_dataloss.py:71; tests/test_launch_resolver.py:10; tests/test_upload_image_pipeline.py:34; tests/test_upload_image_pipeline.py:34; tests/test_upload_limits.py:29
  Done 2026-11-24, tests only: fixed waits replaced by events or polls
  (bulk_scrape_race, 132_parallel_fallbacks, 243_jobs), POLL_SECONDS
  patched down in 268_ra_queue, changelog YAML parsed once in
  i18n_longform, Flatpak bin dirs isolated in emulator_autodetect.
  Timing files stable over 3 runs. The Low and remaining open-question
  rows list only file:line, their text lost with the off-repo ledger, so
  they close with no finding to act on.
  **Layman:** Tests stop waiting longer than they need to.
  Kind: implement.

- ✅ [PASS-59-255] **Every theme colours the whole page: the remaining fixed cyan becomes theme colours (ux, M).**
  - **Status**: todo
  - **Why**: component CSS still names the cyberpunk cyan directly
    (`rgba(76, 201, 240, …)`, `#4cc9f0`), so those parts stay cyan in the
    Matrix, Amber and other themes. PASS-59-245 moved the focus rings and
    focus glows; `docs/specs/themes.md` §1 now says the rest are not done.
  - **Fix**: replace each with a theme colour, for example
    `color-mix(in srgb, var(--primary-cyan) 15%, transparent)`, and look at
    every theme at desktop and 375px. Then drop the caveat from themes.md.
  - **Find them**: `grep -rnE "rgba\(76, ?201, ?240|#4cc9f0" static/css/*/`.
  - **Progress** (2026-11-10): PASS-59-251 review 2026-11-09 adds these places (lanes 05, 15, 16,
    17). Medium: `static/css/components/buttons.css:63-67` and the other
    components, with the `*-bg` tokens in `variables.css`; `pages.css`
    tabs, alphabet nav and panels, with `game-list.css` and settings
    selects; `progress.css:312`, `toasts.css:54-61` (duplicate rules, some
    dead); the game page's inline styles in `game_detail.html`. Low:
    `templates/all_games.html:260,281-282`; `game_detail.html:2255`
    against `hltb.css:45`; `game_detail.html:2078-2081` against
    `trophies.css:364-367`. Contrast and brand colours: PASS-59-281.

  ---
  2026-11-23, from PASS-59-282's Low list (checked against current
  source): more fixed dark-theme colours that ignore the theme.
  - `templates/analytics.html`: `Chart.defaults.color` and
    `borderColor`, axis tick colours and the whole chart palette are
    fixed values. Chart.js cannot read CSS variables; read them with
    getComputedStyle when the charts are built.
  - `rgba(20, 26, 35, …)` (the dark `--card-bg` with alpha) in page
    styles, e.g. `achievements_system.html`; `color-mix` with
    `var(--card-bg)` would follow the theme.
  - `rom_tools_settings.html` `.success-message`: fixed green and white,
    a page copy of a toast; the shared toast may replace it.
  - `wishlist.html` priority badge: JS writes inline colours per item.
  - `changelog.html` `.version-badge`: fixed cyan rgba.
  Done 2026-11-24 (e0265075): CSS, page styles, main.js, analytics
  charts, wishlist badges, ROM Tools success toast. Drop-down arrows
  moved to PASS-59-334.
  **Layman:** Every theme colours the whole page, with no leftover fixed blue-green.
  Kind: implement.

- ✅ [PASS-59-256] **Numbers and sizes are written the way the reader's language writes them (i18n, S).**
  - **Status**: todo
  - **Why**: `formatNumber` (thin-space thousands) and `formatBytes` in
    `static/js/utils.js`, and the Jinja `format_number` filter, ignore the
    language, so a German reader sees English decimal points.
  - **Fix**: format with the page's locale (`Intl.NumberFormat` from the
    `<html lang>`; Babel's `format_decimal` on the server), keeping the thin
    space where a locale has no grouping rule of its own.
  - Not done in PASS-59-246, which wrapped text only.
  - **Progress** (2026-11-10): PASS-59-251 review 2026-11-09 adds (lanes 01-14). Medium:
    `templates/analytics.html:1529`, where Chart.js formats numbers in the
    browser's own way. Low, counts shown without `formatNumber`:
    toast-controller, game-modals, all-games-controller, mame-names,
    museum, settings, the CHD and archive pages, hltb_review, reports,
    dashboard. Also: `static/js/utils.js:74` puts separators into the
    decimal part (0.12345 becomes 0.12 345), while the Jinja copy
    truncates to a whole number; `game_detail.html:840` uses
    `filesizeformat` (English units). Full list: the PASS-59-251 triage
    ledger.

  ---
  Done 2026-12-26. Thousands keep the space in every language, as design
  standards 18 says, instead of each language's own grouping; the
  decimal mark and size units follow the reader.
  **Layman:** Numbers and file sizes are written the way your language writes them.
  Kind: implement.

- ✅ [PASS-59-221] **The slowest test runs real image work: speed up test_screenshot_duplicates_are_dropped (test, S).**
  - **Status**: todo
  - **Source**: measured 2026-10-31, while aligning the local gate with GitHub CI.
  - **Problem**: in the gate's environment, which has the CPU onnxruntime from the lockfile, `tests/test_upload_image_pipeline.py::test_screenshot_duplicates_are_dropped` took 66 to 148 s of a suite that takes 79 to 198 s, depending on machine load. The whole suite on the system Python took 61 s. `test_fu1_csp.py::test_every_action_is_defined` is next, at 37 to 55 s.
  - **Fix**: find what makes it slow; a duplicate check should not need a real upscale. Every push and both GitHub Python versions run it, so this is the largest saving available in the gate.
  - **Progress** (2026-11-10): PASS-59-251 review 2026-11-09 found both slow tests (High, test lane
    T17). `tests/test_upload_image_pipeline.py:34`: `_get_upscaler` is not
    stubbed, so two tests start the real upscaler; stubbing it took the
    file from 50.0 s to 1.3 s (measured by the review).
    `tests/test_fu1_csp.py:234`: `test_every_action_is_defined` took 24.4
    s, running three regex scans over all source for each action and
    reading files twice. Other slow and timing tests: PASS-59-293.

  ---
  **Done** (2026-11-20): `tests/test_upload_image_pipeline.py` stubs
  `_get_upscaler`, and `test_every_action_is_defined` collects defined
  names in one pass per pattern. The two files took 66.85 s before and
  5.06 s after, on this machine. A probe page with two made-up actions
  still failed the test.
  **Layman:** The slowest test runs faster.
  Kind: implement.

- ✅ [PASS-59-262] **Auto-link leaves alone a disc the user unmarked as a bonus disc (audit-fix, S).**
  - **Status**: todo
  - **Why**: `unlink_bonus_disc` (routes/bonus_discs.py) sets
    `is_bonus_disc = 0`, and `auto_detect_bonus_discs` reads 0 as never
    judged, so the next auto-link marks the disc again.
  - **Fix**: a new column (a migration) recording that a person said "not
    a bonus disc"; unlink sets it, a manual link clears it, detection skips
    it. Not a new `is_bonus_disc` value: every game list reads any value
    other than 0 or NULL as hidden.
  - **Not fixed in PASS-59-249** because it needs a schema change; the loop
    half of the same finding shipped there.

  ---
  Shipped 2026-11-11 in the open 4.0.0: migration 043 adds
  games.not_bonus_disc; unlink and unmark set it, a manual link or mark
  clears it, auto-detect skips it. Tests:
  tests/test_pass59_249_bonus_discs.py, tests/test_migration_043.py. No
  changelog line: the web UI has no unlink or unmark button, so only the
  API routes reached the bug.
  **Layman:** Auto-link stops re-marking a disc you said is not a bonus disc.
  Kind: implement.

- ✅ [PASS-59-156] **A hung GPU upscale holds the GPU until the server restarts (MEDIUM, M).**
  - **Status**: todo
  - **Seen 2026-10-22**: at 17:01 `_gpu_run` timed out ("GPU inference
    gave no result in 120s") and the breaker in `_upscale_image` moved to
    CPU. 1.5 h later rocm-smi showed GPU use 99%, VRAM 99% (7.9 GB held
    by the :5000 server), two server threads in `kfd_wait_on_events`,
    CPU idle. No amdgpu error in the kernel log. Only a restart frees it.
  - **Where**: services/image_utils.py `_gpu_inference_worker` /
    `_gpu_run`. The timeout stops the wait, not the `session.run`, and
    nothing in-process can cancel a wedged ROCm kernel.
  - **Plan**: run GPU inference in a child process the server can kill
    on timeout (killing it frees the card), then fall back to CPU as now.
    Check first whether onnxruntime's RunOptions.terminate reaches a
    running ROCm kernel; if it does, that is the smaller fix.
  - **Verify**: force a hang (a test hook that blocks in the child); after
    the timeout the child is gone and rocm-smi shows the VRAM released.

  ---
  Shipped 2026-11-20. Since PASS-59-269 the upscaler runs in a helper
  process; a GPU call that times out now sets image_utils._gpu_hung and
  the helper exits (GPU_HUNG_EXIT), so the server starts a CPU-only one.
  Proven on the RX card: while stuck the helper held about 576 MiB and
  was listed by rocm-smi; after its exit neither. RunOptions.terminate
  was not needed.
  **Layman:** A graphics-card upscale that hangs lets go of the card without a server restart.
  Kind: implement.

- ✅ [PASS-59-160] **Library filter "Action" also matches "Action-Adventure", so the window's count and the result disagree (LOW, S).**
  - **Status**: todo
  - **Seen** 2026-10-23 on the live library copy: the Genre window says
    Action (755 or 795 depending on version grouping), the filter
    returns 935.
  - **Why**: services/game_query.py `_build_games_query` matches each
    multi-value field with `LIKE '%value%'`, a substring. The window's
    counts (`_get_filter_options`) split the comma lists into whole
    values.
  - **Plan**: match whole comma-separated values, e.g. compare against
    `',' || REPLACE(field, ', ', ',') || ','` with `'%,value,%'`, for
    the IS and IS NOT branches alike. Check publisher/developer values
    that contain a comma themselves before choosing.
  - **Verify**: count of `?genre=Action` equals the window's Action count
    under the same grouping; a test pins Action vs Action-Adventure.

  ---
  - **Shipped** (2026-11-10, in 4.0.0): services/game_query.py
    whole_value_sql / whole_value_param match one whole comma-separated
    value, used by the Library filter, /api/filter-games and Similar
    games. On the live library every filter value's count now equals the
    window's, apart from case twins ("Doom" and "DOOM"): the filter
    ignores case, the window counts each spelling. Test:
    tests/test_pass59_160_whole_value_filter.py.
  **Layman:** The Library's "Action" filter shows the same number of games as its count says.
  Kind: implement.

- ✅ [PASS-59-166] **On an achievements system page, the console tabs scroll under the section tabs (FIX, S).**
  - **Status**: todo
  - **Seen 2026-10-23** (Firefox, 500px, /achievements/system/8): the
    `.tool-tabs.achievement-tabs` bar and the `.system-tabs` bar are both
    sticky with the same `top`, so the second sits under the first when
    scrolled. `.system-tabs` is also taller than the screen there when
    its consoles wrap. Same at desktop before PASS-59-165 (both `top: 0`).
  - **Verify**: scroll the page at 500px and desktop; no bar covers another.

  ---
  Shipped 2026-11-11 (24feb965). .system-tabs is no longer sticky; the
  section tabs and each achievements page's A-Z bar carry
  data-sticky-nav, so StickyScroll stacks them. Checked at 500px and
  1280px on a scratch server.
  **Layman:** On an achievements console page, the console tabs stop sliding under the section tabs.
  Kind: implement.

- ✅ [PASS-59-167] **On a phone, some sticky filter bars fill a third or more of the screen (UX, S).**
  - **Status**: todo
  - **Seen 2026-10-23** (Firefox, 500x900): sticky bar heights at phone
    width were Library filter bar 273px plus alphabet bar 61px, Logs
    toolbar 384px, Systems filter bar 199px, ROM Tools tabs 130px. With
    the phone header and bottom bar, little page is left on a real phone.
  - **Plan**: decide per bar whether it stays sticky on a phone, or
    collapses there.
  - **Verify**: scroll each page at phone width; the content keeps most
    of the screen.

  ---
  Done 2026-11-23. At 768px and narrower (layout/responsive.css): Library,
  Systems and Logs filter bars scroll away; tab strips and letter rows
  stay pinned as one sideways row, the current tab scrolled into view
  (main.js). StickyScroll.isPinned() keeps stacking and letter jumps from
  counting an un-pinned bar. build_css.py no longer drops the space
  before a ':' in a selector. Measured at 375x812 on a scratch copy: worst
  page went from 61% of the screen pinned (Logs) to 22% (Settings);
  desktop bars unchanged on every page.
  **Layman:** On a phone, filter bars stop taking up a third of the screen.
  Kind: implement.

- ✅ [PASS-59-175] **Edit-form uploads stop blocking the request, and media removals wait for the save (MEDIUM, S).**
  - **Why**: each uploaded screenshot or fanart runs
    `finalize_downloaded_image` (upscaling included) inside the edit
    POST (`services/game_media_service.py`), so several small
    screenshots can take minutes. The remove_boxart / remove_boxart_3d /
    remove_fanart / remove_video checkboxes in `routes/games.py::game_detail`
    still delete files before the games UPDATE; uploads now wait.
  - **Status**: todo. Lanes: routes, media.
  - **Source**: code review of PR #25, 2026-10-29.

  ---
  Shipped 2026-11-11. Removals and replaced files are deleted after the
  games UPDATE; boxart, 3D boxart and screenshot uploads defer upscaling
  via upscale_queue.defer_for and list the game after the UPDATE. Tests:
  tests/test_pass59_175_edit_media.py.
  **Layman:** Saving the edit form with uploaded pictures stops being slow, and removed pictures go only when you save.
  Kind: implement.
  Lanes: routes, media.

- ✅ [PASS-59-176] **Game page follow-ups: one RPCS3 label table, console missing-metadata count per group (LOW, S).**
  - **Why**: the RPCS3 status labels are written twice, in
    `templates/game_detail.html` and `static/js/game-modals.js`
    (`rpcs3CompatBadgeHtml`). The console page's missing-metadata header
    (`routes/systems.py::system_games`, `total_missing`) counts rows,
    while its Unscraped filter and the Systems page count version groups.
  - **Status**: todo. Lanes: ui, routes.
  - **Source**: code review of PR #25, 2026-10-29.

  ---
  Shipped 2026-11-11 in b65ce2b6: total_missing counts version groups
  (Library and console page); RPCS3 label and hover text come from
  services/rpcs3_compat.status_for_game, printed by game_detail.html and
  rpcs3CompatBadgeHtml.
  **Layman:** Small tidy-ups on the game page and the console page's missing-details count.
  Kind: implement.
  Lanes: ui, routes.

- ✅ [PASS-59-177] **Translation catalogs: drop obsolete duplicates that msgfmt rejects (LOW, S).**
  - **Why**: `msgfmt --statistics` fails on every
    `translations/*/messages.po` with duplicate definitions: obsolete
    `#~` copies of active msgids ("Loading…", "(not set)", "Apply").
    Some active entries are empty while their obsolete copy holds a
    translation (German "Apply"). Already on main before the PR merge
    of 2026-10-29.
  - **Status**: todo. Lanes: i18n.
  - **Source**: found while merging PRs, 2026-10-29.

  ---
  Shipped 2026-11-11: already done by 1359721e (dropped obsolete catalog
  entries). Checked: msgfmt -c passes on every
  translations/*/messages.po, no #~ entries remain, German "Apply" reads
  "Anwenden".
  **Layman:** Old duplicate entries are removed from the translation files.
  Kind: implement.
  Lanes: i18n.

- ✅ [PASS-59-178] **Library-import duplicate check reads only the systems it matches (LOW, S).**
  - **Why**: `routes/platform_import.py::_DuplicateIndex` normalises every
    game title in the library on each fetch-library request; before
    PR #21 it read only the target system.
  - **Status**: todo. Lanes: routes.
  - **Source**: code review of PR #23, 2026-10-29.

  ---
  Shipped 2026-11-11 in the open 4.0.0: `_DuplicateIndex(field,
  system_ids)` reads and normalises titles of the import's target
  systems only; platform-ID matches still search the whole library.
  Test: tests/test_review_routes_core.py. No changelog line.
  **Layman:** The duplicate check on Game Imports looks only at the consoles it needs, so it is faster.
  Kind: implement.
  Lanes: routes.

- ✅ [PASS-59-179] **Settings > System maintenance tools are wrapped for translation (LOW, S).**
  - **Status**: todo
  templates/_settings_tabs/system.html has "Clear Scraped Data" as bare
  text, and the maintenance JS in templates/settings.html (CLEAR SCRAPED
  DATA FUNCTIONS: preview text, confirm title, button reset, the
  "Failed to refresh logos" error) uses bare string literals. Wrap them
  with _() / t(), check the rest of that tab for the same, regenerate
  the catalogs and translate the new msgids into every locale.

  ---
  Shipped 2026-11-12 (1b1c40cc). The whole System tab and its script
  messages are wrapped; 69 older untranslated msgids were filled in the
  same pass. Left English on purpose: the raw bulk-scrape state dump.
  **Layman:** The maintenance tools in Settings can be translated.
  Kind: implement.

- ✅ [PASS-59-188] **Popups placed inside a page's content can sit under the sidebar and phone bars (LOW, S).**
  - **Status**: todo
  `.content-wrapper` has `position: relative; z-index: 1` (layout.css,
  since the first commit, reason unrecorded). That caps the z-index of
  everything inside it, so a `position: fixed` popup in a page's content
  paints under the sidebar (z 1000) and the phone header and bottom bar.
  The screenshot viewer (PASS-59-63) and the cover zoom (2026-10-29) were
  each fixed by moving the popup to body level. Unchecked: the popups in
  local_trophies, psn_trophies, reports, settings account and
  customization tabs, rename/manual-reader modals, select_filter_modal.
  Choose one route: drop the wrapper's z-index (one rule, every page;
  re-check fanart and other negative z-index backgrounds), or move each
  popup to body level. A phone-only `z-index: auto` was proved to fix
  the cover zoom in Firefox before being reverted for the local fix.

  ---
  Fixed 2026-11-20 by dropping .content-wrapper's z-index (route one).
  That alone was not enough: in-page pop-ups at z-index 1000-1001 still
  tied with the sidebar or lost to the phone header (1001), so
  .modal-overlay (modals.css), the trophy pages' .modal, archive
  scanner's two modals and ROM Tools settings' success message moved to
  the modal level, 10000. Checked headless on :5001 at 375 px: nine
  pop-ups all under the phone bars before, all on top after. Ten page
  screenshots (fanart game page, hovered system page, Library,
  Dashboard, Settings; desktop and phone) are pixel-identical before
  and after, so the fanart backgrounds still sit behind the content.
  **Layman:** Pop-ups stop appearing under the sidebar or the phone's top bar.
  Kind: implement.

- ✅ [PASS-59-189] **Tell the user when the AI service refuses a scrape's request (UX, S).**
  - **Problem**: since 2026-10-23 Gemini has answered every scrape's AI
    gap-fill with HTTP 402 (logs/scraping_*.log: "Gemini API error:
    402"). `scraper/hybrid_scraper.py::_run_ai_fallback` logs "AI
    fallback: no results" and the scrape reports missing fields. The
    user saw no error, only empty sales figures, release dates,
    Dimension and Game Structure, and asked why.
  - **Target**: a refused AI request (401, 402, 403, 429, or a
    circuit-breaker trip) shows the user what happened and what to
    check (key, billing, quota), on the scrape result and in bulk
    jobs. One notice per job, not one per game.
  - **Related**: PASS-53-12 (lasting error state on the item).
  - **Status**: todo.
  - **Source**: user, 2026-10-29.

  ---
  Shipped 2026-11-15. scrape_ai._post_to_ai records a 401/403 (key
  refused), 402 (payment needed) or 429 as a service_limits stop per
  provider (gemini/openai/claude) and skips calls while stopped;
  services/service_stop_text.py words each. The words reach bulk scrape
  and bulk AI Fill status (service_stops toast, once per stop), the
  single AI Fill error and the single scrape's flash. Tests:
  tests/test_pass59_189_ai_refusals.py. Not done: the circuit breaker
  never trips on a refusal (the call returns None, no exception), so no
  separate breaker notice was needed.
  **Layman:** RetroDB tells you when the AI service refuses a scrape, instead of failing silently.
  Kind: implement.

- ✅ [PASS-59-254] **Syncing one PlayStation game asks Sony about that game only (perf, S).**
  - **Status**: todo
  - **Why**: `routes/trophies.py::api_psn_sync_game` pulls the user's whole
    trophy-title list (`client.trophy_titles()`) to find one game, then
    downloads every trophy icon one at a time, all inside the request.
  - **Fix**: ask for the one game (`trophy_groups_summary(npwr_id,
    platform)` or `trophy_titles_for_title`), and fetch icons in the
    background or in parallel.
  - **Hazard**: those calls return another shape than `TrophyTitle`, which
    `_psn_trophy_counts` reads. Needs a live PSN account to test, so it was
    not done untested in PASS-59-243.

  ---
  Done 2026-12-26: the title list is read a page at a time and stops at
  the game; icons already downloaded in parallel. Checked with
  stand-ins, not a live PSN account.
  **Layman:** Syncing one PlayStation game asks Sony about that game only, so it is faster.
  Kind: implement.

- ✅ [PASS-59-272] **Regroup the roadmap into version blocks and archive finished items (chore, M).**
  - **Why**: the user, 2026-11-09: align with roadmap-format.md §3.2
    (version blocks) and archive what is finished.
  - **Agreed** (user, 2026-11-09): blocks v4.0.0 (last web version, the
    PASS-59-113 plan), v4.0.x (security and data-loss fixes), v4.x.0
    (desktop/Android app pieces), v5.0.0 (full desktop release). Open
    feature ideas outside the 4.0.0 plan go to the desktop app. Finished
    items move to an archive file, word for word. PASS ids stay.
  - **First**: check which "open" items already shipped (PASS-59-169,
    PASS-59-142, PASS-59-143, PASS-59-186, PASS-59-227 look done).
  - **Blocked-by**: ANTS-6724 (Ants MCP: convert a pass-headings roadmap
    to ants-v1, keeping PASS ids). No hand edits: the store reverts them.
  - **Status**: todo.
  - **Progress** (2026-11-09): **Progress** (2026-11-09): checked the five. Shipped: PASS-59-142 and
    PASS-59-143 (every locale translates the box-face strings),
    PASS-59-186 (commits c0c13e61 to 446b991e). PASS-59-227: core built
    2026-11-02; arcadeDB and libretro-thumbnails as sources remain
    optional. PASS-59-169: built, but its Verify needs a real published
    release, so it is not done until 4.0.0 ships. Agreed with
    ants-terminal for ANTS-6724/6725: PASS ids kept (prefix PASS-59,
    explicit ids on append). A shipped item's version comes from (a) its
    own status text, then (b) the oldest data/changelog.yaml entry citing
    it, then (c) the earliest tag containing a commit citing it; unknown
    goes to a "Shipped, version not known" archive block. Scratch-run
    counts come to RetroDB before any real convert.
  - **Progress** (2026-11-10): ants-terminal reported ANTS-6725 option 2 shipped
    (commit_evidence:false); the convert is ready. Order, all in one
    session after /mcp reconnects (session_orient server_build 0e6e5bdb or
    5b24a45d): (1) project_settings: set id_format, prefix PASS, pattern
    PASS-\d+(?:-\d+)*(?:-[A-Z])?. (2) roadmap_migrate convert: dry run,
    then real (it snapshots the store first). (3) roadmap_log
    op:"place_by_release" dry_run:true, unknown_section:"Shipped, version
    not known", commit_evidence:false. (4) Apply with its plan_id in the
    same session; a plan does not survive a server restart. Expected from
    its scratch run: placed 117, moved to "Shipped, version not known"
    213, unreleased 34 (likely 35 now: c084e5de shipped PASS-59-251 with
    no tag yet), 10 status-vs-changelog disagreements (status wins). If
    counts differ otherwise, send them to ants-terminal. Full scratch
    JSON: /mnt/Games/tmp/ants-6725-proto/pbr-retrodb-nocommit.json.

  ---
  - **Progress** (2026-11-10, later): open work regrouped. Blocks 4.0.0
  (93 items: the plan, every review fix, and the work finished but not
  released), 4.0.x (empty for now), 4.x.0 (26), 5.0.0 (PASS-59-270),
  "Ideas, not planned" (14 considered or dropped). User, 2026-11-10: the
  small web bugs outside the plan and the update-safety items
  (PASS-59-168, 170, 174) ship before 4.0.0. PASS-59-236 goes to 4.x.0
  (user, 2026-11-04: after v4.0.0). PASS-59-142, 143 and 186 flipped to
  shipped. Every open item got a Layman line. The old Active headings
  were removed; their notes are word for word in
  docs/history/roadmap-old-active-notes.md. Left: moving finished
  release blocks to an archive file.
  - **Progress** (2026-11-10, archive): the user chose a separate archive
    (2026-11-10). rotate_minor moved every released minor (3.4 to 3.34)
    into docs/roadmap/<minor>.md; the table of contents points there.
    Left: "Shipped, version not known" has no archive op yet; requested
    from ants-terminal (RetroDB_Ants_MCP_Feedback.md, 2026-11-10).
  - **Progress** (2026-11-10, split): the user asked to split 4.x.0 by
    release. One version per port-plan phase: 4.1.0 browse and play,
    4.2.0 edit and scrape, 4.3.0 tools, cheats and statistics, 4.4.0
    looks and languages, 4.5.0 Android. Each item went to the phase that
    builds its screen; the 4.x.0 heading was removed.
  - **Blocked-by** (2026-11-10): ANTS-6737, roadmap_log op:"archive_section"
    for "Shipped, version not known". It waits on a roadmap-format.md
    § 3.9 change (slug-named archive files) sent to claude-config.
  - **Shipped** (2026-11-11): ANTS-6737 landed; archive_section moved
    "Shipped, version not known" to docs/roadmap/unversioned.md. Every
    finished block is now archived.
  **Layman:** The roadmap is grouped by version, like other projects.
  Kind: implement.

- ✅ [PASS-59-142] **Import Slipcase box files: front, spine and back faces for a game (FEATURE, M).**
  - **Status**: todo
  - **Contract**: Slipcase repo, `docs/specs/SLIP-0104-turnable-3d-box.md`
    § 4.1 (box-file format, `"version": 1`, approved by RetroDB
    2026-10-15) and § 4.2 / INV-11 (2026-10-21: the case texture is baked
    into the face PNGs; shading is not).
  - **RetroDB's checks** (§ 11): each image at most 10 MB; a real image
    (Pillow verify plus the decompression-bomb guard); re-encoded to WebP
    at 1080 px tall; no symlinks followed; fill-only unless the user asks
    to overwrite.
  - **Open for the user**: where import starts (game page, bulk, or a
    watched folder) and whether the faces replace `boxart_3d`.
  - **Verify**: import a Slipcase box file; the three faces land as WebP
    for that game; a symlinked or oversized face is refused.
  - **Progress** (2026-10-21): 2026-10-21, Slipcase session: the box file format may move to v2
    (SLIP-0106, per-system and per-region cases: second spine, per-region
    sizes, case plastic). Build the importer on v1's current fields only
    until Slipcase sends its spec for format review. v1 files stay
    readable.
  - **Progress** (2026-10-21): 2026-10-21, Slipcase SLIP-0106 phase 1 (Slipcase commit ee8b3d5): the
    format stays version 1, so the hold above is lifted. SLIP-0104 § 4.1
    gains an optional fourth face, edge (S.edge.png, the opening side, on
    the front's right). Null or absent means fill it with colours.edge,
    and a named but missing file is refused. Run edge through the same
    image checks as the other faces. Jewel-case fronts now include a tray
    hinge strip, so never reuse the front face as a flat cover. Case sizes
    vary by region and arrive through the existing case keys.
  - **Format update** (Slipcase session, 2026-10-21; SLIP-0110): box files
    (still version 1) may carry optional `faces.top` / `faces.bottom`
    (S.top.png / S.bottom.png, or null). Only a PS1 PAL jewel case has
    them today. Same rule as edge: a non-null name is a plain file name
    and the file must exist; otherwise use `colours.top` /
    `colours.bottom`. Contract: Slipcase
    `docs/specs/SLIP-0104-turnable-3d-box.md` § 4.1. Import them when
    present.
  - **Decided** (user, 2026-10-23): import starts on the game's own
    page (one box file per game); bulk import may follow later. The
    faces are stored alongside `boxart_3d`; they do not replace it.
  - **Built** (2026-10-29, in the open 3.34.0; commit e2f2b14): spec
    `docs/specs/PASS-59-142-box-file-import.md` (fold-back in its loop
    log). `services/box_faces.py`, migration 025 (`games.box_faces`),
    POST/DELETE `/api/games/<id>/box-faces`, the Import 3D box line under
    the game page's cover, the orphan sweep's `box_faces` folder. Tests:
    `tests/test_box_faces.py`. Browser walk on :5001 with a scratch DB and
    a box file from Slipcase's `write_box_file`: import, replace, a
    missing-picture error and Remove all worked. **Still owed**: the 20
    locale translations of the new strings and help line.

  ---
  Shipped (confirmed 2026-11-09, PASS-59-272 check):
  services/box_faces.py; every locale translates the box-face strings.
  Kind: implement.

- ✅ [PASS-59-143] **Turnable 3D box viewer for games with Slipcase faces (FEATURE, M).**
  - **Status**: todo
  - **Contract**: SLIP-0104 (Slipcase repo) § 4.2 / INV-11 and INV-12.
    Show the face images as-is (the case overlay is already baked in; do
    not add one); apply lighting in the viewer; paint nothing outside the
    box, so it sits on the page background.
  - **Plan**: CSS 3D transforms, no new dependency; uses the faces
    imported by PASS-59-142.
  - **Verify**: a game with imported faces shows a box that turns with
    drag and keyboard, has a transparent background, and falls back to
    the flat cover without faces.
  - **Format update** (Slipcase session, 2026-10-21; SLIP-0110): draw
    `faces.top` / `faces.bottom` when present, else fill with
    `colours.top` / `colours.bottom`. Orientation: seen from outside,
    spine on the left; the top's picture has the back at its top edge,
    the bottom's has the front at its top edge. Contract: Slipcase
    `docs/specs/SLIP-0104-turnable-3d-box.md` § 4.1.
  - **Zoom behaviour** (user, 2026-10-23): when the player zooms the
    cover, a game with only a 2D box shows the 2D box; one with only a
    3D box picture shows that picture; one with the full set of faces
    shows the turnable 3D box.
  - **Built** (2026-10-29, in the open 3.34.0; commit 4771a8b):
    `static/js/box-viewer.js` in the cover zoom
    (`templates/_modals/boxart_zoom_modal.html`), CSS in
    `components/modals.css`. Browser walk on :5001 with a scratch DB: a
    labelled six-face box matched SLIP-0104 § 4.1's orientation on every
    face; nothing painted behind the box; 2D-only and 3D-only games zoom
    to their pictures; Remove and re-import update the zoom without a
    reload. **Still owed**: a real mouse drag by eye (only keys were
    driven); the 20 locale translations of the two new strings.
  - **Progress** (2026-11-03): the user dragged the box with a real
    mouse and it turns correctly. Still owed: the 20 locale
    translations of the two new strings.

  ---
  Shipped (confirmed 2026-11-09, PASS-59-272 check):
  static/js/box-viewer.js, commit 4771a8be.
  Kind: implement.

- ✅ [PASS-59-186] **Claude API as an AI provider (FEATURE, M).**
  - **Target**: AI Fill and the other AI features can use Anthropic's
    Claude with the user's API key.
  - **Note**: the key goes in the settings store the other AI keys
    use, never a tracked file. Default to the newest Claude models.
  - **Status**: todo.
  - **Source**: user, 2026-10-29.

  ---
  Shipped (confirmed 2026-11-09, PASS-59-272 check): commits c0c13e61 to
  446b991e; tests/test_ai_claude_provider.py.
  Kind: implement.

- ✅ [PASS-59-71] **ACTION REQUIRED — rotate the PSN NPSSO token that standalone builds shipped (HIGH, S)**
  - **Target**: the live PSN NPSSO credential (`docs/psn-npsso.env`, gitignored).
    Not a code task: `a5e0939` already closed the leak path.
  - **Why**: `retrodb.spec` carried `('docs', 'docs')`, and PyInstaller's
    directory form takes the whole tree with no per-file filter, so every
    standalone build embedded the real token. Confirmed against a bundle already
    on disk built 2026-04-27 — `dist/retrodb/_internal/docs/psn-npsso.env` was
    byte-identical to the live file, so this was shipped, not theoretical. The
    source ZIPs were never affected (the file is gitignored and `build_dist.py`
    excludes it by name); only the PyInstaller path, which keeps its own
    whitelist. `gitleaks` could not have caught it: it is scoped to
    `git ls-files`, so an untracked secret a build step copies into an artifact
    is invisible to it.
  - **Plan**: the code fix has landed and the local `dist/` was deleted. What
    remains is the credential itself. **Rotate it if any standalone build was
    ever shared** — Patreon release, a zip sent to a tester, anything off this
    machine. If no bundle ever left the machine, no rotation is needed; record
    that conclusion here so the question is not reopened.
  - **Verify**: a fresh `--standalone` build contains no `docs/` tree
    (`tests/test_pass58_standalone_docs.py` pins it); then the old token no
    longer authenticates.
  - **Resolution** (2026-11-03): rotated. The user signed out of
    PlayStation, signed in again and saved the new token in Settings. The
    saved token differs from the one in `docs/psn-npsso.env` (compared
    by equality, never printed). One sign-in with the old token: Sony
    refused it (PSNAWPAuthenticationError). One with the new token:
    accepted, as the user's PSN name. RetroDB reads the token from
    Settings only; `docs/psn-npsso.env` is an installer template copy.
  - **Status**: done (2026-11-03). Lanes: security, packaging.
  - **Source**: in-session 2026-09-01 (`a5e0939`); filed 2026-09-02 because it
    existed only in a session handoff, which is not somewhere the next session
    will find it.
  - **Progress** (2026-09-26): the user is not sure whether a standalone
    build ever left the machine, and chose to rotate the token. Waiting on the
    user. The v3.23.12 bundle built today contains no `docs/` tree and no
    `psn-npsso` file.
  - **Progress** (2026-10-23): the user got a new token and saved it in
    docs/psn-npsso.env. A session then printed that file, so the new
    token is exposed in a conversation log. Get one more token, enter
    it in Settings and in that file, then check the app signs in.
  - **Progress** (2026-11-03): still open; the user chose to get the
    new token later.

  ---
  Kind: implement.
  Lanes: security, packaging.

- ✅ [PASS-59-209] **HowLongToBeat: right game, right platform, and minutes counted as minutes (fix, M).**
  - **Resolution** (2026-11-02): Done 2026-11-02, opening 3.35.2. Limits: Check Saved Play Times (ROM
    Tools) still has to be pressed on the live library; 244 saved matches
    were flagged on a copy (233 platform, 11 title), and some are fine
    because HowLongToBeat does not list every system. Stored rows cannot
    be checked by year: no year is stored for a match. A title spaced so a
    Roman numeral stands alone ("Super Spike V' Ball") still scores as a
    sequel, so it goes to review. `gp32` has no platform filter, and
    `pcfx`'s "NEC PC-FX" was not confirmed: two guessed searches found
    nothing. Requests are a second apart here until PASS-59-215 gives a
    shared pace. HowLongToBeat's terms were not read (its page refused the
    fetch).
  - **Status**: done
  - **Source**: PASS-59-162, 2026-10-31. Notes: hltb_ra H1 to H8.
  - **Problem**: `app.py`, `routes/collector_trophies.py` and `services/analytics.py` read `Main: 36 mins` as 36 hours, so totals are far too high. The bulk job ignores `platform_mismatch`. A sequel can pass the 95% bar. The year is never passed, and `Game Boy` is found inside `Game Boy Advance`.
  - **Fix**: one shared time parser or numeric columns; queue mismatches for review; numbers must agree; pass the year; compare whole platform names. Send affected stored rows to the review queue.
  - **Walked** 2026-11-04 (headless Chrome, scratch DB, game 1829
    Sonic the Hedgehog 3, 1400 px and 375 px): empty box warns; lookup,
    Cancel, Save and reload work; no console errors; no sideways scroll
    at 375 px.
    - **Found**: a typed title HLTB does not know still falls back to the
    game's stored alternate titles (`HLTBLookupService.search` loads
    them by `game_id`), so nonsense text offered "Sonic 3 A.I.R" (2019,
    PC/Mobile, 78%) with Save. The via-notice and "Platform not found"
    show. Open: use alternates only when the box holds the game's own
    title. Ask the user.
    - **Found**: the year shows after Save but not after a reload; no
    column stores it.
  - **Fixed** 2026-11-04 (584117d, user's choice): stored alternate
    titles are tried only when the box holds the game's own title.
    - **Owed**: the help manual's "How Long to Beat" steps say "Select the
    correct match from the results"; the page shows one match with Save
    and Cancel. Fix with the translations step (all help files).

  ---
  Kind: implement.

- ✅ [PASS-59-223] **The translated help manuals catch up with older English sections (doc-fix, M).**
  - **Resolution** (2026-11-03): Shipped 2026-11-03 in 419ae7e, into the open 4.0.0 entry. All 20
    manuals match help.html by section structure, <code>/<pre> text, ids,
    hrefs and Jinja. Also fixed: the Back label meant "go back" in af, de,
    es; help.html's stale Official Names mention. Left for the PASS-59-113
    translation step: "MAME Names" is still English in the nb and it
    catalogs. Gap: test_i18n_longform compares hrefs as sets, so it missed
    the lost in-text #ai-fill link.
  - **Status**: done
  - **Problem**: found while translating 3.35.0. The translated `help.<locale>.html` files lack two English sections, Search Anywhere and Keeping a Title, and some older paragraphs lag the English, such as Backfill Alternate Titles. In xh and zu, Custom Images and Fill Missing appear under older labels in older text.
  - **Fix**: compare each locale's sections with `help.html` and translate what is missing. Do it before v4.0.0.
  - **Progress** (2026-11-02): Also missing from the translated manuals: the MAME Names section
    (2026-11-02). New strings for the MAME Names page and the Xbox wording
    in Settings wait on translation too.
  - **Progress** (2026-11-03): 2026-11-03: help.html gained a "Back of the box" item on the game page
    list, and "box back" in Media Handling and Custom Images (PASS-59-225).
    The new UI strings for the Back button and Edit window wait on
    translation too.

  ---
  Kind: implement.

- ✅ [PASS-59-228] **A full-screen play screen that shows the game's logo while it starts (feature, M).**
  - **Target**: when you press Play, a full-screen screen shows the game's logo while the emulator starts.
  - **Why**: PASS-59-224 asked for the logo on a play or loading screen too. None exists: `static/js/game-launch.js::launchGameImpl` relabels the Play button and shows toasts (PASS-59-224 spec §3, §9). Split out when PASS-59-224 shipped, as the user asked (2026-11-03).
  - **Needs**: a design first: when it shows, how it closes, what it shows for a game with no logo.
  - **Shipped** (2026-11-03, 478a00f, in the open 4.0.0): the screen
    lives in `static/js/game-launch.js`, its styles in
    `components/launch-indicator.css`. It also closes 15 s after the
    start, because a game started from another device's browser never
    takes that browser's focus. Walked in headless Chrome on :5001 with
    launch replies faked. **Still owed**: one real Play on the user's
    desktop to see it close as the game window opens; the 20 locale
    translations of its two strings.
  - **Status**: done.
  - **Source**: user, 2026-11-02.
  - **Decided** (user, 2026-11-03): the game's logo, large, on its
    background art. It closes by itself once the emulator opens; Esc or
    a click closes it sooner. A game with no logo shows its title in
    big text instead. Design done; ready to build.

  ---
  Kind: implement.

- ✅ [PASS-59-229] **Some tests pass or fail by run order: they read removed_screenshots from a test database nothing has migrated (test, S).**
  - **Target**: every test file passes when run alone and in any order.
  - **Why**: the push gate's docs check runs in random order and failed once on `tests/test_pass59_217_identify_by_file.py::test_the_history_says_the_file_matched`. That test fails when its file runs alone, before PASS-59-224 as well as after. ScreenScraper merge tests in `test_pass59_216_extra_data.py`, `test_metadata_merger.py` and `test_scrape_fill_only.py` fail the same way alone; the full suite passes.
  - **Cause (likely)**: `get_existing_screenshot_hashes(..., game_id)` reads `removed_screenshots` (migration 035) from the session test database, which has its tables only once some test has imported `app`.
  - **Fix idea**: migrate the session test database in `tests/conftest.py`, or point the affected tests at a migrated fixture.
  - **Shipped** (2026-11-03, e915e1f): a session fixture in
    `tests/conftest.py` migrates the test database before any test runs.
    The four files that failed alone now pass alone; full suite and
    `ci_local.sh --docs` pass.
  - **Status**: done.
  - **Source**: build of PASS-59-224, 2026-11-03.

  ---
  Kind: implement.

- ✅ [PASS-59-231] **The 3D box viewer draws a real case shape: rounded corners and edges, a raised lip, a side seam (FEATURE, M).**
  - **Shipped** (2026-11-03): built to SLIP-0125 § 4.1 as of Slipcase
    52dbd6f (slot centred on the seam, half-round ends). The import keeps
    a valid `shape`; a bad one imports flat. The viewer draws on WebGL2
    (no WebGL2: the flat picture); its geometry equals Slipcase's
    `box_patches` exactly for six test shapes. The depth buffer settles
    the concave solid, so nothing is sorted.
    - **Owed**: the user's own look, after importing a box file from a
    Slipcase build that writes `shape` (the stored Final Fantasy VII
    Rebirth box has none yet). A figure change in Slipcase needs no
    RetroDB change; a geometry change needs boxPatches ported again.
  - **Status**: done; waits for Slipcase's SLIP-0125 spec (PS5 first).
  - **Why**: the user chose real shape plus painted faces, and put it
    in v4.0.0 (user, 2026-11-03).
  - **Agreed with Slipcase (2026-11-03, RetroDB's answer)**: shape as
    a few named mm parameters in an optional `shape` section of box
    file version 1; absent or zero means flat. Released importers
    refuse any version but 1 and ignore unknown keys. Face images
    unchanged (INV-11).
  - **Work**: `services/box_faces.py` keeps `shape` in the record;
    `static/js/box-viewer.js` draws it (CSS 3D first: rounded face
    corners, thin strips for lip and bevel). A box imported before
    this needs importing again to gain its shape.
  - **Progress** (2026-11-03): Slipcase's spec arrived:
    `Slipcase/docs/specs/SLIP-0125-keep-case-shape.md` § 4.1. An optional
    `"shape": {"corner_radius_mm", "edge_radius_mm"}` in box file v1;
    each zero applies on its own (RetroDB agreed); a bad shape draws the
    box flat. Slipcase dropped the raised lip: it makes the solid concave
    at the hinge. The lip stays painted in the face pictures. Unblocked.
  - **Decided** (user, 2026-11-03): no raised lip as a 3D shape; it
    shows only in the face pictures. Build to SLIP-0125 § 4.1.
  - **Decided again** (user, 2026-11-03, later): the real lip shape,
    replacing the no-lip answer above. SLIP-0125 § 4.1 was amended: new
    optional `lip_width_mm`, `lip_height_mm`, `seam_width_mm`,
    `seam_depth_mm` (missing means 0); no lip or seam on the spine side;
    the solid is concave, so check depth sorting in the viewer. Slipcase
    no longer paints the lip's inner wall into the pictures.
  - **Spec update** (Slipcase, 2026-11-03, its commit 95bee0b): SLIP-0125
    § 4.1 (e) adds a finger recess on the opening side, asked for by the
    user: optional `recess_length_mm`, `recess_height_mm`,
    `recess_depth_mm` (missing means 0; any 0 means no recess), with
    their own limits. On the spine side the seam strip is flat and shows
    the spine picture. Which half the recess cuts waits on the user.

  ---
  Kind: implement.

- ✅ [PASS-59-232] **Move Refresh RetroAchievements out of Settings to where weekly jobs live (UX, S).**
  - **Target**: the Refresh RetroAchievements button and its Clear RA
    controls in `templates/_settings_tabs/system.html`.
  - **Why** (user, 2026-11-03): it is a job run about once a week, not a
    setting; Settings holds what changes how the app is used.
  - **Open**: where it goes. Recommendation: the Achievements page, next
    to Refresh Progress. Ask the user before building.
  - **Shipped** 2026-11-03 (366650f): the button is Find Games with
    Achievements on the RetroAchievements page, in a card where every
    button has a line saying what it does; Clear RA Data for all systems
    moved with it; an admin with no linked games gets an empty page with
    the Find button. Settings keeps a link. Owed: translations of the
    new strings; the user's own look after Restart.
  - **Status**: done.
  - **Decided** (user, 2026-11-03): the Achievements page. That page
    also has Sync and Refresh Progress buttons, so each button must say
    plainly what it does (label and a short line under it), so no one
    mixes them up.

  ---
  Kind: implement.

- ✅ [PASS-59-237] **ROM tools never delete or overwrite a working ROM or playlist (audit-fix, M).**
  - **Resolution** (2026-11-04): Done 2026-11-04 in cb6f0b86. New services/disc_files.py; fixes in
    routes/tools.py, routes/reports.py, routes/games_media.py,
    scraper/rom_tools.py; tests in tests/test_pass59_237_disc_files.py.
    Premise corrections: the live Duplicate Finder and CHD scan are in
    routes/tools.py (the DuplicateFinder and CHDConverter classes in
    scraper/rom_tools.py are unused, left for PASS-59-251); the Create M3U
    staging move already repointed rom_path (PASS-59-137). Not done: a
    browser walk of the Duplicate Finder and Screenshot Dedup pages.
  - **Status**: done
  - **Why**: the 2026-11-04 audit (`docs/reviews/2026-11-04-independent-audit.md`,
    lanes 9 and 10). Confirmed in code 2026-11-04 for the first three.
  - **Fix**:
    - Duplicate Finder name mode groups by stem only, so `Game.cue` and
      `Game.bin` are duplicates (`scraper/rom_tools.py` name grouping).
      Group by stem plus extension.
    - `delete_duplicates` unlinks any path sent. Check each is under the ROM
      root, in a found group, and that one copy survives.
    - Hash mode can delete an audio-track `.bin` two releases share, and
      leaves `games.rom_path` stale.
    - Organize Multi-Disc (`routes/reports.py`) writes over an existing
      `.m3u`, and `shutil.move` replaces a same-named file. Refuse both, as
      `rom_tools` Create M3U does.
    - Organize and the Create M3U staging move leave `games.rom_path` on
      the old place, so Clean missing ROMs then deletes those games.
    - Organize puts `.bin` tracks next to their `.cue` in the playlist.
    - CHD convert with delete originals lists `.bin` and `.cue` both and
      deletes only the file chdman got; a `.m3u` naming the `.cue` is not
      updated.
    - `zip -d` matches names as patterns (`[!]`); pass `-nw` and check the
      removed set against the request.
    - Renaming a `.bin` breaks its `.cue`; renaming a disc in a playlist
      folder breaks the `.m3u`.
    - Screenshot-dedup delete (`routes/tools.py`) does not check the file
      belongs to the game or keep one copy.
  - **Source**: audit 2026-11-04.

  ---
  Kind: implement.

- ✅ [PASS-59-238] **Media files are never lost: wishlist pictures, screenshot lists, partial downloads (audit-fix, M).**
  - **Resolution** (2026-11-04): Shipped 2026-11-04 in 71ff0a97, all eight parts, tests in
    tests/test_pass59_238_media.py. Deleting a game removes its media only
    from the two hand deletes (one game, one wishlist item); Clean missing
    ROMs and Clear CLZ imports still leave files to the orphan sweep, so a
    game whose ROM is only briefly missing keeps its pictures.
  - **Status**: done
  - **Why**: audit 2026-11-04, lanes 3, 6 and 8. The first two confirmed in
    code 2026-11-04.
  - **Fix**:
    - The orphan sweep (`services/media_cleanup.py`) keeps only digit
      prefixes, so wishlist files `w<id>_...` are deleted. Keep wishlist
      rows' files.
    - The game page and modal (`routes/games.py`) clear `screenshots` for
      any file not found, on every view, by any user. With `IMAGE_PATH`
      unmounted every viewed game loses its list. Clear only when the
      folder is healthy, or only in scans as CLAUDE.md says.
    - `metadata_merger._download_and_finalize` leaves `.dl_*` temp files
      on early returns; use `finally`.
    - Video and manual downloads write straight over the file the row
      uses; write to a temp file and rename.
    - `webp_migrate`: no `safe_path` containment; a file two rows share is
      deleted by the first conversion and the second row keeps a dead
      name. Run the adopt check before the missing check.
    - The background upscaler can write an old picture over a newer
      download of the same name; compare mtime or inode in `still_wanted`.
    - `_atomic_save` leaves new images at 0600; `_save_image` swallows save
      errors, so failed saves count as done.
    - Deleting a game or a wishlist item leaves its media files.
  - **Source**: audit 2026-11-04.

  ---
  Kind: implement.

- ✅ [PASS-59-239] **Tests can never reach the live database, media or settings files (test, S).**
  - **Resolution** (2026-11-04): Shipped 2026-11-04 in b69b9111. Every listed gap closed; conftest also
    refuses to run if config resolves a live path outside the temp root.
  - **Status**: done
  - **Why**: audit 2026-11-04, lane 14. Confirmed in `tests/conftest.py`
    2026-11-04. A test once wiped a live library (memory
    test-media-isolation).
  - **Fix**:
    - Outside xdist, conftest keeps an inherited `RETRODB_DB_PATH` or
      `RETRODB_IMAGE_PATH`. Always make temp dirs under pytest, or refuse
      any path outside the temp root.
    - `RETRODB_STATIC_PATH` is set only when `RETRODB_IMAGE_PATH` is unset.
    - `settings_manager.SETTINGS_FILE` and `SCRAPER_SETTINGS_FILE` are not
      redirected; `admin_test_client` stubs load but not save.
    - `test_media_path_isolation` checks config equals the env var, not
      that it is a temp dir.
    - `scripts/ci_local.sh` import smoke isolates the DB only.
  - **Source**: audit 2026-11-04.
  - **Progress** (2026-11-10): The PASS-59-251 test review found one more gap. The player
    tests (`tests/test_player_cores.py:73`, `test_player_install.py:31`,
    `test_player_launch.py:36`) are kept away from the live player folder
    only by a `config.BASE_DIR` patch, and conftest does not pin that
    folder. The user decided it joins this isolation work as a tightening;
    it is tracked in PASS-59-289.

  ---
  Kind: implement.

- ✅ [PASS-59-240] **Sign-ins and keys stay out of logs, backups and shared emulator files (security, M).**
  - **Resolution** (2026-11-05): Shipped 2026-11-05 in 20401036. Fixed: redactor (cheevos cfg lines,
    JSON Token), saved job errors and PSN errors redacted, PSN status
    hides error from non-owners, player clears base-cfg sign-in and sweeps
    run layers, user delete/deactivate signs out of RA emulators, backups
    0600 and atomic, migration 038 removes .migrated-015 files. Checked
    and left: scraper check routes, RA sync and Gemini never send a
    credential URL to the browser.
  - **Status**: done
  - **Why**: audit 2026-11-04, lanes 1, 2, 3, 7, 9 and 15. Old scrape logs
    already held ScreenScraper sign-ins (memory redact-scrape-logs).
  - **Fix**:
    - Failure logs print full URLs with credentials:
      `metadata_merger.py` ScreenScraper media; `routes/scraper.py` check
      routes (`sspassword`, `devpassword`, TGDB `apikey`, Gemini `key=`);
      `jobs/ra_sync.py` RA key. Log the error type, or redact the URL.
    - Check where the `log_redactor` filter is attached; add `cheevos_token`
      and a JSON `"Token":` key.
    - `services/player.py`: `cheevos_*` keys can be saved into the base
      `retroarch.cfg` by RetroArch's Save Current Configuration; strip them
      before each launch. Sweep stale `data/player/run/*.cfg` at startup.
    - Deleting or deactivating a user leaves their RA token in DuckStation
      and PCSX2 files (`routes/auth.py`); call `ra_standalone.sign_out`.
    - DB backups are written at 0644 then chmod; write them 0600 and
      atomically (`services/database.py::backup_database`).
    - Migration 015 leaves `.migrated-015` token files.
    - Task logs with exception text are readable by any signed-in user.
  - **Source**: audit 2026-11-04.

  ---
  Kind: implement.

- ✅ [PASS-59-241] **Features that silently do nothing: HLTB auto-apply, RA Refresh hash match, per-user tags, PSN links (fix, M).**
  - **Resolution** (2026-11-05): Shipped in 597a2edb (2026-11-05).
  - **Status**: done
  - **Why**: audit 2026-11-04, lanes 5, 7, 10 and 12. First two confirmed
    in code 2026-11-04.
  - **Fix**:
    - `jobs/hltb_bulk.py` auto-apply UPDATE has 7 placeholders and 5 values;
      every auto-apply fails.
    - `jobs/ra_refresh.py` passes `game.get('folder')`; rows hold
      `system_folder`, so the hash match never runs.
    - Tags: `name` is still UNIQUE across users (001 baseline); a second
      user's same-named tag fails with a 500. Migrate to `(owner_id, name)`.
    - A full PSN sync's COALESCE replaces a link the user set by hand, and
      its substring match links "Doom" to "Doom Eternal".
    - PSN import never links an existing game by title, unlike Steam and
      Xbox.
    - `toast-controller.js` reads `wasActive` after `updateToasts` sets it,
      so job-end messages and the restart poll never fire.
    - Xbox: a refresh drops the gamertag and nothing fetches it again; any
      failed refresh, even a timeout, deletes the tokens.
    - Steam credentials fall back to the shared settings file for a user
      with none (`jobs/platform_sync.py`), so one person's library lands
      under another.
    - Non-admins can never refresh their RPCS3 trophies.
  - **Source**: audit 2026-11-04.
  - **Done** (2026-11-05): all nine fixed, each with a test run red
    first (tests/test_pass59_241_silent_failures.py; the HLTB and RA
    tests sit in test_pass59_209_hltb.py and test_pass59_210_ra_links.py).
    Tags: migration 039 rebuilds tags with UNIQUE(owner_id, name).
    PSN matching reuses the RA subtitle rule in place of the substring
    test. Xbox clears tokens only on HTTP 400/401. Steam: the shared key
    in Settings now serves admins only.
    - **Follow-up**: per-member Steam boxes in Profile are PASS-59-253,
    waiting on the user.

  ---
  Kind: implement.

- ✅ [PASS-59-242] **Scrapes and AI Fill keep what the user typed (audit-fix, M).**
  - **Resolution** (2026-11-05): Shipped in 97f77776 (2026-11-05).
  - **Status**: done
  - **Why**: audit 2026-11-04, lanes 3, 4, 8 and 10. Fill-only is a project
    contract (CLAUDE.md, `docs/decisions/`).
  - **Fix**:
    - `canonicalize_metadata` runs on stored values, so a stored genre, mode
      or perspective not in the lists becomes `''` and overwrites the column;
      players reconciliation rewrites a stored `players`.
    - A scrape writes back every field it read at its start, so an edit made
      during it is lost. Re-read the row before the save.
    - `ai_fill.py` compares raw text before normalizing, so an unchanged
      value (`4` vs `1-4`, reordered genres) is recorded as replaced by the
      AI.
    - AI Fill replaces hand-edited values in `VALIDATE_FIELDS`; the user
      decides whether it may.
    - The system-default controller replaces a typed `controller_support`.
    - The form edit route sets every field it was not sent to NULL.
    - Reset says all metadata is cleared but leaves eight fields and the
      caches.
    - CLZ import stores a year as `YYYY-01-01`.
    - A rating cross-mapped from an AI guess is not marked as a guess.
    - Clear Scraped Data leaves `perspective`, `dimension`, `game_structure`.
  - **Source**: audit 2026-11-04.
  - **Decided** (user, 2026-11-04): AI Fill leaves hand-edited values
    alone; it replaces only scraped values in `VALIDATE_FIELDS`.
  - **Done** (2026-11-05): all ten fixed, each with a test run red first
    (tests/test_pass59_242_user_edits.py). The scrape's save re-reads the
    row (`_what_to_write`): an unchanged field or one edited meanwhile is
    sent as None. `canonicalize_metadata(keep=...)` renames stored labels
    but never empties them. Hand edits are now credited for every
    `VALIDATE_FIELDS` field and `controller_support`, so AI Fill and the
    system-default controller leave them alone. A cross-mapped rating is
    a guess when all its possible sources are guesses.

  ---
  Kind: implement.

- ✅ [PASS-59-243] **Background jobs survive restarts, swaps and one bad game (audit-fix, M).**
  - **Resolution** (2026-11-05): Done 2026-11-05 in four commits by subject: 595e2ee8 (one bad game),
    63151f2c (bulk-scrape queue: displaced jobs saved, run token, writes
    outside the lock, resume claim), eeb37be7 (startup only in the serving
    process, migration version re-read, core downloads drained, wishlist
    stuck/duplicate scrapes), 6c099f0b (PSN sign-in outside the lock,
    keep-alive threshold 2 days). Tests: tests/test_pass59_243_jobs.py.
    Dismissed with reasons in the commit bodies: the service-limit stop
    message (shown since PASS-59-215) and loops after SIGTERM
    (request_shutdown cancels them). Queued: PASS-59-254 (one game's PSN
    sync pulls the whole list; needs a live account).
  - **Status**: done
  - **Why**: audit 2026-11-04, lanes 2, 7, 10 and 11.
  - **Fix**:
    - A demoted or swapped scrape, and a resume queued while one runs, are
      queued in memory only and lost on restart (`jobs/bulk_scrape.py`).
    - After the 60 s swap timeout `reset()` clears `cancelled`, so the old
      worker keeps going beside the new one. Use a run token.
    - Queue DB writes with retry backoff run under `self._lock`, blocking
      status polls.
    - `ss_region_repair` and `ai_fill_bulk` end the whole run on one game's
      error.
    - `player_cores_job` is not drained on shutdown and has no cancel.
    - A run stopped by a service limit ends as completed with no message.
    - Importing `app` from a second process marks the live server's jobs
      interrupted.
    - Resume has no guard against a double click.
    - Wishlist items stay on "scraping" after an error or a restart.
    - Migrations: `apply_pending` reads `user_version` before the lock.
    - PSN: sign-in runs inside `_psn_sync_lock`; keep-alive is per process
      and renews daily; one game's sync pulls the whole title list.
    - After SIGTERM the sync loops run with no delay.
  - **Source**: audit 2026-11-04.

  ---
  Kind: implement.

- ✅ [PASS-59-244] **Updates and game launches recover from a failure (audit-fix, S).**
  - **Resolution** (2026-11-05): Shipped in f331bf48 (2026-11-05). Tests: tests/test_pass59_244_recover.py.
    Dismissed with reasons in the commit body: the standalone version check
    (checksum plus /health after the swap, with rollback) and the scan-root
    check with rom_path unset (LAN-only threat model).
  - **Status**: done
  - **Why**: audit 2026-11-04, lane 15. Related: PASS-59-174 (rollback),
    PASS-59-168 (command port bound to 127.0.0.1).
  - **Fix**:
    - `updater_apply.apply` returns without restarting on an unknown plan
      version, a missing plan key, or a folder error before its `try`; the
      old app has already exited. Restart on every early exit.
    - The standalone build's version is never checked before the swap.
    - Two player launches at once both pass the one-session check.
    - No scan-root check on a ROM when `rom_path` is unset.
    - Cheats: `take_back` can pick up another game's `.cht` with the same
      file name; `place_for_launch` and `take_back` catch `OSError` only.
    - `standalone_settings.write_lines` leaves a temp file on failure,
      replaces a symlink, and sets 0600; `_read_lines` fails on non-UTF-8.
    - `cheats.py` writes `sources.json` in place.
    - `game-launch.js` core wait has no timeout and treats an error page as
      done; it uses `confirm()`, not `showConfirm`.
  - **Source**: audit 2026-11-04.

  ---
  Kind: implement.

- ✅ [PASS-59-245] **Keyboard focus is always easy to see, and every control works from the keyboard (accessibility, M).**
  - **Resolution** (2026-11-05): Done 2026-11-05. One global `:focus-visible` ring (core/reset.css,
    3px, `--primary-cyan-light`, `!important` so `outline: none` cannot hide
    it); focus glows moved to `color-mix` of the theme colour; card filter
    links and the running-games indicator are buttons; the popover closes on
    Esc (focus returns) or an outside click; the play screen keeps Tab;
    swatches carry aria-label and aria-pressed; trophy alts are full names.
    Checked in headless Chrome on a :5001 scratch copy at 1600px and 375px:
    the ring shows in the theme colour, Enter on a filter button refetches
    the filtered list, no sideways overflow, no console errors. The rest of
    the fixed cyan is PASS-59-255; themes.md §1 says so.
    Tests: tests/test_pass59_245_focus.py.
  - **Status**: done
  - **Why**: audit 2026-11-04, lanes 12 and 13. The user is partially
    sighted.
  - **Fix**:
    - No global `:focus-visible` rule; several controls show focus only as a
      1px border change, the same as hover; `launch-indicator.css` removes
      it.
    - Focus rings are a fixed cyan, so they ignore the theme.
    - Library card filter links are spans with no tabindex, role or key
      handler (`all-games-controller.js`); both Library and console pages.
    - The play screen has no focus trap; the running-games popover does not
      close on Escape or outside click.
    - Tag colour swatches lack `aria-label` and `aria-pressed`.
    - Trophy images use `alt="P"`, `"G"`, `"S"`, `"B"`.
    - `docs/specs/themes.md` says every component uses the colour tokens;
      many fixed colours remain. Move the visible ones to tokens and correct
      the claim.
    - Check each fix at desktop and 375px.
  - **Source**: audit 2026-11-04.

  ---
  Kind: implement.

- ✅ [PASS-59-246] **The last untranslated screen text, and right-to-left for Hebrew (i18n, M).**
  - **Resolution** (2026-11-05): Done 2026-11-05: 336a1f24 (queue panel escapes system_name),
    20340a30 (Python replies), b29b55f7 (library card and indicator JS),
    and the template commit (setup, tags, list, compare, ROM Tools settings,
    queue panel, game page). Every edited page renders under the
    pseudolocale (tests/test_pass59_246_i18n.py). Dismissed:
    services/formatters.py "Unknown" (module unused outside tests). Queued:
    PASS-59-256 (number and size formats). Right-to-left stays after
    v4.0.0 (user, 2026-11-04).
  - **Status**: done
  - **Why**: audit 2026-11-04, lanes 5, 11, 12 and 13. Related: PASS-52-1
    (JS toasts), PASS-59-179 (maintenance tools), PASS-43-4 (RTL + Arabic).
  - **Fix**:
    - `app.py`: recovery banner, job-route and setup errors, CSRF, 404/500
      envelopes; `formatters.py` "Unknown".
    - `all-games-controller.js` card labels and badge tooltips;
      `launch-indicator.js` fallback name.
    - `base.html` job-queue panel (also escape `system_name`); `setup.html`;
      `tags.html`; `list_detail.html`; `compare_games.html`;
      `rom_tools_settings.html`; two strings in `game_detail.html`.
    - Steam/Xbox "Game has no achievements" and platform-sync job errors.
    - Number and size formats ignore the language.
    - `base.html` sets no `dir="rtl"` though Hebrew ships; decide with
      PASS-43-4 whether RTL lands for v4.0.0.
    - Translate the new strings with `scripts/translate_release.py`.
  - **Source**: audit 2026-11-04.
  - **Decided** (user, 2026-11-04): right-to-left layout waits until after
    v4.0.0 (PASS-43-4). Hebrew ships marked as a preview whose layout is
    not yet right to left.
  - **Progress** (2026-11-05): the job-queue panel now escapes
    `system_name` (336a1f24). Survey of what is still unwrapped, by file:
    `app.py` (recovery banner per job type with progress and count
    placeholders, Resume/Start, job-route and setup `api_error` texts, CSRF,
    404/500 envelopes); `services/formatters.py` "Unknown"; Steam/Xbox
    "Game has no achievements"; `platform_sync.py` job errors;
    `all-games-controller.js` card labels, filter title, badge titles
    (bonus discs is a plural), "(cross-mapped)"; `launch-indicator.js`
    fallback name; `base.html` job-queue panel; `setup.html` (all but the
    MIT licence text); `tags.html`; `list_detail.html`;
    `compare_games.html`; `rom_tools_settings.html` (one line holds a
    link); `game_detail.html` hybrid-scrape title, HLTB "via {term}" note,
    `Screenshot {n}` alt.
    - **Traps**: `app.py` has no module-level `_` (functions import it);
    `platform_sync.py` errors are set in a job thread, so translate where
    the status is returned; new `t()` msgids reach the page through
    `services/js_i18n_strings.py` (`build_js.py`); plurals take `{count}`.

  ---
  Kind: implement.

- ✅ [PASS-59-247] **Scrapers follow the service rules and close what they open (audit-fix, S).**
  - **Resolution** (2026-11-05): Done 2026-11-05 in six commits: e8eeb89b (ssrf is_global and relative
    redirects, odd release years, IGDB int ids, cache key), c48f9497 (ES-DE
    ~ paths, copy size cap, unused bulk_import_esde removed), 4bb6cef3
    (listed region kept, not defaulted), ccaa7345 (decided: Settings check
    buttons do not wait for a turn, recorded in scrapers.md), 78052df8
    (gap-fill under circuit breakers), d0069c90 (ScreenScraper lookup stop
    rules, dropped replies closed), 215b542d (version suggestions keep
    rejected pairs apart). Tests: tests/test_pass59_247_scrapers.py.
  - **Status**: done
  - **Why**: audit 2026-11-04, lanes 1, 3, 4 and 9.
  - **Fix**:
    - Gap-fill calls TGDB, IGDB, RAWG and ScreenScraper outside their
      circuit breakers; only AI uses one (`hybrid_scraper.py`).
    - ScreenScraper `get_game_info` skips the quota and daily-stop rules.
    - ScreenScraper streamed replies are not closed on early exits.
    - The Settings check routes call services without `wait_for_turn`;
      decide whether checks are exempt and record it.
    - `ssrf.py` fails on a relative `Location` redirect; `_ip_is_public`
      should use `is_global`.
    - A region with no listed part becomes `default_region`.
    - `release_dates.year_gap_with_own_region` can raise and roll back the
      whole scrape.
    - ES-DE: `bulk_import_esde` has no caller and its data does not fit
      `apply_esde_metadata`; fix or remove. `~/` paths are not expanded;
      ES-DE media copies have no size cap.
    - Cache keys `"123:None"` vs `"123:"`.
    - IGDB ids go into query text without `int()`.
    - Version-group suggestions can join a rejected pair through a third.
  - **Source**: audit 2026-11-04.

  ---
  Kind: implement.

- ✅ [PASS-59-248] **Sign-in hardening and release-pipeline checks (security, S).**
  - **Resolution** (2026-11-05): Shipped 2026-11-05 in a627863e (sign-in: session stamp, avatar order,
    setup CSRF, non-text 400s, secret-key warning) and 98431808 (release
    test job, pinned tools, exact cosign identity, true Dependabot comment,
    pip cache). All nine findings and the CI tuning note fixed; none
    dismissed or queued.
  - **Status**: done
  - **Why**: audit 2026-11-04, lanes 1, 11 and 14. Threat model: LAN, one
    household (memory deployment-threat-model), so keep fixes small.
  - **Fix**:
    - A password change or admin reset leaves other sessions valid for 7
      days (`docs/specs/auth.md` §7 says otherwise). Add a session epoch.
    - The old avatar is deleted before the new upload is checked.
    - Setup API has no CSRF before setup completes.
    - Non-string inputs give unformatted 500s on auth routes.
    - `release.yml` runs no tests on a tag push; tool installs there and in
      `dependabot-lockfile.yml` are unpinned.
    - `release.yml` advises `--certificate-identity-regexp '.*'`.
    - `dependabot-lockfile.yml` claims the PR turns green on its own; a
      `GITHUB_TOKEN` push starts no run.
    - A secret key that cannot be written signs everyone out each restart,
      with nothing logged.
  - **Source**: audit 2026-11-04.
  - Found 2026-11-05 (CI tuning, ci-gate): `dependabot-lockfile.yml` has
    no dependency cache (local-gate.md § 9). Add `cache: pip` to its
    setup-python step while pinning its tool installs.

  ---
  Kind: implement.

- ✅ [PASS-59-249] **Smaller correctness and speed fixes from the audit (audit-fix, M).**
  - **Done** (2026-11-06, in the open 4.0.0): groups E (imports), G
    (images), H (database, restore), I (maintenance, scanning), J
    (collections, trophies, ROM tools) and K (`apply_esde_metadata`
    removed; obsolete `#~` catalog entries dropped, and
    `--ignore-obsolete` is now the documented update) closed, after A to
    D and F. Every finding's disposition is in
    docs/reviews/close-findings-2026-11-05-pass-59-249.md. Queued:
    PASS-59-262, PASS-59-263 (the audit's open questions), Xbox lows on
    PASS-59-261, DecompressionBomb on PASS-59-250.
  - **Status**: done
  - **Why**: audit 2026-11-04, all lanes; each low on its own. Already
    filed: PASS-59-160 ("Action" filter).
  - **Fix**:
    - Library card ETag ignores progress and launch changes.
    - BIOS rows in header counts, letter bar and `api_filter_games`; similar
      games lists own regional versions.
    - Letter bar and accented first letters disagree.
    - Select all stops at 10,000 silently; bulk edit splits a string id.
    - Bulk edit runs `_note_hand_edits` per game outside the transaction.
    - Analytics manufacturer map misses five ES-DE folders; use
      `SYSTEM_SPECS`.
    - "Recently scraped" misses re-scrapes.
    - Category logs duplicate `rom_tools` and `image_resize` lines.
    - Changelog and JSON reads in `app.py` have no `encoding=`; test on the
      Windows PC. The changelog YAML is parsed on every request.
    - Museum controller images go under `STATIC_PATH`, not `IMAGE_PATH`.
    - `HSA_OVERRIDE_GFX_VERSION=10.3.0` forced for every AMD card.
    - CLZ import: non-Latin titles all match; preview creates systems.
    - Bonus discs can loop; auto-link re-marks an unmarked disc.
    - GIFs are upscaled then discarded; the model download has no hash.
    - Restore removes `-wal`/`-shm` with connections open.
    - Other lows in the audit file, lanes 2, 5, 6, 8 to 11.
  - **Source**: audit 2026-11-04.
  - Found 2026-11-05 (PASS-59-246): `services/formatters.py` is imported
    only by `tests/test_formatters.py`; `app.py` has a comment saying the
    helpers moved there. Remove the module and its test, or wire it in.
  - Found 2026-11-05: the `.po` catalogs keep obsolete `#~` entries that
    repeat live msgids, so GNU `msgfmt --statistics` reports "duplicate
    message definition" (Babel's compile ignores them). Drop the obsolete
    entries (`pybabel update --ignore-obsolete`, or delete the `#~` blocks).
  - Found 2026-11-05 (PASS-59-247 removed the unused `bulk_import_esde`):
    `scrape_esde.apply_esde_metadata` now has no caller outside tests, yet
    CLAUDE.md and docs/specs/scrapers.md name it the canonical COALESCE
    pattern. Point both at `hybrid_scraper._save_game_row` and remove it,
    with its tests moved to `_save_game_row`.
  - **Progress** (2026-11-05): Closing by subject; the ledger is
    docs/reviews/close-findings-2026-11-05-pass-59-249.md, one row per
    finding with its disposition. Done: A (lists, Select all, bulk edit,
    HLTB, error pages), B (app core), C (logging), D (museum pictures, GPU
    override), F (bonus disc loops). Queued: PASS-59-262. Dismissed with
    reasons: formatters.py "unused", the letter bar, Select all's preferred
    versions, per-record settings load. Left: E (imports), G (images), H
    (database, restore), I (maintenance and scanning), J (collections,
    trophies), K (apply_esde_metadata, obsolete .po entries), and the
    audit's open questions listed in the ledger.

  ---
  Kind: implement.

- ✅ [PASS-59-250] **Docs and comments that say what the code does not (doc-fix, S).**
  - **Resolution** (2026-11-06): 2026-11-06: done. Specs auth, jobs, scrapers, image-pipeline,
    api-contracts, updater §6 and decision record 0003 now match the code;
    stale comments fixed; help contents link added in every locale.
    Image.open audit: only the Screenshot Review scan lacked the
    DecompressionBombError catch — fixed with a test. Code findings left
    over filed as PASS-59-264.
  - **Status**: done
  - **Why**: audit 2026-11-04, all lanes.
  - **Fix**:
    - `auth.md`: §7 session revocation (fixed by PASS-59-248 or reworded),
      §9 bucket clear and force-change, §13.1 bare POST routes, §6 token
      store also holds RetroAchievements.
    - `jobs.md`: lock directory, progress cadence, `current`/`total`.
    - `scrapers.md`: `ai_claude_api_key`; fill-only exceptions match
      CLAUDE.md; `apply_esde_metadata` named as canonical though unused.
    - `api-contracts.md` §3.2 vs museum, achievements, trophies routes that
      answer failures with HTTP 200, and exception text in messages.
    - `image-pipeline.md` §12.1, §15 rule 3.
    - Updater spec §6 lacks `/api/updates/dismiss`.
    - Code comments: CSP "report-only", migration 016 foreign keys, 012 log
      line, `game-launch.js` onclick, `game_utils` examples,
      `security.py` realpath, museum admin-only, `platform_tokens`.
    - `pyproject.toml` pip-compile; `release.yml` `/mnt/Storage`;
      `ci_local.sh` failure text suggests `--no-verify`.
    - `help.html` contents list lacks `#emulators-play`.
  - **Source**: audit 2026-11-04.
  - 2026-11-06, from PASS-59-249: done there, so skip here: scrapers.md
    no longer names `apply_esde_metadata` (removed); `image-pipeline.md`
    §12.1's worklist and disk precheck were rewritten (re-read §12.1 for
    anything else the audit meant). Added here: the audit's open question
    that `Image.DecompressionBombError` is not caught in code everywhere
    the spec says it is; check each `Image.open` site, not only the doc.

  ---
  Kind: implement.

- ✅ [PASS-59-251] **Finish the audit where it only searched, and update its partition (audit, M).**
  - **Resolution** (2026-11-10): Triage done. All 610 findings (code 32 High, 111 Medium;
    tests 16 High, 62 Medium; plus Lows and open questions) are queued:
    new passes PASS-59-274 to PASS-59-293, by subject, and notes added to
    PASS-59-221 (two slow tests), PASS-59-255 (fixed cyan), PASS-59-256
    (number formats) and PASS-59-239 (player-profile isolation, done in
    PASS-59-289). None was fixed or dismissed in the triage; each pass
    says to confirm its findings against current source first. The ledger
    (one row per finding, with the pass it went to) stays off the public
    repo, beside the reports.
  - **Status**: done
  - **Why**: audit 2026-11-04. Lanes 12, 13 and 14 searched patterns more
    than they read; lane 15 skipped `services/emulator_seeder.py`; lane 9
    skipped the `SYSTEM_DEFAULT_CONTROLLER` table; lane 4 skipped lookup
    tables.
  - **Do**:
    - Run cold lanes over the unread JavaScript files, the templates and
      CSS, `tests/`, `install*.py`, `.semgrep.yml`, `.gitleaks.toml` and
      `services/emulator_seeder.py`, split small enough to read in full.
    - Update `roadmap.md` § Periodic Independent Review: drop the four
      missing paths, add the launch/emulators/cheats/updater lane, and
      split the oversized JS and template lanes.
    - Triage the new findings into this audit's passes.
  - **Source**: audit 2026-11-04.
  - **Progress** (2026-11-09): 2026-11-09: lanes ran. review-code (20 lanes, JS, templates, CSS,
    installers, plus the Python files the 2026-11-04 sweep never opened or
    read in part) found 32 High, 111 Medium and about 258 Low/Info.
    review-tests (17 lanes over tests/) found 16 High, 62 Medium and 54
    Low. Reports are kept off the public repo, under
    /mnt/Emulators/.claude/Scratchpad/RetroDB/reviews/RetroDB/review-{code,tests}-2026-11-09/.
    The partition in § Periodic Independent Review is rewritten. Still
    owed: triage the findings into passes (close-findings).
  - **Progress** (2026-11-10): User decisions, 2026-11-10, for the triage: (1) raise --text-muted in
    the six failing themes and drop the "documented acceptable" note in
    docs/theme_contrast.md; (2) design standards §11 also promises
    keyboard use (WCAG 2.1.1) and named controls (4.1.2); (3) brand
    colours (Steam, Xbox, PSN, rating boards, system badges) become named
    tokens with a written exemption from "no hard-coded colours". Also
    decided in the session: the player-profile test gap joins the shipped
    PASS-59-239 isolation work as a tightening; the CSRF-masked auth tests
    get one pass with a shared fixture.

  ---
  Kind: implement.

- ✅ [PASS-59-253] **Each member can save their own Steam key and Steam ID in Profile (feature, S).**
  - **Resolution** (2026-11-06): Done 2026-11-06. Profile has Steam key and Steam ID boxes; the ID must
    be the number, since the sync job does not look up profile names.
    Import errors now point to My Profile. The English help step changed;
    the translated help pages still say "in Settings".
  - **Status**: done
  - **Why**: PASS-59-241 stopped a member with no Steam key getting the
    admin's library. `user_settings` has `steam_api_key` and `steam_id`
    columns, but nothing writes them: Profile offers RA and PSN only. So a
    non-admin cannot sync Steam at all now.
  - **Fix**: add both to `routes/auth.py` `allowed_fields` and to the
    Profile page; the key masked like the others.
  - **Decided** (user, 2026-11-06): yes, add both boxes before v4.0.0.

  ---
  Kind: implement.

- ✅ [PASS-59-257] **A scrape credits only what it wrote, and the edit form credits only what was typed (review-fix, M).**
  - **Resolution** (2026-11-06): Done 2026-11-06 (7d454648). The reviewer's unconfirmed point held for
    AI Fill: it now re-reads the row before writing. The scrape's own
    read-then-write runs on one cursor milliseconds apart; left as is.
  - **Status**: done
  - **Why**: cold read of 97f77776 (PASS-59-242), 2026-11-05. The save
    check's high finding (own media clears) was fixed in ecd19a0a.
  - **Fix**:
    - A field the save check drops still gets a scrape_history entry
      (`_build_scrape_history_json` uses `filled_fields`), so the
      scraper overtakes a hand edit's `(manual)`. Credit only what was
      written.
    - The edit form sends `players` as `{{ game.players or 1 }}`
      (`_modals/edit_modal.html`), and `players` is in
      `HAND_EDITED_FIELDS`, so any save marks an empty Players as a
      typed 1. Ratings the form cross-maps get `(manual)` the same way.
      Credit only fields the person changed.
    - AI Fill's `other_platforms == 'exclusive'` branch
      (`services/ai_fill.py`) runs before the hand-edited check, so a
      hand-set Exclusive is replaced. Check hand edits first.
    - Reviewer's reading, not confirmed: `_what_to_write`'s SELECT and
      `_save_game_row`'s UPDATE are not one transaction; AI Fill builds
      from the row read before the AI call and writes plain `col = ?`.
  - **Source**: session_message 1394 from oneup.

  ---
  Kind: implement.

- ✅ [PASS-59-258] **Screen readers and keyboards: the running-games popover and the library cards (accessibility, S).**
  - **Resolution** (2026-11-06): Done 2026-11-06 (079c6dca); walked in headless Chrome. Not checked:
    Shift+Enter on a filter button.
  - **Status**: done
  - **Why**: cold a11y read of 557461fa (PASS-59-245), 2026-11-05. Its
    high finding (hidden indicator a Tab stop) was fixed in 632da447.
  - **Fix**:
    - `aria-live="polite"` on the indicator button reads a bare "1" on
      each 5 s refresh. Drop it; write "1 game running" into a hidden
      `role="status"` span only when the count changes.
    - `aria-haspopup="true"` announces a menu; the popover is a plain
      div. Use `"dialog"` (or none) plus `aria-controls`, give the
      popover `role="dialog"` and a name, and move focus into it on open.
    - Kill closes the popover and drops focus to the page top; return
      focus to the indicator (or the next control if it hides).
    - Kill and Next disk buttons do not name the game; with two games
      a reader hears "Kill" twice.
    - A library card (`all-games-controller.js`, `.game-card-new`) opens
      only on click: no keyboard way to a game's details. Put a button
      or link in the title.
    - The filter buttons on a card are named by value only ("Capcom");
      name them "Filter by Developer: Capcom" in full.
    - Not checked: whether Shift+Enter on a filter button excludes.
  - **Source**: session_message 1403 from localwebservermanager.

  ---
  Kind: implement.

- ✅ [PASS-59-259] **Bulk scrape hand-off: no counts from the old worker, and the token read under the lock (review-fix, S).**
  - **Resolution** (2026-11-06): Done 2026-11-06 (132dc2c6).
  - **Status**: done
  - **Why**: cold read of 63151f2c (PASS-59-243), 2026-11-05. Its
    reproduced finding (a second swap lost a job) was fixed in aa4e2c8b.
  - **Fix**:
    - After the swap's 60 s join gives up, the old worker's game in
      flight still adds to the new job's success, skipped or failed
      count and its recent list; only loop top and exit check
      `_replaced()`. Check it before those writes too. The demote
      warning still says "state mixing possible".
    - `_run_scrape` reads `self._run_token` inside the new thread, and
      `self._thread` is assigned outside the lock in `start()`,
      `resume_from_params`, `_start_next_queued` and the swap. Read the
      token and job fields under the lock and pass them to the thread.
    - `routes/collections.py` replies success to a refused second
      wishlist "scrape all" click (the job returns None).
  - **Source**: session_message 1382 from album-builder (F2, F3, and the
    eeb37be7 cosmetic note). Not done: migration 012's own commit lets a
    second process re-run it; dismissed, 012 is idempotent.

  ---
  Kind: implement.

- ✅ [PASS-59-260] **PSN sync can correct a wrong automatic game link (review-fix, S).**
  - **Resolution** (2026-11-06): Done 2026-11-06: psn_games.link_set_by_hand (migration 041). Old links
    are checked again on the next sync (user, 2026-11-06). A read of the
    live library found 238 of 691 links the matcher no longer confirms, 94
    of them to a PS1 game named "D". Tag id reuse after 039: dismissed; a
    tag id is kept only in game_tags, which cascades.
  - **Status**: done
  - **Why**: cold read of 597a2edb (PASS-59-241), 2026-11-05. Its high
    finding (migration 039 stopping the app) was fixed in da22c8d7.
  - **Fix**:
    - `routes/trophies.py` keeps the stored `psn_games.linked_game_id`
      over a new match. Automatic and hand-set links are stored alike,
      so every wrong link the old substring match made ("Doom" to
      "Doom Eternal") is now frozen. Mark how a link was made, and let
      sync replace only an automatic one.
    - Unverified: migration 039's table rebuild resets the tags id
      counter, so a deleted tag's id can be reused. Matters only if a
      tag id is kept elsewhere (saved filters, URLs); check, then fix
      or dismiss.
  - **Source**: session_message 1388 from contact-list.

  ---
  Kind: implement.

- ✅ [PASS-59-264] **Failure replies at HTTP 200, and launch errors that show raw system text (audit-fix, S).**
  - **Resolution** (2026-11-09): 2026-11-09 part 2 done (26430cf0, 6c1148dc, 0d122bcf): every
    LaunchResolutionError message translated (resolver, player.py,
    CoreMissing), names and paths kept; spawn/kill failure logs the OS
    text and replies with a translated sentence naming the program;
    unknown launch token = translated 404; RA sign-in reason wrapped in a
    translated sentence; api-contracts.md §13 records the exception. Tests
    in tests/test_pass59_264_error_status.py.
  - **Status**: done
  - **Found by**: PASS-59-250, checking api-contracts.md §3.2 and
    decision record 0003 against the routes.
  - **HTTP 200 failures** (§3.2 now lists them): `routes/museum.py`
    `fetch_controller_image`, `upload_controller_image`,
    `remove_controller_bg`; `achievements.api_achievements_sync_cancel`
    on another user's job (should be 403); job start/pause/resume/cancel
    routes that `return jsonify(result)`. Check each browser caller
    before converting (record 0003). `/api/psn/status` stays 200.
  - **Raw text to the client**: `routes/launch.py::_launch_game` sends
    `str(LauncherError)`, which `services/launcher/local.py` builds from
    the OSError and the emulator path; `LaunchResolutionError` messages
    are English and carry config values; `api_ra_sign_in` passes
    RetroAchievements' own error text through untranslated.
  - **Dead line**: `routes/auth.py::api_login` clears
    `{ip}:login:{user_id}` on success, which no failure ever writes
    (auth.md §9). Remove it or count failures per user too.
  - **Progress** (2026-11-06): 2026-11-06 part 1 done: museum image routes answer
    400/404/409/422/500; job start/pause/cancel routes go through
    api_helpers.job_reply (refusal = 409); RA sync-cancel of another
    user's job = 403; six JS callers fixed (bulk-scrape.js start, main.js
    RA refresh, museum.js, toast-controller performCancel/cancelQueued,
    achievements.js); dead login-bucket clear removed (auth.md §9). Tests
    tests/test_pass59_264_error_status.py. LEFT: launch errors. User
    decided 2026-11-06: translate every LaunchResolutionError message and
    keep names/paths; a spawn or kill failure logs the OS text and shows a
    short translated message; RA sign-in wraps RA's reason in a translated
    sentence. WIP for services/launch_resolver.py saved at
    /mnt/Games/DevTools/cache/retrodb-p264-launch-wip.patch (git apply).
    Still to do: services/player.py raises, routes/launch.py
    spawn/kill/status, services/ra_sign_in.py,
    test_launch_resolver/test_launcher_local wording, catalog regen and
    translation of the new msgids.

  ---
  Kind: implement.

- ✅ [PASS-59-265] **Reset to defaults keeps setup done and the ROM path, so the sign-in-free setup pages stay shut (security, S).**
  - **Resolution** (2026-11-06): Done 2026-11-06: reset_to_defaults keeps setup_completed and rom_path
    under the settings write lock; the reply no longer claims a restart.
    Locked by tests/test_settings_reset.py. No page calls this route; an
    admin's direct request could.
  - **Status**: done
  - **Why**: `settings_manager.reset_to_defaults` saves `DEFAULT_SETTINGS`
    (`setup_completed` False, `rom_path` empty). With `config.ROM_PATH`
    empty, as shipped, `/api/setup` and `/api/setup/browse-folders` answer
    without a sign-in until an admin redoes setup. Checked 2026-11-06.
  - **Fix**: keep `setup_completed` and `rom_path` through a reset; the
    reply's `restart_required` is also wrong (the redirect is at once).

  ---
  Kind: implement.

- ✅ [PASS-59-266] **One answer to which kind a system is, for the ROM naming check (fix, S).**
  - **Resolution** (2026-11-09): Shipped 2026-11-09: SYSTEM_TYPE_MAP moved to services/game_utils.py as
    the one table; get_system_type() reads systems.system_type first.
    Test: tests/test_pass59_266_system_type.py.
  - **Status**: done
  - **Why**: `game_utils.get_system_type` and `routes/systems.py`
    `SYSTEM_TYPE_MAP` disagree on many folders (3ds, vita, thomson, mac,
    zxnext, adam, virtualboy...). The naming report uses the first, so a
    computer such as `mac` is checked for a Region tag, and a type set on
    the Systems page is ignored.
  - **Fix**: one source, preferably `systems.type`.

  ---
  Kind: implement.

- ✅ [PASS-59-267] **The log viewer hides secrets in old log files too (security, S).**
  - **Resolution** (2026-11-06): Done 2026-11-06: log_manager.get_log_content and get_full_log_content
    run log_redactor.redact() on what they return; the download route
    sends that redacted text instead of the file. Locked by
    tests/test_pass59_267_log_redaction.py.
  - **Status**: done
  - **Why**: `routes/scrape_logs.py` content, view and download send the
    file as written; redaction happens only at write time, so a log from
    before a pattern was added (RA `y`/`z`, ScreenScraper `sspassword`)
    shows it in clear. Needs `system_functions`.
  - **Fix**: run `log_redactor.redact()` on what those routes send.

  ---
  Kind: implement.

- ✅ [PASS-59-268] **A RetroAchievements job asked for while another runs waits in a real server queue (ux, M).**
  - **Resolution** (2026-11-09): Shipped 2026-11-09 as a real server queue (user's choice, 2026-11-09):
    services/jobs/ra_queue.py, /api/ra-queue, ra_queue in both status
    replies; the localStorage queue is gone. Test:
    tests/test_pass59_268_ra_queue.py. Also fixed: the console page's
    Refresh RA button sent no system id.
  - **Status**: done
  - **Why**: RA sync and refresh routes reply `queued=True` and start
    nothing; the queue lives in this browser's localStorage and runs only
    while a page here polls. Other devices and users never see it.
  - **Fix**: queue on the server as bulk scrape does, or reword the
    reply and toast to say busy, retry.

  ---
  Kind: implement.

- ✅ [PASS-59-269] **Load the AI upscaler only while an upscale runs (perf, S).**
  - **Resolution** (2026-11-09): 2026-11-09 (48e75a67): services/upscale_worker.py runs Real-ESRGAN in
    `app.py --upscale-worker`, started on first upscale, exits after 120 s
    idle; crash → CPU-only helper → off until restart. Idle :5001 scratch
    server 1.39 GB RSS (onnxruntime + 9 ROCm libs mapped) before, 87–90 MB
    with none after; an upscale through the queue still worked on GPU.
    Helper log: logs/upscale_worker.log.
  - **Status**: done
  The live server held about 730 MB with onnxruntime and the ROCm
  (hip*) libraries mapped while idle (measured 2026-11-09). Import
  them only inside the upscale job, ideally in a child process that
  exits when the job ends. Check: RSS of an idle server before and
  after; an upscale still works.

  ---
  Kind: implement.

- ✅ [PASS-59-271] **4.0.0 is the last web version: say so everywhere, and its updater points to the desktop app (feature, M).**
  - **Decisions** (user, 2026-11-09): the web version stays available
    to download after 4.0.0; future versions are desktop and Android
    only (PASS-59-270). Said in the 4.0.0 changelog, the README, Help
    and Settings > Updates, and on the website. Until the desktop app
    does everything, 4.0.x gets security and data-loss fixes only.
  - **Updater**: 4.0.0 reads GitHub's release list. A 4.0.x release is a
    web update and installs as before; 4.1.0 and up is the desktop app:
    a message and a download link, never an install. The desktop app
    ships in pieces as 4.x.0, then 5.0.0 (user, 2026-11-09); web fixes
    stay 4.0.x.
  - **Shipped** (2026-11-09): updater reads the release list
    (services/updater.py `_newest_by_line`, `WEB_LAST_LINE`); Settings >
    Updates, dashboard banner, Help, README and the 4.0.0 notes say it, in
    every language. Website asked to say it at the 4.0.0 release.
  - **Status**: done.

  ---
  **Changed** (user, 2026-11-21): the web version keeps getting bug
  fixes and, now and then, a new feature, all as 4.0.x. The desktop app
  ships once, as 5.0.0, when finished. The README, Help, Settings >
  System and the 4.0.0 changelog now say so.
  Kind: implement.

- ✅ [PASS-59-273] **Museum background removal runs in a helper that closes when idle, like the upscaler (perf, M).**
  - **Asked** (user, 2026-11-09): load heavy items into memory only when
    needed, and clear them out when not in use.
  - **Measured** (2026-11-09, standalone script, CPU path): rembg's
    `birefnet-general` model (973 MB file) takes a process from 237 MB to
    2.1 GB when loaded and to about 9 GB during one 512 px removal;
    dropping the session leaves 900 MB. `routes/museum.py` keeps it in the
    server for good (`_rembg_session`). The GPU path failed on this machine
    with MIOPEN error 7, so the code's CPU fallback is the one that runs.
  - **Do**: run it in its own helper process, on `services/upscale_worker.py`'s
    machinery (start on first use, exit after `IDLE_SECONDS`), never in the
    same process as the upscaler.
  - **Checked, fine**: idle server 89 MB, 172 MB after every main page;
    the upscaler already runs in a helper (PASS-59-269); the other in-memory
    caches are capped.
  - **Resolution** (2026-11-09): **Resolution** (2026-11-09): built in the open 4.0.0 (commit
    4d01977a). `services/rembg_worker.py` runs rembg in `app.py
    --rembg-worker` on the upscale helper's machinery; `routes/museum.py`
    never imports rembg. Real-model run: calling process 37 MB, helper
    peak 2.5 GB (GPU worked in the helper), helper exited after 121 s
    idle. Tests: `tests/test_rembg_worker.py`. Not walked: the Museum page
    in a browser.
  - **Status**: done.

  ---
  Kind: implement.

- ✅ [PASS-59-274] **Keyboard: confirm dialogs, focus traps, and controls only a mouse can use (accessibility, M).**
  - **Status**: todo
  - **Source**: PASS-59-251 review 2026-11-09.
  - **Do first**: write the promise into `docs/RETRODB_DESIGN_STANDARDS.md` §11: every control works from the keyboard (WCAG 2.1.1) and has a name and role (4.1.2). User decision 2026-11-10.
  - **Then**: fix the findings, and walk each named page with the keyboard alone.
  - **Follows**: PASS-59-245 and PASS-59-258 (shipped).
  - **Before fixing**: confirm each claim, and its fix, against current source. Full text: off-repo `triage-2026-11-10/ledger.json` beside the review reports.
  - **Findings**:
  - H `static/css/components/forms.css:134-138,175-177`: Toggle switches show no visible focus: the ring lands on a hidden zero-size input and the slider only…
  - H `static/css/pages/game-list.css:1366-1369`: Game-card open button's focus ring is drawn outside and clipped by the overflow-hidden title, so library…
  - H `static/js/log-viewer.js:449`: Log session headers are unfocusable divs and bodies are hidden, so keyboard users cannot open any…
  - H `templates/achievements_system.html:218-219…`: Game cards are unfocusable divs, so keyboard users cannot open any game's achievements on three pages.
  - H `templates/base.html:488-492`: A document-wide Enter handler confirms the modal even when focus is on × or Cancel, so keyboard users…
  - H `templates/compare_games.html:607`: Compare search results are plain divs that cannot take focus, so the compare page is unusable from the…
  - H `templates/game_detail.html:3185-3187,5370`: Scrape-source checkbox is display:none, so keyboard users cannot select secondary scrape sources at all.
  - H `templates/game_imports.html:194-199`: CLZ file input is display:none behind a label, so the tab's only action cannot be reached by keyboard.
  - H `templates/login.html:212`: Login profile picker items are divs with no tabindex/role/key handler, so a keyboard-only user cannot…
  - H `templates/tags.html:149-155,413`: Tag Edit/Delete buttons are invisible (opacity 0) unless hovered, focus ring included; the tag card…
  - M `static/js/bulk-scrape.js:407-411,392,365`: Reopening the bulk-scrape modal from a toast activates no focus trap; closing it then pops whatever trap…
  - M `static/js/main.js:1450,1712-1715`: Pressing ? with the shortcuts dialog open stacks a second focus trap; after Escape, Tab is dead…
  - M `templates/base.html:512-515`: The confirm callback runs before the modal hides, so a follow-up showModal/alert is hidden at once and…
  - M `templates/psn_trophies.html:1689`: On network error the bulk modal hides without deactivating its focus trap, so every Tab press is blocked…

  ---
  Shipped 2026-11-10 (commits 2e468d39, dc840b13, cec59029, 466f7710; in
  the open 4.0.0 entry). Confirmed against source first: 12 of 14 held;
  H1 partly (a faint ring existed, but on a zero-size input); H2 already
  fixed in 079c6dca. §11 "Keyboard" written. Dialog fixes proven
  red/green in headless Chrome. Mouse-only controls converted on every
  page with the pattern, including sites the review missed. Left:
  dashboard row (title link exists), museum.html grid zoom (inside the
  card link), archive scanner path cell (View button). New aria-label
  strings are untranslated in the catalogs. Not run in a browser: M1
  (needs a live bulk scrape), M4 (needs PSN sign-in).
  Kind: implement.

- ✅ [PASS-59-276] **Escape every value put into page HTML, and close the data-on-* gadget (security, M).**
  - **Status**: todo
  - **Source**: PASS-59-251 review 2026-11-09.
  - **Do**: run each named value through the shared escape helper; limit `data-on-*` in `static/js/main.js` to an allowlist of handlers.
  - **Threat model**: LAN, one household (docs/decisions). Scraped data and file names are still outside input.
  - **Before fixing**: confirm each claim, and its fix, against current source. Full text: off-repo `triage-2026-11-10/ledger.json` beside the review reports.
  - **Findings**:
  - H `templates/game_detail.html:4112,4303,4383,4635,4719,4803,4931`: Seven edit-modal tag renderers put scraped DB values into innerHTML unescaped; injected data-on-* can…
  - H `templates/multi_disc_organizer.html:323,329,330`: File names and system go into innerHTML unescaped, so a crafted ROM name injects attributes that call…
  - M `static/js/main.js:288-303`: data-on-* calls any function reachable from window with JSON args, so any HTML injection can fire…
  - M `static/js/toast-controller.js:1546`: return_url check passes /\evil.example and /<TAB>/evil.example, so one user's toast can send others to…
  - M `templates/game_detail.html:5561`: Filter-modal boxart URL is neither encoded nor escaped; a quote breaks out of src and opens the…
  - M `templates/game_detail.html:5751,5755,5759,5672,5741`: HLTB values from howlongtobeat.com go into innerHTML unescaped.
  - M `templates/reports.html:788,961,1079`: item.system (disk folder name) goes into innerHTML unescaped in the system select and badges.
  - M `templates/rom_tools_settings.html:461,500`: Saved unwanted-pattern and excluded-path strings go into innerHTML unescaped, unlike the archive…
  - M `templates/settings.html:2554-2557,2482,2492,2530,2564,2604,2694,2620`: checkRateLimits puts ScreenScraper response fields and error text into innerHTML unescaped.
  - M `templates/settings.html:2888`: Admin-entered dropdown-option values go into innerHTML unescaped.
  - M `templates/settings.html:4343-4346,4339,3755,3582`: Logo-reference table, system select text and manufacturer options interpolate DB/disk names into HTML…
  - M `templates/systems.html:719,728,752,770`: System type, spec values and folder name go into innerHTML unescaped, unlike line 816 in the same file.
  - Low: static/js/global-search.js:96; templates/base.html:367-370; templates/game_detail.html:5140; static/js/all-games-controller.js:594,607,666,679…; static/js/museum.js:311; templates/wishlist.html:615,640-642; templates/settings.html:2056; templates/settings.html:2036,3715,3763,3822,3898,4132,4868-4…; templates/archive_scanner.html:1279-1281; templates/psn_trophies.html:1230; templates/psn_trophies.html:1378; templates/reports.html:963,1084,1156,1160
  - Open questions (answer first): static/js/game-list.js:41; templates/settings.html:2888

  ---
  Shipped 2026-11-10 (12d102cf, 186f8686, 41db8f0e, f440c94e, baa19aba,
  f166faf6). data-on-* runs only names the app writes
  (services/action_names.py via base.html); every listed sink escaped or
  encoded; return-URL guard parses every value. Open questions answered:
  dropdown editor is admin-only to write; fanart names are app-made.
  Kind: implement.

- ✅ [PASS-59-277] **Job progress: stuck pollers, repeated "completed" toasts, and failures nobody is told about (review-fix, M).**
  - **Status**: todo
  - **Source**: PASS-59-251 review 2026-11-09.
  - **Needs a decision**: the Queue Manager in `templates/base.html` has no way to open it (H, `jobs.md` §9). Wire it to the queued toast, or delete it and correct §9. Ask the user.
  - **Follows**: PASS-59-243 (shipped).
  - **Before fixing**: confirm each claim, and its fix, against current source. Full text: off-repo `triage-2026-11-10/ledger.json` beside the review reports.
  - **Findings**:
  - H `static/js/rom-tools.js:163-171; templates/chd_verify.html:324…`: cancel() stops the poller before onCancel runs, so CHD pages stay with Start disabled; cancel errors…
  - H `static/js/rom-tools.js:94-109`: TaskPoller stops only on completed/error/cancelled; workers set 'failed', so a crashed CHD job polls…
  - H `static/js/toast-controller.js:225-230,790-801`: Completion keys age by job start time, so an hour after a job starts every page load deletes the key and…
  - H `templates/base.html:796`: openQueueManager has no caller, so the Queue Manager (promote/demote/swap) promised in jobs.md §9 cannot…
  - M `static/js/apply-progress.js:131-138`: One failed poll closes the gauge with 'Could not apply metadata' while the apply succeeds; no deadline…
  - M `static/js/bulk-scrape.js:319-321,347-349`: Pause and Cancel failures on a running bulk scrape are only logged; the user gets no sign it was refused.
  - M `static/js/rom-tools.js:110-116`: One failed poll stops polling for good and reports an error while the server task keeps running; scanner…
  - M `static/js/rom-tools.js:79-86; templates/archive_scanner.html:1215`: 'Task not found' branch can never run (API.get throws on 404, message is translated), so the…
  - M `static/js/toast-controller.js:1266-1270`: The completion key is shared across tabs, so other tabs return early and their toast stays on 'Complete'…
  - M `static/js/toast-controller.js:1323,1361`: Bulk queued toasts lack a .queue-position span, so after a reorder they show a stale 'Queued (#N)' and…
  - M `static/js/toast-controller.js:1469-1471,1411-1413,1503-1505…`: Failed cancel/pause/cancel-queued requests are only logged; the toast stays and the user is told nothing.
  - M `templates/achievements_system.html:345-543…`: achievements.js is never loaded; it got the i18n/format/refusal fixes while the live page copy of sync…
  - M `templates/achievements_system.html:404-408,620`: After a sync starts the button stays disabled showing 'Syncing...' until reload; nothing resets it on…
  - M `templates/dashboard.html:1168-1177,1213-1222`: dismissJob is silent on failure and dismissAll removes the banner without waiting, so jobs reappear…
  - M `templates/dashboard.html:1189-1209`: Resume All reports success even when all fail, animates out failed items, and leaves the banner stuck…
  - M `templates/psn_trophies.html:1574,1587-1608`: After a server restart status returns phase 'idle', which is unhandled, so the sync modal polls forever…
  - M `templates/screenshot_dedup.html:439`: Cancel fetch is not awaited or checked; an editor gets a silent 403 while the log says 'Cancelling…
  - Low: static/js/toast-controller.js:856-858; templates/base.html:834; static/js/toast-controller.js:225; static/js/bulk-edit.js:283…; static/js/mame-names.js:42-44; static/js/museum.js:150-152; static/js/museum.js:130; templates/steam_achievements.html:188-202…; templates/achievements_system.html:624; templates/dashboard.html:1352
  - Open questions (answer first): static/js/main.js:1196; routes/trophies.py:1064; templates/psn_trophies.html

  ---
  Shipped 2026-11-10 (59c92a02). User chose to connect the Queue
  Manager: queued scrape toasts get a Reorder button (jobs.md §9
  updated). Pollers handle failed/404/idle, completion keys age by write
  time, failures shown. Q answered: the client owns the PSN idle case.
  Kind: implement.

- ✅ [PASS-59-283] **Game, Library, Collections and Museum pages: bugs found by the review (audit-fix, M).**
  - **Status**: todo
  - **Source**: PASS-59-251 review 2026-11-09.
  - **Before fixing**: confirm each claim, and its fix, against current source. Full text: off-repo `triage-2026-11-10/ledger.json` beside the review reports.
  - **Findings**:
  - H `templates/game_detail.html:5722-5727`: The game page's HLTB save omits hltb_id and players, so every save NULLs them and the HLTB link and…
  - M `static/js/ai-fill-bulk.js:56,135`: Stale-response guard checks only the system, so an old count can appear in the paid 'Fill {count} games…
  - M `static/js/all-games-controller.js:1187`: Filter tags show the system's numeric id on /games, and raw untranslated system_type/source/rating…
  - M `static/js/game-box-faces.js:21-29,47,77`: fetch has no try, so a network/server failure on upload or remove ends in an unhandled rejection with no…
  - M `static/js/game-modals.js:919,1253`: Quick-edit stores HLTB confidence on a 0-100 scale then multiplies by 100 again, so every saved match…
  - M `static/js/museum.js:231-245,309-312`: A failed Search/Upload on an imaged controller card adds a placeholder beside the existing image; Search…
  - M `static/js/museum.js:345-350`: The background-removal confirm's Cancel and Escape both upload the file, so the user cannot abort the…
  - M `templates/list_detail.html:99-100`: data-key='Enter' applies to every event on the input, so debounceGameSearch on input never runs…
  - M `templates/lists.html:310-321; templates/tags.html:386-397…`: If the lists/tags/wishlist load fails, the page is blank with no message (error only logged, no !success…
  - M `templates/lists.html:419-461; templates/tags.html:483-521…`: Only wishlist disables Save during the request; in Lists a double click creates two lists.
  - Low: static/js/game-modals.js:1166; static/js/box-viewer.js:316,323; static/js/game-emulator-settings.js:107…; templates/filter_modal.html…; templates/game_detail.html:5322; templates/game_detail.html:5787-5789,5801; templates/game_detail.html:5779,5712; templates/game_detail.html:5969; templates/game_detail.html:6034-6035; templates/game_detail.html:4052; templates/game_detail.html:5436,5440,5458,5555; static/js/all-games-controller.js:1308-1309…; static/js/all-games-controller.js:822,1053; templates/compare_games.html:581,596; templates/list_detail.html:487-491,75; static/js/museum.js:296-297,302-303; templates/list_detail.html:384
  - Open questions (answer first): static/js/manual-reader.js:45; static/js/game-modals.js:1089; routes/collections.py:169,418,631

  ---
  Shipped 2026-11-10 (c23c2ff6). HLTB save keeps hltb_id and players;
  data-key applies to key events only. Qs: sort title follows the server
  rule (pronoun I kept); collections stay login_required (owner-scoped);
  duplicate filterModal ids never share a page; manual-reader CSP not
  re-tested.
  Kind: implement.

- ✅ [PASS-59-284] **Settings, sign-in and dashboard: bugs found by the review (audit-fix, M).**
  - **Status**: todo
  - **Source**: PASS-59-251 review 2026-11-09.
  - **Before fixing**: confirm each claim, and its fix, against current source. Full text: off-repo `triage-2026-11-10/ledger.json` beside the review reports.
  - **Findings**:
  - H `static/js/emulators-settings.js:307,372; routes/launch_settings.py:135`: Emulator folders are joined/split on ':', so every Windows path is refused and the feature is unusable…
  - H `templates/_settings_tabs/account.html:257`: Change Password block is admin-only, so editors, players and viewers can never change their own password.
  - H `templates/_settings_tabs/data.html:160-161`: Toggle label's for= points at the select-all checkbox, so clicking it selects all rows and the filter…
  - H `templates/dashboard.html:1279; routes/scraper.py:297-298`: Scraper check endpoint is admin-only, so editors and viewers see a false 'N configured APIs are offline'…
  - M `static/js/emulators-settings.js:234`: Save failure uses browser alert(), which the design standards forbid; a nearby comment wrongly says no…
  - M `static/js/settings-page.js:265; templates/settings.html:2102-2162`: showConfirm is overridden by a page-local copy with English buttons, lost line breaks, dropped onCancel…
  - M `static/js/theme.js:224-227,141`: If the theme save POST fails, only the console hears; the server copy wins on next load, so the old…
  - M `templates/_settings_tabs/account.html:110,196,241…`: Stored API keys and tokens are rendered as value= attributes (mostly type=text), exposing them in page…
  - M `templates/_settings_tabs/account.html:315,423…`: UI copy and login comment say only admins need a password, contradicting auth.md (every role has one).
  - Low: static/js/global-search.js:16; static/js/global-search.js:144-147; static/js/updates.js:191; static/js/launch-indicator.js:63-66,53; templates/settings.html:2308-2315; templates/settings.html:1192,1214,1319-1342,5242,5266,5147; templates/settings.html:1044,1095,1105; templates/settings.html:2060-2063; templates/settings.html:1021,3130-3165,1018,4379-4410; templates/setup.html:570,498; templates/setup.html:520; templates/login.html:307…; static/js/emulators-settings.js:431-437; templates/_settings_tabs/data.html:54; templates/settings_emulators.html:136-138,161-164; templates/_settings_tabs/library.html:242,5-10; templates/systems.html:843
  - Open questions (answer first): templates/base.html:1421-1436; templates/_macros/sticky_subnav.html; templates/settings.html:1132-1138; templates/setup.html:359; templates/_settings_tabs/account.html:420-423; templates/dashboard.html:248

  ---
  Shipped 2026-11-10 (3c26b8ed). Qs: setup browse refuses after setup;
  subnav pages both define scrollToSection; per-user RA/Steam settings
  win over the global fallback by design; autocomplete stays off except
  on fields naming a purpose. Stored keys: password inputs only; full
  fix filed as PASS-59-295.
  Kind: implement.

- ✅ [PASS-59-285] **ROM tools and maintenance pages: bugs found by the review (audit-fix, M).**
  - **Status**: todo
  - **Source**: PASS-59-251 review 2026-11-09.
  - **Before fixing**: confirm each claim, and its fix, against current source. Full text: off-repo `triage-2026-11-10/ledger.json` beside the review reports.
  - **Findings**:
  - H `static/js/log-viewer.js:53; log_manager.py:176`: Log line regex expects 4 fields but files have 5, so Source filter and module column show request IDs…
  - H `templates/chd_verify.html:295-299,236`: Verify results are matched to rows by index, so after unticked or rejected files Valid/Invalid badges…
  - H `templates/game_imports.html:784,811-819`: Header select-all ticks rows hidden by the platform filter, and Import sends them, silently importing…
  - M `static/js/log-viewer.js:116-127`: If the log file list fails to load, the File select stays on 'Loading...' and the user is told nothing.
  - M `templates/archive_scanner.html:1395-1396`: closeArchiveModal nulls currentArchivePath before viewArchive uses it, throwing a TypeError so the modal…
  - M `templates/archive_scanner.html:814`: rom_path is put into a JS string HTML-escaped; Windows paths like D:\xbox cause a SyntaxError that kills…
  - M `templates/game_imports.html:696,877`: If the Xbox/PSN status check fails, status stays 'Checking...' with Fetch disabled and no explanation.
  - M `templates/game_imports.html:974-975,244`: Steam ID is pre-filled from install-wide settings and preferred by the server, reviving the…
  - M `templates/rom_tools_settings.html:588,300,591`: Reset writes a hardcoded Linux path /mnt/Games/ROMS and copies the pattern default by hand, wrong on…
  - Low: templates/archive_scanner.html:878-886…; templates/multi_disc_organizer.html:410; static/js/rom-tools.js:269-320…; templates/screenshot_dedup.html:447; templates/screenshot_review.html:202; static/js/log-viewer.js:502; static/js/log-viewer.js:11,373; templates/game_imports.html:776-777; templates/hltb_review.html:237; templates/duplicate_finder.html:189-196; templates/duplicate_finder.html:317-332; templates/game_imports.html:621
  - Open questions (answer first): log_manager.get_full_log_content; templates/game_imports.html (applyPlatformVisibility)

  ---
  Shipped 2026-11-10 (186f8686..f1fa214d, f166faf6). Reset uses
  rom_tools_defaults(). PSN 'Not Configured' text on Game Imports still
  names the wrong tab: PASS-59-296.
  Kind: implement.

- ✅ [PASS-59-286] **Achievements, trophies, reports and analytics: bugs found by the review (audit-fix, M).**
  - **Status**: todo
  - **Source**: PASS-59-251 review 2026-11-09.
  - **Before fixing**: confirm each claim, and its fix, against current source. Full text: off-repo `triage-2026-11-10/ledger.json` beside the review reports.
  - **Findings**:
  - H `templates/local_trophies.html:397`: AlphabetNav.init runs inline before the deferred games bundle loads, so the A-Z bar renders but no…
  - H `templates/psn_trophies.html:1335-1337`: Select-mode click handler attaches only to existing cards; later-loaded cards navigate away and lose the…
  - H `templates/steam_achievement_game.html:224`: unlock_time is an integer epoch but the tz filter only handles datetime/str, so Steam unlocks show a raw…
  - M `templates/analytics.html:1553-2530`: Chart.js canvas animations ignore prefers-reduced-motion; the CSS rule does not reach them.
  - M `templates/analytics.html:2761,2771,2773`: On plain-HTTP LAN navigator.clipboard is undefined and throws before the fallback; fallback reports…
  - M `templates/local_trophy_detail.html:356-365,432`: HLTB save/clear never checks the response, so a refused (403) save or clear is shown as done.
  - M `templates/psn_trophies.html:1141-1143`: A failed games fetch is only logged: empty grid with no message, and infinite scroll stops silently.
  - M `templates/psn_trophies.html:922-951,1153-1154`: Saved letter filter is restored without marking its button, silently limiting the grid to one letter on…
  - M `templates/reports.html:1309,606-617,1186; routes/reports.py:691-745`: Batch rename uses suggestions from an unexpiring cached scan and the server never checks the current…
  - M `templates/reports.html:739,755,769-770`: A {success:false} scan reply raises no warning and old results are saved with a fresh 'just now'…
  - Low: templates/steam_achievements.html:25…; templates/psn_trophy_detail.html:299-325; templates/analytics.html:2798; templates/analytics.html:2784; templates/analytics.html:2807; templates/reports.html:1461-1466,1322-1327,1345-1346,1484-14…; templates/reports.html:1261,1276; templates/analytics.html:2734-2737,2809-2813; templates/reports.html:610
  - Open questions (answer first): templates/reports.html (rename buttons)

  ---
  Shipped 2026-11-10 (41db8f0e..f40b7ece). Q answered: rename buttons
  now editor/admin only.
  Kind: implement.

- ✅ [PASS-59-288] **Tests: sign-in refusal tests must reach the sign-in check, not stop at the CSRF check (test, S).**
  - **Status**: todo
  - **Source**: PASS-59-251 review 2026-11-09.
  - **User decision 2026-11-10**: one pass with a shared fixture that seeds a CSRF token and completes setup, then asserts the sign-in layer's own reply.
  - **Before fixing**: confirm each claim, and its fix, against current source. Full text: off-repo `triage-2026-11-10/ledger.json` beside the review reports.
  - **Findings**:
  - H `tests/test_auth_hardening.py:432`: Anonymous POSTs to destructive endpoints are refused by the CSRF 403, so the test stays green if…
  - H `tests/test_pass40_1_8_security.py:532`: Accepts 302, which the first-run setup gate returns before safe_path runs; also depends on user 1's role…
  - H `tests/test_retroarch_detect.py:137`: Anonymous POST has no CSRF header, so validate_csrf's 403 answers first; removing the login/admin guard…
  - H `tests/test_routes_smoke.py:180`: 19 anonymous POST cases get the CSRF 403 before auth runs (also :208, routes_launch:35…
  - M `tests/test_pass41_security.py:1081`: Anonymous-rejection test accepts 302, which the setup gate returns with no setup_complete fixture…
  - Low: tests/test_routes_launch.py:138
  - Open questions (answer first): tests/test_auth_hardening.py:432; tests/test_auth_hardening.py:428; tests/test_emulator_autodetect.py:92; tests/test_pass41_security.py:1081; tests/test_retroarch_detect.py:137; tests/test_emulator_registry_routes.py:44; tests/test_routes_smoke.py:180

  ---
  Shipped 2026-11-10 (4d7db867): conftest anon_client +
  assert_sign_in_refused; 28 anonymous request tests moved onto them and
  proved red against a guard-stripping plugin. The m3u path test signs
  in as admin and asserts 400; the viewer launch/shutdown refusals check
  their own message. Source-text "requires_admin" tests are left to
  PASS-59-292.
  Kind: implement.

- ✅ [PASS-59-290] **Tests that cannot fail: stubs on names the code never reads, and asserts that never run (test, M).**
  - **Status**: todo
  - **Source**: PASS-59-251 review 2026-11-09.
  - **Do**: for each, prove it red against a broken copy of the code before calling it fixed.
  - **Before fixing**: confirm each claim, and its fix, against current source. Full text: off-repo `triage-2026-11-10/ledger.json` beside the review reports.
  - **Findings**:
  - H `tests/test_bulk_scrape_race.py:98`: Both swap/demote ordering tests (also :149) would pass on the old cancel-sleep-reset code they exist to…
  - H `tests/test_etag_and_gzip.py:120`: test_request_parity skips on every run (setup gate 503), so its ETag/304 assertions never run.
  - H `tests/test_input_hardening_scrapers.py:63`: example.invalid fails the SSRF DNS gate first, so the patched get and the 100 MB cap are never reached…
  - H `tests/test_pass40_1_8_security.py:392`: Fake chdman never makes the .part file, so conversion fails and nothing is ever deleted; the decoy check…
  - H `tests/test_pass46_frozen_paths.py:39`: conftest always sets RETRODB_*_PATH, so the if-guards at :39/:45/:53 never run and three tests assert…
  - H `tests/test_pass59_247_scrapers.py:43`: hybrid_scraper has no http_post, so that case patches nothing; sent == [] always holds, and a regression…
  - H `tests/test_pass59_packaging.py:441`: Stale-tag guard test never runs release-standalone.sh; it only checks git resolves an old tag elsewhere…
  - H `tests/test_pass59_scrapers.py:146`: Stub on base_scraper.validate_and_pin_url is never read (imported from services.ssrf in-function); real…
  - M `tests/test_launch_resolver.py:62`: raising=False patch on _RETROARCH_OVERRIDES (also :421, :475) is the only isolation; a rename makes…
  - Low: tests/test_auth_hardening.py:63; tests/test_etag_and_gzip.py:60; tests/test_game_logo.py:48; tests/test_log_redactor.py:228; tests/test_media_path_isolation.py:111; tests/test_pass32_hardening.py:237; tests/test_pass32_hardening.py:193; tests/test_pass38_ra_check_helper.py:96; tests/test_pass41_security.py:1275; tests/test_pass41_security.py:599; tests/test_pass45_security.py:2236; tests/test_pass59_215_service_limits.py:164; tests/test_translate_release.py:247
  - Open questions (answer first): tests/test_ai_fill_bulk.py:183; tests/test_bulk_scrape_race.py:98; tests/test_ci_gate_parity.py:14; tests/test_etag_and_gzip.py:120; tests/test_input_hardening_scrapers.py:63; tests/test_launch_resolver.py:62; tests/test_mame_names.py:229; tests/test_pass40_1_8_security.py:392; tests/test_pass46_frozen_paths.py:39; tests/test_pass59_237_disc_files.py:64; tests/test_pass59_237_disc_files.py:64; tests/test_pass59_216_extra_data.py:235; tests/test_pass59_245_focus.py:22; tests/test_pass59_auth_api.py:125; tests/test_pass59_scrapers.py:146; tests/test_pass59_scrapers.py:146; tests/test_rembg_worker.py:97

  ---
  Shipped 2026-11-10 (f16e3765). All nine tests confirmed and each
  proven red against broken code.
  Kind: implement.

- ✅ [PASS-59-294] **The Logs page lists files it then refuses to open (fix, S).**
  - Seen: on a fresh browser the Logs page loaded its first listed file
    and got 403 "Invalid log file". /api/logs/content accepts only names
    starting with VALID_PREFIXES (routes/scrape_logs.py); logs/ also holds
    upscale_worker.log, which has none of them. Which file was first in
    the list is not confirmed.
  - Fix: make /api/logs/files list only what /api/logs/content serves, or
    serve the extra files. Confirm against source first.
  Shipped 2026-11-10 (e59b72ff): /api/logs/files lists only names
  VALID_PREFIXES accepts. The first file was upscale_worker.log (reverse
  name sort). Test: tests/test_pass59_294_log_list.py.
  **Layman:** Opening the Logs page can show "Invalid log file" straight away, because it offers a file the server will not show.
  Kind: fix.
  Source: PASS-59-274 browser walk 2026-11-10.

- ✅ [PASS-59-295] **Stop sending stored API keys and tokens to the Settings page.**
  - **Status**: todo
  - **Why**: account.html and scraping.html render each stored key as an input value (now type=password, autocomplete off), so it sits in page source.
  - **Do**: render a set/not-set marker; send a key only when the field changes; the save routes keep the stored key when the field is left blank. Every save path must agree, or a save blanks keys.
  - **Threat model**: LAN, one household (docs/decisions); low priority.
  Shipped 2026-11-10 (746fe0ba). The Scraping tab was already masked
  (Pass 26.5); My Profile's RA key, NPSSO and Steam key now are too
  (USER_SECRET_FIELDS, routes/auth.py), in the page and GET
  /api/users/settings. A mask echoed on save keeps the key; PSN Save &
  Test with the mask tests the stored token. Test:
  tests/test_pass59_295_user_key_masks.py.
  **Layman:** Settings shows your saved keys as dots now, but the page still carries them; this would send only 'set' or 'not set' instead.
  Kind: security.
  Source: PASS-59-284 2026-11-10.

- ✅ [PASS-59-296] **Game Imports' PSN "Not Configured" message names the wrong place.**
  - **Status**: todo
  - **Where**: templates/game_imports.html, the PSN 'Not Configured' text, set through innerHTML in English.
  - **Do**: point it at Settings > My Profile (the NPSSO wizard) and translate it.
  - **Source**: reported by the PASS-59-285 helper.
  Shipped 2026-11-10 (8b5b139d): info box and status point at Settings >
  My Profile (#profile); status text through _()|tojson and t().
  **Layman:** The PSN import tells you to go to Settings, API Keys, but the PSN sign-in is under My Profile.
  Kind: fix.
  Source: PASS-59-284 2026-11-10.

- ✅ [PASS-59-297] **Viewer pages ask for admin-only data and log 403s.**
  - **Status**: todo
  - **Seen**: headless walk as a viewer on :5001, 2026-11-10.
  - **Every page**: toast-controller.js polls /api/ai-fill-bulk/status (editor-only) for every role.
  - **Settings**: /api/settings/paths, /api/backups, /api/settings and /api/check-scraper/* answer 403 to a viewer.
  - **Do**: poll and fetch only for roles the route allows (window.IS_ADMIN, or a role flag from base.html).
  Shipped 2026-11-10 (420a3342): window.IS_EDITOR in base.html gates the
  AI Fill poll; five admin-only Settings loaders return early for
  non-admins. Viewer walk: 12 403s before, 0 after.
  **Layman:** Nothing breaks on screen, but for a viewer every page quietly asks the server for things only an admin may see.
  Kind: fix.
  Source: browser walk 2026-11-10.

- ✅ [PASS-59-298] **One spelling per name: "Doom" and "DOOM" become one, and the AI gives official capitals (enhancement, M).**
  - **Why**: found 2026-11-10 (PASS-59-160 live check): case twins
    ("Doom" 14 games, "DOOM" 3) count as two entries in the filter
    window but filter together. Settings > Normalization cannot fix
    them: get_unique_values keys on lower case, so it hides twins, and
    apply_normalization skips a change that only alters capitals.
  - **Agreed** (user, 2026-11-10): (1) AI Fill asks for franchise,
    publisher and developer names with their official capitalisation.
    (2) A saved name equal to a library spelling apart from capitals
    takes the library's spelling. (3) Settings > Normalization lists
    each twin group, most-used spelling pre-selected; the user confirms
    or picks another, then Apply. Nothing changes without the user.
  - **Verify**: on a copy of the live DB, the twins list shows Doom /
    DOOM; applying one spelling leaves one entry with the summed count;
    a scrape bringing "doom" saves the library's spelling.
  - **Status**: shipped.
  - **Shipped** 2026-11-10 (4.0.0): normalization.use_library_spellings
    in the scrape save and AI Fill; Settings > Normalization lists twin
    groups (case_twin_groups / apply_spellings); the AI prompt asks for
    official capitals. Checked on a copy of the live DB: Doom 14 / DOOM 3
    became Doom 17. Tests: tests/test_pass59_298_one_spelling.py.
  **Layman:** A franchise, publisher or developer spelled with different capitals shows as one name, spelled the official way.
  Kind: enhancement.
  Source: user-request-2026-11-10.

- ✅ [PASS-59-299] **Company names ending ", Ltd." or ", Inc." are split into two names (fix, S).**
  - **Why**: found 2026-11-10 in the PASS-59-298 walk. publisher and
    developer split on every comma, so "Foo, Ltd." becomes "Foo" and
    "Ltd."; Settings > Normalization > Publisher lists "Ltd, LTD" and
    "Ltd., LTD." as names. On 2026-11-10 the live library held 187
    games with ", Ltd" or ", Inc" in either field.
  - **Fix**: keep a company suffix (Ltd., Inc., Co., Corp., LLC) with
    the name before it wherever these fields are split, and never
    rewrite stored names (user, 2026-11-10: keep the name whole, comma
    included).
  - **Status**: todo.
  - **Shipped** 2026-11-10 (b72874a1): `normalization.split_names` keeps
    a suffix with its name everywhere the fields are split; the Library
    cards use `firstCompany`. No stored name was rewritten, and a
    2026-10-22 backup shows the old dropped-suffix bug never hit a row.
  - **Left open**: a filter on a bare name ("Sega Enterprises") also
    matches "Sega Enterprises, Ltd." in `whole_value_sql`. Extra games
    shown, none hidden; PASS-59-300's merge makes it rarer.
  **Layman:** A company such as "Foo, Ltd." shows as two names, "Foo" and "Ltd.", in filters and Settings.
  Kind: fix.
  Source: pass59-298-live-check-2026-11-10.

- ✅ [PASS-59-300] **One company under different names: suggest look-alikes, the user merges them (feature, M).**
  - **Why**: the user, 2026-11-10: "Eidos" and "Eidos Interactive" are
    one company and should show as one name.
  - **Decision** (user, 2026-11-10): Settings > Normalization suggests
    publisher and developer names that look like one company; the user
    picks the name to keep and ticks which to merge. Nothing merges by
    itself: "Atari, Inc." and "Atari Games" are two companies.
  - **Fix**: group names where one is the other plus a common company
    word (Interactive, Entertainment, Software, Games, Studios, a
    suffix such as Ltd.). The merge rewrites stored names, like the
    PASS-59-298 spellings, and later scrapes take the chosen name.
  - **Builds on**: PASS-59-299 (whole company names) and PASS-59-298.
  - **Status**: todo.
  - **Shipped** (2026-11-11, 4af900c6): Settings > Normalization >
    Publisher / Developer lists look-alikes (normalization
    .company_lookalike_groups), none ticked. Merge rewrites both company
    fields and saves `company` rules that company_aliases() lays over
    COMPANY_ALIASES. On the live library it suggests 162 publisher and
    142 developer groups. Test: tests/test_pass59_300_company_lookalikes.py.
  **Layman:** "Eidos" on one game and "Eidos Interactive" on another become one name, once you confirm it in Settings.
  Kind: feature.
  Source: user-request-2026-11-10.

- ✅ [PASS-59-301] **A comma inside brackets splits a company name in two (fix, S).**
  - **Seen**: the PASS-59-300 browser walk listed "Majesco (licensed
    from Konami" and "Disney)" as names: split_names cuts at every
    comma, even inside brackets.
  - **Fix**: split_names (and the JS firstCompany twin) skip commas
    inside brackets; check what the stored rows hold first.
  - **Status**: todo.
  - **Shipped** 2026-11-11 (8ca9476e): split_names and firstCompany split
    only at commas outside () and []; a stray closer is ignored. The live
    library held three such publishers, all balanced; no stored name was
    rewritten. ada1166d also stops the PASS-59-300 tests leaking company
    merges into other tests (it broke the PASS-59-213 Acclaim case under
    shuffled order).
  **Layman:** A publisher such as "Majesco (licensed from Konami, ...)" shows as broken pieces like "Disney)"; it should stay one name.
  Kind: fix.
  Source: pass-59-300-walk-2026-11-11.

- ✅ [PASS-59-302] **Settings > Bonus Discs gets a "Not a bonus disc" button, so a wrong Auto-Link mark can be undone (ux, S).**
  - **Why**: the Bonus Discs panel in `templates/settings.html` can only
    mark and link. `/api/bonus-discs/unlink/<id>` and `/api/bonus-discs/mark`
    with `is_bonus: false` have no button, so a disc Auto-Link marked
    wrongly stays hidden. PASS-59-262 made the server remember the answer
    (`games.not_bonus_disc`).
  - **Do**: list current bonus discs with a "Not a bonus disc" button
    (editors only) calling the unmark route; translate the new strings.
  Shipped 2026-11-11: Settings > Bonus Discs lists current bonus discs
  (from /api/bonus-discs/stats) with a "Not a bonus disc" button for
  editors, calling /api/bonus-discs/mark with is_bonus false. No server
  change. Checked on a :5001 scratch copy: desktop, 375px, viewer (no
  buttons), failed request (button re-enabled, error toast).
  **Layman:** You can tell RetroDB a disc is not a bonus disc, and Auto-Link will leave it alone.
  Kind: ux.
  Source: user, 2026-11-11 (found in PASS-59-262).

- ✅ [PASS-59-303] **Removing a picture in the Edit form keeps the file when another game still uses it (fix, S).**
  routes/games.py: the Edit form's `_remove` queues the old file for deletion
  without the sharing check `_upload` makes, so a file another games row
  names is deleted from under it. Both paths should use one check.
  Shipped 2026-11-11 in fd197bcd.
  **Layman:** If two games share one picture, removing it from one game no longer deletes it from the other.
  Kind: fix.
  Source: user-request-2026-11-11.

- ✅ [PASS-59-304] **Small back-of-box pictures from a scrape get upscaled like the front (fix, S).**
  A scrape defers every small image's upscale (upscale_later), but the
  worker's list services/upscale_queue.py `_MEDIA_FIELDS` has no
  `boxart_back`, so a deferred back cover is never upscaled.
  Shipped 2026-11-11 in fd197bcd.
  **Layman:** Back covers saved small by a scrape are now enlarged in the background, as front covers already are.
  Kind: fix.
  Source: user-request-2026-11-11.

- ✅ [PASS-59-305] **Settings > Scraping is wrapped for translation (LOW, M).**
  - **Problem**: `templates/_settings_tabs/scraping.html` is almost all
    bare English: its sub-tab links ('🔍 Scraper', '🔑 API Keys'), its
    card headings, labels, hints and scraper descriptions. The other
    Settings tabs' links are wrapped (`'📁 ' ~ _('Paths')`). Found while
    writing PASS-59-189's message, which could not name "API Keys"
    truthfully in other languages.
  - **Target**: wrap the tab's text and the strings its scripts write
    into it, translate the new msgids in all 20 locales, and check with
    the eo pseudolocale that nothing on the tab is left unwrapped, as
    PASS-59-179 did for Settings > System.
  - **Source**: PASS-59-189 work, 2026-11-15.
  Shipped 2026-11-15. templates/_settings_tabs/scraping.html and the
  Scraping parts of templates/settings.html's script are wrapped (137
  new msgids), translated in all 20 locales. eo walk of #tab-scraping:
  only product and model names and HTML comments are left bare. Known
  rough edges: a few rate-limit sentences are split around a coloured
  number span; eo's generator scrambles the <a> tag inside the Steam and
  Xbox {% trans %} hints (eo only). zh_Hant was converted from zh_Hans
  by the helper; a native read-through is still worth doing.
  **Layman:** The Scraping page in Settings shows in your chosen language, not always English.
  Kind: fix.
  Source: PASS-59-189 work, 2026-11-15.
  Splits-from: PASS-59-278.

- ✅ [PASS-59-306] **Remove the game page's dead bulk-scrape conflict code (refactor, S).**
  - **Status**: todo
  - **Why**: `openScrapeModal` in `templates/game_detail.html` reads
    the localStorage keys `bulkScrapeState` and `bulkScrapeGameIds`.
    Nothing writes them since bulk scrape became a server job, so the
    conflict modal, `scrapeNowRemoveFromBulk` and
    `pauseBulkScrapeForSingle` never run. Settings > System's
    `bulkScrapeStateDisplay` debug box reads the same dead keys.
  - **Not done in PASS-59-287**: it is dead code across two pages, not
    a doc fix. Service limits (PASS-59-215) now keep a single scrape and
    a bulk scrape from overrunning a service, so nothing needs adding.
  - **Do**: delete the branch, the modal and its helpers, and the debug
    box with its clear button; search the tests for the names first.
  Shipped 2026-11-15: removed the conflict branch, modal and helpers
  from game_detail.html, and the Bulk Scrape box with
  displayBulkScrapeState / clearStuckBulkScrape from Settings > System;
  catalogs regenerated. The help manual's "Bulk Scrape Stuck" advice is
  rewritten with the manual's troubleshooting work.
  **Layman:** Old leftover code on the game page, which can never run, gets removed.
  Kind: refactor.
  Source: PASS-59-251 review 2026-11-09; split from PASS-59-287 2026-11-15.

- ✅ [PASS-59-307] **Make the help manual searchable (feature, S).**
  - **Do**: a search box on /help that hides sections without a match,
    highlights the matches, says when nothing matches, and works the
    same in every language's manual.
  Shipped 2026-11-15: static/js/help-search.js on all 21 help templates;
  hides parts without every typed word, accent-blind, CSS Highlight API
  marks; nav links hide with their targets. Browser-checked desktop +
  375px, de/ja/he.
  **Layman:** A search box at the top of the help page shows only the parts of the manual that mention what you type.
  Kind: feature.
  Source: user-request-2026-11-15.

- ✅ [PASS-59-308] **Give the help manual troubleshooting for each feature (doc, M).**
  - **Do**: troubleshooting grouped by feature, each fix checked
    against the code, mirrored into all 20 help.<locale>.html. Replaces
    the "Bulk Scrape Stuck" advice, whose button PASS-59-306 removed.
  Shipped 2026-11-15: Troubleshooting rewritten by feature (ts-*
  anchors), every fix checked against code; also fixed the manual's psx
  sub-folder example, scraper-delay claim, HLTB offline claim and the
  System Tab list. Mirrored into 20 locales; xh and zu have had no
  native review. Gaps found: PASS-59-312.
  **Layman:** The help manual's Troubleshooting section gets advice for when a feature such as scraping, playing or achievements does not work.
  Kind: doc.
  Source: user-request-2026-11-15.

- ✅ [PASS-59-309] **Add a troubleshooting section to README.md for install and start-up (doc, S).**
  - **Do**: install and start-up problems only, each checked against
    install.py, the launchers and app.py.
  Shipped 2026-11-15: README Troubleshooting. Found and fixed with it:
  installer_core.MIN_PYTHON was 3.8 though the lock needs 3.12 (numpy
  2.5.4; uv refuses 3.11); app.py's port-in-use text named a Settings >
  System > Server Port that never existed.
  **Layman:** The README says what to do when RetroDB will not install or start.
  Kind: doc.
  Source: user-request-2026-11-15.

- ✅ [PASS-59-310] **Settings > System's "Clear Stuck RA Sync" says it cleared things it did not (fix, S).**
  - **Why**: `clearStuckRASync` in `templates/settings.html` removes
    localStorage keys `toast-controller.js` already drops on every page
    load, then posts /api/achievements/sync-cancel and shows "RA sync
    state and queue cleared!" whatever the reply (409 nothing running,
    403 another user's job). That route cancels only a running sync,
    never a refresh or a waiting item. The "Current RA Sync Queue" box
    reads localStorage, not the server queue.
  - **Real controls**: the progress toast's stop button and each waiting
    item's "Remove from queue" in the toast.
  - **Decided** (user, 2026-11-15): remove the card; the toast does
    the job.
  Shipped 2026-11-15 (0231ba6c): the Troubleshooting card and its script
  removed; help's System Tab list updated.
  **Layman:** The button for a stuck RetroAchievements sync reports success even when nothing was stopped, and its queue box is always empty.
  Kind: fix.
  Source: PASS-59-308 research 2026-11-15.

- ✅ [PASS-59-312] **Translate the English left on Settings, the scrape window and two messages (fix, M).**
  - **Not wrapped for translation**: game_detail.html's scrape window
    "No results found. Try a different search term." (and its siblings
    there); services/auth.py "You do not have permission to access this
    feature"; Settings: My Profile card heading, region chip "Remove",
    "Add region...", "Add", "Save Naming Settings", the whole Bonus Disc
    Management and Database Backup & Restore cards, the naming-builder
    tag labels in JS, "Apply 0 Selected", the Add/Edit User modal titles
    and the "User ... created successfully" reply, the RA queue box text.
  - **Help manual**: the Data Normalization paragraph on company names
    and spellings (Doom/DOOM, Eidos, Atari) is in help.html only; no
    help.<locale>.html has it.
  - **Note**: some locale manuals now quote the first two messages
    translated, ahead of the app; wrapping them closes that gap.
  Shipped 2026-11-15 (71dce1d6 wrapping; d3432ae5 locale manuals gained
  the Names Spelled Two Ways section). The new msgids get their
  translations from translate_release.py at release.
  **Layman:** Some buttons, headings and messages still show in English whatever language you pick; this translates them.
  Kind: fix.
  Source: PASS-59-308 translation and Settings inventory 2026-11-15.

- ✅ [PASS-59-311] **Settings page review: remove, move and reword what makes it hard to use (ux, L).**
  - **Review**: /mnt/Emulators/.claude/Scratchpad/RetroDB/settings-review/review.md
    (evidence: inventory.md beside it). Section A lists ten bugs to fix
    whatever is chosen: Add User silently sets the password "changeme";
    non-admins see admin settings whose Save is refused; and others.
  - **Decided** (user, 2026-11-15): section A first, A1 and A2 leading.
    Sections B-D wait for the user after that; the proposed order is
    Theme/Language and notification times to My Profile, then the
    removals, the rewording, and the bigger moves last.
  - **Section A done 2026-11-15** (67ba0b0f, 0231ba6c): A1-A8 and A10.
  A9 is PASS-59-312. Tests: tests/test_pass59_311_settings_fixes.py.
  Help changes still to mirror into the locale manuals. Sections B-D
  wait for the user.
  **Decided** (user, 2026-11-16): every item in sections B, C and D,
  as review.md words them, with these choices. Database Location moves
  to System > Server as information. Support Development moves to the
  Help page. A custom match score set before stays, shown as "Custom".
  The Server Port box notes that the address changes after Restart.
  Order: personal settings to My Profile, removals, rewording, then the
  bigger moves.
  **B and most of C done 2026-11-16** (893f1e73): personal settings on
  Account, per-user notification times, paths in one card, logos in one
  button, Support on Help, port/database/Troubleshooting on System >
  Server, six dead settings retired. Still to do: Controllers on its own
  page; all of D (Strict/Normal/Loose, one named Save per card, Change
  Password confirm box, AI prices, RetroAchievements words, plain words,
  TheGamesDB and Clear Scraped Data descriptions); help.html Settings
  sections and the 20 locale manuals; the 4.0.0 changelog and its 20
  locale copies; catalogs; push. Found: the live server gets PORT=5000
  from outside RetroDB, so the new port box shows read-only there.
  **Rest of C and all of D done 2026-11-16**: Controllers on
  /controllers (linked from Customization); Strict/Normal/Loose with
  Custom; one Save My Profile (a new PSN token goes through save-npsso,
  so a refused one keeps the working token); Change Password confirm box
  and 12-character note; AI prices gone; RetroAchievements words and
  whose-key-wins notes; plain words on Scraping, Maintenance and
  Emulators. help.html Settings section rewritten to the page as it is,
  mirrored into the 20 manuals; 4.0.0 changelog and its 20 copies; the
  names the manual quotes translated in each catalog. Tests:
  tests/test_pass59_311_settings_fixes.py.
  **Layman:** A review of every setting found broken buttons, settings in the wrong place and confusing words; the user chooses which changes to make.
  Kind: ux.
  Source: user-request-2026-11-15.

- 🚫 [PASS-59-0313] **Arcade cheats: a MAME cheat pack, shown for the emulator each system is set to (feature, M).**
  - **Found**: MAME games (system `mame`) start in standalone MAME
    0.289 (`/usr/bin/mame`, openSUSE package), args
    `-rompath "{rom_dir}" "{rom_name}"`, no `-cheat`. The player has no
    arcade core. The libretro pack's `FBNeo - Arcade Games` folder holds
    few files and does not work in MAME.
  - **Source**: Pugsy's XML collection, `cheat.7z` inside a zip, from
    mamecheat.co.uk (newest found: for MAME 0.264). The RetroArch MAME
    core reads the same file from `system/mame/`.
  - **Decided** (user, 2026-11-15): standalone MAME first. A Download
    button like the other packs, with Import as the backup if the link
    moves. The Cheats panel follows the emulator the system is set to
    and shows the cheats for that emulator.
  - **Do**: pack `mame` in `services/cheats.py`; launch adds `-cheat`
    and `-cheatpath` for MAME; game page lists the game's cheats (on
    and off in MAME's own menu, Tab > Cheat). Check whether MAME can
    start with chosen cheats on before promising switches.
  Filed with a padded id by mistake; the item is PASS-59-313.
  **Layman:** Arcade games get cheats too: one button downloads the big MAME cheat collection, and each game page shows the cheats that work in the emulator that game starts with.
  Kind: feature.
  Source: user-request-2026-11-15.

- ✅ [PASS-59-313] **Arcade cheats: a MAME cheat pack, shown for the emulator each system is set to (feature, M).**
  - **Found**: MAME games (system `mame`) start in standalone MAME
    0.289 (`/usr/bin/mame`, openSUSE package), args
    `-rompath "{rom_dir}" "{rom_name}"`, no `-cheat`. The player has no
    arcade core. The libretro pack's `FBNeo - Arcade Games` folder holds
    few files and does not work in MAME.
  - **Source**: Pugsy's XML collection, `cheat.7z` inside a zip, from
    mamecheat.co.uk (newest found: for MAME 0.264). The RetroArch MAME
    core reads the same file from `system/mame/`.
  - **Decided** (user, 2026-11-15): standalone MAME first. A Download
    button like the other packs, with Import as the backup if the link
    moves. The Cheats panel follows the emulator the system is set to
    and shows the cheats for that emulator.
  - **Do**: pack `mame` in `services/cheats.py`; launch adds `-cheat`
    and `-cheatpath` for MAME; game page lists the game's cheats (on
    and off in MAME's own menu, Tab > Cheat). Check whether MAME can
    start with chosen cheats on before promising switches.
  Shipped 2026-11-15 (43b6808e). Import only: mamecheat.co.uk answers
  403 to automated requests, so no Download button (the user's chosen
  backup). Panel lists names without switches; switches are PASS-59-314.
  2026-11-15, before release: the import now keeps cheat.7z packed (its
  readme asks; 181,842 files) and saves arcade sets' cheat names in
  own/mame/names.sqlite3 by streaming the archive once (5 s for 0.279).
  MAME 0.289 loaded Galaga's 11 cheats from the packed file. Spec §4.8
  and INV-12 updated.
  **Layman:** Arcade games get cheats too: one button downloads the big MAME cheat collection, and each game page shows the cheats that work in the emulator that game starts with.
  Kind: feature.
  Source: user-request-2026-11-15.

- ✅ [PASS-59-314] **MAME cheats: on/off switches on the game page (enhancement, M).**
  - **Found**: MAME 0.289's cheat plugin keeps no record of which cheats
    are on, but exposes `emu.plugin.cheat.list()` / `.get(i):set_enabled()`
    to Lua (`/usr/share/mame/plugins/cheat/init.lua`). An `-autoboot_script`
    written per launch could switch on the names chosen on the page.
  - **Open**: where the choices live (MAME has no per-game file to hold
    them), and whether a "run" cheat switched on at boot behaves.
  - Spec: docs/specs/PASS-59-155-cheats.md §4.8.
  Shipped 2026-11-16. Choices live in data/cheats/own/mame/on/<set>.txt;
  the launch adds -autoboot_script retrodb.lua, which switches them on
  at each start (hard resets included) and writes MAME's switches back
  as the game stops. Only run/off cheats without a value get a switch;
  value and one-shot cheats stay in MAME's menu. MAME 0.289 on Galaga:
  Infinite Lives on at start held the lives byte at 6 (251 without); a
  mid-game change came back to the file. Spec §4.8, INV-13.
  **Layman:** Lets you pick a MAME game's cheats on its page before you press Play, instead of in MAME's own menu.
  Kind: enhancement.
  Source: PASS-59-313 build 2026-11-15.

- ✅ [PASS-59-315] **Light on the computer: moving backgrounds pause when idle, the Cyberpunk mist moves to the graphics card, titles stop pulsing (perf, M).**
  - Measured (headless Chrome, 3840x2160, signed-in Systems page): the
    Cyberpunk mist took 99% of one core and ~11% GPU; now 0.4% and ~4%
    (WebGL shader on a 1/6-size canvas, 10 fps). Every theme drops to
    ~0% after the idle pause (window not focused, tab hidden, or 60 s
    with no input).
  - Settings > Library > Display gains a Moving background switch
    (per browser, localStorage).
  - Page titles hold their glow; the glitch titles flicker on hover only.
  - Spec: docs/specs/themes.md sections 4 and 6.
  **Layman:** RetroDB stops keeping a processor core busy and the graphics card working while it just sits open.
  Kind: perf.
  Source: user-request-2026-11-15.

- ✅ [PASS-59-316] **Settings page probes ~330 hardware pictures on every load (perf, S).**
  - Noted by the 2026-11-15 session (handoff); not yet measured or
    located. Check what requests the admin Settings page makes on load
    and whether they can wait until the section that needs them opens.
  Measured 2026-11-16 on :5001: the admin Settings page sends ~540 logo
  and hardware picture requests on load (loadSystems →
  loadLogoReference, on DOMContentLoaded whatever tab shows). A Save
  pressed meanwhile waits behind them: Save My Profile's reply came ~3 s
  late. The Customization tab's reloadLogoReference already loads the
  table when the tab opens, so the load-time call looks redundant.
  Done 2026-11-16: the load-time loadSystems() call and the function are
  gone; the Customization tab's reloadLogoReference fills the table when
  it opens. Headless Chrome on :5001 (scratch DB, admin): before, 889
  logo/hardware requests on load; after, 0 (52 requests in all); opening
  Customization fills 193 rows.
  **Layman:** Makes the admin Settings page lighter to open.
  Kind: perf.
  Source: user-request-2026-11-15.

- ✅ [PASS-59-317] **Locale manuals out of step: one extra bold phrase in eight, "Display" named two ways in four (doc-fix, S).**
  - help.es/fr/it/ja/ko/nb/xh/zu.html each hold one <strong> pair that
    help.html lacks, near tag 3477 of the whole-file tag sequence; ids and
    anchors match. Present at 6e72ab2b, before PASS-59-315.
  - The Display tab is named differently in the manual and the catalog:
    af (Vertoning / Vertoon), es (Pantalla / Visualización),
    ko (디스플레이 / 표시), tr (Görünüm / Görüntü).
  Found 2026-11-16 (PASS-59-311 D mirroring): in many locales the manual
  names Clear Scraped Data differently from the catalog (e.g. ja, zh,
  it, pt_BR, pl); the rewritten Settings lines now use the catalog name,
  older lines elsewhere do not. id keeps English tab headings ("Tab
  Account"). The af catalog translates Controllers as "Beheerders",
  which reads as "administrators".
  Shipped 2026-11-16. The extra bold phrase named a card the app does
  not have ("Fill Empty Fields with AI"; the card is Bulk AI Fill), so
  it was removed in the eight locales. Display now uses the catalogue
  word in af/es/ko/tr; uk Clear Scraped Data matches; id tab headings
  translated. af keeps "Beheerder" (user, 2026-11-16: usual word, admins
  are "Admin"). Remaining catalogue-name differences: PASS-59-319.
  **Layman:** Tidies small differences between the translated help pages and the English one.
  Kind: doc-fix.
  Source: PASS-59-315 locale mirroring 2026-11-15.

- ✅ [PASS-59-318] **Arcade achievements: games with RetroAchievements start in FBNeo in the player, with FBNeo's cheat pack (feature, M).**
  - **Found** (2026-11-16): RetroAchievements lists only FinalBurn Neo
    (libretro) for arcade, plus Flycast for NAOMI/Atomiswave
    (docs.retroachievements.org emulator-support page). Not MAME. Arcade
    games are hashed by file name. 462 of 6291 `mame` games are RA-linked;
    all 462 are in FBNeo's dats (libretro/FBNeo `dats/`). By CRC against
    the user's zips: 359 complete; 97 Neo Geo lack only neo-po.bin,
    neo-epo.bin, neodebug.bin, neopen.sp1 (likely optional, unconfirmed);
    6 lack game ROMs (gng, mario, kov2, dmnfrnt, avspirit, sailormn).
  - **FBNeo cheats**: native `.ini` pack (github.com/finalburnneo/
    FBNeo-cheats, no stated license) into `<system>/fbneo/cheats/`;
    shown as core options (Quick Menu > Core Options > Cheat); reset to
    off at every boot by design (libretro.cpp reset_cheats_from_variables,
    README FAQ). MAME's cheat.7z is not read. Cheats on = no hardcore.
  - **Decided** (user, 2026-11-16): only RA-linked arcade games start in
    FBNeo in the player; the rest stay in MAME. A Download button for the
    FBNeo pack; the game page lists the game's FBNeo cheats with how to
    switch them on in RetroArch's menu, no switches.
  - **Do**: `fbneo` core in data/player_cores.json for the arcade folders;
    launch routing for RA-linked arcade games (a per-game override still
    wins); cheats pack `fbneo`; panel view. Open: the 6 incomplete sets
    (stay in MAME?); confirm the Neo Geo BIOS gap once FBNeo is in.
  Done 2026-11-16 (4.0.0): `achievements_only` arcade folders (mame,
  fbneo, arcade, neogeo) send a game with achievements and no override
  to the player's fbneo core; the player is never their default. fbneo
  pack (FBNeo-cheats master zip, 3418 files); the panel lists names
  without switches, skipping notes and separators; a launch copies the
  set's .ini into <RetroArch system>/fbneo/cheats/ only where none is
  and removes it after. Open items settled: the 6 incomplete sets got an
  Emulator override to MAME in the user's library (user, 2026-11-16);
  Neo Geo has no BIOS gap — FBNeo reported "No missing files" on mslug
  (and sf2). Coverage: 318 of the 462 linked sets have an FBNeo cheat
  file. Not tested: earning an achievement in a real signed-in session.
  **Layman:** Arcade games that have achievements start in an emulator that supports them, and their page lists that emulator's cheats.
  Kind: feature.
  Source: user-request-2026-11-16.

- ✅ [PASS-59-319] **Locale manuals name screen items unlike the app's catalogue in many places (doc-fix, M).**
  Find them per locale with
    ~/.claude/tools/translate-review templates/help.<lc>.html
    --english templates/help.html --lang <Language> --check-only
    --ui-catalogue translations/<lc>/LC_MESSAGES/messages.po
  Lines saying 'names "X" unlike the app' are the work. Not all are
  wrong: an imperative verb ("Scan your library") is flagged as a
  button name, French "100 %" against "100%" is correct typography,
  and a catalogue entry left in English (fr "MAME Names") is offered
  as the right word. Decide each, fixing the catalogue where it is
  the one at fault. Changelog history names screens as they were
  then; leave it. id also uses English for Settings, Analytics,
  Game Imports and Playtime in prose. af keeps "Beheerder" for
  controllers (user, 2026-11-16).
  **Done** (2026-11-16, 7352f7ff): all 20 manuals use their catalogue's
  names; checker flags from about 1240 to decided false alarms.
  Catalogue fixes: Background (it/ko/zh), nl Image Resize, zu "N: "
  prefixes. "No results found" stays English in the manuals until
  PASS-52-1 translates it.
  **Layman:** Makes the translated help pages call buttons and tabs by the same names the app shows.
  Kind: doc-fix.
  Source: PASS-59-317 translate-review check 2026-11-16.

- ✅ [PASS-59-320] **Fill the empty and fuzzy entries in every UI catalogue, so those words stop showing in English (i18n, M).**
  - **Measured 2026-11-18** (`msgfmt --statistics` on each
    `translations/<locale>/LC_MESSAGES/messages.po`): every human locale
    has the same set of fuzzy and empty entries; `eo` has none. Gettext
    shows the English msgid for both.
  - Fuzzy entries are wrong guesses, not near-misses. de examples:
    "Create Backup" → "Sicherung wiederherstellen" (restore), "Restore" →
    "Speicher", "Moving background" → "Hintergrund wird entfernt…".
    Translate afresh; never just clear the fuzzy flag.
  - Empty in de: "No results found. Try a different search term.",
    "FinalBurn Neo arcade cheats". "You do not have permission to access
    this feature" is fuzzy. help.de.html quotes the first and last in
    German while the app shows English; filling the catalogue fixes both.
  - "Completionist" has msgstr = msgid in de; decide per locale whether
    the loanword is right.
  - Done when `msgfmt --statistics` reports no fuzzy and no untranslated
    entries for every locale, and the i18n freshness gate passes.
  Shipped 2026-11-18: scripts/translate_release.py filled every fuzzy and
  empty entry; msgfmt --statistics reports none in any locale and the
  i18n freshness gate passes. "Completionist" kept as the loanword in
  de, nl and id; af "Voltooier", zu "Umqedi". The re-translated 4.0.0
  changelog entry now uses each locale's on-screen name for Fix Box and
  Manual Regions and its What changed list.
  **Layman:** Some buttons and messages still show in English in every language because their translation is missing or is a wrong guess; this fills them in.
  Kind: fix.
  Source: translate-mirror session report 2026-11-18.
  Lanes: i18n.

- ✅ [PASS-59-321] **System names and specs reach existing installs: move SYSTEM_NAME_MAP and SYSTEM_SPECS out of config.py (fix, M).**
  - An update never rewrites config.py
    (tests/test_scraper_platform_maps.py::test_maps_reach_existing_installs
    says so for the scraper maps, which were moved out for that reason).
    SYSTEM_NAME_MAP and SYSTEM_SPECS still live in config.py, so the
    2026-11-18 xboxseriesx name and specs reach new installs only; on an
    existing one the Series X|S card keeps "XBOXSERIESX" and its ℹ️ window
    shows no specs (its logo, type and picture do arrive).
  - Fix: move both tables into a shipped module, as the TGDB and IGDB maps
    were; keep a config.py override only if someone needs one. Readers:
    scraper/scan_roms.py, routes/systems.py, routes/museum.py,
    services/jobs/museum.py, services/formatters.py,
    services/game_utils.system_defaults, routes/clz_import.py.
  - Then migration 045's rename reaches those installs on the next scan or
    a later migration; check which.
  Done 2026-11-18: both tables live in services/system_catalog.py;
  config.example.py no longer has them, and no reader or test uses
  config for them
  (tests/test_scraper_platform_maps.py::test_system_tables_reach_existing_installs).
  No config.py override: an old config.py keeps an unused copy.
  Migration 045 renames a bare XBOXSERIESX row from the shipped map.
  **Layman:** A new console name or its specs added in an update only shows on new installs today; this makes every update carry them.
  Kind: fix.
  Source: session-2026-11-18 Xbox Series X|S fix.
  Lanes: config.

- ✅ [PASS-59-323] **Game cards in the two-column list overlap the card below them (MEDIUM, S).**
  Seen 2026-11-20 in the user's Brave, list view with two columns of
  cards (007 titles, then numbers-first titles such as 2 Player
  Baseball and 3 Bags Full). Each card's top edge lands inside the
  card above it:
  - The World is not Enough covers the bottom of GoldenEye (Tiger).
  - Its achievements bar (8/44) spills past its own bottom edge,
    under 2 Player Baseball.
  - In the right column, Nightfire and Tomorrow Never Dies start
    inside the cards above them.
  The cards that overflow carry a second badge row (age badge, Played,
  star score, user score, achievements bar). Guess, unchecked: the
  rows get a fixed or estimated height, or the columns are placed by
  script, and a card taller than that runs over. Next session: find
  which page and view this is (Library or a system page; both use
  AllGamesController), reproduce on :5001 at desktop and phone width,
  and fix it on every page that uses the same card list.
  Fixed 2026-11-20. Cause: the masonry script measured each card once, then
  re-measured only after every image in the new batch loaded. Lazy box
  art below the fold never loads, so the re-measure never ran, and a
  card that grew (rating icons sized and wrapped to a second row, about
  36px) ran over the next. all-games-controller.js now watches each
  card with a ResizeObserver and re-places the grid when a height
  differs from the one it was placed at. Checked headless on :5001:
  2 and 3 columns, Library and a system page, 1,300 cards via infinite
  scroll, phone width: no on-screen overlaps, no console errors. The
  Systems page masonry places after window load and showed none.
  **Layman:** In the game list, some cards are taller than their slot and run over the next card, hiding part of it.
  Kind: fix.
  Source: user-report-2026-11-20.
  Evidence: /home/ants/Pictures/ClaudePaste/paste_20261120_153019_666_be249f57.png

- ✅ [PASS-49-8] **Job resume off-by-one silently drops the in-progress game (MEDIUM, S)**
  - **Status**: deferred — pre-existing (predates the Pass 49 per-game-commit fix);
    surfaced by the Loop-2 cold re-review.
  - **Lane**: background jobs (Lane 7).
  - **Finding**: the periodic-persist block runs at the *top* of iteration `i` and
    writes `'current': i + 1`, but only games `0..i-1` are committed at that point.
    `resume_from_params` computes `remaining_ids = game_ids[resume_index:]` =
    `game_ids[i+1:]`, so the in-progress game at index `i` is skipped on resume and
    counted in neither success nor failed (`ra_sync.py`, `platform_sync.py` ×2).
  - **Decision**: persist `current` as completed-count, or resume from
    `max(resume_index - 1, 0)` — the upserts are idempotent (`ON CONFLICT DO
    UPDATE`), so re-processing one already-done game is harmless. Re-runnable sync
    job, so impact is LOW-MEDIUM.

  ---
  Moved into 4.0.0 (user, 2026-11-20).
  Already fixed by PASS-59-59 (commit 37cf46e7): every game-walking job
  saves the finished count, and tests/test_pass59_jobs_resume.py pins
  it. Re-checked 2026-11-21: tests pass.
  **Layman:** A resumed job could skip the game it was on.
  Kind: implement.

- ✅ [PASS-49-2] **bulk-scrape swap/demote counter corruption after join timeout (MEDIUM, M)**
  - **Status**: deferred — needs careful concurrency design.
  - **Lane**: background jobs (Lane 7).
  - **Finding**: `services/jobs/bulk_scrape.py` `swap_with_running` /
    `demote_running` `join(timeout=60)` then proceed even if the old worker is
    still alive; a hung scraper's worker can wake after `reset()` and increment
    the *new* job's `success_count`/`failed_count`.
  - **Decision**: block or hard-fail the swap when the old thread is still alive
    rather than "proceed with state mixing possible".
  Moved into 4.0.0 (user, 2026-11-20).
  Already fixed (checked 2026-11-21): PASS-59-243 gave each job a run
  token and PASS-59-259 made `_count` drop a replaced worker's counts
  under the lock; the index, title and finish writes check the same
  token. Pinned by
  tests/test_pass59_259_bulk_handoff.py::test_a_replaced_worker_does_not_count_its_game_in_flight.
  **Layman:** Swapping a running bulk scrape could mix up its counts.
  Kind: implement.

- ✅ [PASS-49-4] **`organize-multidisc` relies on incidental path-nesting (MEDIUM, S)**
  - **Status**: deferred — currently safe; explicit hardening.
  - **Lane**: maintenance/reports (Lane 9).
  - **Finding**: `routes/reports.py` move branch blocks a traversing `system`
    param only because `folder_path` nests under `system_path` and `safe_path`
    catches the escape — there is no independent DB/`safe_path` check on `system`
    like the multidisc-scan path has.
  - **Decision**: add an explicit `system` validation mirroring `reports.py:405`.
  Moved into 4.0.0 (user, 2026-11-20).
  Done 2026-11-23: system and name must each be one folder name
  (safe_filename), which also closes a cross-system move through name.
  No DB lookup: the scan offers built-in folders with no systems row.
  Test:
  tests/test_pass59_237_disc_files.py::test_organize_takes_one_folder_name_each.
  **Layman:** Add an extra check on the multi-disc organiser, which is safe today.
  Kind: implement.

- ✅ [PASS-49-3] **SSRF redirect-chain HEAD probes are unpinned (MEDIUM, M)**
  - **Status**: deferred — hardening; the GET is now correctly pinned (Pass 49 port-0 fix).
  - **Lane**: core/SSRF (Lane 11).
  - **Finding**: `services/ssrf.py` `validate_redirect_chain` validates each hop
    then issues `session.head(...)` unpinned, re-resolving DNS — a rebinding
    server can pass validation and serve a private/metadata IP to the HEAD.
  - **Decision**: wrap each HEAD hop in `pin_host_ip` (or re-validate the IP the
    HEAD resolved). Low live risk on a LAN with no internal SSRF targets.
  Moved into 4.0.0 (user, 2026-11-20).
  Done 2026-11-23: each HEAD hop runs inside pin_host_ip with the
  address validate_outbound_url just checked; a hop with no address is
  refused. Test:
  tests/test_pass59_247_scrapers.py::test_each_redirect_probe_goes_to_the_address_just_checked.
  Smoke: http://github.com followed to https://github.com/; localhost
  refused.
  **Layman:** A web-safety check on followed links could be tightened further.
  Kind: implement.

- ✅ [PASS-49-7] **Assorted LOW / INFO review notes (LOW, S)**
  - **Status**: deferred bundle — verified-but-low; pick up opportunistically.
  - Items:
    - `services/migrations/__init__.py` — add a defensive `not conn.in_transaction`
      assert before `BEGIN IMMEDIATE` so a future stray open transaction fails loudly.
    - `services/database.py:_fsync_path` duplicates `services/atomic_io.py:fsync_path`
      — dedupe to prevent drift.
    - `services/jobs/museum.py` `get_status()` field names (`current_index`/
      `total_systems`/`success_count`) diverge from the §7/§9 toast contract
      (`current`/`total`/`success`, no `processing`/`percent`).
    - `services/jobs/webp_migrate.py` resume path adopts a pre-existing `.webp`
      sibling without the `verify()` the fresh path does (spec §12.1) → corrupt
      sibling can silently replace a good boxart.
    - `image_resize` and `webp_migrate` take distinct singleton locks and can race
      the same boxart tree (stranded orphan `.png`); responsive-variant regen runs
      on `'skipped'` files too (disk churn).
    - `routes/trophies.py` import-time global monkeypatch of `pyrate_limiter`
      (`_Limiter._try_acquire`) is fragile across library upgrades.
    - ~~`scraper/scrape_thegamesdb.py` assigns free-text TGDB ratings verbatim into
      `esrb_rating`; `metadata_merger.py` drops bare single-letter ESRB codes
      ("E"/"T"/"M") that lack a trailing space.~~ Closed by Pass 59.19 — both
      parses share one whole-token parser and the verbatim fallback is gone.
    - `scraper/scrape_rawg.py` defaults `players` to `1` (truthy), pre-filling a
      weak value that crowds out a better secondary source.
    - ~~Xbox scrapers (`scrape_xbox.py`) bypass `base_scraper.http_get` — no SSRF
      risk (hardcoded `*.xboxlive.com`/`login.live.com` hosts) but `docs/specs/
      scrapers.md` §10 wrongly claims Xbox was migrated; fix the doc.~~ Closed by
      Pass 59.26 — the code was migrated instead, so §10 is now true as written.
    - `hybrid_scraper.py` generic-controller `elif` branch is a no-op `pass` whose
      comment promises to clear generic controller values.
    - ~~`static/js/main.js` `performGlobalSearch` is dead (`#globalSearch` absent
      from all templates, `/api/search` route absent) — surface before removing.~~
      Closed by Pass 59.39 — deleted with its binding and helpers.
    - `build_dist.py` source-ZIP walk is denylist-only (a gitignored
      `audit_rule_quality.json` shipped); `EXCLUDE_DIRS` matches by basename at any
      depth. No secret leaked today, but make the walk respect `.gitignore` and
      anchor `EXCLUDE_DIRS` to top-level.
    - **(Loop-2)** `ra_sync`/`platform_sync` skip-path (`if result is None:
      continue`) bypasses the `shutdown_requested.wait()` rate-limit — a long run
      of skipped games becomes a tight loop that drains a SIGTERM slightly slower
      than the per-request budget implies.
    - **(Loop-2)** `services/ssrf.py` pin host match is exact-string + fail-open
      (`return _orig_getaddrinfo` on miss); a future caller passing a
      non-normalized host (trailing dot / uppercase) to `pin_host_ip` would
      silently skip the pin. Normalize/lower the host on both store and compare.
  Moved into 4.0.0 (user, 2026-11-20). Confirm each note against current
  source first.
  Closed 2026-11-24, each note checked against source.
  Fixed: one fsync helper (database imports atomic_io's); museum
  status sends the jobs.md §9 names too; image_resize and
  webp_migrate refuse to start while the other runs
  (base.job_lock_held); trophies drops the global pyrate_limiter
  patch for a PSNAWP-only Rate(10/s) (PSNAWP 3.x no longer has the
  inverted check); dead generic-controller branch removed; Steam and
  Xbox syncs keep their pace after a skipped game; ssrf pins match a
  host whatever its case or trailing dot. Tests:
  tests/test_pass49_7_review_notes.py and one in
  test_xbox_openxbl.py, red on the old code.
  Dismissed: the migrations assert (sqlite3 already refuses a nested
  BEGIN); webp adopt verify, variant regen on skipped and RAWG
  players (already fixed); build_dist anchoring (git ls-files walk
  since Pass 59.13; anchoring would ship nested __pycache__/venv).
  PSN pace: the user chose PSNAWP's own 1 request per 3 s
    (2026-11-24); routes/trophies.py _PSN_RATE.
  **Layman:** A bundle of small, low-risk code notes from a review.
  Kind: implement.

- ✅ [PASS-49-9] **`clear-ra-data` library-wide vs per-user semantics (MEDIUM, S)**
  - **Status**: deferred — design decision, not a silent fix.
  - **Lane**: collections/achievements/trophies (Lane 10).
  - **Finding**: `routes/ra_sync.py` `api_clear_ra_data_all` / `_system` DELETE
    `game_achievement_progress` with no `user_id` predicate, wiping every user's
    earned-achievement progress (the table is per-user, migration 009). It is
    paired with clearing the *shared* `games.ra_game_id` links, so clearing all
    progress is internally consistent (otherwise orphaned) — which is why this is
    a semantics call, not a clear bug.
  - **Decision**: confirm intended meaning — a library-wide admin reset (current)
    or a per-user clear. If per-user, scope BOTH the link clear and the progress
    DELETE by `g.user['id']`. Single-household threat model keeps impact LOW.
  Decision (user, 2026-11-20): both. An admin can still clear all
  RetroAchievements data for everyone; every user can also clear their
  own progress only, scoped by user id.
  Shipped 2026-11-21: POST /api/clear-ra-progress[/<system_id>]
  (login_required) deletes only the caller's RA rows; links and other
  users' rows stay. Clear My Progress button on
  achievements_system.html. Admin clear-all unchanged. Test:
  tests/test_pass59_trophy_dataloss.py::test_a_user_clears_only_their_own_ra_progress.
  **Layman:** Decide whether clearing RetroAchievements data clears everyone's or only yours.
  Kind: implement.

- ✅ [PASS-59-324] **Try emulator Detect on the Windows test PC with portable emulators.**
  PASS-59-280 matched each emulator's exact .exe from release files,
  but no Windows run has tried it. The test PC (ssh wintest; the user
  does not use Windows, so this is ours to run) has no emulators. Unpack
  portable builds (DuckStation, PCSX2, PPSSPP, RetroArch, Azahar) into a
  scratch folder there, run RetroDB from a source checkout, press Detect
  with that folder listed, and compare against the expected matches.
  Also settles Azahar/Citra's Windows .exe name, which has no pattern
  yet. Remove the scratch folder after.
  Done 2026-11-21 on Windows 10 (ssh wintest). Real downloads of
  DuckStation, PCSX2 2.8.2, PPSSPP 1.20.4 and Azahar 2126.2 were
  unpacked, and Detect's scan was run from a source checkout: each was
  found at its main program, with updater.exe, uninstaller.exe and
  azahar-room.exe skipped. RetroArch 1.22.2 could not be unpacked there
  (BCJ2 .7z), so its retroarch.exe came from the archive's file list.
  Azahar was missing on every OS and was added: azahar.exe,
  azahar*.AppImage, Flatpak org.azahar_emu.Azahar. Not run: the Detect
  button over HTTP, and macOS. Scratch removed.
  **Layman:** Check that Settings > Emulators really finds emulators on a Windows computer, not just in tests.
  Kind: test.
  Source: PASS-59-280 close 2026-11-20.

- ✅ [PASS-59-183] **MobyGames as a scrape source (FEATURE, M).**
  - **Target**: RetroDB fetches game details from MobyGames. The user
    has no API key.
  - **Research first** (unverified): whether MobyGames' API needs a
    paid or approved key, its rate limits and terms, and whether any
    keyless route is allowed. Scraping its web pages may breach its
    terms. Fits PASS-59-162's source review.
  - **Status**: todo.
  - **Source**: user, 2026-10-29.

  ---
  User, 2026-11-21: has a MobyGames API key now; build it into 4.0.0.
  Take everything MobyGames offers, including spine scans so the 3D box
  is built from the real box (logos included). Order: last among online
  sources, before AI Fill. API v2 (api.mobygames.com/v2), key as the
  api_key query argument, URL-encoded; non-commercial limit 720 requests
  an hour, at most one a second (MobyGames API page, pasted by the user
  2026-11-21).
  Research 2026-11-21 with the user's key (stored at
  ~/.config/retrodb-mobygames.key, mode 600; never print it). Hobbyist
  tier. Server pace is 0.2 requests a second (header ratelimit-policy
  "0.2;w=1, 720;w=3600"; 429 carries retry-after); headers
  ratelimit-remaining and ratelimit-reset give the hourly allowance. GET
  /v2/games returns only id, title and moby_url unless include= names
  fields. Hobbyist fields: covers, description (HTML), developers,
  publishers (each with platforms[]), genres (with category), moby_score
  (0-10), official_url, platforms (per-platform release_date),
  release_date, screenshots (per platform_id). Bronze-and-up fields
  (alternate_titles, critic/player score, ratings, releases,
  product_codes, promo images) are silently omitted, not refused. One
  search with title=, platform=<id> and the full include list returns
  whole records: one request per game. title= is a substring match (VII
  also matches VIII); fuzzy=true found nothing for "final fantasy 7".
  Covers: groups per release, each with countries[], platforms[] and
  attributes (packaging: Box, Jewel Case, Keep Case, Slipcase, Sleeve);
  images[] carry type.name (Front Cover, Back Cover, Spine/Sides, Media,
  Manual, Inside Cover, Full Cover, Other) and a caption; image_url is
  about 800 px tall. Spine scans exist for some releases only and
  captions vary (Back Left, Left 1, Front Cover - Spine Left). The 3D
  viewer (static/js/box-viewer.js) uses case mm only as proportions, so
  a box's size can come from scan pixel ratios. Probe answers kept in
  /mnt/Emulators/.claude/Scratchpad/RetroDB/moby/. Next: write-spec
  draft (Q1 yes: new columns, 3+ subsystems, the box_faces rule in
  PASS-59-142 §3 that only imports write faces changes).
  User, 2026-11-21 (later): the box should build itself, with no Slipcase
  work for most games. Fetch front, back and spine from one MobyGames
  cover group; with no spine scan, paint one from the front cover's edge
  colour plus the title. An imported box (PASS-59-142) always wins. Also
  fetch and keep, for PASS-59-325's open-box viewer: ScreenScraper's
  physical media picture and MobyGames' Media, Manual, Inside Cover and
  Other scans. Pace: the user's Hobbyist plan page says 1 request a
  second, but the server still answers "0.2;w=1, 720;w=3600" (checked
  twice 2026-11-21), so read the pace from each reply's headers rather
  than fixing it. A bulk scrape waits its turn per game and skips
  MobyGames only once the hour's 720 are spent. ScreenScraper side or
  flat-box media: unconfirmed; check from inside the app.
  **Built** 2026-11-21 (in the open 4.0.0). Live timing changed the
  request plan: a light search then the record by id (2 requests, about
  2 s) beat one whole-record search (12-50 s). A timeout or 5xx pauses
  MobyGames 10 minutes and lists the game for the catch-up job. Also
  fixed: the game page's Clear deleted an imported Slipcase box's face
  files. Not yet done: a browser walk of Settings > Scraping; whether
  MobyGames' terms ask for a credit link (its API page refuses automated
  reads).
  2026-11-21 user report "MobyGames finds nothing": (1) its title filter
  is letter-for-letter, '%' is its wildcard; search_games now joins
  words with '%' and, if still empty, asks by the longest word. (2) The
  Settings/Dashboard online check skipped the 5-second pace, so a search
  right after it got 429; it now takes its turn
  (service_limits.take_turn) but still ignores a stop. (3) The check
  asked for whole records (4.6 s, up to 50 s) against a 5 s timeout,
  showing "Connection error"; it now asks include=game_id (0.4 s).
  Live-checked on :5001: "Castlevania Bloodlines" finds Castlevania:
  Bloodlines.
  Settings > Scraping walked 2026-11-22 in headless Chrome at 1400 and
  375 px on a :5001 scratch copy. Found and fixed: (1) a list saved
  before MobyGames gave it the place after AI; it now goes before
  `ai`. (2) MobyGames refused checks sent at its stated 5 s gap; the
  gap is now 5.5 s, counted from each reply. (3) Saving API keys
  forgot whose turn was next, so a fresh check jumped the queue and
  got a 429; it now lifts stops only (`clear_stops`). (4) On a phone
  the source rows squeezed their text a word wide and cut the switch
  off; status and switch now wrap to a second line. Re-walked: no
  MobyGames refusals, order ends mobygames, ai. Still open: whether
  MobyGames' terms ask for a credit link.
  Terms checked 2026-11-23 in Chrome. The API page's FAQ
  (mobygames.com/api/subscribe/) asks for the credit "Data by
  MobyGames.com" wherever the data is used; no link is required. It also
  forbids competing with MobyGames, reselling the data or claiming it.
  The site's Terms of Use forbid using MobyGames content to ground an
  AI. Done: the credit is no longer translated; AI Fill neither shows
  the AI nor rewrites a field credited (MobyGames)
  (services/ai_fill.py). Screenshots and box scans already come from one
  platform's group.
  **Layman:** MobyGames as another place to look up game details.
  Kind: implement.

- ✅ [PASS-59-326] **Build a real-looking 3D box automatically from scraped scans (FEATURE, L).**
  - **Target**: from a game's front, back and spine scans (PASS-59-183,
    ScreenScraper, TheGamesDB, ES-DE), RetroDB builds box_faces itself,
    on the real case for the console: keep case with clear sleeve and
    rim, jewel case, cardboard cartridge box, clamshell. No spine scan:
    generate one. An imported Slipcase box always wins.
  - **Reuse**: Slipcase (the user's MIT app) has the case table
    core/case_types.py::CASE_TYPES, face builders core/case_texture.py,
    core/jewel.py, core/spine_generator.py; RetroDB's box-viewer.js
    already ports core/box_shape.py. Port to RetroDB's server side.
  - **Not usable**: LaunchBox 3D boxes are closed built-in meshes and
    community flat images with no licence (research 2026-11-21).
  - **Changes**: PASS-59-142's rule that only imports write faces.
  - **Order**: after PASS-59-183, before PASS-59-325.
  Shipped 2026-11-21 (67a48c5c). Spec:
  docs/specs/PASS-59-326-auto-3d-box.md. ROM Tools > Build 3D Boxes for
  games scraped before.
  **Layman:** Every scraped game gets a turning 3D box that looks like its real case, with no Slipcase work.
  Kind: feature.
  Source: user, 2026-11-21.

- ✅ [PASS-59-325] **Open the 3D box and view its contents (FEATURE, M).**
  - **Target**: the rotating 3D box opens; inside are the disc or
    cartridge picture (ScreenScraper physical media), the inside-cover
    scans and the manual and leaflet scans (MobyGames Manual, Inside
    Cover, Other).
  - **Depends on**: PASS-59-183, which downloads and keeps those scans
    in 4.0.0.
  - **Decision** (user, 2026-11-21): build the viewer in 4.0.0, since
    it is the last web version; the desktop app rebuilds it later.
    Built after PASS-59-183, as its own item.
  User, 2026-11-21: it must look like the real case, not paper covers:
  a PS2 game is the plastic keep case with the paper sleeve under clear
  plastic; inside, the disc hub, manual clips and memory-card holder as
  on the real case. The lid opens on its hinge. Nothing exists yet:
  Slipcase plans opening only (SLIP-0109, no spec) and has no interior
  parts; no openable model with a usable licence was found
  (2026-11-21). Build the lid and interior parts procedurally in
  static/js/box-viewer.js (WebGL2, no library), per case type, from
  reference photos. Box faces come from PASS-59-326. Tell the Slipcase
  session the design, since SLIP-0109 wants the same lid and parts.
  Built 2026-11-21 (open 4.0.0): static/js/box-viewer.js opens keep
  cases and clamshells like a book (shell cut at the seam), jewel cases
  under the lid, cartons by the top flap; disc on a toothed hub with a
  ridge, cartridge or card in a holder, manual under clips, PS2
  memory-card holder when no manual; scans from box_scans.scans_for;
  Open button, O key, a strip of scans and a large view. User,
  2026-11-21: a case must show the seam where it opens, so unmeasured
  keep cases got working shapes by family (services/box3d/cases.py), the
  build signature includes the shape, and bare plastic gets a sheen and
  a shaded groove. Checked headless on :5001 with a scratch DB: PS2, PS1
  jewel, SNES carton, Switch, Mega Drive clamshell, 1400 and 375 px.
  ScreenScraper's disc pictures split to PASS-59-328. Still owed: the
  new strings and help line in the translation batch; existing built
  boxes need Build 3D Boxes again to get their shape.
  **Layman:** Open a game's box on screen and look at the disc or cartridge, the manual and the leaflets inside.
  Kind: feature.
  Source: user, 2026-11-21.

- ✅ [PASS-59-328] **ScreenScraper's disc and cartridge pictures inside the open box (FEATURE, S).**
  - **Target**: ScreenScraper's `support-2D` picture (the disc or
    cartridge) stored as a second key in `games.box_scans`
    (PASS-59-183 spec §4.5: one key per source), kind `media`, so
    `box_scans.scans_for` hands it to the open box.
  - **Open question**: box_scans is fill-only (`COALESCE`), so a game
    MobyGames already filled needs the new key merged in, not skipped.
  - **Verify**: a game with only ScreenScraper media shows its disc in
    the open box.
  - **Also ES-DE** (user, 2026-11-21): ES-DE's `physicalmedia` folder
    holds the same cartridge or disc picture (ScreenScraper's), already
    on disk, e.g. Krusty's Super Fun House on Mega Drive. Read it as a
    `media` source too, so a game with no MobyGames scan shows its
    cartridge in the open box. `scrape_esde.py` already lists the folder.
  **Built** 2026-11-21 (in the open 4.0.0). Open question answered:
  box_scans is now fill-only per source (box_scans.with_source), so
  MobyGames merges into a record ScreenScraper or ES-DE filled, and the
  reverse. ScreenScraper (support-2D, nearest the game's region) and
  ES-DE (physicalmedia, re-encoded to WebP) add one `media` item only
  while no source has one; the open box shows MobyGames' disc first
  (box_scans.SOURCES). Checked on :5001 with a scratch DB, headless
  Chrome at desktop and 375 px: Krusty's Super Fun House with MobyGames'
  cartridge removed got ES-DE's cartridge in the open box. ScreenScraper's
  live download was not run (unit test only).
  **Layman:** Show the real disc or cartridge inside the open box for games MobyGames has no picture of, using ScreenScraper's.
  Kind: feature.
  Source: split from PASS-59-325, 2026-11-21.

- ✅ [PASS-59-329] **Every 3D case type checked against photos of the real case: lips, seams, tabs, finger holes.**
  - **Ask**: for each case in `services/box3d/cases.py`, compare with
    photos of the real case (blank and with a game), found through
    Google Images in Chrome, and set its `CaseShape` and features:
    raised lip, seam step, hanging tab, finger recess. The user names
    the finger holes on PS3, PS4, PS5 and GameCube cases.
  - **Start from**: Slipcase already has some shapes (the PS5's, with
    its recess, SLIP-0125); the Mega Drive case was done from the
    user's photos of a PAL Sonic case (2026-11-21).
  - **Verify**: each case drawn in the viewer next to its photo.
  - **Mega Drive / Master System done** (2026-11-21, user's ruler by eye):
    lip 2 mm top and bottom, 3 mm down the opening side (new
    `lip_side_width`), 2.5 mm high (judged); hanging tab 50 x 20 mm,
    centred, rounded corners, shop-peg slot with a round bump. The
    remaining cases still need their photos.
  - **User request 2026-11-23**: cases differ by region (e.g. US PS1
  jewel thin like a music CD, PAL much thicker). Research every
  console's case per region (size, depth, colour, special features),
  using Gemini in Chrome and cross-checking other sources, then compare
  with services/box3d/cases.py (already per region for several consoles,
  from Slipcase). Report differences for the user to decide before
  changing the table.
  **Region research, first round (2026-11-23).** Web research and
  comparison: /mnt/Emulators/.claude/Scratchpad/RetroDB/case-research/
  (comparison.md; delete when 4.0.0 ships). Slipcase's
  docs/research/SLIP-0106/0108 are the sources cases.py cites. Done: Mega
  Drive / Master System 124 x 177 (user's ruler); Japanese Mega Drive no
  tab; tall US PS1 front gets PS1 Long Box; US NES 1985-10 to 1987-09 gets
  the hang-tab box. Still open, for Gemini (needs Claude in Chrome):
  Japanese Master System cardboard box size; early Japanese PS1 18 mm
  case (no clear date to choose by); New 3DS EU 14 mm case (no signal
  per game); multi-disc cases (Dreamcast/PC 24 mm, US PS1 double, PS one
  Books 5 mm); PAL Mega CD thickness; PAL Saturn case; PS5 blue darker
  than PS4; Game Gear JP size and tab; Genesis cardboard and EA cases.
  Gemini asked 2026-11-23 (Auto mode; the deeper mode is locked on the
  free account). Reply and comparison: Scratchpad
  case-research/gemini-reply.md and gemini-diff.md. Gemini gives no
  links, and ten of its sizes clash with cited sources or the user's
  ruler. User decision 2026-11-23: change nothing from Gemini alone; its
  leads are search targets only: multi-disc depths (PS1 ~24, Saturn JP
  and Dreamcast US 26-27), PAL Saturn ~140x215x16 card-wrapped early,
  PAL Mega CD double 24, Game Gear JP ~92x115x20, Genesis cardboard
  ~134x191x23, NES PAL early small box, PS2 JP colours, PS3 and Xbox One
  moulded top band, eco cut-outs, Wii U green and red editions.
  **Round 2 (2026-11-24)**: sourced search of Gemini's leads, in
  Scratchpad case-research/round2.md (links and certainty per lead).
  Done 2026-11-24 (user's choices): added PS1 PAL multiway
  142x125x25 and Maxibox 142x125x17, early PS1 Japan 142x129x17, New
  3DS EU black 14 mm, edition colours (Wii U green and red, PS4 Hits
  red, 3DS red; yellow left out, one source), Xbox One / Series X
  embossed front logo; Game Gear JP has no tab. The builder picks a
  case from the Edition field, the title and a PAL PS1 game's disc
  count; the Edit window's "3D box case" list picks any case by hand
  (games.box_case, migration 047). Slipcase sent the list (inbox).
  Waiting on the user's measurements: a PAL PS1 case's short side
  (table 125, psxpaldb.com 129-130); own PS3 case for a moulded top
  band; PS4 case for a finger recess; photos with a ruler of any Japanese
  Game Gear box, PS one
  Books, PAL Saturn or PAL Mega CD case. No
  source found: US PS1, JP Saturn and Dreamcast multi-disc depths;
  PAL Saturn and Mega CD sizes; Game Gear JP, Mark III, Genesis
  cardboard and early PAL NES box sizes; PS2 JP colours.
  **GameCube done 2026-11-24** (user's photos of PAL Sonic Mega
  Collection and two-disc Resident Evil 4; user's ruler 134 x 190 x 15):
  finger groove 125 x 11.5 mm with a square latch hole in its middle
  (read from an angled photo; user accepted the estimate); opened, a
  raised hexagon tray, memory card holder, moulded logo, "MEMORY CARD
  STORAGE" and handling pictures, and a two-disc flap (faces_for adds
  `discs`). From the user's close-ups (same day): the hook clips and lid
  ridges, and on a PAL case only (built records now carry `region`) the
  hinge's patent line and the lid's CE mark and "D-63760". Also PAL only:
  "DOL-007(EUR)" in the hinge channel near the bottom. "INSTRUCTION
  BOOKLET" is
  printed on the booklet, not the case.
  PS5 open case vs the user's 61 RealityScan photos (2026-11-25; photos in /mnt/Games/3D Engine Assets/Models/Props/Electronics/PS5 Case/Original scan/Photos). User's goal: 95%+ true to the real case. Differences found in box-viewer.js insideParts, by eye, no sizes yet:
  - Booklet clips: drawn as two flat bars centred top and bottom; real = two rounded-square frames with a sprung tongue, in the corners on the opening side (top and bottom).
  - Disc hub: drawn as a 12-point star ~15 mm, 5 mm tall; real = a raised round platform about a third of the disc's width, 8 radial slits each ending in a small round hole, centre button split into fingers.
  - Disc ring: drawn flat and even; real ring has finger dips (count and places not readable).
  - Missing: raised wall round each half's edge with small notches; two ridges on the spine; a rib along the top edge of the booklet half.
  - Finger notch: not visible in these photos.
  Sizes wait on ruler photos: open case from above, hub (top and side), each clip, finger notch, closed case side. The scan mesh is too rough to measure details (clear plastic); overall 284 x 170 mm open confirmed by the user's ruler.
  PS5 ruler photos 2026-11-25 (26 photos, dark cloth, rulers): /mnt/Games/3D Engine Assets/Models/Props/Electronics/PS5 Case/Ruler photos/. Photo 0 (top-down, open) straightened to the user's 284 x 170 mm with cv2 (four outer corners to a rectangle). Readings, +-2 mm; across = 0..170 along the case's height, along = from the booklet half's opening edge (0) to the disc half's (284):
  - Hub: flat round platform ~42 mm across, centred in the disc half; centre button ~15 mm, three-lobed, ringed by rectangular sprung tongues; 8-10 slits each ending in a round hole (photo 9).
  - Disc ring: raised wall, ~121 mm inside, ~130 mm outside, nearly to the half's edges; clearly taller than the floor (photo 5). FOUR finger dips (user, 2026-11-25): two on the spine side, at about 10 and 2 o'clock in photo 0, and two on the opening side. Read the opening-side pair's places from photos 10-13, not photo 0, where they barely show.
  - Booklet clips: rounded-square frames ~20 x 26 mm with a U slot (sprung tongue, lip at its tip), ~8 mm in from the opening edge and ~15-19 mm in from the top and bottom edges (photos 0, 2).
  - Booklet rails: narrow raised rails just inside the booklet half's top and bottom edges, ~80 mm long (along 40..128).
  - Finger notch: ~60 mm long cut in the middle of the booklet half's opening edge (across 50..117); groove on the closed edge ~7 mm tall (code: 59 x 6).
  - Spine: ~13 mm, two ridge lines, moulded text.
  - Closed thickness ~14 mm +-0.5 (photo 21); CASE_TYPES has depth 13.
  Disc sizes as anchors (user, 2026-11-25): a disc is 120 mm across with
  a 15 mm centre hole, the same for CD, DVD and Blu-ray. Build the hub
  button to fit the hole (~15 mm, as measured) and the ring's inside to
  clear the disc (~121 mm, as measured); use the disc's 120 mm as the
  scale check for parts measured from the photos.
  **PS5 inside drawn 2026-11-25** (box-viewer.js ps5Base / ps5Lid; depth
  14 in cases.py). Opening-side dips read from photo 0 (full-size crops)
  and photos 11-12: all four dips sit about 51 degrees either side of
  the spine and of the opening side. Hub: ten evenly spaced slits, a
  tongue in every other gap (photo 9). Not drawn: the wall's small
  notches and the spine's moulded text (too unclear to place or read).
  The renderer draws the plastic opaque, so the dips show only faintly.
  Awaiting the user's judgement of the side-by-side render.
  Round 2 (2026-11-25, d0b766b4), from the user's 19 photos of a full
  case (PS5 Case/Full case photos/): booklet between the rails, its edge
  under the clips; latch windows near each end of the closed opening
  edge (about 22 mm from each end, 10 x 5 mm, by eye); notches in the
  rims by the spine. User: round 1 was "close but not quite there". Free
  online case models checked: none accurate; best is BlenderKit's DVD
  case set, 136.5 x 190 x 13.2 (ours 135 x 190 x 14). Downloads in
  Scratchpad/RetroDB/models-dl/.
  Round 3 (2026-11-25, c325c8a0), from the user's 66 close-ups (PS5
  Case/Close-ups latches and clips/). User: the closing latches are
  inside, not windows on the closed edge; the booklet clips are smaller
  and not thin frames. Now: two hooks on the inside of the disc half's
  opening wall, about 22 mm from each end; each clip a solid plate 18.5
  x 25 mm, rounded on its spine side, U slot 8 x 14.5 mm closed on the
  opening side, lip at its spine end (measured on the straightened photo
  0). User: the disc hub is still not quite right but a disc hides it,
  so it can stay.
  PS5 booklet clips accepted by the user (2026-11-25, rounds 4-7, last
  5a6f215c), from the user's spring photos (PS5 Case/Clip spring
  photos/). Replaces round 3's solid plate: each clip is a 1 mm frame
  on a 1 mm post by the opening side, its rounded end over the
  booklet; a 1.5 mm U slot runs through it; the tongue joins at the
  rounded end, runs flat, bends down onto the booklet, then curves up
  at a rounded tip so the booklet does not catch. User: other small
  differences remain, but the PS5 case is good enough. PS5 done.
  PS3 case photos (2026-11-25, Heavenly Sword, PAL): 191 photos in
  Scratchpad/RetroDB/ps3-case/photos, numbered in index.txt (000-190);
  small/ and sheets/ hold survey copies. User confirmed this reading:
  - Outside already right: 135 x 171.5 x 14, opening-edge groove (023),
    clear top strip with Blu-ray logo (overlays.py). Nothing to add.
  - Both halves: a low cross wall about 15 mm below the top edge closes
    off the clear strip (044); a tiny rib mid top wall (053).
  - Disc half: raised clear ring round the disc with finger dips, seen at
    the top either side (140, 053, 038; check the rest while building).
    Round raised pad (~38 mm across) holding the hub: a triangle "PUSH"
    button (133) and three square flaps cut free by slits that end in
    small round holes; each flap carries a rounded bump at its inner end
    that grips the disc hole (133, 148).
  - A catch in each half's opening-side wall, about midway (046, 127).
  - Booklet half: two clips by the opening side's top and bottom corners
    (083, 101, 096). User: same design as the PS5 clips, so reuse
    ps5Lid's clip code. No rails. Top clip sits just under the cross wall.
  - Scale: no ruler inside; use the disc (120 mm, 15 mm hole).
  Build plan: ps3Base / ps3Lid in box-viewer.js beside ps5Base / ps5Lid,
  pull the clip into a shared function; test on a standalone page or a
  :5001 scratch copy (PS3 games with box_faces: ids 5116, 5138).
  **PS3 inside drawn 2026-11-25** (box-viewer.js ps3Base / ps3Lid; the
  PS5 clip is now the shared bookletClip). Sizes read against the disc:
  ring 60.5-65 mm, dips at 50 and 130 degrees from the opening side only
  (none show elsewhere, photos 038, 169); pad 38 mm; triangle button
  corners 5.8 mm out; flaps 11.5 mm wide, slits to holes about 16 mm out;
  cross wall 15 mm below the top, 2 mm high, in both halves; catch and
  ribs midway on the opening wall; top clip just under the cross wall,
  bottom clip centred 19 mm from the bottom edge (photo 101, by eye).
  Not drawn: "PUSH" on the button. Renders checked headless against
  photos 101, 140, 169 by eye; the PS5 render is unchanged (pixel diff
  at most 1 level). Awaiting the user's judgement of the render.
  Still to do (user, 2026-11-25): the OUTSIDE of a PS3 case. The photos
  (001, 012 in the user's PS3 photo set) show a clear strip about 13.5 mm
  deep across the top of the front and back, with "PLAYSTATION 3" and the
  Blu-ray logo moulded in; the cover starts below it. Downloaded PS3 covers
  measure 0.854 wide to tall (median of 152), which fits the face below
  the strip, so today services/box3d stretches every PS3 cover about 8%
  taller to fill the whole face. Fix the builder (services/box3d, ported
  from Slipcase: keep its names) and the viewer's shell, then the user
  re-runs Build 3D Boxes. Check the spine and back in the photos too.
  **PS3 outside drawn 2026-11-25** (cases.py top_band_mm / band_logo;
  image_ops.inset_in_rim; overlays._band_logo). From photo 001 against the
  case's 135 mm width: the sheet starts 16.5 mm below the top edge (2.5 mm
  lip + 14 mm clear strip), on front, spine and back (photo 185). That
  leaves 0.869 wide to tall, so PS3 covers (0.854-0.875) are no longer
  stretched. Moulded in the front strip: "PLAYSTATION 3" across 54-130 mm,
  7.2-9.8 mm down; the Blu-ray mark at 6.5-22.5 mm. Both shapes are the
  logos the user supplied, as masks in services/box3d/marks/. The Blu-ray
  ridge line moved to the strip's lower edge. Only PS3 boxes rebuild (band
  in the build signature). A built record carries clear_top_mm; the viewer
  cuts the front, spine and back there and draws the strip see-through
  (STRIP_ALPHA 0.3; moulding 2.5x stronger to stay visible). Back strip
  left plain (no photo shows its moulding). Awaiting the user's
  judgement of the render; then the user re-runs Build 3D Boxes.
  User review 2026-11-25 (after 78c7314f): the strip still does not look
  like see-through plastic; look at LaunchBox's community 3D boxes. Eight
  PS3 "Box - 3D" images (Metadata.zip, images.launchbox-app.com) in
  Scratchpad/RetroDB/launchbox/img (list ps3_3d.tsv). Their strip is fully
  opaque light grey (RGB ~225-230) yet reads as clear because: the logos
  are thin grey outline strokes, not filled shapes; a fainter second copy
  of the logos sits offset below (the back half's moulding seen through);
  the back half's inner rim lines and rounded corners show through, with a
  line where the strip ends; a bright highlight runs along the top edge.
  Our 78c7314f strip (30% opaque) shows the background through but looks
  like dark tinted glass on the viewer's dark background.
  **PS3 strip redrawn LaunchBox's way 2026-11-25** (user agreed the plan;
  logos confirmed right). overlays._band_moulding paints the strip on
  front, back and spine: milky grey shading down, the marks as thin
  outlines plus a faint copy 4 mm left and 2.5 mm down (front only), the
  lip's inner line with a rounded corner on the opening side, a line where
  the strip ends, a bright top edge. The viewer draws it nearly solid
  (STRIP_ALPHA 0.92) and keeps it lit as it turns (STRIP_GLOW 0.8, shader
  u_glow), so it reads ~200 grey, not ~155. Band signature now band=2, so
  PS3 boxes rebuild. Renders checked headless next to LaunchBox's
  Heavenly Sword crop. Awaiting the user's judgement.
  2026-12-14: Mega Drive / Master System and the PS3 case are built
  (6231209d, 78c7314f, d1402106, 04cfec8f, b79f3bde), so in progress;
  the other cases still need their photos.
  User decisions 2026-12-30: the guessed sizes of the rarer cases stay as
  they are for 4.0.0. The user will look at the PS3 case and say whether it
  is right; that is all this item waits on before 4.0.0.
  Closed 2026-12-30 (user): the PS3 cases look right. Guessed sizes of the
  rarer cases stay as they are.
  **Layman:** Make each kind of 3D game box look like the real case, with its edges, finger holes and hanging tabs.
  Kind: research.
  Source: user-request-2026-11-21.

- ✅ [PASS-59-331] **The 3D viewer shows the same release as the downloaded 3D box picture (enhancement, M).**
  - **Seen 2026-11-23**: game 4363 (Clockwork Knight 2, Saturn, region
    USA). boxart_3d is ES-DE's US box; ES-DE's flat cover and back and
    MobyGames' only group (57546) are the European box, so the built box
    is European.
  - **User decision 2026-11-23**: the downloaded 3D picture is the truth
    and stays; the viewer must match it (drawing boxart_3d from the model
    was declined).
  - **Plan (user chose all three)**: compare the built front with the
    front in boxart_3d; on a mismatch try another MobyGames group whose
    front matches; failing that, cut the front and spine out of boxart_3d
    and straighten them. Back: another release's back scan (user chose
    this over a plain back).
  - **Facts**: boxart_3d files are 1080 px tall (sample of 400).
  - **Verify**: game 4363's viewer shows the US front and spine.
  - **Correction 2026-11-23**: cutting the front out of 4363's boxart_3d showed it IS the European cover the viewer uses. The real differences: the spine (MobyGames has no spine scan, so the builder drew a text spine; boxart_3d has the printed one) and the grey hinge strip the viewer adds. So the main fix is: with no spine scan, take the spine from boxart_3d. Keep the front comparison for real mismatches.
  - **Prototype**: /mnt/Emulators/.claude/Scratchpad/RetroDB/p331/cut.py finds the fold where the top edge of the opaque outline peaks, fits lines to the top and bottom edges, and straightens each face with PIL QUAD. 300 of 300 sampled boxart_3d pictures (both sources) have a transparent background with the spine on the left.
  - **Done 2026-11-23** (61c6d8ad): with no spine scan the spine is cut from boxart_3d; a front that is another release's artwork gives way to boxart_3d's front and spine (same_art under 0.5; on 279 library games about one in ten covers was another release); MobyGames picks the cover group whose front matches, at most four thumbnail probes. Two more causes on 4363: MobyGames' "Jewel Case" label squashed the tall PAL Saturn box into a CD case (now checked against the front's shape), and Belgium was not a PAL code. Dry build of 4363 shows the tall Saturn box with the printed spine. Wide SNES/N64 pictures lie flat and are not cut; they keep the generated spine.
  - **Live check is the user's**: press Restart, run Build 3D Boxes (BUILD_VERSION 3 rebuilds built boxes), then open game 4363.
  **Layman:** The turning 3D box shows the same front and spine as the 3D box picture on the game page.
  Kind: enhancement.
  Source: user-request-2026-11-23.

- ✅ [PASS-59-335] **Shutdown does not cancel the Build 3D Boxes job.**
  - `services/jobs/base.py::request_shutdown` lists every job to
    cancel; `box_build_job` (services/jobs/__init__.py) is missing and
    docs/specs/jobs.md §8 does not say why (webp_migrate_job's absence
    is deliberate and documented there).
  - Fix: add it to the list if its cancel is safe mid-box, and to the
    test's list in tests/test_graceful_shutdown.py; else document why
    it is left out.
  Shipped 2026-11-25 (ca3a406e): box_build_job is in request_shutdown's
  list and the test's; it checks cancel between games, so no box is left
  half built. jobs.md §8 list also gained mobygames_catch_up_job and
  player_cores_job.
  **Layman:** When RetroDB stops, a running Build 3D Boxes job is not told to stop with the others.
  Kind: fix.
  Source: PASS-59-291 test work 2026-11-24.

- ✅ [PASS-59-338] **A bulk scrape lists the games it failed or skipped, with the reason and a link to each (enhancement, M).**
  Today services/jobs/bulk_scrape.py keeps only counts; the names
  and reasons are only in the day's scraping log. Record each failed
  or skipped game with its reason (no match passed the filter, no
  results, error, all fields filled, scraped in the last 24 hours,
  source at its limit). Show the failed list in the Bulk Scraping
  window and the background progress card when the job ends, each
  name linking to its game page; skipped games under their own
  heading, closed by default. Keep the list until the next bulk
  scrape starts, including after a page reload.
  Done 2026-11-27. Table bulk_scrape_outcomes (migration 050) holds each
  failed or skipped game with a reason code (OUTCOME_REASONS in
  services/jobs/bulk_scrape.py); a fresh start empties it, queued jobs add
  to it. GET /api/bulk-scrape-job/outcomes lists it; the status reply
  carries the counts. static/js/bulk-scrape-outcomes.js (core bundle)
  fills the Bulk Scraping window and shows a card on every page until it
  is closed (per job, localStorage) or the next run starts; it survives a
  reload and a restart. Walked headless on a :5001 scratch copy at 1400
  and 375 px: card, dialog with links, closed skipped list, close holds
  over reload, no console errors from this code.
  **Layman:** When a bulk scrape ends, you see which games failed and why, and can open each one to scrape it by hand.
  Kind: enhancement.
  Source: user-request-2026-11-25.
  Evidence: /home/ants/Pictures/Screenshots/Screenshot_20261125_174811.png

- ✅ [PASS-59-339] **The Logs page filters a scraping log by outcome and by game (enhancement, S).**
  Finding failed games today means searching the raw log text for
  "match filter" or "No results". Add filters for outcome (failed,
  skipped, updated, errors) and a game-name search, so the reasons
  behind a bulk scrape can be read without knowing the log wording.
  Pairs with PASS-59-338.
  Shipped 2026-11-27 in the open 4.0.0: Outcome (Updated / Skipped /
  Failed / Has errors) and Game filters on scraping logs, both views.
  Also fixed how the viewer reads a bulk scrape: a skipped game is its
  own entry, the scrape's search line no longer splits a game in two,
  "No results passed match filter" counts as failed, the image dedup's
  "Skipping duplicate" no longer marks a game skipped, and a Steam game
  shows the name from its outcome line.
  tests/test_log_viewer_outcomes.py.
  **Layman:** In the Logs page, you can show only the failed or skipped games from a scrape, or only one game's lines.
  Kind: enhancement.
  Source: user-request-2026-11-25.

- ✅ [PASS-59-340] **When no 3D box picture can be downloaded, draw one from the game's own box, in the scrapers' look and angle.**
  Fills boxart_3d only when empty and no source has one (fill-only). Render
  the box the viewer already builds (box faces, case shape) at the angle
  and lighting ScreenScraper's 3D boxes use, on a transparent background,
  and save it as the game's 3D box picture. Credit it as made by RetroDB,
  so a later scrape that finds a real one replaces it. Related: PASS-59-326,
  PASS-59-331.
  services/box3d/picture.py, drawn after a box is built; name holds
  _retrodb3d_.
  **Layman:** A game with no downloadable 3D box art gets one made by RetroDB, matching the angle and style of the ones from ScreenScraper.
  Kind: feature.
  Source: user-request-2026-11-25.

- ✅ [PASS-59-341] **Add and replace box scans (cover inside, disc, manual) from the game's edit screen.**
  The user asked for this while reviewing the PS3 case inside (PASS-59-329).
  Today only scrapes fill games.box_scans (services/box_scans.py); the edit
  modal has no way to add one. Only 18 of 152 built PS3 boxes had an
  "inside" scan on 2026-11-25. Without one, the open PS3 case shows the
  cover's own picture faded behind the clear tray. Needs: upload per kind
  (inside, media, manual), credited as a hand edit so a scrape does not
  replace it, and Clear. Read docs/specs/PASS-59-183-mobygames-source.md
  first: it owns box_scans' shape.
  Started 2026-12-26.
  Edit window, "Inside the 3D box"; box_scans.set_own, user entry.
  **Layman:** Lets you give a game a picture of the inside of its cover, its disc or its manual yourself, so the opened 3D box shows them when no scraper has them.
  Kind: feature.
  Source: user-request-2026-11-25.

- ✅ [PASS-59-342] **Each person can turn the scan-line effect off in their profile settings (enhancement, S).**
  The CRT lines are body::after in static/css/effects/backgrounds.css,
  tinted per theme in core/themes.css; today only a reduced-motion
  request hides them. Add a per-user setting beside theme_preference
  (user_settings column + migration, allowed_fields in routes/auth.py,
  the profile page), and a class on <body> that hides body::after.
  Default on. The user noticed it as stripes on 3D box renders.
  Done 2026-11-27. User chose per person over per browser (2026-11-27).
  user_settings.hide_scanlines (added in ensure_user_tables, like the other
  per-user columns), saved through /api/users/settings (true/false only);
  base.html puts class scanlines-off on <body>, backgrounds.css hides
  body::after for it. Switch "Screen lines" beside Moving background,
  ThemeManager.setScanlines applies it at once. tests/test_pass59_342_
  scanlines.py red 7, green 7; walked headless on a :5001 scratch copy as
  a viewer: off at once, stays off on other pages and after reload.
  **Layman:** A switch in your own settings to hide the faint retro screen lines drawn over every page.
  Kind: enhancement.
  Source: user-request-2026-11-25.

- ✅ [PASS-59-343] **A scrape asks the AI for sales on its own, and keeps an all-console total for the analytics page (fix, M).**
  Measured 2026-11-25: 404 of ~5,700 non-arcade games had units_sold.
  Of ~4,400 the AI saw, ~1,900 were asked and came back empty and ~1,700
  were scraped before units_sold existed (2026-10-27); Fill Missing never
  returns to them (units_sold is not in FILL_MISSING_FIELDS).
  Paid test (Claude Haiku + web search, 10 games that came back empty):
  asked alone, 7 got a per-console figure (Going Commando 2,966,000,
  MK Armageddon 1,060,000, Castlevania III 850,000, JSRF 660,000, MUA2
  740,000, Murdered 330,000, Gungrave 190,000); 2 had only an
  all-console total (Battlefield Hardline 8M, Quantum Break 760k); 1
  none. Asked inside the gap-fill's combined prompt: 1 of 3.
  Do: (1) when units_sold is empty, the gap-fill and AI Fill ask it in a
  separate call; (2) a new column keeps an all-console total with its
  platforms, shown on the analytics page only; the per-console field
  stays blank (user, 2026-11-25); (3) log the raw answer when
  parse_units_sold rejects one. Script: Scratchpad sales-test/run.py.
  Done 2026-11-26. scrape_ai.get_game_details asks an empty units_sold in its
  own call (_sales_prompt), so the gap-fill and AI Fill both get it. A total
  published only across consoles goes to games.sales_all_platforms
  (migration 049, JSON units + platforms), fill-only; the analytics page has
  a Sales section with both lists. Refused answers are logged as written.
  Smoke call: Battlefield Hardline PS4 gave the 8M all-platform total and no
  PS4 figure. Fill Missing still does not revisit units_sold; AI Fill with
  Copies sold ticked does.
  **Layman:** More games get a sales figure, because the AI is asked about sales separately instead of among a dozen other questions.
  Kind: fix.
  Source: user-request-2026-11-25.

- ✅ [PASS-59-344] **Sales figures from Wikipedia's best-selling games lists, one page per console (feature, M).**
  User agreed 2026-11-25. One 'List of best-selling <console> video
  games' page per system, matched to games by title; fill-only, credited
  Wikipedia. Sends only console page names, never the library. Runs
  before the AI so the AI is asked only for the rest.
  scraper/wikipedia_sales.py; 25 list pages, fill-only, credited
  Wikipedia.
  **Layman:** RetroDB reads Wikipedia's free best-seller list for each console and fills in sales without any AI cost.
  Kind: feature.
  Source: user-request-2026-11-25.

- ✅ [PASS-59-181] **Console museum: three new presentations to choose from (UX, M).**
  - **Target**: three mockups of how the console museum could be
    presented, by Claude's own design; the user picks one.
  - **Mockups**: `docs/mockups/museum/`. Building waits for the pick.
  - **Status**: todo.
  - **Source**: user, 2026-10-29.

  ---
  User, 2026-11-25: do it before v4.0.0 (moved here from desktop
  milestone 3). Start by reviewing how the museum works today
  (routes/museum.py, templates/museum.html, museum_system.html; since
    split into templates/museum/), then
  three mockups. Consoles and peripherals shown in a 3D viewer like the
  cases: PASS-59-345.
  2026-11-26: museum reviewed (faults filed as PASS-59-346). The user
  chose to update the three 2026-10-29 mockups rather than start over:
  the app's normal look, and a turnable 3D console space on each
  console page. Waiting for the user's pick.
  User, 2026-11-30: keep all three. A switch on the Museum page lets
  each person pick Hall, Gallery or Encyclopedia, remembered per person;
  the hall is the default. Each view has its own console page too.
  Missing facts (year discontinued, units sold, launch price, main
  rival) are filled by the AI history writer and can be corrected by
  hand. Speed and memory numbers come from the stored cpu/ram text;
  family line from maker + generation. No spec (spec-format §1: one subsystem; new
  nullable columns nothing else reads; the per-person choice mirrors
  the screen-lines setting). Build one view at a time.
  State, 2026-11-30 (session break). Committed: 41ab350d (migration
  051 facts, save_museum_content, fill_missing_facts, POST
  /api/museum/facts/<id>, user_settings.museum_view) and 1702221d
  (services/museum_views.py). UNCOMMITTED in the tree, tests green
  (190): routes/museum.py renders museum/<view>.html and
  museum/<view>_system.html (_museum_view, _museum_entries,
  _library_stats; console page gets entry, life, family, before, after,
  rival, library); templates moved to templates/museum/hall.html and
  hall_system.html, shared pieces in templates/museum/_parts/ (history,
  specs, top_games, controllers, dialogs, view_switch, facts_editor);
  museum.js: data-museum-group/data-museum-item filter, setMuseumView,
  showHardwareTab, showInlineModel, facts editor; hardware-model.js
  show(url, {spin, focus}); lifespan_chart in museum_views (pass
  chart= from the route); empty static/css/pages/museum-views.css in
  build_css.py. Not done: hall.html must add view_switch, chart,
  genbar, data-museum-group/item, game counts; hall_system.html must
  add facts list, life timeline, In my library tab, before/after/rival
  links, Photo/3D tabs, Edit facts button + facts_editor include;
  gallery.html, gallery_system.html, encyclopedia.html,
  encyclopedia_system.html (until they exist ?view=gallery fails); CSS;
  i18n + all-locale translations; changelog line in every locale;
  browser check desktop + 375px; push. Models tab left out (needs new
  data; offer as its own item).
  User, 2026-11-30 (second session): people switch views freely (the
  switch on the Museum page and on every console page). Ship the WHOLE
  museum with the product, so a new install needs no download and no AI:
  history, summaries, top games, facts, controllers AND controller photos.
  Wherever logos, photos or the like show, add a note that trademarks and
  copyright material belong to their companies. Facts: use every method
  available, Wikipedia first.
  State, 2026-11-30 (later). Committed ffecc50c: data/museum_seed.json
  (191 consoles' text + facts checked on Wikipedia, 385 controllers),
  photos tracked in static/images/controllers/, services/museum_seed.py
  (fill at startup and after a scan), scripts/export_museum_seed.py
  (--facts FILE...), trademark_notice() macro on Systems page + About.
  Not pushed (5 local commits ahead). Owed, still UNCOMMITTED and as
  listed in the earlier state note: the views (hall/gallery/encyclopedia
  templates, route, museum.js, hardware-model.js, museum-views.css);
  put trademark_notice() on every museum page; the view switch on every
  console page too; translations/*.po were regenerated (pybabel update)
  but are uncommitted, with 9 new msgids untranslated (the notice + view
  strings); the changelog line for the shipped museum + views in every
  locale; browser check incl. the Systems page note. Controllers and
  peripherals research running: PASS-59-350. 3D for all: PASS-59-351.
  Shipped 2026-11-30: 692e47ff (Hall + view switch + shared parts), 231e996f
  (Gallery), 8dec685e (Encyclopedia), a28719de (translations, changelog in
  all 20 locales). trademark_notice() on every museum page; 3D credits
  name the trademark owners. Browser walk on a :5001 scratch copy, desktop
  and 375px: no overflow, no console errors; 3D tab, compare (4th tick
  refused), view remembered, gallery order all checked. Left out, as
  planned: the Models tab (needs per-model data; not filed yet). The
  Mega Drive's stored rival is "PC Engine"; the user may want the SNES.
  **Layman:** Three new looks for the console museum to choose from.
  Kind: implement.

- 🚧 [PASS-59-345] **The museum shows consoles and peripherals in a 3D viewer, as the game cases are (feature, L).**
  User, 2026-11-25: most hardware, accepting not all. Before v4.0.0,
  with the museum redesign (PASS-59-181). Open questions for research:
  where the 3D models come from (free licensed models, or built from
  photos as the cases are), how box-viewer.js could show a model it did
  not build, and which systems and peripherals are covered first.
  Research, 2026-11-26. Sources: Sketchfab is the only one found
  with real coverage under a licence a Patreon release can use. CC BY
  models exist for NES (Digital Heritage Australia scan of ACMI's
  console), Famicom, SNES, N64, PS1 (+DualShock), PS2, Mega Drive /
  Genesis, GameCube, Saturn, Master System, Atari 2600 and the Zapper;
  PS2 and NES licences re-checked through api.sketchfab.com. NC and ND
  models sit beside them, so check each. Sketchfab's download API needs
  each end user's own login, so download once by hand under CC BY,
  shrink, ship as GLB under static/, show author, licence and link.
  Console makers' logos are a separate question, not researched.
  Wikimedia Commons and Poly Haven: nothing useful; Smithsonian
  refused the fetch; Thingiverse/Printables mostly NC, untextured.
  Viewer: box-viewer.js is plain WebGL2; showing a GLB needs a small
  reader (header, JSON, binary chunk, indices, base-colour texture
  via a blob: URL, CCW winding, camera fit to the model's bounds).
  three.js (MIT) or model-viewer (Apache-2.0, ~475 KB) also fit the
  CSP if copied into static/js/vendor/. Draco/meshopt compression
  needs 'wasm-unsafe-eval', which the CSP lacks: ship uncompressed.
  Fallback for flat hardware with no model: a box with photo faces.
  Data: controllers has no model column; a model file plus author,
  licence and source URL fields would be needed.
  Shortlist, 2026-11-26 (Sketchfab API, downloadable, CC BY;
  no CC0 hit for any item). The 3d-assets MCP searches only Sketchfab's
  CC0 models, so it misses all of these; query api.sketchfab.com
  directly. BlenderKit "Royalty Free" models are not CC: not used.
  Sketchfab uid, author, faces:
  NES ffd427134d5e44b4850628030aa66236 Darren.Hogan 20k (with pad);
   scan alt c7e91cebc2d844089dc847471a4fdd94 digitalheritageaustralia.
  Famicom f00c88ca6216499ba05269c91f29bb04 digitalheritageaustralia 99k.
  SNES 459939cff0f3443b946adaf8b3d0d7b8 MannyRuiz 20k;
   alt cb62a1ddd75841e0a6b143e53c9240bd Druid_CZ 28k.
  N64 0bec1e1ed1bf4a96af858008b72437a3 JosephRohm 16k (with pad).
  PS1 96bed8283f2940d7bb4b1866ab0637a2 ecjhr0awipso 283k (shrink).
  PS2 b53f858aa1584229a7f906239fc158a2 Dolgov12 53k (with pad).
  Mega Drive d1487aa8b216490ba7c414b95531479e kaveshkoli3 63k.
  GameCube 34ca13c57463417b825cf72604eda75d LuisAR 9k.
  Saturn 12050d94b9264056968994a207e127fc evansharp 214k.
  Master System 0ec998c9b9de4e7f956cab56bbca3c0f dark_igorek 58k.
  Atari 2600 2024d933f6214117a399ad4287ede64d dark_igorek 64k.
  Pads: NES 5f85c2e259bd4ab5845d482ff4f1c039; SNES
  961d6215e3624c6eb861970acc953592; N64 8fb694b8c4bf4bbb8bc66f38503f4ffb;
  DualShock f7c2b63cb5dd430bab71ec7ff4c8620e; GameCube
  21983501bac64993ac09cdc7936ffdf2; Master System
  ee797386dafc4775b2c36b2bc0e93f0b; 2600 stick
  89630ecdba2d412591818a2611a539e5; Zapper 2a0e016f3deb40d3aebec797f3ac2bce.
  None found: Mega Drive pad, Saturn pad: build in Blender.
  Scenes holding console plus pads get split in Blender (CC BY allows
  changes; say so in the credit).
  User, 2026-11-26: a model showing a maker's logo carries an
  on-screen note that all logos and trademarks belong to the companies
  that own them (beside the CC BY credit, translated). Models we build go
  on Sketchfab under CC BY, without logos, each upload asked first.
  All 21 shortlisted models downloaded (licences rechecked: CC BY).
  Cleaning pass, 2026-11-26 (user: clean dirty models, glossy where
  the real one is, all text legible). Mega Drive, N64, PS2, NES pad and
  Famicom textures cleaned (grime wiped, labels kept) and given a flat
  glossy finish; floors, posters, game carts, cards and cases removed
  (other companies' game art). PS1 pad replaced: valdes1302
  7a0b576162e74490a925d10eaddcd14a, reduced to about 60k faces, symbols
  fixed. Atari joystick now cut from dark_igorek's 2600 model. Mega Drive
  and Saturn pads built from scratch in Blender (ours, CC BY, no logos).
  Each CC BY credit must say the model was changed. Known limit: the N64
  badge and other tiny print are only a few pixels tall in the source.
  Scripts are in the session scratch folder (build/); they move into
  scripts/ if the pipeline is kept. Next: shrink files (several are 8-10
  MB), then the GLB viewer.
  Shrink step (2026-11-26): the 21 cleaned models are copied, shrunk, to
  sketchfab/small/ (89 MB → 31 MB). Pictures are WebP at most 1024 px
  (EXT_texture_webp; the CSP already allows blob: images). There is no
  Draco, meshopt or quantization, so the box-viewer GLB reader needs only
  float attributes and WebP images. The PS1 shape is simplified to 30%
  of its triangles, with no visible change close up. The Saturn keeps
  its full shape (7 MB): simplifying it dented the lid by the reset
  button. build/webp2png.py turns WebP back to PNG for f3d previews.
  Re-run the shrink after any change from the review.
  Viewer step (2026-11-26): the 21 models ship in static/models/hardware/
  (models.json says which system folder or controller part number each
  shows; services/hardware_models.py matches them; CREDITS.md). A View in
  3D button on the museum system page's console picture and on matching
  controllers opens static/js/hardware-model.js, a WebGL2 GLB reader, with
  the CC BY credit, licence link and the trademark note (user's own pads:
  no note). retrodb.spec now bundles static/models. SNES model: inserted
  cartridge removed (game label art). User, 2026-11-26: N64 badge and
  GameCube lid text stay as they are. Open: the user's review of the models (2026-11-27: most look good,
  some need work; the user names which).
  Pads cut, 2026-11-27 (user's choice): NES, N64, PS2, GameCube, Atari
  2600, Master System and SNES now show the console alone; pads, cables,
  plugs and the PS2 memory card removed (clean_spec.json drop_nodes;
  CREDITS.md says so). The shrink needs --compress false: without it
  gltf-transform adds meshopt and quantization, which the viewer cannot
  read. Checked in hardware-model.js headless: all seven load, no errors. Placement follows PASS-59-181's pick.
  **Layman:** Turn a console or controller round in 3D in the museum, the way you can with game boxes.
  Kind: feature.
  Source: user-request-2026-11-25.

- ✅ [PASS-59-346] **Museum: admin buttons shown to everyone, an empty "Engine" filter, controller pictures from the user folder not shown.**
  - museum.html and museum_system.html show Generate All, Generate
    Content, Fetch All Images, Remove BG, Search and Upload to every
    user; only the API routes check for an admin.
  - The type filter offers "Engine"; `_get_system_type` in
    routes/museum.py never returns it.
  - routes/museum.py `_controller_image_file` finds a picture in
    IMAGE_PATH/controllers first (PASS-59-249), but museum_system.html
    always links static/images/controllers/, so a picture kept only in
    the user folder is a broken image. Read in the code, not seen run.
  Done 2026-11-27. Buttons calling the editor-only museum APIs now show
  to editors and admins only (the APIs are @editor_required, not admin).
  _get_system_type returns Engine for ENGINE_SYSTEMS. The third point was
  not a fault: app.py's /static/images/<path> route serves IMAGE_PATH
  first, and Flask picks it over the plain static route (checked with a
  stand-alone app). tests/test_pass59_346_museum.py: red 5, then green 7.
  **Layman:** Three small museum faults: buttons only admins can use show for everyone, one filter choice never finds anything, and some controller pictures may not appear.
  Kind: fix.
  Source: PASS-59-181 museum review, 2026-11-26.

- ✅ [PASS-59-347] **Translate the interface lines left in English in every language (i18n, S).**
  Found 2026-11-26 while translating PASS-59-345's lines:
  scripts/apply_po_translations.py reports 49 lines missing in each of
  the 20 human-translated catalogs (de shown: "No such system or
  emulator.", "Clear My Progress", "Select {name}", "Played in RetroDB:
  %(minutes)s min", ...). Most are fuzzy guesses from pybabel update,
  which Babel does not compile, so the page shows English. Fill them with
  apply_po_translations.py (exit 0 means none missing) before v4.0.0.
  Done 2026-11-27: the 49 lines filled in all 20 catalogs
  (apply_po_translations.py exit 0 each; no fuzzy or empty entry left).
  Each catalog's existing words reused; the "Build 3D Boxes" sentence
  names the translated button. xh and zu are best effort: a native
  speaker's check would help.
  **Layman:** Some newer buttons and messages still show in English when RetroDB is set to another language.
  Kind: chore.
  Source: claude-found-2026-11-26.

- ✅ [PASS-59-350] **Controllers and peripherals: every one findable for every console, shipped and kept up to date.**
  User, 2026-11-30. 129 of the 194 library systems had no controllers.
  Decisions (user, 2026-11-30):
  - Storage: keep the editable controllers table, but each shipped item
    gets a stable catalogue key and an "edited by you" mark (like
    facts_manual), so a later release corrects shipped items nobody
    edited; a kind (controller, light gun, other peripheral) so the
    museum shows Controllers and Peripherals apart.
  - Scope: everything findable - official, licensed and third-party.
  - Photos: wherever they can be found. Claude told the user a trademark
    note covers names and logos, not someone else's photo; so free photos
    (Wikimedia Commons, credited) first, web photos only where none,
    listed so the user can see the count.
  Research output: /mnt/Emulators/.claude/Scratchpad/RetroDB/periph_NN.json
  (one per helper batch). Then: migration (catalog_key, kind, edited,
  photo credit), museum_seed update, Controllers page edit marks,
  museum Peripherals tab, export, photos, translations, changelog.
  Research pass 1 done, 2026-11-30: periph_0..7.json cover all 191
  folders, 921 new items, 226 with a free Commons photo (URL, page,
  licence, author from the Commons API; nothing downloaded), 78 resting
  partly on the helper's memory (source "knowledge"; check them).
  Known faults to fix while merging: cross-console items filed under the
  wrong system (NES Zapper / Power Glove / R.O.B. under fds); duplicates
  across folders and against existing names (Capcom/Hori pads, Neo Geo
  stick, Sega multitaps); dos and pc identical; Game Boy Player and Super
  Game Boy listed as adapters; some photos matched by caption or file name
  only (TRS-80 keyboard, Thomson light pen, Game.com cable, Xbox 360 colour
  variants); 5 Commons licences unchecked (rate-limited). Gaps for pass 2:
  long articles read only to ~100k chars; Wikipedia only (no Sega Retro and
  similar fan wikis); Japanese computers (FM-7, X1, X68000, PC-88/98)
  need Japanese Wikipedia; most items still need a photo search. Helper
  scratch: p1w/, p2work/, mk6.py, cq6.py (delete after merging).
  Shipped 2026-11-30: 207e2e3c + b752b72f (migration 052: catalog_id,
  kind, edited, photo_credit, controllers_removed; seed corrects unedited
  items, adopts older copies by name; Edited badge; Peripherals tab/case/box;
  photo credits), 7299c1c8 (643 items, 135 Commons photos), 202268fe
  (translations, changelog). JSON field is catalog_id, not catalog_key:
  gitleaks reads "*_key" slugs as secrets. Seed now 1028 items (527
  controllers, 25 light guns, 476 peripherals); 383 with a photo, 135
  credited. Merge report: Scratchpad/RetroDB/periph_merge_report.md.
  Open points from the merge, for the user: Neo Geo Controller Pro vs
  shipped NEO-AEC stick, "Atari Joypad (2600 Jr)" vs shipped CX78, the
  shipped "Light Gun (CX70)" has a joystick description (the CX70 is a
  light pen); generic no-maker items kept ("Light pen", "Sound Sampler");
  19 memory items dropped though some are likely real (4 PS4 accessories,
  PC-FX backup memory, PC Engine mouse, CoCo mouse, Amstrad SSA-1).
  Follow-up: PASS-59-353.
  **Layman:** The museum lists every controller and add-on each console and computer had, with photos, and RetroDB updates can correct them.
  Kind: feature.
  Source: user-request-2026-11-30.

- 🚧 [PASS-59-351] **Museum: a 3D model viewer option for every console, controller and peripheral.**
  User, 2026-11-30: "Ideally, I want everything to have a 3D model
  viewer option." Today 11 consoles + 10 controllers (PASS-59-345, CC BY
  fan models, static/models/hardware/models.json). Most other items have
  no free model. Step 1: count, per item, whether the 3d-assets MCP finds
  a model with a shareable licence. Step 2: tell the user the count and
  the cost of building the rest from photos (memory: explain first, build
  after a yes; trademark note shown).
  User, 2026-11-30: our own models KEEP the real logos ("without the
  logo, the model isn't really worth much in terms of accuracy"), owners
  credited in the app and in each shared model's description.
  Needs PASS-59-350's item list first.
  User, 2026-11-30: every model we build ourselves is shared on every
  platform we can (Sketchfab and others that take free 3D models), CC BY
  4.0, real logos kept with the owners credited, for other people to use. Each upload is asked
  for first (it publishes outside the machine).
  Step 1 done, 2026-11-30. The 3d-assets MCP found nothing new (it
  searches only Sketchfab's CC0 models). Direct api.sketchfab.com search,
  one query per item, downloadable, CC0/CC BY/CC BY-SA, title naming the
  item (upper estimate): consoles 76 of 158 hardware folders, controllers
  95 of 527, peripherals 50 of 476, light guns 2 of 25; 14 queries failed.
  Sampled by eye: most console matches are the right machine, about 1 in 3
  controller and 1 in 4 peripheral matches are. Estimate worth checking:
  ~60 consoles, ~30-35 controllers, ~12 peripherals. Downloads need a
  Sketchfab login (PASS-59-345). Results:
  Scratchpad/RetroDB/models351/census.json (+ census.py). Waiting on the
  user's choice of how to go on.
  User, 2026-11-30: (1) Found Sketchfab models: "I will leave it to you"
  - Claude chose: Claude checks each candidate by its picture and gives
  the user a list of links; the user downloads them with their own
  Sketchfab account (no token). (2) Build our own: the 20 best-known
  items with no free model first, listed for the user, built one at a
  time in Blender from photos, each shown before use; real logos kept,
  owners credited, CC BY; each upload asked first.
  2026-11-30 step 2 done: picture check of 213 candidates; 55 items
  passed (52 distinct Sketchfab models, all CC BY except Xbox 360
  Controller and Steam Link, CC BY-SA). List with links:
  Scratchpad/RetroDB/models351/checked.md + checked.json. Given to the
  user to download with their own Sketchfab account; when they say where
  the files are, add them to static/models/hardware/models.json with
  credits. Step 3 list of 20 to build from photos, one at a time, shown
  before use: consoles Nintendo Switch, Wii, Wii U, Xbox, Xbox 360, Xbox
  One, Game Boy Advance, Nintendo DS, Game Gear, PC
  Engine/TurboGrafx-16, PS Vita, Sega CD, Atari 7800, Atari Jaguar;
  controllers DualSense, Xbox One Wireless Controller, Switch Pro
  Controller, Dreamcast Controller, The Duke, Wii U Pro Controller.
  Light guns: no free model passed.
  2026-11-30: all 52 checked models downloaded as .glb (223 MB) with the
  user's Sketchfab token to Scratchpad/RetroDB/models351/dl/<uid>.glb
  (uid → item in models351/checked.json). Next: render a preview of
  each, strip extras (monitors, drives, floors, cartridges) as the
  shipped models did, shrink textures to ≤1024 px WebP (gltf-transform),
  add to static/models/hardware/models.json + CREDITS.md (note:
  CREDITS.md says all CC BY 4.0; Xbox 360 Controller and Steam Link are
  CC BY-SA), show the user before shipping. The 3d-assets MCP can now
  download Sketchfab CC0/BY/BY-SA by id (local branch in the clone; see
  memory 3d-assets-mcp).
  2026-12-01: all 52 downloaded models prepared and added to static/models/hardware (models.json, CREDITS.md): 34 console/computer entries, 18 controller/peripheral entries; each matches only its own catalogue item. Extras cut in Blender by position; textures <=1024 px WebP; six very detailed ones simplified (gltf-transform). Fixes found on the way: see-through (BLEND) materials made solid (the viewer draws them solid anyway); Dreamcast shell set white; Steam Controller's tiled grain textures dropped (viewer reads no KHR_texture_transform); Virtual Boy and PS VR use sheared 3ds Max node matrices, which Blender and gltf-transform turn into broken move/turn/scale, so their world matrices are baked into the vertices (models351/scripts/bake.py). Xbox 360 pad starts small in the viewer (extra room in its bounds); not fixed. Credit line names CC BY-SA 4.0 for pad-xbox360 and steam-link (new msgid, all locales). All 52 drawn in the app viewer headless with no console errors.
  User decisions 2026-12-01: computers shown as machine and keyboard only (monitors, drives cut); "Light Gun (CX70)" renamed XG-1 Light Gun with a correct description (same catalog_id); Atari Joypad (2600 Jr) merged into the CX78 item (atari2600 link added); the Neo Geo pair stays separate until checked; other-site search (PASS-59-353) after these ship.
  Still open: user to look at the models before commit; Neo Geo model is the MVS arcade cabinet, not the AES home console. Then step 3 (20 models from photos).
  User, 2026-12-01: keep the MVS arcade cabinet as the Neo Geo model
  (RetroDB's Neo Geo games are the arcade sets). Step 2 (the 52
  Sketchfab models) committed. Next: step 3, the 20 models from photos,
  one at a time, each shown first; each upload asked first.
  User, 2026-12-01 (step 3): Wii built first (simplest shape). Console
  models are the console only, no controller beside it. Extra references
  allowed: Wikimedia Commons photos (front, back, sides) and published
  sizes, read only. Wii described and confirmed: white slab 44 x 157 x
  215.4 mm standing on edge, slot + blue strip, power/reset top, SD flap,
  GameCube flap on top side, ports at back, grey stand, real Wii logos.
  2026-12-01 step 3: Wii first draft built, waiting for the user's look.
  Files: Scratchpad/RetroDB/models351/step3/ (wii_tex.py draws front,
  back, top pictures; wii_build.py builds in blender-5.3; views.py
  renders 3 angles; refs_wii/ holds 6 public-domain Evan-Amos/M. P.
  Argall Commons photos + public-domain Wii.svg logo). wii/wii.glb
  passes check.py (1428 triangles). Stand is a grey tray plus a round
  clear plate (not a wedge). Not yet: app viewer check, models.json
  entry (test needs a non-Sketchfab credit form for our own models).
  User, 2026-12-01: Wii gets the visible real markings only: ATI badge
  and pressed-in Nintendo logo on the right side (public-domain Commons
  SVGs), side panel seam, faint moulded USB / SENSOR BAR labels on the
  back, vent 5x5. No model/serial/power label: on the RVL-001 it is on
  the bottom edge, hidden in the stand, and no photo exists to copy.
  User asks for labels and warning/power stickers wherever they are
  visible on later models: include them when a photo shows them clearly.
  User, 2026-12-01: models can be turned over, so every underside must be
  finished: labels, rubber feet, screws/screw covers, vents, battery and
  expansion covers, warranty seals, battery-compartment print, edge
  sockets/wheels, moulded text. Serials and barcodes are made up (real
  format/prefix, no real console's number). Wii: shown standing on its
  own feet with the grey stand beside it, so its bottom edge (label,
  3x5 vent, clock battery cover + screw, 4 feet; iFixit teardown 812
  step 1-2 photos) can be seen. Earlier note "no label" is superseded.
  2026-12-01: Wii draft 2 built (wii/wii.glb, 2468 triangles, passes
  check.py): bottom edge from the iFixit photo (label upside down as on
  the real one, made-up serial LU12345678, decorative barcode, fine print
  drawn as unreadable lines, vent 3x5, battery cover + screw, Nintendo
  panel, 5 rubber feet); console stands on its feet; stand beside it with
  an empty slot (slot depth/shape guessed: no photo of the empty stand).
  views.py renders a 2x2 sheet incl. an underneath view.
  2026-12-01: Wii shipped (dbd0bb01, pushed): static/models/hardware/wii.glb,
  models.json "ours" + new "logos" field (credit names Nintendo, AMD
  (ATI); new msgid in every locale), CREDITS.md row, changelog 46
  consoles + Wii sentence in all locales, test pins the owners line.
  Checked headless in the app viewer at 1280 and 375 px. Known: the app
  lights the clear stand plate bright white. Step-3 tools for the next
  19: Scratchpad/RetroDB/models351/step3/ (wii_tex.py, wii_build.py,
  views.py with an underneath view, walk_wii.py). Next: the other 19,
  one at a time, each explained and shown first, undersides finished.
  User, 2026-12-01: Wii U next, black 32GB (WUP-101(02)) as in the four
  public-domain Evan-Amos Commons photos (FL, BR, Bottom-FL, Bottom-BR;
  refs in models351/step3/refs_wiiu). Lying flat, no stand. Wii's clear
  stand plate to be tinted light grey (ships with the Wii U commit).
  Untracked static/images/controllers/659-666.webp are Atari 2600 photos
  added in the museum editor 2026-12-01 morning; 660 (Atari 2800
  All-in-One) and 663 (Atari Joypad 2600 Jr) are the same wrong picture
  (the whole 2600+ bundle). User: find proper photos for those two, then
  commit all eight.
  2026-12-01: Wii U shipped (user approved the renders):
  static/models/hardware/wiiu.glb (2184 triangles), models.json "ours" +
  logos Nintendo, HDMI Licensing Administrator; CREDITS.md row; changelog
  line now 47 consoles and names the Wii U, all 20 locales. Tools:
  models351/step3/wiiu_tex.py, wiiu_build.py, views_wiiu.py (adds a light
  from below for the underneath view), walk_hw.py <museum ids> (viewer
  walk on a :5001 scratch DB). Trap: Blender primitives bring their own
  UV map; planar_uv now removes it first. Wii stand plate tinted grey.
  Atari 2600 photos: 659, 661, 662, 664, 665, 666 shipped and named in
  data/museum_seed.json (no photo credit, like 248 other shipped photos);
  no free photo exists on Commons for the Atari 2800 controller or the
  2600 Jr joypad, so their wrong picture was removed from the live
  library (copies in models351/atari_wrong/). Next: the other 18.
  2026-12-01: Xbox One (2013, model 1540) described, user said build.
  Refs: models351/step3/refs_xone (4 Evan-Amos PD corner photos, PD
  Commons Xbox logos, iFixit 19718 bottom label/feet read only). Tools:
  xone_tex.py, xone_build.py, views_xone.py. Built 1312 triangles,
  check.py OK, test_hardware_models passes, app viewer at 1280 and 375 px
  with no console errors. Uncommitted in the tree: xboxone.glb,
  models.json "ours" + logos Microsoft, HDMI Licensing Administrator,
  CREDITS.md row, changelog 48 consoles + Xbox One named in all 21 files.
  Waiting for the user's look at the renders before commit.
  2026-12-01: Xbox One shipped (user approved; e846164b, pushed).
  static/models/hardware/xboxone.glb. Test-server setup for walk_hw.py:
  backup DB to step3/t/roms.db, strip PSN tokens, insert a viewer user
  with services.auth.hash_password, write its id to t/uid and its
  password into walk_hw.py; scratch DB deleted after. Next: the other 17;
  suggested next Atari 7800.
  2026-12-01: Atari 7800 (NTSC CX7800) described, user said build.
  Refs: models351/step3/refs_a7800 (Evan-Amos PD corner photos +
  Breakdown-06 underside; PD Commons Atari logos; size 279x216x76 mm from
  the Computer History Museum catalogue). Tools: a7800_tex.py,
  a7800_build.py (slot cut with a Blender boolean), views_a7800.py (adds a
  logo close-up). Built 1660 triangles, check.py OK, test_hardware_models
  passes, app viewer (museum id 18) at 1280 and 375 px, no console errors.
  Silver band darkened: the app lights it near-white. Uncommitted in the
  tree: atari7800.glb, models.json "ours" + logos Atari, CREDITS.md row,
  changelog 49 consoles + Atari 7800 named in all 21 files. Waiting for
  the user's look at the renders before commit.
  2026-12-02: Atari 7800 shipped (user approved; 6f912939).
  static/models/hardware/atari7800.glb. Next: the other 16, one at a
  time; suggested next Atari Jaguar.
  2026-12-02: Atari Jaguar (NTSC J8001) described, user said build.
  Refs: models351/step3/refs_jaguar (Evan-Amos PD Commons photos, PD
  Jaguar logo; underside read from The Liberator teardown photos, nothing
  copied; size 241x254x44 mm from the Computer History Museum). Tools:
  jag_tex.py, jag_build.py (top is a height map cut to the outline, with
  normals set from its slope), views_jag.py. Built 9513 triangles, 0.3 MB,
  check.py OK, test_hardware_models passes, app viewer (museum id 20) at
  1280 and 375 px, no console errors. Uncommitted in the tree:
  atarijaguar.glb, models.json "ours" + logos Atari, CREDITS.md row,
  changelog 50 consoles + Atari Jaguar named in all 21 files. Waiting for
  the user's look at the renders before commit.
  2026-12-02: Atari Jaguar shipped (user approved; 8c844805).
  static/models/hardware/atarijaguar.glb. Next: the other 15, one at a
  time, each described first and built after a yes.
  2026-12-02: user chose the original Xbox next; described, user said
  build. Refs: models351/step3/refs_xbox (10 Evan-Amos PD Commons
  photos: front, back, top, bottom, both sides, four corners;
  info.json).
  2026-12-02: Xbox (2001) built: size 320x259x91 mm (dimensions.com,
  size-charts.com). PD 2001 Xbox logos from Commons (refs_xbox). Tools:
  xbox_tex.py, xbox_build.py (dome height map with the four X dips cut
  by booleans; 21 fins per side over a vent recess), views_xbox.py (adds
  straight top, side, underneath views). 5294 triangles, 0.4 MB,
  check.py OK; test_hardware_models + changelog + locale tests 219
  passed. Uncommitted: static/models/hardware/xbox.glb, models.json
  "xbox" ours + logos Microsoft, CREDITS.md row, changelog 51 consoles +
  Xbox named in all 21 files. Scratch DB for walk_hw: t/roms.db, viewer
  uid 9; museum id 186. Next: app-viewer walk, then the user's look
  before commit.
  2026-12-02: Xbox shipped (user approved; f640e1ab).
  static/models/hardware/xbox.glb. App walk on museum 186 at 1280 and
  375 px, no console errors; the side shield shows silver in the app
  (the Blender preview lights it dark). Scratch DB deleted; settings,
  videos and controller images unchanged. Next: the other 14, one at a
  time, each described first and built after a yes.
  2026-12-02: user chose the Xbox 360 next; described, user said build
  (original white 2005 "Pro", lying flat). Refs: models351/step3/refs_x360
  (6 Evan-Amos PD Commons photos: four corners, back, flat with pad;
  PD Commons "Xbox 360 wordmark.svg" and "X Box 360 logo.svg"). Size
  309 x 258 x 83 mm (Microsoft's archived spec page: 310 x 80 x 260).
  User decision 2026-12-02: the Xbox 360 gets a model per outside
  redesign (Original 2005, S 2010, E 2013; the Elite is a colour, not a
  redesign), and so does the PS3 (original, Slim, Super Slim). Built one
  at a time, each described first. The console page gets a row of
  buttons under the viewer to switch versions; it lands with the
  Xbox 360 S. Other consoles' redesigns: noted on the roadmap, decided
  after this list is done.
  2026-12-02: Xbox 360 (original) built. Underside read from iFixit
  teardowns 1203 and 72725 (nothing copied): plain white with vent bands
  and a faint XBOX 360, four round feet; the product label is on the back,
  so the made-up serial is there. Tools: x360_tex.py, x360_build.py (body
  is a loft of rounded cross-sections; top and underside dip 4 mm; grey
  mesh caps; hard drive on the left end), views_x360.py, cl_x360.py
  (changelog line in every locale), walk_x360.sh (queued walk: server on
  the scratch DB, walk_hw.py 187, kill -9). 11688 triangles, 0.4 MB,
  check.py OK; test_hardware_models + i18n_longform + pass59_249 195
  passed. Uncommitted: static/models/hardware/xbox360.glb, models.json
  "xbox360" ours + logos Microsoft, CREDITS.md row, changelog 52
  consoles + Xbox 360 named in all 21 files. Scratch DB t/roms.db, viewer
  uid 9, museum id 187. App walk queued behind a demoreel machine hold
  (cc-job x360walk). Then the user's look before commit.
  2026-12-02: Xbox 360 (original) shipped (user approved; f1a6f145).
  static/models/hardware/xbox360.glb. App walk on museum 187 at 1280 and
  375 px, no console errors; scratch DB deleted; settings, videos and
  controller images unchanged. Next: Xbox 360 S (2010), described first,
  with the version buttons on the console page; then the Xbox 360 E;
  then the other 13, one at a time.
  2026-12-02: user asked to get reference photos for the downloaded
  (Sketchfab) models and fix each to match them. 71 downloaded models
  (pad-megadrive, pad-saturn and the 7 step-3 builds are ours).
  Work in Scratchpad/RetroDB/models351/fix: tools/views8.py (8 views),
  sheets/<key>.jpg, tools/commons.py (Commons photo fetch), BRIEF.md,
  batch1-6.txt; helpers write refs/<key>/ and findings/<key>.md. Next:
  show the user the findings, fix after a yes.
  2026-12-02: comparison done (findings/<key>.md): 11 good, 43 small
  fixes, 20 with big problems. X1 "red is wrong" finding dropped (a red
  X1 was sold). User decided 2026-12-02: big problems first, each shown
  before/after, then small fixes in batches; the 7 worst (Famicom, MSX,
  PS Move, Sharp X1, SG-1000, DualShock 3, Wii Remote) are rebuilt by us
  from photos, each described first. Patched models' credit says
  "modified for RetroDB"; CC BY-SA ones stay CC BY-SA.
  2026-12-02: 13 big-problem patches shipped (8560ef29, user approved
  the before/after sheets): gb, virtualboy, pad-xbox360, gamecube,
  power-glove, gameboy-camera, x68000, pad-mastersystem, ps3,
  gameandwatch (also turned 180 to face the viewer), zapper, snes-mouse,
  pad-ps1. User asked 2026-12-02 that ALL text on models be legible:
  test = tools/zoom4.py (viewer max zoom 4x, 900 px), redraw what fails;
  done for these 13. User decided: the "DualShock" model is the older
  pad, moved to pad-ps1.glb / Control Pad (SCPH-1010 / SCPH-1080); the
  DualShock gets a model we build. Tools and notes:
  models351/fix (FIX_BRIEF.md, LEGIBLE_BRIEF.md, fixes/<key>.md, tools/,
  work/*/L and leg/ decal scripts). Next: small-fix batches for the other
  models with findings (minor fixes + legibility check on each), then the
  8 rebuilds from photos (Famicom, MSX, PS Move, Sharp X1, SG-1000,
  DualShock 3, Wii Remote, DualShock), each described first.
  2026-12-02: small-fix batch started: the 40 downloaded models with
  "minor fixes" findings, in 5 helper groups (models351/fix/_grp00..04;
  Blender serialised with flock F/blender.lock). Each gets out/<key>.glb,
  ba/<key>.jpg, legible/<key>.jpg, fixes/<key>.md. Next: check every
  sheet, show the user, ship after a yes.
  2026-12-03: small-fix batch shipped (user approved the before/after
  sheets): 39 downloaded models patched from photos and every text area
  checked at 4x zoom; fixes/<key>.md in models351/fix. PS5 left as it
  is (its faults need a reshape). Partly done, rest needs new parts:
  ps1, saturn, vectrex, wiiu-gamepad. User decisions 2026-12-03: the
  SNES pad is the North American SNS-005; the Mega Drive is the
  European one (red band, label 1601-18); creator serials that may be
  real (PSP, TI-99) replaced with made-up ones. pad-3do laid flat to
  face the viewer. Six models keep 2048 px textures for their print
  (megadrive, pc, psp, ti99, trs80, zxspectrum). App walk: all 39 drawn
  on a :5001 scratch DB, no console errors. Next: the 8 rebuilds from
  photos (Famicom, MSX, PS Move, Sharp X1, SG-1000, DualShock 3, Wii
  Remote, DualShock), each described first; then the Xbox 360 S (with
  version buttons) and the step-3 items. The 11 "good" models have not
  had the 4x text check yet.
  2026-12-03: Famicom rebuild in progress (not shipped). Work in
  Scratchpad/RetroDB/models351/fam: fam_tex.py + fam_build.py (earlier
  versions *_v1..v4), famicom.glb, refs/ + refs2/ (Commons photos;
  logos.json), tools ortho.py (flat views, old scan at rot 336.5),
  photo_angle.py, zoom2.py, zoom_all.sh. Size from Nintendo's spec page:
  150 wide x 220 deep x 60 high. User reviews one issue at a time,
  photo crop beside render (memory model-review-one-issue-at-a-time).
  Done and accepted: front logo stripe ("close enough for now").
  Still to review one by one, all already changed once: controller
  lip (flange at the back), recessed back vent with ribs, three eject
  grooves (centre one with a raised lip), rounded front port tab,
  underside vents running front to back. Then ship (CREDITS.md,
  models.json ours + logos Nintendo, changelog line in all locales,
  app walk on :5001, commit, push), then the MSX.
  2026-12-03 Famicom state (later): power switch now a ridged hull
  (base, slopes to a flat ridge; old scan agrees), not yet confirmed by
  the user. Base rebuilt as a red tray with a wide front bevel (12.5 in,
  7 up, cut corners) and narrow side/back bevel; dark round rubber feet
  at x±65, y -88/+96; FOOT 1.2. Backup before the base: fam_build_v5.py.
  New reference: the user's own Famicom clone (DY-556, Taiwan), shell
  same as the Famicom except front ports/back sockets/stripe; photos
  /home/ants/Pictures/NES (set2/ = straight views). Fit tools in
  Scratchpad/RetroDB/nes: fitview.py (model body ortho, 4 px/mm, pads
  removed), fitsheet.py + bb.json (photo crops fitted to 150x220).
  Sheets: ~/Pictures/NES/base_compare.jpg, fit_1_top_under.jpg,
  fit_2_sides.jpg. Next, one at a time: side trays (black hole where
  pads come out), back vent (slanted ribs in a sloping hollow), sunken
  framed top panels + wider red lid further forward, power switch
  slot/moulded POWER text, then the old list (controller lip, eject
  grooves, front tab).
  2026-12-03 Famicom (later still): controller holders rebuilt from the
  user's sketch and photos: slot 12 mm deep (pad 14 mm, stands 2 mm
  proud), groove near the middle of the floor running up both end walls
  with rounded ends, pad has a ridge round all four sides 3-5.5 mm in
  from its back, slot ends curve into the floor. Sheets
  ~/Pictures/NES/holder_compare2..5.jpg; awaiting the user's OK.
  Black "hole" on the side was only a hard shadow in the preview
  renders. Backups fam_build_v6/v7a/v7b/v7c.py; review renders in
  fam/hold/ (fitview_ns.py, closeup_np.py, closeup_sh.py, photo_np.py,
  photo_big.py). Next, one at a time: eject grooves (yours: sunken
  frame, two flat plates with one slot between, not three black
  grooves), power switch (small tab in a slot inside a sunken POWER
  frame), then base, back vent, top panels, front tab. Possible: the
  real holder is ~128 mm long, pads are 120.
  2026-12-03 Famicom: holders got a thin upright groove in each
  inner wall (2 mm wide, 2 mm deep, top to floor, centred y -12, about
  a quarter back from the slot's front end), from the user's photo
  set2/20261203_122219.jpg. Sheet ~/Pictures/NES/holder_compare6.jpg;
  awaiting the user's OK. Backup before it: fam_build_v7d.py.
  2026-12-03 Famicom: holders ACCEPTED by the user (upright wall
  groove; at each slot end the top of the end wall from the groove's
  middle to the outer edge cut away, groove-deep, down to z 23 front /
  25.5 back, from the user's drawing). Eject slits now 1 mm (one at each
  lever end x±16..17, one in the middle), shape and painted floor both
  (fam_tex.py line for the slit floors); sheet
  ~/Pictures/NES/eject_compare1.jpg, awaiting OK. Backups
  fam_build_v7e/v7f.py, fam_tex_v5.py.
  2026-12-03 Famicom: eject slits (1 mm) ACCEPTED. Power switch
  ACCEPTED, rebuilt from the user's side-cut drawing
  (~/Pictures/ClaudePaste/paste_20261203_143154_623_264b8da3.png):
  sunken frame 1 mm (x -59.3..-20.8, y -86..-60), hole through a 3 mm
  top (x -41.3..-24.7, y -82.4..-64.3), red plate under it, switch in
  the OFF place (front): low steps front/back below the top, sloped
  ridge above it; POWER decal left of the hole. Sheet
  ~/Pictures/NES/power_compare3.jpg. Slice-render tool hold/section.py.
  Still open on the power area: POWER letters are printed grey, the
  user's are moulded; RESET keeps its old raised panel. Next, one at a
  time: base, back vent, top panels, front tab; then ship, then MSX.
  Backups fam_build_v7g/v7h.py.
  2026-12-03 Famicom base (awaiting the user's OK): underside keeps the
  real Famicom layout (not the clone's). User: vent centred on the front
  edge, slots wider (now 5 mm, sunk 3 mm, ending y 89 clear of the
  feet). Also, on my list the user approved: wide slope along both long
  sides (7 in, 6.5 up), raised panel centred behind the vent, smaller
  label (42x24), grey feet r6 at x±61.5, y -86/+97, FOOT 2.0. Sheet
  ~/Pictures/NES/base_compare3.jpg. Backups fam_build_v7i.py,
  fam_tex_v6.py.
  2026-12-03 Famicom base, round 2 (user: "much better"): vent now 17
  slits cut 3 mm up, so they run onto the front slant; six screw holes
  cut in the side slopes (x±70.5, y -92/-5/100); port cover moved onto
  the white front face above the base (30 wide, 1.5 proud, x -9..21,
  stops below the stripe). Sheet ~/Pictures/NES/base_compare4.jpg,
  awaiting OK. Seen, not yet raised: the real front has a much taller
  white band under the stripe. Backups fam_build_v7j.py, fam_tex_v7.py.
  2026-12-03 Famicom base, round 3 (user's crops): vent slits further
  apart (pitch 3.9, was 3.4); port cover now D-shaped like a VGA plug
  (wide top, slanted sides, rounded corners; d_tab in fam_build.py),
  x -9.5..27 under the C..E of COMPUTER, z BASE+0.4..SF+0.2. Sheet
  ~/Pictures/NES/base_compare5.jpg, awaiting OK. The cover can only be
  ~6 mm tall until the front's vertical white face is raised (real one
  is far taller, also in the user's side photo); that is the next item
  (front). Backups fam_build_v7k.py, fam_tex_v8.py.
  2026-12-03 Famicom base ACCEPTED by the user ("isn't 100% but good
  enough for now"), as on base_compare5.jpg. Next: front (raise the
  vertical white face under the stripe, then the port cover to its real
  height), back vent, top panels.
  2026-12-03 Famicom front ACCEPTED: the white shell was 9 mm
  too low (22 mm against 33 on the user's side photo and 31 on the old
  real scan, sheet ~/Pictures/NES/front_compare1.jpg). Whole shell
  raised: SF 26 (17 mm upright face under the stripe), ZDK 40, ZMID 47,
  ZB 41; eject lever and holder end-wall cuts moved with it; back
  labels and sockets left at their old heights (back is its own item).
  Port cover 12 mm tall, corners r 4, x -1.5..35 (user: rounder,
  further right); sheets front_compare2.jpg, cover_compare1.jpg.
  Backups fam_build_v7l.py (before the raise), fam_build_v7m.py. Next:
  check the pads, which now stand ~9 mm less above the deck; then back
  vent, top panels.
  2026-12-03 Famicom pads ACCEPTED at the raised height: holder
  floors GB 20.5, FW 22.5 (+9 with the shell), sheet
  ~/Pictures/NES/pads_height2.jpg. Eject slits now stop at y -11, before
  the upright step to the middle level (cut and painted floor, fam_tex
  Y(-11)); user's crops ~/Pictures/ClaudePaste/paste_20261203_151317_*
  and paste_20261203_151354_*; sheet slits_step1.jpg. User: "much
  better" but still not like the real part: "think of how it would work
  in real-world terms" (the lever slides in a sunken frame; photo shows
  a recessed frame with a dark gap at one end and a raised divider with
  a slot). OPEN, next session: study that photo, explain the real
  mechanism to the user first, then rebuild. Backups fam_build_v7n.py
  (before floors), fam_build_v7o.py (before slit stop), fam_tex_v9.py.
  Then: back vent, top panels, ship, MSX.
  2026-12-03 Famicom cords (the user raised this before the eject lever):
  each cord now leaves the TOP edge of its pad near the back end
  (black strain-relief boot), arches up and back, and drops into the
  grey ring at the back; it no longer comes out low and drags on the
  table. From the user's photo crop paste_20261203_151743_*. Sheet
  ~/Pictures/NES/cord_compare1.jpg, awaiting OK. Backup
  fam_build_v7p.py. Eject lever still open after this.
  2026-12-03 Famicom cords, round 2 (user: the cord comes out of the
  pad's SHORT end nearest the console's back, in the part standing above
  the holder): exit at y PY1, z FLOOR+PV-13, mid-thickness, black boot
  along Y; cord curves back and down into the ring. Sheet
  ~/Pictures/NES/cord_compare2.jpg, awaiting OK.
  2026-12-03 Famicom cords ACCEPTED by the user as on cord_compare2.jpg.
  Next: eject lever (explain the real mechanism first).
  2026-12-03 Famicom eject rebuilt as the real part works (explained to
  the user first, sheet eject_explain1.jpg; user: continue): a sunken
  track 2 mm deep (x ±18.5, y -67..-12) the lever slides back along,
  thin raised rim round it, 1 mm gaps along both walls, middle slot with
  a raised collar (2 mm walls, 1.4 high); lever stands in the track's
  front end (its rest place). From the user's top photo set2/122014 and
  crop paste_20261203_151354_*. Sheet ~/Pictures/NES/eject_compare2.jpg,
  awaiting OK. Backups fam_build_v7q.py, fam_tex_v10.py.
  2026-12-03 Famicom eject track ACCEPTED by the user ("looking good"),
  as on eject_compare2.jpg. Next: back vent, top panels (moulded POWER
  letters, RESET panel), then ship, then MSX.
  2026-12-03 Famicom back vent rebuilt (user: "try it, I'll correct"):
  back corners are now flat raised blocks at ZMID with a 7-in, 5-down
  bevel on the back edge; between them a channel x ±39 from y 54: flat
  floor ZMID-5 to y 72, then sloping to ZMID-11 at the back; vent pocket
  (35 long) and 15 ribs sit on that slope; fam_tex vent floor Y(73..108).
  Build fix: carve() now triangulates the shell before each cut (long
  n-gons made the exact cut leave the cutter's fins). Sheets
  ~/Pictures/NES/backvent_compare1.jpg (before), backvent_compare2.jpg,
  awaiting the user's corrections. Backups fam_build_v7r.py,
  fam_tex_v11.py. Seen, not done: the photo's corner blocks have
  slanted inner walls.
  2026-12-03 Famicom back vent ACCEPTED by the user ("looks good"),
  as on backvent_compare2.jpg. Next: top panels (moulded POWER letters,
  RESET panel), then ship, then MSX.
  2026-12-03 Famicom top panels, item 1 of 3 (order agreed with the
  user: RESET frame, raised letters, EJECT frame): RESET is now a sunken
  frame mirroring POWER (x 20.8..59.3, y -86..-60, 1 mm), button in a
  square hole on its inner side (x 26.4..42, y -82..-66, top 1.5 mm
  above the frame floor), RESET decal right of it; old raised panel
  gone. Sheets panels_compare1.jpg (before), reset_compare1.jpg,
  awaiting OK. Backup fam_build_v7s.py.
  2026-12-03 Famicom RESET frame ACCEPTED ("great, I like it"). Item 2,
  raised letters: POWER, RESET, EJECT are now 3D letters (Liberation
  Sans Bold, POWER 13.8 mm wide, 0.7 thick: raised() in fam_build.py),
  tops a cleaner white, sides dust-grey; POWER and RESET frame floors
  painted dustier (196,192,182) as on the photo so the words read at
  4x zoom. Grey printed decals removed. EJECT still faint until its
  frame and floor come (item 3). Sheet letters_compare1.jpg, awaiting
  OK. Backups fam_build_v7t.py, fam_tex_v12.py.
  2026-12-03 Famicom letters, round 2 (user: paint them grey like the
  old print, still moulded): letter tops now grey (104,100,94), sides
  dust-grey; all three words read clearly, EJECT too. Sheet
  letters_compare2.jpg, awaiting OK. Then item 3: the EJECT frame.
  2026-12-03 Famicom item 3, EJECT frame: sunk 1 mm like POWER and
  RESET (x ±18.5, y -86 to the track at -67, dusty floor in fam_tex),
  EJECT letters dropped onto it; thin raised walls (0.6 mm, x 18.5..20.8,
  y -86..-60) between the three frames. Sheet
  ~/Pictures/NES/eject_frame_compare1.jpg, awaiting OK (grey letters on
  letters_compare2.jpg also still awaiting OK). Backups
  fam_build_v7u.py, fam_tex_v13.py.
  2026-12-03 Famicom EJECT frame and grey raised letters ACCEPTED by the
  user, as on eject_frame_compare1.jpg. Famicom model done; next: ship
  it (CREDITS.md, models.json, changelog in all locales, app walk on
  :5001), then the MSX.
  2026-12-03 Famicom SHIPPED (commit b0ad3d1a): famicom.glb replaced
  (1.0 MB, 22012 triangles), models.json "ours" with Nintendo logos,
  CREDITS row, changelog list in all locales; 309 tests pass; museum 50
  viewer checked headless at 1280 and 375 px. Push queued behind other
  projects' quiet-machine jobs (cc-job fampush). Next: the MSX, rebuilt
  from photos the same way (photos from all sides first, explain, then
  build one issue at a time).
  2026-12-03 MSX rebuild started. The user approved the plan (Sony HitBit
  HB-75P; slot empty, flap closed). Size ~390 x 235 mm, from the 19 mm key
  pitch. Photos in models351/msx/ref (credits.txt; msx.org wiki w_*.jpg),
  sheet msx_photos.jpg. The left side has no photo: it stays plain. Next:
  the case and its three levels, shown photo beside render.
  2026-12-03 MSX: new method from the user. Build from the photos, then
  cold reviewers judge the renders against the photos, PASS/FAIL per area.
  Loop until every area passes, then show the user (memory
  model-cold-review-loop). First full build in models351/msx:
  msx_layout.py (positions measured on Hb75pa.jpg), msx_tex.py (prints),
  msx_build.py, views.py (renders r1/). Round 1 has three reviewers: top
  and keyboard; back and right side; shape, underside and left.
  2026-12-03 MSX cold-review loop: rounds 1 and 2 failed in all three
  areas (about 45, then about 50 points), and all are fixed. When reviewers
  contradict each other, the photo settles it: the cursor well does meet
  the keyboard well; the side seam is at the strip front (p3 crop). Review
  renders now use Cycles, because Eevee shadow aliasing read as jagged
  edges. Heavy renders go through cc-job and quiet-machine. Backups in
  msx/bak, patch scripts in msx/patches. Round 3 (renders r3/) is out.
  2026-12-03 MSX cold-review loop, rounds 3–7. Body, underside and left
  side passed in round 4. Top and back failed every round, but by round
  7 only on fine print detail. Reviewers often flip-flopped (cover tint,
  cord colour, clip pose, logo shape), so every contested point was
  settled on a photo crop. Recurring traps: w_Hb75pa is over-exposed, so
  judge colours relatively; the HB-75D chart plate is not on the P;
  loose parts vary in pose. Round-8 renders are in msx/r8 and the
  comparison sheet is msx/r/msx_r8_sheet.jpg, shown to the user for a
  judgement before more rounds.
  2026-12-04 PS Move rebuild started (user approved the plan: one
  CECH-ZCM1E standing upright, ball unlit, no wrist strap). Size 200 mm
  long with a 46 mm ball (Sony's manual: approx. 200 x 46 mm). Photos in
  models351/psmove/ref (Commons: PS_Move_2026_1-3 CC0, Evan-Amos PD front,
  William Hook Rear/Base CC BY-SA; PD Sony and PlayStation logo SVGs in
  psmove/logo). Tools: pm_tex.py, pm_build.py, pm_views.py (photo angles
  and close-ups), BRIEF.md for the cold reviewers. Round 1 (renders r1/)
  out to three reviewers: front; back; shape and ends.
  2026-12-04 PS Move (CECH-ZCM1E): cold-review loop passed every area by
  round 13 (front r6, bottom end r9, cap r11, back r13); 6 false
  reviewer claims overruled on photo crops/scripts. Build
  out/psmove.glb, 72k tris, 1.7 MB, 4x text OK. Sheet
  meas/psmove_sheet.jpg shown. User review found 3 issues still open,
  not shipped: (1) a seam visible in the photos is missing; (2)
  SELECT/START side buttons look smaller than in the photos; (3) the
  trigger does not curve up (hook) enough vs big_2. Fix them in a new
  session with the same cold-review loop, then ship. Scratch:
  /mnt/Emulators/.claude/Scratchpad/RetroDB/models351/psmove/
  (pm_build.py, pm_tex.py, pm_views.py, BRIEF.md, bak/).
  2026-12-04 PS Move, the user's three issues. (1) Seam: the side seam
  (front to back shell, cap seam to top ring, through SELECT/START),
  confirmed by the user on meas/seam_explain.jpg; now a real groove (G in
  pm_build: 0.2 mm gap + 1.2 mm bevel). (2) SELECT/START measured by
  script (meas_side.py, meas_proj.py): face 12.5 x 4.2, slot 14.5 x 5.8
  (was 14.6 x 4.0 in 15.4 x 4.8); words START 7.8, SELECT 9.6 mm long,
  2.4 tall. (3) Trigger: by script, big_1/big_2 were taken ~50/45 deg
  round, not the 35/30 the p1/p2 cameras used; at 30 deg the trigger hid
  behind the head. User decided (2026-12-04, sheet
  meas/trigger_explain.jpg): reshape, don't just raise; move p1/p2 to the
  fitted angles. Done by outline overlays (ovl.py): hood bulge 4.5 -> 2
  mm, trigger + slot + hollow 3 mm nearer the grip (TS), thick crest with
  a scooped ball-side face, crest ~6.7 mm proud, hollow wider (24).
  Backups bak/*_r14*, *_r15a-c. Round 15 (r15/) to cold review.
  2026-12-04 PS Move shipped (ef4a3b09) after rounds 15-31. Also added
  on the user's request: four screw holes with recessed Torx-like screws
  and the pinhole, moved to photo-measured places; domed bottom end; head
  narrowed to the front photo (43.7 vs 43.9 mm); slot ledge; MADE IN CHINA
  on the 5V line. The trigger hollow went back to round 28's smooth shape
  (user's choice); the last reviewers still failed the trigger (about 4 mm
  less side shows than in big_2, a gap behind it, faint creases) and the
  user signed it off as close enough. The user also judged the side seam
  a little too pronounced (G in pm_build): a candidate touch-up, not
  owed. Sheet meas/psmove_sheet_r31.jpg; 114k tris, 2.7 MB. Next model:
  Sharp X1, to be explained before building.
  2026-12-04 Sharp X1 explained to the user. User decided (2026-12-04):
  silver X1; collector and museum web photos may be used as reference
  only (nothing copied into the model), as for the MSX. Scope: main unit
  with its cassette deck and its keyboard, no monitor or disk drives;
  SHARP and X1 logos, readable keys, back ports, underside label with a
  made-up serial. Commons has one free photo (Sharp_X1_computer_set.jpg,
  CC BY 4.0, Darklanlan; in models351/fix/refs/x1/). Old model's faults:
  models351/fix/findings/x1.md. Work folder: models351/x1/. Next: gather
  reference photos, pick the exact model by its front, build, then the
  cold-review loop.
  2026-12-05 Sharp X1: the model is the silver CZ-800CS (1982), 390 x 390
  x 108 mm, keyboard 390 x 189 x 35 mm (eaw.app spec table; ja.wikipedia
  39 cm width). 37 reference photos in models351/x1/ref (credits.txt):
  Akiba PC Hotline (silver front, back, keyboard), Computing History
  (red), anniversary-net (white: panel, deck, keyboard), Yahoo! Auctions
  closed listings (underside, rating plate, sides, keyboard plate),
  Commons. Sheet x1/x1_photos.jpg. User decided (2026-12-05): build from
  these; back I/O slots closed with blank plates, as sold; keypad keys
  clean cream, not aged yellow.
  2026-12-05 X1 first build. Scratch models351/x1: x1_lay.py (every
  position, measured on grids of front_red_1, pcw_16, side_right_3,
  under_1, pcw_18 by grid.py), x1_logo.py (X1 outline logo traced on
  side_left_1, three closed strokes), x1_tex.py (all prints in one 4096
  atlas tex/x1_print.png + x1_uv.json; SHARP from the PD Commons SVG in
  x1/logo), x1_build.py (out/x1.glb, 1.5 MB; keyboard parts named "KB
  ..."), x1_views.py (19 views, Cycles via cc-job + quiet-machine),
  BRIEF.md for the cold reviewers. Round 1 renders in x1/r1, out to three
  reviewers: front/top/sides; back/underside; keyboard/cord. Unknown from
  photos: the left side (left plain, two screws).
  2026-12-05 Sharp X1 shipped (b6bbc182). Seven cold-review rounds
  (r1-r7 in models351/x1), disputes settled on full-size photo crops:
  top vents are 28 rows x 16 slots, long side to side (side_right_3 at
  full size; small copies misled two reviewers and me), now a fact in
  BRIEF.md. User approved from x1/x1_sheet.jpg. Viewer lesson: its
  alpha cut-out breaks fine vent holes into dots at a distance, and it
  draws BLEND as opaque; vent and arrow prints are opaque tiles in their
  surface colour. Checked: check.py 53139 tris 2.1 MB, 4x zoom of all
  print, pytest 4990 passed, app walk :5001 (museum 184) at 1280 and
  375 px. Next model: ask the user.
  2026-12-14: work has shipped (Sharp X1 b6bbc182, Xbox 360 2317f414;
  4.0.0 changelog: 52 consoles and computers, 28 controllers), so in
  progress, not planned.
  User, 2026-12-23: as many models as possible. The user expects Opus
  5.6 to be better at 3D shapes, so new models are built with it. This
  answers "Next model: ask the user": pick the next ones without asking.
  User, 2026-12-23: "For the museum, I would like all models built and shown
  off so as to be a proper museum for consoles / computers." So the goal is
  every real machine, not only the first 20. Of the museum's 191 systems, 53
  have a model. Sorted by Claude from data/museum_seed.json, still to build
  (* = in work or finished in Scratchpad/RetroDB/models351):
  - Handhelds (17): gba*, gamegear*, psvita*, nds, switch, ngp, ngpc,
    wonderswan, wonderswancolor, pokemini, ngage, gp32, supervision, gamate,
    megaduck, gmaster, arduboy.
  - Consoles (22): pcengine*, tg16, supergrafx, pcfx, 3do, colecovision,
    intellivision, atari5200, odyssey2, videopac, mark3, neogeocd, amigacd32,
    cdtv, cdimono1, gx4000, crvision, pv1000, scv, multivision, supracan,
    uzebox.
  - Add-ons shown on or beside their console (10): segacd/megacd, sega32x,
    pcenginecd, tg-cd, fds, n64dd, satellaview, atarijaguarcd, sgb, sufami.
  - Computers, machine and keyboard only (26): vic20, plus4, zx81, zxnext,
    electron, archimedes, atari800, atarixe, atarist, amiga600, amiga1200,
    adam, apple2gs, macintosh, dragon32 (also tanodragon), oric, samcoupe,
    spectravideo, moto, to8, msx2, msxturbor, fm7, fmtowns, pc88, pc98.
  - Arcade boards and cabinets (13): arcade, cps1, cps2, cps3, naomi,
    naomi2, naomigd, atomiswave, model2, model3, stv, triforce, type-x.
  Can share a model with a sister system once checked: megadrivejp,
  saturnjp, snesna, megacdjp, neogeocdjp, sega32xjp, sega32xna. The rest are
  software or services (scummvm, steam, pico8 and the like) with no machine
  to show.
  2026-12-23 state: PC Engine and Game Boy Advance finished and reviewed,
  not yet in the app; Game Gear awaits its last review; PS Vita failed its
  first review, fixes measured but not applied. Per-model state, shipping
  steps and next action: Scratchpad/RetroDB/models351/STATUS.md.
  2026-12-26: PC Engine and Game Boy Advance are in the app (54 consoles
  and computers). Next in models351/STATUS.md: Game Gear, PS Vita, DS
  and Switch, which wait for cold reviews; the user paused new review
  lanes until 31 December.
  2026-12-30: the user photographed their own Xbox One pad (Model 1537,
  121 photos) and DualSense (red, 79 photos; model it in the white pack-in
  colours). A Dreamcast pad follows. Xbox Series pad in build.
  2026-12-30: the user photographed their Dreamcast pad, its VMU and the VMU
  fitted in the pad (249 photos, every side and the plug). Build both, after
  the Xbox One pad.
  2026-12-31: Xbox Series pad built (six rounds) and compared with all five
  photos. Body, buttons, sticks and ports match; trigger and bumper need one
  repair pass before the cold reviews. DualSense next.
  2026-12-31: eight more in the app (59 consoles and computers, 31
  controllers and peripherals): Game Gear, PS Vita, Nintendo DS, Switch,
  Sega CD (alone, without a Genesis), Wii U Pro Controller, Switch Pro
  Controller and Xbox Series controller. ChatGPT workers now build and
  review, and the main session briefs, judges the pictures and merges
  (user, 2026-12-31). Lessons: open every model in the museum itself, not
  only in Blender; a repeated picture needs power-of-two sides, or the
  viewer shows false ribs. Next: DualSense (white), Xbox One pad (1537),
  Dreamcast pad with VMU; state in models351/STATUS.md.
  **Layman:** Every item in the museum can be turned and zoomed in 3D, not only the 21 that can today.
  Kind: feature.
  Source: user-request-2026-11-30.

- ✅ [PASS-59-352] **A BIOS folder setting: the Play button's RetroArch finds BIOS files however the folder is laid out.**
  User, 2026-11-30: BIOS files are in /mnt/Emulators/BIOS_Files/ (libretro
  layout: retroarch_system-libretro/<Maker - System>/<file>, 262 files;
  also PSX, PS2, PS3 Firmware, PS4 Reinstallation, RetroPieBIOS-master.zip).
  Today the player's system_directory is the user's own RetroArch's
  (services/player.py _user_system_dir), which holds 7 of them.
  Plan (user chose it, 2026-11-30): Settings > Paths gets a BIOS folder
  box with browse_button(); at launch, for the core's .info firmwareN_path
  entries (as emulator_adapters._retroarch_bios reads them), find each file
  by name anywhere under the folder and make it available at that path in
  a player-owned system folder (link, or copy where links fail, e.g.
  Windows); the BIOS check uses the same folder and names a missing file.
  Never write into the user's folder. Zips are not read. Comes after
  PASS-59-181 and PASS-59-350.
  Shipped 2026-11-30: e02d75a3 (services/player_bios.py, <profile>/system,
  Settings > Paths box, player's copy of the buildbot info.zip, BIOS status
  counts the folder for the player row, specs 64/91/81 amended), 30ff5554
  (translations). Found while building: the player's cores had no .info
  files at all, so its BIOS status was always "unknown"; now fetched once.
  Real check: 7 of 8 installed BIOS-needing cores fully served from
  /mnt/Emulators/BIOS_Files (same_cdi needs cdimono1.zip, absent). The user
  still has to set the folder in Settings; saving the box and a real launch
  were not exercised in-session.
  **Layman:** Point RetroDB at your BIOS collection once, and the built-in RetroArch uses it.
  Kind: feature.
  Source: user-request-2026-11-30.

- 📋 [PASS-59-353] **Controllers and peripherals, pass 2: photos for the rest, and the gaps pass 1 left.**
  Follows PASS-59-350 (2026-11-30). 508 of the 643 new items have no
  photo; 11 of them have a free Commons photo that Commons refused with
  HTTP 429 (gc memory card 59/251/1019, Ericsson Chatboard, Apple IIe
  Card, Sony JS-55, Arkanoid Vaus, torne, Satellaview, Nintendo Power
  cartridge, TI-99/4A joysticks, TI Peripheral Expansion Box, ZX81 16K RAM
  pack). User rule: free photos first (credited), web photos only where
  none, counted for the user. Gaps: long articles read only to ~100k
  chars; Wikipedia only (no Sega Retro or similar); Japanese computers
  (FM-7, X1, X68000, PC-88/98) need Japanese Wikipedia. Also the shipped
  controllers' 248 older photos carry no credit (from earlier web
  searches): find their source or a free replacement.
  2026-12-26: the 11 photos Commons had refused are in (657c015f), each
  credited; 146 items now have a free photo. About 497 still have none,
  and pass 1 found no free photo for them.
  Progress (2026-12-27): 53 more credited photos from a walk of the Wikimedia
  Commons hardware categories (a0760454); 193 of the 642 newer entries now
  have one. The walk ended early when Commons dropped the connection, after
  5,882 files. Turned down: wrong model, a remake, or no named photographer.
  Progress (2026-12-30): 9 more credited photos from 173 new Commons names
  (both Konami Justifiers, J-Cart, DS Rumble Pak and Memory Expansion Pak,
  Randnet modem, SK-1100 twice, TeraDrive keyboard). 193 of the 642 newer
  entries now carry a credit; the 193 given on 2026-12-27 counted six
  uncredited pictures. The TeraDrive keyboard is renamed HTR-2106, its real
  part number. The category walk now saves its place and can resume.
  Progress (2026-12-30, second batch): 114 more credited photos (935de7c2),
  from Openverse and Wikimedia Commons, each looked at beside its entry. 257 of
  the 642 newer entries now carry a credit. Turned down where the photo showed
  another product, such as the plain Circle Pad Pro for the XL one. Some older
  shipped entries that had no photo have one now too.
  2026-12-30: third batch, twelve more photos (Game Genie for Game Boy,
  CMD RAMLink, AMX Mouse, Mobile Adapter GB, Go!Cam and others), each
  looked at and credited. The Commons category walk is finished and its
  easy matches are used up. Left out: a Mockingboard photo (a modern
  remake) and a PSP camera photo whose model could not be told.
  **Layman:** More of the museum's controllers and add-ons get a picture, and consoles whose accessories were only half found get the rest.
  Kind: research.
  Source: user-request-2026-11-30.

- ✅ [PASS-59-354] **Duplicate library entries: imports stop adding them, a ROM Tools page finds and merges them.**
  Cause: normalize_title_for_dedup ran NFKD first, which turns ™ into
  "TM" and ℠ into "SM", so "HEAVY RAIN™" never matched "Heavy Rain" and
  the import added it again (stored with the sign stripped). Steps,
  decided by the user 2026-12-02: (1) strip the signs before NFKD;
  (2) remove ™ ® © ℠ from the names already stored (10 PSN games);
  (3) a Duplicate Entries page in ROM Tools listing same-title,
  same-system groups, with Merge: the kept game takes the other's
  trophies, play time, store ids and empty fields, then the other is
  removed. Nothing removed without the user choosing.
  2026-12-02: shipped. Fix 8e3756b3, page and migration 053 1abf2a06.
  The user's library held 13 such groups (PS3 CLZ+PSN pairs, Xbox CLZ+ROM
  pairs); merging them is the user's, on the new page. Incident: a dry
  run on a DB copy without RETRODB_IMAGE_PATH deleted the live box faces
  and scans of 7 duplicate-side games (6494 6509 6514 6663 6669 6672
  6681); each pair's kept entry has its own full set, so merging those
  pairs loses nothing. No backup existed.
  **Layman:** A game imported from Steam, Xbox or PlayStation with a ™ in its name no longer appears twice, and a new page finds doubles already there and joins each pair into one.
  Kind: fix.
  Source: user-request-2026-12-02.

- 📋 [PASS-59-355] **Museum: 3D models of other consoles' outside redesigns (PS2 Slim, PSone, Wii Mini, DS Lite, Mega Drive II, Game Boy Color and more).**
  User decision 2026-12-02: decide which redesigns to add after the
  PASS-59-351 list is done. The Xbox 360 and PS3 versions are already
  part of PASS-59-351, with the version buttons on the console page.
  Planned 2026-12-26 (the user asked for every considered item that can
  now be built). The tools, the viewer and the version buttons exist
  (PASS-59-351). First step: list the redesigns with the photos each needs,
  for the user to pick from; they said on 2026-12-02 to choose after the
  PASS-59-351 list is done.
  List for the user to pick from, 2026-12-26 (from general knowledge; each
  one's details are checked against photos before it is built).
  Recommended first ten: PSone, PS2 Slim, Game Boy Pocket, Game Boy
  Advance SP, DS Lite, NES top-loader, Mega Drive II, Atari 2600 Jr, Wii
  Mini, Xbox One S.
  Others: Master System II, Saturn model 2, Genesis 3, SNES Jr, AV Famicom,
  Game Boy Light, Game Boy Micro, DSi, 3DS XL, 2DS, Switch Lite, Switch
  OLED, PSP Go, PS Vita 2000, PS4 Slim, PS4 Pro, PS5 Slim, PS5 Pro, Xbox One
  X, Atari Lynx II, Intellivision II, Commodore 64C.
  Photos each needs: front, back, both sides, top, underside, and a sharp
  close-up of the label; a folding one also open and closed.
  Choice made: see the decisions below.
  2026-12-29 (user): not a chosen few but every version of every console we
  can, because this is a museum. Also wanted: a way to show how each console
  evolved, saying what changed in the case and in the hardware inside.
  Correction: the version buttons this item says exist are not in the app;
  services/hardware_models.py returns one model per console. The page that
  shows the versions is the next item.
  No longer waiting on a choice of models. Still open: before or after 4.0.0.
  User decision 2026-12-30: the 3D models of redesigns come after 4.0.0.
  **Layman:** A console that was redesigned could show each of its looks in 3D, not only the first one.
  Kind: feature.
  Source: user-request-2026-12-02.

- ✅ [PASS-59-356] **Museum: invite contributors to send detailed 3D models, credited by name.**
  Write a short public call (where models go, licence they must allow,
  how credit appears in CREDITS.md and the viewer). The wording and
  where it is posted need the user's OK before anything goes public.
  2026-12-03: wording approved by the user. Published as a
  CONTRIBUTING.md section (commit 1e55274d), pinned issue
  milnet01/RetroDB#37, and a request to the hub website session
  (message 2805) for a notice on the RetroDB page.
  **Layman:** People who build better console models can send them in, and their names go in the credits.
  Kind: feature.
  Source: user-request-2026-12-03.

- ✅ [PASS-59-360] **First-run setup and the starting admin account need closing up (security, MEDIUM).**
  - **Review type**: Codebase (review-code, verify-delivery and
    review-readability, 2026-12-07).
  - **Status**: shipped 2026-12-07 (9aeaecf8). Verified against the code on 2026-12-07.
  - **Kind**: security.
  - **Findings**: A01#1, A01#2, A02#1, A01#7
  - **Files**: app.py, services/database_init.py, routes/auth.py
  - **Details**: kept out of this public file on purpose. Evidence and
    fix per finding: `.review-reports/2026-12-07/close-findings-security-dataloss.json`
    (gitignored, local only).
  shipped 2026-12-07 (9aeaecf8). Setup done is read from the database
  too; admin login required; passwords kept as typed; admin/admin only
  into an empty users table. tests/test_pass59_360_setup_gate.py.
  **Layman:** Stops someone else on the network from taking over the admin account before or after setup.
  Kind: security.
  Source: review 2026-12-07.

- ✅ [PASS-59-361] **Sign-in and sign-out hardening (security, MEDIUM).**
  - **Review type**: Codebase (review-code, verify-delivery and
    review-readability, 2026-12-07).
  - **Status**: shipped 2026-12-07 (9aeaecf8). Verified against the code on 2026-12-07.
  - **Kind**: security.
  - **Findings**: A01#4, A01#5, VD-M1, A01#13, A01#10, A01#8, B05a#1,
    B05a#5, B05a#6
  - **Files**: routes/auth.py, app.py, templates/login.html,
    templates/force_change_password.html,
    templates/base.html
  - **Details**: kept out of this public file on purpose. Evidence and
    fix per finding: `.review-reports/2026-12-07/close-findings-security-dataloss.json`
    (gitignored, local only).
  shipped 2026-12-07 (9aeaecf8). Login needs the CSRF token; sign-out is
  a POST that ends the account on every device (user, 2026-12-07).
  B05a#1 dismissed: roles stay on the sign-in page (user, 2026-12-07).
  tests/test_pass59_361_signin.py.
  **Layman:** Signing out really signs you out, and other websites cannot sign you in or out.
  Kind: security.
  Source: review 2026-12-07.

- ✅ [PASS-59-362] **Keys, passwords and error text kept out of sight (security, LOW).**
  - **Review type**: Codebase (review-code, verify-delivery and
    review-readability, 2026-12-07).
  - **Status**: shipped 2026-12-07 (9aeaecf8). Verified against the code on 2026-12-07.
  - **Kind**: security.
  - **Findings**: A02#4, A14#7, A14#18, A09b#6, A04#7, B05b#8,
    B10a#13, L01-C02, A03#5, A12#10, A04#5, A04#6, A07#6
  - **Files**: services/atomic_io.py, routes/scraper.py,
    services/log_redactor.py, services/jobs/ra_sync.py,
    templates/_settings_tabs/scraping.html,
    templates/game_imports.html, app.py,
    services/jobs/bulk_scrape.py, routes/trophies.py,
    services/ra_sign_in.py, services/ra_standalone.py,
    routes/launch.py
  - **Details**: kept out of this public file on purpose. Evidence and
    fix per finding: `.review-reports/2026-12-07/close-findings-security-dataloss.json`
    (gitignored, local only).
  shipped 2026-12-07 (9aeaecf8). Owner-only settings files, wider
  redaction, passwords masked as ***, RA token clean-up, generic error
  text. tests/test_pass59_362_secrets.py.
  **Layman:** API keys, passwords and internal error text stay hidden from other people and from log files.
  Kind: security.
  Source: review 2026-12-07.

- ✅ [PASS-59-363] **Role checks: viewers cannot use what only editors and admins should (security, MEDIUM).**
  - **Review type**: Codebase (review-code, verify-delivery and
    review-readability, 2026-12-07).
  - **Status**: shipped 2026-12-07 (9aeaecf8). Verified against the code on 2026-12-07.
  - **Kind**: security.
  - **Findings**: A13#1, A11#8, A16#15, A07#12, A10#15
  - **Files**: routes/collections.py, routes/games_search.py,
    services/hltb_service.py, routes/emulators.py,
    routes/tools.py
  - **Details**: kept out of this public file on purpose. Evidence and
    fix per finding: `.review-reports/2026-12-07/close-findings-security-dataloss.json`
    (gitignored, local only).
  shipped 2026-12-07 (9aeaecf8). Viewers lose wishlist scrapes, scraper
  search and emulator paths; HLTB alternate titles capped. The buttons
  viewers still see are PASS-59-456 / PASS-59-669.
  tests/test_pass59_363_role_checks.py.
  **Layman:** Viewer accounts can no longer spend scraper allowances or see server settings.
  Kind: security.
  Source: review 2026-12-07.

- ✅ [PASS-59-364] **Untrusted input and downloaded files are checked before use (security, LOW).**
  - **Review type**: Codebase (review-code, verify-delivery and
    review-readability, 2026-12-07).
  - **Status**: shipped 2026-12-07 (9aeaecf8). Verified against the code on 2026-12-07.
  - **Kind**: security.
  - **Findings**: A05#1, A09a#3, A08#8, A03#12, A10#9, A09a#6, A09b#7,
    B10b#1, B05b#7, L08-C01, A12#11, A03#11, VD-L20,
    A10#16, A05#8, A03#2, A11#9
  - **Files**: services/game_media_service.py, scraper/scrape_esde.py,
    scraper/metadata_merger.py, services/jobs/base.py,
    scraper/rom_tools.py, scraper/scrape_rawg.py,
    scraper/scrape_xbox.py, templates/controllers.html,
    templates/settings.html, services/security.py,
    routes/trophies.py, routes/bulk_scrape.py,
    routes/tools.py, services/media_cleanup.py,
    routes/games.py
  - **Details**: kept out of this public file on purpose. Evidence and
    fix per finding: `.review-reports/2026-12-07/close-findings-security-dataloss.json`
    (gitignored, local only).
  shipped 2026-12-07 (9aeaecf8). All 20 findings fixed.
  tests/test_pass59_364_untrusted_input.py.
  **Layman:** Odd files, odd answers from outside services and hand-made requests can no longer slip past the checks.
  Kind: security.
  Source: review 2026-12-07.

- ✅ [PASS-59-365] **Release builds use only pinned, checked packages (security, MEDIUM).**
  - **Review type**: Codebase (review-code, verify-delivery and
    review-readability, 2026-12-07).
  - **Status**: shipped 2026-12-07 (9aeaecf8). Verified against the code on 2026-12-07.
  - **Kind**: security.
  - **Findings**: A06#12, B11#5, B11#13
  - **Files**: build_dist.py, .github/workflows/release.yml,
    .github/workflows/dependabot-lockfile.yml
  - **Details**: kept out of this public file on purpose. Evidence and
    fix per finding: `.review-reports/2026-12-07/close-findings-security-dataloss.json`
    (gitignored, local only).
  shipped 2026-12-07 (9aeaecf8). Hashed requirements-build.lock, signing
  in its own job, Dependabot job split. Runs for real only at the next
  release. tests/test_pass59_365_hashed_build.py.
  **Layman:** The downloadable app is built only from packages whose exact versions are checked.
  Kind: security.
  Source: review 2026-12-07.

- ✅ [PASS-59-366] **Restore and update never damage the library or settings (data loss, MEDIUM).**
  - **Review type**: Codebase (review-code, verify-delivery and
    review-readability, 2026-12-07).
  - **Status**: shipped 2026-12-07 (7b8fd1ae). Verified against the code on 2026-12-07.
  - **Kind**: review-fix.
  - **Findings** (id, place, what goes wrong):
    - A14#1 `routes/settings.py:397,424`: A restore from a folder
      whose name has # or ? replaces the live library DB with an empty
      one. Only the pre_restore copy recovers it.
    - A06#1 `updater_apply.py:281-285`: Anyone who kept API keys in
      config.py silently loses them on update, and the file loosens to
      0644.
    - A06#2 `services/updater.py:518`: Disk use grows by roughly 600
      MB to several GB per standalone update.
    - A06#7 `updater_apply.py:267-271, 524`: A torn manifest means
      later updates leave stale files behind. An error there skips the
      success status.
    - A06#8 `updater_apply.py:399`: An interrupted rollback can leave
      a torn roms.db, though the backup remains.
    - A02#12 `updater_apply.py:379`: After a power cut mid-update the
      pre-update DB copy might be absent. This is rare.
  - **Details**: evidence and fix per finding:
    `.review-reports/2026-12-07/close-findings-security-dataloss.json` (gitignored).
  shipped 2026-12-07 (7b8fd1ae). Restore opens the backup by an encoded
  URI and refuses one with no games table; config.py keeps the user's
  keys and mode; old rollback folders pruned; manifest and rollback
  restore written via rename. tests/test_pass59_366_restore_update.py.
  **Layman:** Restoring a backup or updating RetroDB can no longer wipe the library, lose keys or fill the disk.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-367] **Saving settings never wipes other saved settings (data loss, MEDIUM).**
  - **Review type**: Codebase (review-code, verify-delivery and
    review-readability, 2026-12-07).
  - **Status**: shipped 2026-12-07 (7b8fd1ae). Verified against the code on 2026-12-07.
  - **Kind**: review-fix.
  - **Findings** (id, place, what goes wrong):
    - A14#2 `routes/scraper.py:295`: Saving API keys in Settings
      silently deletes a hand-added remove.bg key and any field the
      form did not send.
    - L09-C05 `routes/scraper.py:295, 107-117`: Same root as A14#2.
    - A10#17 `routes/tools.py:127-140`: A damaged
      rom_tools_config.json is silently replaced by defaults on the
      next ROM Tools save.
    - A14#3 `services/scraper_settings_validators.py:145-148`: A
      crafted admin request can overwrite the stored keys with junk.
      The shipped page never sends the block.
    - A04#4 `services/jobs/platform_sync.py:43-46`: Only with a
      relocated data folder or a frozen build does Steam sync say the
      shared key is missing.
  - **Details**: evidence and fix per finding:
    `.review-reports/2026-12-07/close-findings-security-dataloss.json` (gitignored).
  shipped 2026-12-07 (7b8fd1ae). API-key save merges and masks removebg;
  scraper-settings never writes posted keys; a corrupt ROM Tools file
  refuses the save; Steam reads the configured settings file.
  tests/test_pass59_367_settings_saves.py.
  **Layman:** Saving one setting no longer deletes others, such as the remove.bg key.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-368] **Scraping never replaces good pictures or hand-typed data with worse (data loss, HIGH).**
  - **Review type**: Codebase (review-code, verify-delivery and
    review-readability, 2026-12-07).
  - **Status**: shipped 2026-12-07 (7b8fd1ae). Verified against the code on 2026-12-07.
  - **Kind**: review-fix.
  - **Findings** (id, place, what goes wrong):
    - A08#1 `scraper/metadata_merger.py:175-199`: A 200 reply that is
      not an image, such as ScreenScraper's NOMEDIA text, becomes a
      broken picture, video or manual. In Full Re-scrape it replaces
      the good file of the same name.
    - A08#2 `scraper/hybrid_scraper.py:1501 and 1938`: A Full
      Re-scrape while MobyGames is over its hourly limit permanently
      deletes that game's MobyGames box scans, and the 3D box then
      loses its inputs.
    - A09a#7 `scraper/scrape_esde.py:896`: A full disk or crash during
      an ES-DE copy leaves a truncated picture where good art was.
    - A05#5 `services/image_utils.py:627`: A phone photo uploaded with
      a rotation tag, a controller photo for example, shows sideways
      after the re-save.
    - A08#6 `scraper/hybrid_scraper.py:635-636`: A scrape resets a
      sort title the user typed, so the game moves in sorted lists.
      Locking the title is the only workaround.
    - A09a#12 `scraper/scrape_ai.py:1231-1235`: An AI reply that gives
      an object for a text field puts junk text in that field.
    - A09a#13 `scraper/scrape_ai.py:1286-1290`: An AI reply with an
      infinite count can abort validation of the whole reply instead
      of one field. I did not trace the caller, so how far it spreads
      is unconfirmed. This is rare.
    - L11-C04 `services/ai_fill.py:162-163 and 108-109`: Running AI
      Fill replaces a similar-games list the user typed by hand.
    - A09b#2 `scraper/scrape_screenscraper.py:875 and 918`: With
      rejected developer credentials, ScreenScraper lookups by file
      and by id fail every time, while name search still works.
  - **Details**: evidence and fix per finding:
    `.review-reports/2026-12-07/close-findings-security-dataloss.json` (gitignored).
  shipped 2026-12-07 (7b8fd1ae). Non-media replies refused before
  replace; box scans replaced per source; typed sort title and similar
  games kept; EXIF orientation kept; ScreenScraper retries without a
  refused dev login. tests/test_pass59_368_scrape_keeps_data.py.
  **Layman:** A scrape no longer deletes box scans, saves broken pictures or overwrites what you typed.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-369] **Edit dialogs never erase or invent data on save (data loss, HIGH).**
  - **Review type**: Codebase (review-code, verify-delivery and
    review-readability, 2026-12-07).
  - **Status**: shipped 2026-12-07 (7b8fd1ae). Verified against the code on 2026-12-07.
  - **Kind**: review-fix.
  - **Findings** (id, place, what goes wrong):
    - B02#1 `static/js/game-modals.js:1884 and 1910-1915`: Editing any
      unrelated field in the quick-edit dialog stamps 'Exclusive' on
      every game with no platform data, a made-up fact that also
      blocks AI fill from filling the field.
    - B06#2 `templates/game_detail.html:4023`: Saving any edit on the
      game page records 'Exclusive' for games with no platform data.
    - B02#2 `static/js/game-modals.js:1058`: Saving any edit on a game
      with a scraped region that is not in the dropdown silently
      erases its region.
    - B02#3 `static/js/all-games-controller.js:1789`: Open a game, run
      a bulk scrape, open and Save the same game: the old data
      overwrites what the scrape just filled in.
    - B06#4 `templates/game_detail.html:4386-4406`: A failed or slow
      emulator list quietly removes the per-game emulator choice when
      the user saves the edit.
    - B08#2 `templates/psn_trophy_detail.html:796-805`: Saving HLTB
      from the PSN trophy page wipes the game's HLTB link and player
      count.
    - B10b#2 `templates/controllers.html:995-1038`: If the GET fails
      (server restart, session expiry), one add or remove click
      replaces a console's whole default controller list.
    - B01#5 `static/js/main.js:1530`: Pressing g then d/s/l while an
      edit dialog has focus on a button (not a field) leaves the page
      and drops unsaved edits.
    - B06#9 `templates/game_detail.html:4861`: Rare: after Delete the
      user lands on a 404 for the removed game instead of the list.
    - B06#10 `templates/game_detail.html:5272`: Quickly switching the
      sort or filter in the filter-games dialog can show results for
      the wrong sort or filter.
    - B07#17 `templates/reports.html:1391-1396`: Cosmetic: one stale
      count flash in a reopened batch-rename dialog.
  - **Details**: evidence and fix per finding:
    `.review-reports/2026-12-07/close-findings-security-dataloss.json` (gitignored).
  shipped 2026-12-07 (7b8fd1ae). Blank platforms and off-list regions
  kept in both edit windows; edit cache dropped after bulk scrape;
  override, shortcuts, PSN HLTB, controller defaults, delete redirect
  and stale replies fixed. tests/test_pass59_369_edit_dialogs.py.
  **Layman:** Saving an edit no longer marks games 'Exclusive', clears regions or brings back old data.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-370] **ROM tools and renames keep files and game records in step (data loss, MEDIUM).**
  - **Review type**: Codebase (review-code, verify-delivery and
    review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Kind**: review-fix.
  - **Findings** (id, place, what goes wrong):
    - A10#2 `routes/tools.py:1248`: A duplicate delete frees the space
      but reports a failure. The game row is left pointing at a
      missing file, and Clean Missing ROMs will later remove it.
    - A10#3 `routes/tools.py:831`: Converting with Skip existing off
      can stop partway. The source is already deleted and its row
      dangles.
    - A10#8 `scraper/rom_tools.py:60`: A hand-made API call could
      destroy a CHD, and only if chdman accepts a CHD as input. The
      page never offers one.
    - A10#10 `scraper/rom_tools.py:144`: The spec misstates a
      destructive operation, so an admin or a future maintainer is
      misled.
    - A10#11 `scraper/rom_tools.py:143`: Nearly unreachable. A
      malformed cue could delete a playlist the user never wanted
      deleted.
    - A11#1 `routes/games_media.py:131`: A rename that hits a locked
      database can lose a game's whole metadata at the next cleanup.
    - A13#4 `routes/reports.py:787`: Renaming a playlist leaves its
      disc rows with dead paths, and Clean Missing ROMs can then
      delete them.
    - A13#7 `services/duplicate_entries.py:184`: A merge can make a
      game its own parent. Effect on the display is unknown.
    - A11#12 `routes/games.py:1352`: A failed bulk edit can leave the
      statuses changed but the other fields not. A hand-made request
      can write status rows for missing games.
    - A11#10 `routes/games.py:562`: Removing or replacing an image in
      the Edit form can delete a file a wishlist row still shows.
    - A11#11 `routes/games_media.py:175`: Another game that shares the
      screenshot file loses its picture. Shared files are rare but
      happen after merges.
    - A05#12 `services/jobs/webp_migrate.py:439`: A wishlist item that
      shares a game's picture file would show a broken image after the
      WebP migration. This is rare.
    - B09#1 `templates/archive_scanner.html:1311-1335`: Opening two
      archives in quick succession can show archive A's file list
      under B, so Remove Selected acts on the wrong archive. This
      needs unlucky timing.
    - B09#3 `templates/duplicate_finder.html:586-587`: A delete that
      partly fails (a playlist-listed disc, a bad path) reports
      success and the file just reappears after the rescan.
    - B09#13 `templates/archive_scanner.html:1426`: After a page
      reload the cleaned archive shows up in the results again until
      it is rescanned.
    - B09#14 `templates/screenshot_dedup.html:642-646`: Screenshots
      that could not be deleted are not reported; they return on the
      rescan.
  - **Details**: evidence and fix per finding:
    `.review-reports/2026-12-07/close-findings-security-dataloss.json` (gitignored).
  Shipped 2026-12-08 in 9a8f2c7a (Data loss batch 2). Every finding
  fixed, each with a red-then-green test; full suite 5237 passed.
  **Layman:** Deleting, converting or renaming ROMs no longer leaves games pointing at missing files.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-371] **Sync jobs never overwrite what you set by hand (data loss, MEDIUM).**
  - **Review type**: Codebase (review-code, verify-delivery and
    review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Kind**: review-fix.
  - **Findings** (id, place, what goes wrong):
    - A16#1 `services/hltb_service.py:424`: A hand-picked HLTB match
      can be wiped by Reject, or overwritten by Approve all, from an
      old queued row.
    - A03#6 `services/jobs/hltb_bulk.py:288-300`: A full HLTB re-run
      can erase a stored play time and un-approve a match you
      confirmed.
    - A12#6 `routes/trophies.py:1483`: A bulk PSN refresh wipes your
      renamed DLC groups and can leave a generic 'DLC'.
    - L06-C01 `services/jobs/psn_refresh.py:630,723`: Same as A12#6.
    - A13#2 `routes/platform_import.py:1019-1023`: Importing a PSN
      game you already linked by hand creates a duplicate game and
      re-points your trophies to it.
    - A04#12 `services/jobs/platform_sync.py:235-265`: One failed
      Steam schema call blanks stored achievement icons until the next
      good sync.
    - A09b#4 `scraper/scrape_steam.py:149-151 with
      services/jobs/platform_sync.py:236-269`: One failed schema call
      blanks a game's Steam achievement icons and descriptions until
      the next good sync.
    - A12#8 `routes/achievements.py:296-307`: RA numbers on a game
      also linked to Steam or Xbox stay labelled with that platform
      and drop out of RA totals.
    - A12#2 `routes/trophies.py:150-181, 197-200`: A network blip
      throws away a valid 10-day session and forces a fresh NPSSO
      login.
    - A12#13 `routes/trophies.py:552-554`: Two simultaneous rescans
      could give one of them a 500. Negligible.
    - A03#1 `services/jobs/base.py:264-277`: A trophy icon that failed
      once shows broken forever and is never re-fetched.
    - A03#4 `services/jobs/bulk_scrape.py:773-777, 839-849`: Stopping
      the app while jobs are queued can lose the next queued scrape or
      start it mid-shutdown.
    - A04#2 `services/jobs/ra_refresh.py:152`: After a restart,
      resuming both RA jobs runs them together against
      RetroAchievements and the same rows.
    - A03#13 `services/jobs/mame_names.py:101-104`: With few changed
      rows the write lock is held for the whole apply, and other
      writers wait.
  - **Details**: evidence and fix per finding:
    `.review-reports/2026-12-07/close-findings-security-dataloss.json` (gitignored).
  Review 2026-12-07 M1#3 (missing tests): the PSN avatar download also
  streams straight into its final file, so a failed download can cut the
  old good avatar short. Fix it with A03#1, and add the test M1#3 asks
  for.
  Shipped 2026-12-08 in 9a8f2c7a (Data loss batch 2). Every finding
  fixed, each with a red-then-green test; full suite 5237 passed.
  **Layman:** PlayStation, Steam, RetroAchievements and HLTB syncs keep your own edits and choices.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-372] **Museum and 3D box jobs never overwrite your photos, text or imports (data loss, MEDIUM).**
  - **Review type**: Codebase (review-code, verify-delivery and
    review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Kind**: review-fix.
  - **Findings** (id, place, what goes wrong):
    - A15#1 `services/museum_seed.py:74-75, 143-146`: A startup seed
      could overwrite a controller photo the user fetched or uploaded
      with the shipped one (source installs only).
    - A05#11 `services/jobs/museum_images.py:133`: A photo the user
      sets while the bulk fetch runs is overwritten, and the fetched
      photo is left unmarked as edited.
    - A15#3 `services/jobs/museum.py:611-627`: Regenerating a
      console's museum text can wipe its good history or summary when
      the AI gives only one.
    - A15#4 `routes/museum.py:666`: A full disk or crash while saving
      a controller photo leaves a broken picture.
    - A15#6 `routes/museum.py:692`: After a background removal,
      sibling controllers show a credited photo with no credit.
    - A15#7 `services/box3d/build.py:385-389 and 424`: An import with
      one lost face file is replaced by an auto-built box at the next
      scrape, and its other faces are deleted.
    - A15#9 `services/box3d/build.py:418-424 with
      services/box_faces.py:391`: An import saved during the build is
      overwritten. The window is a few seconds.
  - **Details**: evidence and fix per finding:
    `.review-reports/2026-12-07/close-findings-security-dataloss.json` (gitignored).
  Shipped 2026-12-08 in 9a8f2c7a (Data loss batch 2). Every finding
  fixed, each with a red-then-green test; full suite 5237 passed.
  **Layman:** Your own controller photos, museum text and imported 3D boxes stay as you left them.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-373] **Files are written safely, so a crash cannot leave them half-written (data loss, MEDIUM).**
  - **Review type**: Codebase (review-code, verify-delivery and
    review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Kind**: review-fix.
  - **Findings** (id, place, what goes wrong):
    - A07#3 `services/launch_resolver.py:172`: A crash or full disk
      during a VICE launch can wipe the user's RetroArch core-options
      file for that core.
    - A07#4 `services/player.py:215`: A crash mid-write loses the
      user's saved in-game settings. The next launch overwrites them
      with defaults, and an FBNeo cheat copy can be orphaned.
    - L18-C05 `services/player.py:246`: After a Reset, a stale FBNeo
      cheat file stays in the user's RetroArch folder.
    - A01#12 `routes/auth.py:657`: A failed avatar upload (disk full)
      can leave the current avatar broken.
    - B11#11 `scripts/apply_po_translations.py:107`: Maintainer-only.
      A crash can lose uncommitted translations.
    - A14#5 `routes/scrape_logs.py:166-170`: After today's log is
      deleted in the viewer, new log lines are lost until UTC midnight
      or a restart.
    - A05#6 `services/upscale_worker.py:125`: Stopping the server with
      Ctrl-C can leave a roughly 220 MB ROCm core dump. Nothing else
      breaks.
    - A05#10 `services/upscale_queue.py:161-165`: A picture a scrape
      saves during an upscale could be replaced by the older upscaled
      copy. The window is a few seconds.
    - B11#17 `scripts/export_museum_seed.py:82-85`: Rare duplicate
      museum catalog id in the shipped seed.
    - B11#19 `scripts/ci_local.sh:117`: Concurrent local gate runs on
      different commits can fail spuriously.
  - **Details**: evidence and fix per finding:
    `.review-reports/2026-12-07/close-findings-security-dataloss.json` (gitignored).
  Shipped 2026-12-08 in 9a8f2c7a (Data loss batch 2). Every finding
  fixed, each with a red-then-green test; full suite 5237 passed.
  **Layman:** A crash or full disk no longer leaves settings, emulator files or pictures broken.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-374] **Tests never touch the user's real emulator files or logs (test, HIGH).**
  - **Review type**: Test (review-tests 2026-12-07, theme T-1).
  - **Status**: shipped 2026-12-07 (64f6f836). Verified on 2026-12-07.
  - **Kind**: test.
  - **Findings**:
    - `tests/test_launch_resolver.py` keyboard-focus test (VICE row): sets
      no `HOME`, so `_merge_pad_defaults` can rewrite the user's real
      `~/.config/retroarch/config/VICE x64sc/VICE x64sc.opt`. The
      `_vice_launch` tests beside it do set `HOME`.
    - `tests/test_pass59_249_logging.py` `_written`: `CategoryFileHandler`
      opens today's real `logs/<category>_<date>.log` in its constructor,
      before the test swaps `_setup_handler`; the handler is never closed.
    - Same root, not shown to misfire: `test_cheats_store.py`,
      `test_cheats_standalone.py`, `test_cheats_api.py` (real `data/cheats`
      kept out only by a module patch), `test_pass59_248_hardening.py`,
      `test_player_install.py`; `test_units_sold.py` may use a real RA key.
  - **Fix shape**: `conftest.py` pins `HOME` and points `logs/` and
    `data/cheats` at the per-worker temp root, like the `RETRODB_*_PATH`
    pins; one safety-net test asserts it, as `test_media_path_isolation.py`
    does for media.
  Review 2026-12-07 lane findings with this root cause: L03#1, L10#2,
  L11#1, L13#2, L30#4. Details in
  .review-reports/2026-12-07/close-findings-review-tests-docs.json
  (local only).
  Fixed in 64f6f836 (2026-12-07): conftest pins HOME, the XDG folders
  and RETRODB_LOGS_DIR into the temp root and refuses a real cheat-store
  or player-profile path; app.py reads config.SCRAPER_SETTINGS_FILE;
  tests/test_real_files_isolation.py is the safety net. Full suite 5007
  passed; no real file changed during the run.
  **Layman:** Running the tests can no longer change your real RetroArch settings or add false lines to the app's logs.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-375] **Clear the 13 ESLint errors so the pre-push gate is green (chore, MEDIUM).**
  - **Review type**: Codebase (ESLint first run, 2026-12-07; added in
    1a134a9f).
  - **Status**: shipped 2026-12-08 (818b89f9). Verified on 2026-12-08: `npx eslint .` exits 0 (15 errors at fix time).
  - **Kind**: chore.
  - **Findings**: unused values or arguments in `achievements.js:124`,
    `all-games-controller.js:15`, `box-viewer.js:494` and `:1707`,
    `game-modals.js:272`, `:842` and `:947`, `theme.js:1013`,
    `toast-controller.js:355` and `:360`, `versions.js:142`; two `let`
    declarations in `case` blocks at `toast-controller.js:1432` and `:1436`.
  - **Check each**: an unused value can hide a bug (a result meant to be
    used). Read each before deleting it; rebuild the JS bundle after.
  **Layman:** Tidies 13 small slips in the page scripts that the new code checker flags, so changes can be pushed again.
  Kind: chore.
  Source: review 2026-12-07.

- ✅ [PASS-59-376] **Library page and Previous/Next stay fast on big libraries (performance, HIGH).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: PF01#2, PF01#6, PF01#7, PF01#3, PF01#8
  - **Files**: services/game_query.py, routes/games.py, services/image_utils.py,
      services/launch_resolver.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped 2026-12-08 (v4.0.0, open). Library count groups versions with
  COUNT(DISTINCT) instead of ranking: 390 ms to 30 ms on a 35,858-game
  scratch library; ids query 305 to 121 ms (same rows); Previous/Next
  548 to 153 ms (a window-function rewrite measured slower and was
  dropped); filter options one pass, 556 to 432 ms cold; Play checks
  read roots and systeminfo once per request; box-art folder listing
  kept until the folder changes (re-listed after a minute for
  FAT/network shares). PF01#10: the 3D box build inside a save measured
  about 450 ms and left as is. Tests:
  tests/test_pass59_376_list_speed.py, tests/test_game_query.py.
  **Layman:** The library list ranks, scans and lists far more than the hundred games on screen; trimming that keeps it quick at 30,000 games.
  Kind: perf.
  Source: review 2026-12-07.

- ✅ [PASS-59-377] **Images, the dashboard and the changelog load quickly (performance, HIGH).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: PF01#4, PF01#5, PF01#9
  - **Files**: app.py
  - **Fix needs a decision first**: PF01#5
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 22 (be8f8f42), 2026-12-10. games.last_scraped
  (migration 057, kept by triggers, indexed) feeds the dashboard list:
  about 110 ms to 0.07 ms on the live library copy. Image and static
  requests skip the user lookups and 404 plainly. Changelog uses
  CSafeLoader. Picture cache headers filed as PASS-59-719.
  **Layman:** Box images skip sign-in lookups, the landing page stops reading every game history, and the changelog parses faster after a restart.
  Kind: perf.
  Source: review 2026-12-07.

- ✅ [PASS-59-378] **Scraping a game and the alternate-titles backfill ask only the sources that matter (performance, HIGH).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: PF02#1, PF02#3, PF02#4, PF02#5, PF02#6, PF02#7
  - **Files**: scraper/hybrid_scraper.py, scraper/scraper_manager.py,
      scraper/match_scorer.py, services/jobs/alt_titles_backfill.py,
      services/jobs/bulk_scrape.py
  - **Fix needs a decision first**: PF02#1, PF02#5, PF02#6, PF02#7
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Batch 11 (2026-12-08). Fixed PF02#3 (alt-titles backfill asks IGDB and
  ScreenScraper only), PF02#4 (sequel check normalises the search title
  once), PF02#5 (bulk asks MobyGames only when no other source passes
  the match filter; user 2026-12-08), PF02#6 (no repeat fallback search
  for a source that found nothing for the same title; ES-DE, IGDB, RAWG
  only), PF02#7 (Fill Missing skips for 30 days a game whose last scrape
  filled nothing; user 2026-12-08). PF02#1 queued as PASS-59-689 (user
  chose measure first).
  Shipped 2026-12-08 in 8bd21c50 (Batch 11).
  **Layman:** Each scrape waits on slow sources and re-asks others; on a big library this adds hours. Several changes cut the waiting and the repeated requests.
  Kind: perf.
  Source: review 2026-12-07.

- ✅ [PASS-59-379] **Create M3U lists whole discs only, and two runs cannot clobber each other (bug, HIGH).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: A10#1, A10#4, A10#5
  - **Files**: scraper/rom_tools.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped 2026-12-10 in Batch 20 (62078a09): Create M3U and the
  multi-file check drop the tracks a .cue or .gdi in the archive names,
  so a one-disc archive is not multi-file and the playlist lists sheets
  only; the game folder is made before any clean-up can run, so a second
  run fails instead of clobbering; each CHD conversion writes its own
  temp file (tests/test_batch20_rom_tools.py, walked on :5001).
  **Layman:** Making a playlist from a disc archive stops listing the raw track files as separate discs, and running the tool twice at once can no longer delete a half-built game folder or keep a half-written disc file.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-380] **ROM tools stay fast on big libraries (performance, HIGH).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: PF06#3, PF06#6, PF06#7, PF06#8, PF06#9, PF06#10, PF06#11
  - **Files**: routes/tools.py, scraper/rom_tools.py
  - **Fix needs a decision first**: PF06#6, PF06#8, PF06#11
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped 2026-12-10 in Batch 20 (62078a09): Duplicate Finder and
  Screenshot Dedup hash only same-size files; one tree walk for the CHD
  and archive scans; the poll sends only new log lines; the delete reads
  each folder's playlists once; Screenshot Review scores on 3 threads
  (120 shots 7.6 s -> 2.9 s). The archive test step stays serial: a cold
  zip test spent 0.16 s of processor time in 5.2 s, waiting on the disk
  (PF06#6 dismissed on that measurement).
  **Layman:** Duplicate Finder, archive scan, CHD scan, screenshot tools and task polling do far less disk reading and repeat work on a library of tens of thousands of games.
  Kind: perf.
  Source: review 2026-12-07.

- ✅ [PASS-59-381] **Trophy and achievement syncs report what really happened and stop locking the database (bug, HIGH).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: A12#1, A12#3, A12#4, A12#5
  - **Files**: routes/trophies.py, routes/xbox_achievements.py,
      routes/steam_achievements.py, routes/achievements.py
  - **Fix needs a decision first**: A12#4
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 14 (a92d3e39), 2026-12-09. A12#1 PSN full sync
  commits each title before its icon download; A12#3 single PSN sync
  marks trophies_synced only after the trophy rows are saved, a failed
  fetch answers 502; A12#4 (user: say it failed) Xbox and Steam single
  syncs answer 502 on a failed fetch, Steam's 400 no-stats reply is
  no_stats; A12#5 an RA reply with no Achievements block is no answer.
  Tests: tests/test_pass59_381_sync_truth.py, seen red on the old code.
  **Layman:** A PSN sync can freeze other saves in the app, and several single-game syncs say "done" or "no achievements" when they failed or wiped progress.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-382] **Search and filters work on the achievements and Game Imports pages (bug, HIGH).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: B01#1, B01#2
  - **Files**: static/js/main.js, templates/game_imports.html,
      templates/achievements_system.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in 6048d0bc (Batch 7).
  **Layman:** A shared script replaces each page's own search function, so searching on those pages errors or does nothing.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-383] **Edit button and console RA refresh button recover after use (bug, HIGH).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: B02#4, B02#8
  - **Files**: static/js/game-modals.js, static/js/game-list.js, static/js/main.js
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped 2026-12-08 (v4.0.0, open). Edit fetches the game when its
  cache misses, so it reopens after a save; the console page Refresh RA
  button comes back when the job ends, and stays Queued while a queued
  refresh waits. Walked in a headless browser, old code then new.
  **Layman:** Edit does nothing after a save, and the RA button stays stuck on Running.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-384] **Keyboard users can use every dialog, the screenshot viewer and the scraper order list (accessibility, HIGH).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: B05a#2, B05a#3, B05b#1, B06#1, B06#12
  - **Files**: templates/setup.html, templates/base.html,
      templates/game_detail.html, templates/settings.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 18 (b03354ea), 2026-12-09.
  **Layman:** People who use only the keyboard can open screenshots, reorder scrapers and are never stuck in a message box.
  Kind: accessibility.
  Source: review 2026-12-07.

- ✅ [PASS-59-385] **The log viewer opens big logs without freezing (performance, HIGH).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: PF08#2, PF08#3, PF08#9, B03#7
  - **Files**: static/js/log-viewer.js
  - **Fix needs a decision first**: PF08#3
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 16 (6e11e599): newest 2,000 lines + Show older (user,
  2026-12-09); grouped view draws a session on open.
  **Layman:** Large scraping logs put hundreds of thousands of lines on the page at once.
  Kind: perf.
  Source: review 2026-12-07.

- ✅ [PASS-59-386] **Upgrading an old database cannot get stuck, and migrations are safe to run twice (data-loss, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: A02#2, A02#3, A02#8, A02#9
  - **Files**: services/migrations/scripts/007_psn_user_id.py,
      services/migrations/scripts/009_achievement_tables_user_id.py,
      services/migrations/scripts/020_player.py,
      services/migrations/scripts/027_games_ra_title.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 14 (a92d3e39), 2026-12-09. Migrations 009 and 007
  skip rows of deleted games (007 keeps the PSN row, clears the dead
  link); 020 checks is_player and 027 checks for a queued ra_refresh
  before adding one. Tests in tests/test_pass59_migrations_dataloss.py,
  seen red on the old code.
  **Layman:** An old library with leftover rows for deleted games could fail every start-up after an upgrade; this makes the upgrade skip those rows and tidies two re-run slips.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-387] **Editor actions do not make people wait as long (performance, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: PF01#1, PF01#10
  - **Files**: routes/games_search.py, scraper/scraper_manager.py, routes/games.py
  - **Fix needs a decision first**: PF01#1, PF01#10
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped 2026-12-08 (v4.0.0, open). The editor match search waits at
  most 5 s (SEARCH_DEADLINE_S) and names the sources still searching;
  scrape jobs still wait for every source. A late source still spends
  its request allowance. Tests:
  tests/test_pass59_387_search_deadline.py.
  **Layman:** The online game search waits for its slowest source and a case change redraws the 3D box during the save; both could be made to respond sooner.
  Kind: perf.
  Source: review 2026-12-07.

- ✅ [PASS-59-388] **RetroAchievements sync never zeroes saved progress and keeps its queue honest (data loss, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: A04#1, A04#8, A04#9, A04#10, A04#11, PF05#11
  - **Files**: services/jobs/ra_sync.py, routes/ra_sync.py,
      services/jobs/ra_queue.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 30 (ce8eb60b), 2026-12-12. A04#1 a 200 reply without
  NumAchievements fails and writes nothing; A04#8 queued and resumed
  syncs skip bonus discs; PF05#11 one requests.Session per run; A04#9
  RAQueue.submit checks and starts under the queue lock (refresh routes
  and the per-system sync route); A04#10 cancel answers 404 once
  started; A04#11 the queued row is written outside the lock. Tests red
  first: tests/test_pass59_batch30_ra_ai.py.
  **Layman:** A bad reply from RetroAchievements could wipe a game's saved achievement progress; the queue could also start two jobs or say a running job was cancelled.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-389] **Steam and PlayStation syncs no longer lock the database during downloads (performance, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: A04#3, PF05#3, PF05#4, PF05#5
  - **Files**: services/jobs/platform_sync.py, routes/trophies.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 30 (ce8eb60b), 2026-12-12. A04#3/PF05#3 the Steam
  schema is fetched before the game's first write; PF05#5 a single-game
  PSN sync downloads trophy icons four at a time after the loop
  (_download_trophy_icons). PF05#4 was already fixed by a92d3e39. Tests
  red first: tests/test_pass59_batch30_trophies.py.
  **Layman:** While Steam or PlayStation syncs download images or schemas, the rest of the app can stall; the downloads move outside the saving step.
  Kind: perf.
  Source: review 2026-12-07.

- ✅ [PASS-59-390] **PlayStation refresh skips needless calls and waits, and records a cancel as a cancel (performance, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: A04#13, PF05#8, PF05#9, PF05#14
  - **Files**: services/jobs/psn_refresh.py, routes/trophies.py
  - **Fix needs a decision first**: PF05#8
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 30 (ce8eb60b), 2026-12-12. A04#13 a cancel or
  shutdown during the title fetch is cancelled or interrupted, not
  failed; PF05#8 (user, 2026-12-12: skip when no DLC)
  trophy_groups_summary runs only when a trophy has a non-default group;
  PF05#14 no wait on a skip; PF05#9 _PsnLinkIndex built once per sync.
  Tests red first: tests/test_pass59_batch30_trophies.py.
  **Layman:** The PlayStation refresh makes an extra call and pauses for games that need neither, and a cancel at the start looks like a failure.
  Kind: perf.
  Source: review 2026-12-07.

- ✅ [PASS-59-391] **Bulk scrape bookkeeping stays cheap on big libraries (performance, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: PF02#2, PF02#8, PF02#10, PF02#12
  - **Files**: services/jobs/bulk_scrape.py, scraper/hybrid_scraper.py
  - **Fix needs a decision first**: PF02#10, PF02#12
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 30 (ce8eb60b), 2026-12-12. PF02#2 outcome_summary
  counts kept in memory, dropped on record or clear and re-read after
  SUMMARY_MAX_AGE (30 s); PF02#8 skipped games stamp and record on the
  worker connection. PF02#10 and PF02#12 left unchanged (user,
  2026-12-12: small at household size). Tests red first:
  tests/test_pass59_batch30_images_scrape.py.
  **Layman:** Status polling and skipped games open many database connections, and ROMs are re-read each scrape; cheaper bookkeeping keeps long runs smooth.
  Kind: perf.
  Source: review 2026-12-07.

- ✅ [PASS-59-392] **Achievement and trophy pages open fast on big libraries (performance, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: PF05#1, PF05#2, PF05#10
  - **Files**: routes/achievements.py, routes/trophies.py
  - **Fix needs a decision first**: PF05#1, PF05#10
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 14 (a92d3e39), 2026-12-09. PF05#1 profiled: warm
  queries ~45 ms; the slow first visit was reading game rows from disk.
  Migration 056 adds a partial covering index (idx_games_ra_linked), and
  overall totals are summed from the per-system rows. PF05#10 (user:
  shorter wait) the game RA page waits 8 s, no retry. PF05#2 /trophies
  builds exact-title lookups once and reads only the card columns.
  **Layman:** The achievements pages rescan the whole library and wait for RetroAchievements on every visit; profiling then fixing keeps them quick.
  Kind: perf.
  Source: review 2026-12-07.

- ✅ [PASS-59-393] **RetroAchievements refresh, Xbox sync and museum generation do less repeated work (performance, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: PF05#6, PF05#7, PF05#12, PF05#13
  - **Files**: services/achievement_linking.py, services/jobs/platform_sync.py,
      routes/museum.py
  - **Fix needs a decision first**: PF05#12
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 14 (a92d3e39), 2026-12-09. PF05#6 _RaIndex per
  console list (3.7 s to 0.14 s on 400 x 4000, same matches); PF05#7
  file_md5 skips the CRC read; PF05#12 (user: skip unchanged) one
  title-history call, synced games with matching counts skipped; PF05#13
  with_top_games runs the two museum AI calls side by side. Follow-up:
  PASS-59-706 (confirm OpenXBL's title history carries the counts). Trade-off:
  when the history call fails, the top-games call has already been paid for.
  **Layman:** Refreshing RetroAchievements links rebuilds lists and reads each ROM twice; Xbox and museum jobs also repeat avoidable calls.
  Kind: perf.
  Source: review 2026-12-07.

- ✅ [PASS-59-394] **Picture upscaling and background removal stay within memory (bug, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: A05#2, PF04#3, A05#3, PF04#4
  - **Files**: services/image_utils.py, services/rembg_worker.py,
      services/upscale_worker.py
  - **Fix needs a decision first**: PF04#4
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 25 (4ebb6a69), 2026-12-11. The 4x upscale canvas
  is uint8 and an output past 64 MP uses Lanczos; the rembg helper uses
  the server pixel cap; a museum cut-out is enlarged with Lanczos so the
  upscale helper is not loaded beside rembg (user's decision, 2026-12-11).
  **Layman:** One huge or very stretched picture can use up the computer's memory while it is being enlarged or having its background removed.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-395] **Bulk image jobs and the upscale queue waste less work and go easy on games (performance, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: PF04#1, PF04#2, PF04#5, PF04#6, PF04#8, PF04#9
  - **Files**: services/jobs/image_resize.py, services/image_utils.py,
      services/upscale_queue.py, services/jobs/box_build.py,
      scraper/image_dedup.py
  - **Fix needs a decision first**: PF04#1, PF04#5
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 30 (ce8eb60b), 2026-12-12. PF04#1 header_height_ratio
  skips in-band pictures without decoding (controllers and hardware
  still decode for the crop); PF04#2 no format fix before a certain
  re-save; PF04#5 (user, 2026-12-12: low priority, fewer threads, no
  pause) ONNX capped at half the cores, helper at niceness 10 or
  below-normal on Windows; PF04#6 box_scans/cutout_tried/ markers;
  PF04#8 variants rebuilt only when needed. PF04#9 was already fixed
  (PASS-59-412). Spec: docs/specs/image-pipeline.md (9cef6094).
  **Layman:** Image jobs decode pictures they do not need to change and can slow a game being played.
  Kind: perf.
  Source: review 2026-12-07.

- ✅ [PASS-59-396] **Library page, delete and cleanup stay fast on big libraries (performance, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: PF04#7, PF04#10, PF04#11, PF04#12
  - **Files**: services/image_utils.py, services/media_cleanup.py, routes/games.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 25 (4ebb6a69), 2026-12-11. A delete or merge
  reads only rows that may name its files (names_still_used). PF04#7 and
  PF04#11 were already fixed by PASS-59-376 and PASS-59-676. PF04#12
  dismissed: the page after a save shows the box, so it is built first.
  **Layman:** Several everyday actions read the whole library or whole folders each time.
  Kind: perf.
  Source: review 2026-12-07.

- ✅ [PASS-59-397] **3D boxes keep your case choice, update with region and survive bad box files (bug, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: A15#2, A15#8, A15#10, A15#11, A15#13
  - **Files**: services/box3d/build.py, services/box3d/cut3d.py,
      services/box3d/jewel.py, services/box_faces.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 25 (4ebb6a69), 2026-12-11. A hand- or rule-picked
  case is kept; a region change rebuilds; a full wrap is always split;
  cut3d works at twice the face height; bad box files and unencodable
  faces give a clear refusal.
  **Layman:** The 3D box builder overrides a case you picked and misses a few updates and bad inputs.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-398] **Museum photo and facts screens report failures honestly (bug, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: A15#5, A15#15, A15#16, A15#17
  - **Files**: routes/museum.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped 2026-12-11 in Batch 27 (c85b67d1). A15#5: Remove BG answers
  502 when nothing was removed and leaves the photo unmarked as edited;
  an upload keeps its background with a warning. A15#15: a non-object
  facts body is 400, units sold over UNITS_SOLD_MAX is 422. A15#17: a
  failed clean-up is logged. A15#16 was already fixed. Tests red first.
  **Layman:** Background removal can claim success when it did nothing, and some bad requests give server errors.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-399] **3D viewers and the Edit window use less graphics memory and fewer requests (performance, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: PF08#1, PF08#4, PF08#5, PF08#6, PF08#7, PF08#8
  - **Files**: static/js/hardware-model.js, static/js/box-viewer.js,
      static/js/game-modals.js
  - **Fix needs a decision first**: PF08#5, PF08#7
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped 2026-12-08 (v4.0.0, open). The open box strip shows small
  copies (box_scans/thumbs/, made on first ask, deleted with their scan,
  swept as orphans; links refused): 77 KB to 10.8 KB per picture. The
  hardware model stops spinning off screen and loads are ticketed. Edit
  loads Gameplay and Technical lists on first tab show (6 requests on
  open to 0). PF08#4 and PF08#7 left unchanged, not measured. Tests:
  tests/test_pass59_399_scan_thumbs.py.
  **Layman:** The spinning console model never rests, and the box viewer and Edit window do work for parts you are not looking at.
  Kind: perf.
  Source: review 2026-12-07.

- ✅ [PASS-59-400] **A failed or interrupted update cleans up after itself (bug, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: A06#3, A06#4, A06#5, A06#6, A06#13
  - **Files**: updater_apply.py, services/updater.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 28 (d64b2275): a half-done copy is undone, a failed
  download leaves nothing, a plan missing a key is refused and recorded,
  a future check stamp is stale, update.log rotates (A06#3-6, A06#13).
  **Layman:** If an update runs out of disk or fails, it no longer leaves half-written files or huge leftovers behind, and a damaged status file cannot break the check.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-401] **Progress buttons and long requests tell the truth and recover (bug, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: B04#1, B04#2, B04#3, B04#4, B04#8, B04#9
  - **Files**: static/js/achievements.js, static/js/versions.js,
      static/js/updates.js, static/js/ai-fill-bulk.js
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 14 (a92d3e39), 2026-12-09. B04#1, #3, #4
  achievements.js pollStatus reads current, reports failed or cancelled,
  retries a lost poll and gives the button back after five; B04#2
  versions.js 120 s signal; B04#8 updates.js retries a lost download
  poll; B04#9 ai-fill-bulk.js re-enables Run. Walked headless on a :5001
  scratch copy.
  **Layman:** The RetroAchievements sync shows real progress, reports failure as failure, and the Sync, update and AI buttons come back after a hiccup; the AI summary is given enough time.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-402] **Normalisation page applies only what the user chose (bug, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: B04#5, B04#6
  - **Files**: static/js/settings-page.js
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 18 (b03354ea), 2026-12-09.
  **Layman:** Switching the filter or the field no longer resets ticks and typed values or mixes up fields before Apply.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-403] **Duplicate, help and update pages work for screen readers and every language (bug, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: B04#7, B04#10, B04#11, B04#12, B04#13
  - **Files**: static/js/duplicate-entries.js, static/js/versions.js,
      static/js/updates.js, static/js/bulk-scrape.js,
      static/js/help-search.js
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Batch 11 (2026-12-08). Fixed L21-C06/B04#10 (bulk scrape Starting
  translated), B04#7 (duplicate radio reads its label), B04#11 (help
  search: one CJK character, kana marks kept), B04#12 (focus moves to
  the next card after merge or link, duplicates and regional versions),
  B04#13 (update overlay is an alertdialog with a focus trap). Timeout
  recovery of that overlay filed as PASS-59-690.
  Shipped 2026-12-08 in 8bd21c50 (Batch 11).
  **Layman:** Screen reader users can tell duplicate entries apart and keep their place; the install overlay is announced; one toast and the CJK help search are fixed.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-404] **Translation scripts reject broken translations and retry failed ones (bug, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: B11#2, B11#3, B11#4, B11#8, B11#9, B11#10, B11#12
  - **Files**: scripts/translate_release.py, scripts/apply_po_translations.py
  - **Fix needs a decision first**: B11#2, B11#3
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 28 (d64b2275): %% and lone % checked (five live
  fr/ja/ko/zh translations that broke ROM Tools fixed), older failed
  entries retried, a later body noticed, always compiles, apply_po
  checks both ways, plurals and saved entries (B11#2-4, #8-10, #12,
  L03-C04).
  **Layman:** A translation with a stray percent sign or wrong placeholders is refused, and failed or stale changelog and catalog work is picked up again.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-405] **ROM tool scans cope with odd folder names and bad settings, and report errors (bug, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: A10#6, A10#7, A10#12, A10#18, A10#19, A10#20
  - **Files**: routes/tools.py, scraper/rom_tools.py, scraper/scan_roms.py
  - **Fix needs a decision first**: A10#7, A10#20
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped 2026-12-10 in Batch 20 (62078a09): scan paths are never glob
  patterns, so [Redump] folders work; Duplicate Finder compares a
  cue/gdi disc by its tracks and deletes them with it; a failed archive
  scan gets an end time; saved ROM Tools settings are validated on load;
  a failed archive listing is an error, not an empty archive; Scan
  Library finishes and then names any folder it could not scan.
  **Layman:** The CHD scan works in folders with brackets in their names, the Duplicate Finder stops treating different discs with identical cue sheets as copies, and failed scans and old settings are handled and reported.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-406] **Library cards, naming reports and analytics stay fast on big libraries (performance, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: PF06#1, PF06#2, PF06#4, PF06#5, PF06#12
  - **Files**: services/launch_resolver.py, routes/reports.py,
      services/analytics.py, scraper/scan_roms.py
  - **Fix needs a decision first**: PF06#4, PF06#12
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 23 (3ca4a017), 2026-12-10. Scan commits per console
  (user's decision); naming reports look each console's type up once;
  launch_checker checks each mapping once. PF06#1 was already fixed in
  Batch 6. PF06#4 measured: cold analytics about 400 ms at 11,954 games
  over 21 helpers, none dominant, so nothing merged.
  **Layman:** The Play-button check, the naming report and the Analytics page do their lookups once instead of once per game, and a library scan no longer holds the database for its whole walk.
  Kind: perf.
  Source: review 2026-12-07.

- ✅ [PASS-59-407] **RetroArch portable installs and player mappings resolve the right core and emulator (bug, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: A07#2, A07#8, A07#14
  - **Files**: services/launch_resolver.py, services/emulator_adapters.py,
      services/player_cores.py
  - **Fix needs a decision first**: A07#2, A07#8, A07#14
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 23 (3ca4a017), 2026-12-10 (user's decisions). core_file
  reads a portable RetroArch's libretro_directory; Auto-detect offers it.
  A launcher script pairs with the AppImage named like it. Wiring keeps
  the emulator Play picks (default row, else lowest id).
  **Layman:** A portable RetroArch finds its own cores without the admin typing the folder, a launcher script pairs with the right program, and the player default is decided one way everywhere.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-408] **Scraper failures are told apart from "not found" and never saved as success (bug, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: A08#3, A08#9, A09a#2, A09a#8, A09b#5, A09b#8, A09b#9, PF03b#9
  - **Files**: scraper/hybrid_scraper.py, scraper/scrape_igdb.py,
      scraper/scrape_rawg.py, scraper/scrape_ai.py,
      scraper/hltb_lookup.py, services/jobs/hltb_bulk.py,
      scraper/scrape_thegamesdb.py, scraper/scrape_esde.py
  - **Fix needs a decision first**: A09a#2
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Batch 11 (2026-12-08). Fixed A08#3 (no source answered: not marked
  scraped, no_source outcome; one-game route answers 503), A08#9 (failed
  save logs a traceback), A09a#2 (IGDB/RAWG/AI searches raise on outage
  so breakers skip a dead source 2 min; user 2026-12-08), A09a#8, A09b#5
  and PF03b#9 (HLTB down stops the ladder; bulk job ends after 3; single
  lookups say HLTB is not answering), A09b#9, L12-C04/A09b#8 (TGDB HTTP
  errors). Other sources: PASS-59-694; AI empty vs down: PASS-59-693.
  Shipped 2026-12-08 in 8bd21c50 (Batch 11).
  **Layman:** When a service is down or a lookup fails, RetroDB says so, skips the dead service, and does not mark the game as scraped.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-409] **ES-DE gamelists are read and matched correctly (bug, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: A09a#1, A09a#4, A09a#9, A09a#10
  - **Files**: scraper/scrape_esde.py, scraper/hybrid_scraper.py
  - **Fix needs a decision first**: A09a#10
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Batch 11 (2026-12-08). Fixed A09a#1 (alternativeEmulator block
  stripped before parsing), A09a#4 (bare file-name match only when one
  row has it), A09a#9 and L12-C03 (~ expanded, only a literal ./
  removed), A09a#10 (no unquote of real file names; callers checked).
  Shipped 2026-12-08 in 8bd21c50 (Batch 11).
  **Layman:** ES-DE text and pictures come from the right game and are no longer lost for systems with an alternative emulator.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-410] **Scrapers pick the right game, refresh media and stop on quota (bug, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: A08#4, A08#5, A08#7, A09a#5, A09a#11, A09b#3, A09b#10
  - **Files**: scraper/hybrid_scraper.py, scraper/base_scraper.py,
      scraper/service_limits.py, scraper/scrape_ai.py,
      scraper/scrape_screenscraper.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Batch 11 (2026-12-08). Fixed L10-C02/A08#4 (Full Re-scrape without
  Keep existing media replaces TheGamesDB pictures; old file kept until
  the new one is finalized), L10-C03/A08#5 (best score over every
  regional name), L11-C03/A09b#3 (quota words stop ScreenScraper in
  every lookup), A08#7 (stop re-checked after the wait), A09a#5 (unknown
  saved Claude model falls back to the default; 400 claim not tested
  with a real key), A09a#11 (AI replies parsed with _json_object),
  A09b#10 (bounded error-body read).
  Shipped 2026-12-08 in 8bd21c50 (Batch 11).
  **Layman:** Fallback matching, Full Re-scrape of TheGamesDB art, Claude model settings and ScreenScraper quota handling behave as described.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-411] **Page checks, AI calls and RAWG requests cost less quota, money and waiting (performance, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: PF03a#1, PF03a#2, PF03a#3, PF03a#4, PF03a#9, PF03b#7
  - **Files**: routes/scraper.py, scraper/scrape_ai.py, scraper/scrape_rawg.py,
      scraper/scrape_screenscraper.py, scraper/service_limits.py
  - **Fix needs a decision first**: PF03a#2, PF03a#3, PF03a#9
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Batch 11 (2026-12-08). Fixed PF03a#1 and PF03a#4 (status checks cached
  10 min, cleared on key save, Check Status Now on Settings; Dashboard
  button filed as PASS-59-691), PF03a#3 (AI providers paced by
  service_limits, sleeps dropped), PF03a#9 (refused developer login
  remembered 1 h per developer id; word match filed as PASS-59-692),
  PF03b#7 (RAWG screenshots skipped when the merger would refuse them).
  PF03a#2 dismissed: user kept the units-sold question in series
  (2026-12-08).
  Shipped 2026-12-08 in 8bd21c50 (Batch 11).
  **Layman:** Opening Dashboard or Settings no longer spends quota every time, and AI and RAWG calls waste less.
  Kind: perf.
  Source: review 2026-12-07.

- ✅ [PASS-59-412] **Picture downloads are faster and not repeated (performance, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: PF03b#2, PF03b#3, PF03b#8, PF03b#14, PF03a#7
  - **Files**: scraper/metadata_merger.py, scraper/scrape_esde.py, services/ssrf.py
  - **Fix needs a decision first**: PF03b#2, PF03b#3, PF03b#8
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Batch 12 (2026-12-09). Fixed PF03b#2 (ScreenScraper merger downloads its media in parallel, at most min(3, maxthreads); maxthreads read from each reply; user 2026-12-09), PF03b#3 (ssrf.pinned_get: one request per file, each redirect hop validated and pinned; user), PF03b#8 (migration 055 screenshot_sources skips a judged address before download; user), PF03b#14 and PF03a#7 (existing screenshot hashes computed lazily, once per file version). PF03a#6 was already fixed in 8bd21c50; test added.
  Shipped 2026-12-09 in 5b229c2f (Batch 12).
  **Layman:** Applying a scrape downloads fewer and faster, with no repeat of screenshots that were already judged.
  Kind: perf.
  Source: review 2026-12-07.

- ✅ [PASS-59-413] **HLTB lookups and review buttons are quicker (performance, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: PF03b#1, PF03b#12, PF03b#13
  - **Files**: scraper/hltb_lookup.py, services/hltb_service.py
  - **Fix needs a decision first**: PF03b#1, PF03b#13
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Batch 12 (2026-12-09). Fixed PF03b#1 (alternates deduped by canonical_title, capped at 3; user 2026-12-09), PF03b#12 (stored match check stops at the first fitting title). PF03b#13 dismissed (user 2026-12-09): Approve all keeps row-by-row saves, so a failure part-way keeps earlier rows.
  Shipped 2026-12-09 in 5b229c2f (Batch 12).
  **Layman:** An HLTB lookup tries fewer pointless searches and the bulk review buttons finish sooner.
  Kind: perf.
  Source: review 2026-12-07.

- ✅ [PASS-59-414] **Searches and wishlist scraping do less needless work (performance, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: PF03a#5, PF03a#6, PF03a#8, PF03b#4, PF03b#5, PF03b#6, PF03b#10,
      PF03b#11, PF03b#15
  - **Files**: scraper/scrape_igdb.py, scraper/scrape_esde.py,
      scraper/scrape_mobygames.py, services/wishlist_scraper.py,
      services/jobs/platform_sync.py, scraper/retroachievements.py
  - **Fix needs a decision first**: PF03a#8, PF03b#6, PF03b#10
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Batch 12 (2026-12-09). Fixed PF03a#5 (IGDB result names cleaned like the query), PF03b#10 (a manual search asks MobyGames once; user 2026-12-09), PF03b#11 (Steam schema asked only for a row with no icon), PF03b#15 (RA failure stops the source 120 s), PF03b#4, PF03b#5, L12-C06 (wishlist gap-fill asks one source and stops on the fields those sources fill), PF03b#6 (wishlist pictures not upscaled; user). PF03a#6 already fixed in Batch 11. PF03a#8 dismissed (user 2026-12-09): IGDB fallbacks stay in series; multiquery unverified and the order picks the winner.
  Shipped 2026-12-09 in 5b229c2f (Batch 12).
  **Layman:** IGDB, ES-DE, MobyGames, wishlist, Steam and RetroAchievements lookups waste fewer requests and CPU.
  Kind: perf.
  Source: review 2026-12-07.

- ✅ [PASS-59-415] **Clear Scraped Data wipes the same fields as per-game Reset (bug, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: A11#2
  - **Files**: services/game_cleanup.py, routes/games.py
  - **Fix needs a decision first**: A11#2
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped 2026-12-08 (v4.0.0, open). Bulk Clear Scraped Data and
  per-game Reset clear one shared list (game_cleanup._SCRAPED_FIELDS,
  now with rating, campaign, edition, other platforms, alternate titles
  and the HLTB match); Clear keeps locked titles and chosen box cases,
  Reset clears those too. Tests: tests/test_pass59_415_clear_scraped.py.
  **Layman:** Clear Scraped Data leaves some scraped details (HLTB match, alternate titles, rating) behind that Reset removes. Make both use one list.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-416] **Reports and playlist renames stay correct and complete (bug, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: A13#3, A13#5, A13#8, A13#9
  - **Files**: routes/reports.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 32 (9daf570f).
  **Layman:** Fixes the naming reports so they skip arcade sets and do not miss real ROMs, and makes a playlist rename tell you when it fails instead of leaving a broken playlist.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-417] **Wishlist scrapes retry after failures and never run twice at once (bug, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: A13#6, A13#13
  - **Files**: services/wishlist_scraper.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Batch 12 (2026-12-09). Fixed A13#6 (a wish no source answered is 'failed' and keeps its earlier source) and A13#13 (per-item in-flight guard, shared by single scrapes and scrape-all).
  Shipped 2026-12-09 in 5b229c2f (Batch 12).
  **Layman:** A wish whose scrape failed is retried later instead of being marked done, and double clicks no longer start two scrapes.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-418] **Settings saves are safe and accept real paths (bug, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: A14#4, A14#6, A14#20, A14#21
  - **Files**: routes/settings.py, services/settings_validators.py,
      settings_manager.py
  - **Fix needs a decision first**: A14#21
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 18 (b03354ea), 2026-12-09. A14#21: user chose to
  refuse only newer backups (2026-12-09).
  **Layman:** Saving settings at the same moment no longer loses one, Windows and accented folders can be used for RetroArch, and a restore checks the backup matches this version.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-419] **Regional-version summary and suggestions respect source terms and rejections (bug, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: A16#4, A16#7, A16#8
  - **Files**: services/version_groups.py, scraper/scrape_ai.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Batch 12 (2026-12-09). Fixed A16#4 (fields credited to MobyGames blanked before the AI versions prompt), A16#7 (summary keyed by the ids of the members sent), A16#8 (a rejection holds across each side's whole group, in suggestions and clusters).
  Shipped 2026-12-09 in 5b229c2f (Batch 12).
  **Layman:** The version AI summary stops sending MobyGames data and no longer saves a stale summary, and rejected pairs stay rejected.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-420] **Failures show a clear message instead of false success or silence (bug, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: B01#3, B01#9, B02#7, B02#17, B02#18, B03#12
  - **Files**: static/js/main.js, static/js/all-games-controller.js,
      static/js/game-cheats.js, static/js/museum.js
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 16 (6e11e599).
  **Layman:** Several actions hide the server's reason or claim success when refused.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-421] **Toasts, tabs, filters and the 3D viewers work for keyboard and screen-reader users (accessibility, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: B01#4, B01#6, B01#8, B02#5, B02#9, B02#10, B02#12, B02#13, B03#5
  - **Files**: static/js/toast-controller.js, static/js/game-modals.js,
      static/js/all-games-controller.js, static/js/box-viewer.js,
      static/js/hardware-model.js, static/js/main.js,
      static/js/game-cheats.js, static/js/game-launch.js
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 16 (6e11e599); one-key shortcuts switch per browser.
  **Layman:** Several controls cannot be reached or understood without a mouse, and the 3D viewers block browser zoom.
  Kind: accessibility.
  Source: review 2026-12-07.

- ✅ [PASS-59-422] **Back/forward navigation keeps the Library and job toasts working (bug, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: B01#10, B02#6
  - **Files**: static/js/toast-controller.js, static/js/all-games-controller.js
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 16 (6e11e599): teardowns on pagehide only when
  discarded, six files.
  **Layman:** Pages restored from the browser cache stay switched off.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-423] **PS1 boxes show discs and the box open button behaves (bug, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: B03#1, B03#8
  - **Files**: static/js/box-viewer.js
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 25 (4ebb6a69), 2026-12-11. PS1 Multiway and
  Maxibox cases draw discs; Close mid-opening shuts, Home mid-move
  finishes the move (walked in headless Chrome).
  **Layman:** Multi-disc PS1 cases show a cartridge, and Close mid-animation keeps opening.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-424] **Museum, ROM tools and log viewer pages handle long jobs and filters correctly (bug, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: B03#2, B03#3, B03#4, B03#6, B03#13
  - **Files**: static/js/museum.js, static/js/rom-tools.js, static/js/log-viewer.js
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped 2026-12-11 in Batch 27 (c85b67d1). B03#2: long museum
  requests wait 5 minutes. B03#6: a changed photo keeps all three
  buttons. B03#13: a lost bulk fetch stops after six failed reads. B03#4:
  the log viewer drops a vanished source filter. B03#3 shipped in Batch
  20 (62078a09). Checked in headless Chrome on a scratch copy.
  **Layman:** Long museum jobs time out falsely, polls misbehave, a log filter hides lines invisibly.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-425] **Library page and job toasts stay fast on big libraries (performance, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: PF07#1, PF07#2, PF07#3, PF07#4, PF07#5, PF07#6, PF07#7
  - **Files**: static/js/all-games-controller.js, static/js/toast-controller.js,
      static/js/theme.js
  - **Fix needs a decision first**: PF07#1, PF07#3, PF07#4, PF07#7
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped 2026-12-08 (v4.0.0, open). Fan art shows after a 150 ms hover
  (4 requests to 1 on a quick sweep); a hidden tab starts no active
  polling; gradient cache capped at 12 with LRU refresh; a card that
  changes height shifts only its own column (1,364 ms full relayout of
  1,600 cards to 12 ms). PF07#3, #4 and #7 measured and left as is.
  **Layman:** Scrolling and page loads do more work than needed with thousands of cards.
  Kind: perf.
  Source: review 2026-12-07.

- ✅ [PASS-59-426] **Screen readers can name switches, key boxes, section links, charts and filters (accessibility, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: B05b#4, B05b#5, B07#2, B07#3, B07#14, B07#15, B07#16, B07#18
  - **Files**: templates/rom_tools_settings.html,
      templates/_settings_tabs/scraping.html,
      templates/_settings_tabs/data.html, templates/dashboard.html,
      templates/analytics.html, templates/systems.html,
      templates/all_games.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped 2026-12-10 in Batch 20 (62078a09): switches, key boxes, AI
  selects, Specs buttons and the To time are named; phone tab labels are
  visually hidden, not removed; each Analytics chart writes its values
  as text when built (24 of 24 data charts on :5001); filter buttons
  carry aria-pressed and the Export menu aria-expanded; the Systems
  count and maintenance result are status regions.
  **Layman:** Controls and charts have readable names and say whether they are on or open.
  Kind: accessibility.
  Source: review 2026-12-07.

- ✅ [PASS-59-427] **Settings pages never save over stored values after a failed load or quick clicks (data loss, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: B05b#2, B05b#3, B05b#6
  - **Files**: templates/settings.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 18 (b03354ea), 2026-12-09.
  **Layman:** If settings did not load, Save no longer wipes your paths or naming rules.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-428] **Pages tell the truth: errors show as errors, renames match, sort titles and dates are right (bug, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: B05a#4, B05a#9, B06#3, B06#5, B06#8, B06#11, B07#1, B07#9, B07#13
  - **Files**: templates/game_detail.html, templates/reports.html,
      templates/analytics.html, templates/dashboard.html,
      templates/base.html, templates/setup.html
  - **Fix needs a decision first**: B07#1
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in 6048d0bc (Batch 7).
  **Layman:** Failed saves and searches say so, and a few small wrong results are fixed.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-429] **Game page loads only what it needs (performance, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: PF09a#1, PF09a#2, PF09a#3, PF09a#4, PF09a#5, PF09a#6, PF09a#7
  - **Files**: templates/game_detail.html, routes/games_search.py
  - **Fix needs a decision first**: PF09a#5
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in 6048d0bc (Batch 7).
  **Layman:** Opening a game does fewer background requests and searches.
  Kind: perf.
  Source: review 2026-12-07.

- ✅ [PASS-59-430] **Dashboard, Settings and Analytics stop re-checking outside services and loading unseen parts (performance, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: PF09b#1, PF09b#2, PF09b#3, PF09b#4, PF09b#5, PF09b#6, PF09b#7
  - **Files**: templates/dashboard.html, templates/settings.html,
      templates/analytics.html, routes/scraper.py
  - **Fix needs a decision first**: PF09b#3
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 16 (6e11e599): free model-info AI check (user,
  2026-12-09); lazy Settings tabs and Analytics charts; Dashboard poller
  rests when hidden. Server-side logo list: PASS-59-709.
  **Layman:** Fewer outside calls and requests when these pages open, and no paid AI call just from visiting.
  Kind: perf.
  Source: review 2026-12-07.

- ✅ [PASS-59-431] **PlayStation trophy pages show bulk-refresh progress, link games by keyboard and look up the right platform (bug, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: B08#1, B08#3, B08#4, B08#8, B08#10, B08#11
  - **Files**: templates/psn_trophies.html, templates/psn_trophy_detail.html,
      templates/local_trophies.html, routes/trophies.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 14 (a92d3e39), 2026-12-09. B08#1 bulk-refresh status
  sends success_count; B08#3 link results are keyboard buttons; B08#4
  PSN HLTB context sends gameId and systemFolder; B08#8 role=status on
  sync, bulk and scan status; B08#10 badge alt names the grade; B08#11
  A-Z buttons carry disabled and aria-pressed. Walked headless at 1366
  and 375 px.
  **Layman:** The PlayStation trophy pages stop stalling when games fail, work from the keyboard, search the right console on HowLongToBeat and speak their status to screen readers.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-432] **The archive scanner and CHD pickers use the live ROM folder and report results truthfully (bug, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: B09#2, B09#6, B09#7, B09#8, B09#9, B09#10, B09#11, B09#12
  - **Files**: templates/archive_scanner.html, templates/chd_converter.html,
      templates/chd_verify.html, templates/duplicate_finder.html,
      routes/tools.py
  - **Fix needs a decision first**: B09#10
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped 2026-12-10 in Batch 20 (62078a09): the ROM tools always scan
  the live ROM folder (shown read-only on the ROM Tools settings page);
  the four folder pickers accept the root, refuse a folder outside it
  with a message, and read either separator; the server marks unwanted
  archive members with the scan's own rule; only an admin saves scanner
  choices; removal counts are the server's.
  **Layman:** The archive scanner stops using an old saved ROM folder, restores your choices reliably and reports exactly what it removed or cleaned.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-433] **ROM tools: delete choices and results are spoken by screen readers (accessibility, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: B09#4, B09#5, B09#19, B09#20
  - **Files**: templates/duplicate_finder.html, templates/screenshot_dedup.html,
      templates/rom_tools_hub.html, templates/logs.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped 2026-12-10 in Batch 20 (62078a09): each Keep choice in
  Duplicate Finder and Screenshot Dedup is named by its file (Duplicate
  Finder by its path under the ROM folder, so identical names are told
  apart).
  **Layman:** Screen reader users hear which file the keep/delete choice belongs to, what a maintenance card finished doing and what the log time boxes are.
  Kind: accessibility.
  Source: review 2026-12-07.

- ✅ [PASS-59-434] **Game imports, lists and wishlist keep your ticks, filters and failure state (bug, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: B10a#1, B10a#2, B10a#3, B10a#10, B10a#11, B10a#12, B10a#14
  - **Files**: templates/game_imports.html, templates/wishlist.html,
      routes/collections.py, templates/lists.html
  - **Fix needs a decision first**: B10a#3
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in 6048d0bc (Batch 7).
  **Layman:** Importing from CLZ, Steam, Xbox and PlayStation keeps what you ticked, keeps the platform filter, leaves failed games retryable and shows correct counts; a missing list says so.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-435] **Bulk edit, wishlist, HLTB review, Controllers and Museum controls are named and show their selected state to screen readers (accessibility, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: B10a#6, B10a#7, B10a#9, B10b#14, B10b#15, B10b#16, B10b#17
  - **Files**: templates/_bulk_edit_modal.html, templates/_bulk_scrape_modal.html,
      templates/wishlist.html, templates/hltb_review.html,
      templates/controllers.html, templates/museum/hall.html,
      templates/museum/encyclopedia.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in 6048d0bc (Batch 7).
  **Layman:** Switches, tabs, filters and checkboxes say what they are and which one is chosen; the Museum image zoom works from the keyboard.
  Kind: accessibility.
  Source: review 2026-12-07.

- ✅ [PASS-59-436] **Small service fixes: Windows time zones, genres, analytics labels and scores, names and dates (bug, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: A16#2, A16#3, A16#5, A16#6, A16#9, A16#10, A16#11, A16#12, A16#13,
      A16#14
  - **Files**: requirements.txt, requirements.lock, services/template_filters.py,
      build_dist.py, services/normalization.py, services/analytics.py,
      templates/analytics.html, services/release_dates.py,
      services/ai_fill.py, services/hltb_service.py, routes/settings.py
  - **Fix needs a decision first**: A16#3
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Batch 12 (2026-12-09). Fixed A16#2 (tzdata on Windows), A16#3 (compound genre suggestion uses split_labels; user 2026-12-09), A16#5 (analytics returns keys, template words them), A16#6 and L07-C07 (score scatter keeps 0-100 scores; user 2026-12-09, after the live library showed 23 ES-DE half-star scores of 10 drawn as 100), A16#9, A16#10, A16#11, A16#12 ("#" before a digit kept; "###Plot" still stripped), A16#13 (:146 only), A16#14.
  Shipped 2026-12-09 in 5b229c2f (Batch 12).
  **Layman:** A handful of small slips in how RetroDB stores and shows names, dates, genres and chart numbers are put right.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-437] **Remaining English text in scripts and pages is translated (i18n, MEDIUM).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: B01#7, B02#11, B09#25, B09#28, B10a#8, B10b#3, B10b#4, B10b#18
  - **Files**: static/js/toast-controller.js, static/js/game-modals.js,
      static/js/game-list.js, templates/controllers.html,
      templates/hltb_review.html, templates/chd_converter.html,
      templates/multi_disc_organizer.html, templates/compare_games.html,
      templates/changelog.html, templates/museum/_parts/dialogs.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Also (noticed 2026-12-08, Batch 10): the Settings rate-limit card for
  RetroAchievements shows the server's English note 'RetroAchievements
  does not publish rate limits.' (routes/scraper.py
  api_scraper_allowance); wrap it or render it client-side.
  Also (found 2026-12-09, Batch 16): four catalog msgids are untranslated in
    all 20 locales: "%(field)s cannot be appended to", "Steam API key or
    Steam ID not configured: only store details were filled.", the HLTB
    'Found: "{match}"{platform}{confidence}{alt}...Accept this match?'
    prompt, and " ({confidence} confidence)". Fill them with
    scripts/apply_po_translations.py; it exits 0 only when every locale
    is complete.
  Shipped in Batch 17 (f06003e8). Script text on Controllers,
  CHD Converter, Multi-Disc Organizer, HLTB review; job names;
  compare-page values; changelog title; museum alt text; RA rate-limit
  note; the four msgids named above, all 20 locales. Duplicate Finder /
  Screenshot Dedup log lines moved to PASS-59-710.
  **Layman:** Messages and labels that still show in English appear in your chosen language.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-438] **Sign-in limits and account edits hold up under simultaneous requests and bad input (security, LOW).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: A01#3, A01#6, A01#9, A01#11
  - **Files**: app.py, services/security.py, routes/auth.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 22 (be8f8f42), 2026-12-10. Login and change-password
  count each attempt before the password check
  (reserve/release_login_attempt). Last-admin guard and write share
  BEGIN IMMEDIATE. User settings refuse a list body and an unknown time
  zone. Setup validates its folders.
  **Layman:** Closes small gaps: setup accepts a bad folder, a burst of wrong passwords gets extra tries, two admin edits at once can remove the last admin, and a bad settings request gives an error.
  Kind: security.
  Source: review 2026-12-07.

- ✅ [PASS-59-439] **Start-up and file saves fail loudly instead of silently (bug, LOW).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: A02#10, A02#11
  - **Files**: services/database_init.py, services/atomic_io.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 22 (be8f8f42), 2026-12-10. ensure_user_tables runs
  under BEGIN IMMEDIATE from its first probe. atomic_write_bytes raises
  an fsync error other than EINVAL/ENOTSUP/EOPNOTSUPP.
  **Layman:** Two copies starting together no longer crash on a clash, and a disk write error while saving settings is no longer hidden.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-440] **Scrape queue hand-offs stay correct and never freeze the page (bug, LOW).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: A03#3, A03#7, A03#8, A03#9, A03#10, A03#14, PF02#9, PF02#11
  - **Files**: services/jobs/bulk_scrape.py, routes/bulk_scrape.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 31 (c54e0df5), 2026-12-14.
  **Layman:** Starting, swapping or cancelling queued bulk scrapes could occasionally refuse a job, redo one game or freeze the screen for a moment; these small cases get closed.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-441] **Region repair, image jobs and museum facts job handle odd data and rate limits (bug, LOW).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: A05#7, A05#9, A15#14
  - **Files**: services/jobs/ss_region_repair.py, services/jobs/image_resize.py,
      services/jobs/webp_migrate.py, services/jobs/museum.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 21 (04c04ea4), 2026-12-10.
  **Layman:** Three background jobs fail or misbehave in rare situations.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-442] **Build scripts rebuild when they must and fail when files are missing (bug, LOW).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: B04#14, B04#15, B04#16, A06#11
  - **Files**: build_css.py, build_js.py, build_dist.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 28 (d64b2275): ZIP named from config.example.py,
  fonts.css and vendor files watched, --dev fails on missing files, and
  the unchanged JS msgid manifest no longer keeps the build stale
  (L02-C03, A06#11, B04#14-16).
  **Layman:** Editing only the fonts or a vendor script now refreshes the cache hash, the verify option fails honestly, and local builds name the right version.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-443] **Maintainer scripts and hooks report their problems (bug, LOW).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: B11#1, B11#6, B11#7, B11#16, B11#18, B11#20
  - **Files**: scripts/hook-on-static-asset-edit.sh,
      scripts/fix_onnxruntime_rocm_rocsolver.sh,
      scripts/fix_onnxruntime_rocm_libhipblas.sh,
      scripts/audit_contrast.py, scripts/setup-hooks.sh
  - **Fix needs a decision first**: B11#20
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Noted in Batch 28 (2026-12-12):
  scripts/fix_onnxruntime_rocm_libhipblas.sh checks each library with
  `ldd ... | grep -q "not found"` under pipefail; grep -q can end the
  pipe early and hide the warning. Check with grep without -q.
  Shipped in Batch 29 (dbbc20d0): hook reads stdin once and sends
  additionalContext (B11#1, B11#20), ROCm scripts capture output before
  grep (B11#6, B11#7, the Batch 28 note), contrast audit fails on SKIP
  (B11#16), setup-hooks restores the pin from a trap (B11#18).
  libhipblas script not run (sudo install).
  **Layman:** The ROCm fix scripts, hook setup, contrast audit and the rebuild reminder say what went wrong instead of failing quietly.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-444] **Launchers start RetroDB reliably on every system (bug, LOW).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: A06#9, A06#10, B11#14, B11#15
  - **Files**: start.bat, packaging/standalone/install-launcher.sh,
      scripts/retrodb_launcher.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 23 (3ca4a017), 2026-12-10. start.bat errorlevel,
  install-launcher.sh Exec quoting, retrodb_launcher HTTP error and dead
  server handling. start.bat not run on Windows.
  **Layman:** Windows with only python3, standalone folders with spaces, and a server that crashes or answers with an error are all handled by the launchers.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-445] **Reading disc serial numbers stays inside the library and stays small (security, LOW).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: A10#13, A10#14
  - **Files**: services/disc_serial.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 18 (b03354ea), 2026-12-09; m3u entries confined too.
  **Layman:** A damaged or hostile disc file can no longer make the serial reader open other files or write a huge temporary file.
  Kind: security.
  Source: review 2026-12-07.

- ✅ [PASS-59-446] **A finished game finishes its clean-up before the next launch, and a clock jump cannot kill a save (bug, LOW).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: A07#1, A07#10
  - **Files**: services/launcher/local.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 23 (3ca4a017), 2026-12-10. A second exit watcher waits
  for the clean-up; the kill grace uses a steady clock.
  **Layman:** Pressing Play right after a game ends waits for the old session clean-up, and closing a game uses a steady timer.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-447] **Player install, launch checks and cheat copies fail safely and say why (bug, LOW).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: A07#5, A07#7, A07#9, A07#11, A07#15
  - **Files**: services/player_install.py, services/launch_resolver.py,
      services/cheats.py, services/player.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 24 (bcc20b6c), 2026-12-11. A failed swap puts the old
  player or pack back; a refused player launch writes nothing (checks in
  player.check_launch first); the | refusal names its folder; a bad
  args_template is a 422 naming the token; with a BIOS folder the FBNeo
  copy goes into folders of the player's own.
  **Layman:** A failed player update keeps the old player, a refused launch changes nothing, arcade cheat copies stay out of your own folders, and bad launch templates give a clear message.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-448] **Game, HLTB and media routes answer errors the way the API contract says (bug, LOW).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: A11#3, A11#4, A11#5, A11#6, A11#13
  - **Files**: routes/games_hltb.py, routes/games_media.py, routes/games.py,
      routes/games_search.py, services/game_metadata_service.py
  - **Fix needs a decision first**: A11#6
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in 8ee35d91 (Batch 8).
  **Layman:** Small clean-ups so errors give the right status, no server paths, no 500 on odd input and a log trace when similar games fail.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-449] **Trophy and achievement pages handle rare cases cleanly (bug, LOW).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: A12#7, A12#9, A12#12, A12#14, A12#15
  - **Files**: routes/trophies.py, services/achievement_linking.py,
      routes/achievements.py, routes/collector_trophies.py
  - **Fix needs a decision first**: A12#9
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 15 (1848563e), 2026-12-09. A12#9: library cards use
  the Trophies page matcher (user, 2026-12-09).
  **Layman:** Small fixes: a stuck PSN sync after a database error, library-card matching, a stale Achievements link, a double-click error and a missing log line.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-450] **Steam, Xbox, PSN and CLZ imports behave the same and survive bad input (bug, LOW).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: A13#10, A13#11, A13#12
  - **Files**: routes/platform_import.py, routes/clz_import.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped 2026-12-11 in Batch 27 (c85b67d1). A13#10: a non-object entry
  fails alone in every import. A13#11: CLZ uses game_utils.new_game_title.
  A13#12: Steam, Xbox and PSN imports refresh the statistics. Tests red
  first.
  **Layman:** Makes all imports sort titles the same way, refresh statistics, and not drop a whole batch on one bad entry.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-451] **Collection text and PDF uploads have sensible limits (security, LOW).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: A13#14, A13#15
  - **Files**: routes/collections.py, routes/clz_import.py
  - **Fix needs a decision first**: A13#15
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in 8ee35d91 (Batch 8).
  **Layman:** Puts size limits on tag, list and note text, and on how long a PDF import may work.
  Kind: security.
  Source: review 2026-12-07.

- ✅ [PASS-59-452] **Settings and maintenance replies follow the API rules (bug, LOW).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: A14#8, A14#9, A14#10, A14#11, A14#19
  - **Files**: routes/settings.py, routes/maintenance.py, routes/scraper.py,
      routes/scrape_logs.py
  - **Fix needs a decision first**: A14#11
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped 2026-12-09 in Batch 19 (45789a04). A14#8: settings saves read
  the body with get_json(silent=True), so broken JSON answers 400.
  A14#9: backup list, settings read and reset log the exception. A14#10
  and L07-C06: region-repair cancel, pause and resume answer through
  job_reply. A14#11: the scraper-settings read adds success: true beside
  the settings (user decision 2026-12-09). A14#19: the log routes keep
  only @permission_required. Tests in
  tests/test_batch19_settings_routes.py, red on the old code.
  **Layman:** Bad requests and refused job actions get the right answers, and errors are logged.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-453] **Logs and backup lists report honestly and safely (bug, LOW).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: A14#12, A14#13, A14#14, A14#15, A14#16, A14#17
  - **Files**: log_manager.py, routes/settings.py, routes/scrape_logs.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 22 (be8f8f42), 2026-12-10. Log reads hide the path,
  decode damaged bytes, tell unreadable from missing, cap the viewer at
  the last 5 MB, and log failed clean-ups; log times carry their offset;
  backup times show in the viewer's time zone.
  **Layman:** Log errors no longer show folder paths, damaged logs open, failures to delete are reported, huge logs are capped and times agree.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-454] **Game edit and bulk edit windows handle closing, repeat opens and unknown values correctly (bug, LOW).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: B02#14, B02#15, B02#16, B02#19, B02#20, B02#21
  - **Files**: static/js/game-modals.js, static/js/bulk-edit.js,
      static/js/all-games-controller.js
  - **Fix needs a decision first**: B02#19
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in 8ee35d91 (Batch 8).
  **Layman:** Small edit-window slips: false errors, stacked focus, wrong labels, reset sort.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-455] **3D model viewer recovers from overlapping loads, failed builds and lost graphics (bug, LOW).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: B03#9, B03#10, B03#11
  - **Files**: static/js/hardware-model.js, static/js/box-viewer.js
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 25 (4ebb6a69), 2026-12-11. A failed model build
  frees what it made; both viewers restore after a lost WebGL context
  (box viewer walked in headless Chrome; hardware model not walked).
  B03#9 was already fixed by PASS-59-399.
  **Layman:** Rare viewer slips leak memory or stay blank.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-456] **Viewers and editors see only the buttons they can use (bug, LOW).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: B07#11, B07#12
  - **Files**: templates/systems.html, templates/all_games.html,
      templates/system_games.html
  - **Fix needs a decision first**: B07#12
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in 8ee35d91 (Batch 8).
  **Layman:** Buttons that would fail for your role are hidden.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-457] **Small display fixes: translated dropdowns and genres, theme colours (bug, LOW).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: B06#7, B06#13, B07#10
  - **Files**: templates/game_detail.html, templates/dashboard.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in 8ee35d91 (Batch 8).
  **Layman:** A few labels and colours follow your language and theme.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-458] **Achievement pages show times in your timezone, hide buttons you cannot use and never say "null%" (bug, LOW).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: B08#5, B08#9, B08#14
  - **Files**: templates/achievement_game.html,
      templates/steam_achievement_game.html,
      templates/xbox_achievement_game.html,
      templates/local_trophy_detail.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 15 (1848563e), 2026-12-09.
  **Layman:** Achievement and trophy detail pages show times the way the rest of the app does and only offer buttons your role can use.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-459] **ROM tool pages keep progress, logs and buttons in step with the job (bug, LOW).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: B09#15, B09#16, B09#17, B09#18, B10b#13
  - **Files**: templates/duplicate_finder.html, templates/screenshot_dedup.html,
      templates/screenshot_review.html, templates/ss_region_repair.html,
      templates/controllers.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 21 (04c04ea4), 2026-12-10.
  **Layman:** Log lines, Show more, progress updates and error messages on the maintenance pages and the Controllers page behave and report failures instead of freezing or staying silent.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-460] **Pages use the shared theme colours and styles (style, LOW).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: B08#12, B08#13, B09#21, B09#22, B09#23, B10b#12
  - **Files**: templates/psn_trophies.html, templates/achievements_system.html,
      templates/archive_scanner.html, templates/logs.html,
      templates/multi_disc_organizer.html, templates/controllers.html,
      templates/hltb_review.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 15 (1848563e), 2026-12-09.
  **Layman:** Hard-coded colours and duplicated style blocks give way to the theme variables and shared CSS, so every theme looks right and phone tab strips swipe.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-461] **Help page matches where settings and tools really are (docs, LOW).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: B10b#5, B10b#6, B10b#7, B10b#8, B10b#9, B10b#10, B10b#11
  - **Files**: templates/help.html, templates/help.*.html (locale copies)
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 32 (9daf570f).
  **Layman:** The manual stops pointing at settings tabs, cards and options that do not exist, and states the real 7-day sign-in length.
  Kind: doc-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-462] **Specs match what the code does (docs, LOW).**
  - **Review type**: Codebase (review-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: A01#14, A01#15, A02#5, A02#6, A02#7, A03#15, A05#14, A05#15, A15#12,
      A06#14, A07#16, A09a#14, A09b#1, A11#7, A12#16, A12#17, A14#22,
      B01#11, B01#12, B05a#10, B05b#10
  - **Files**: docs/specs/api-contracts.md, docs/specs/auth.md,
      docs/specs/migrations.md, routes/auth.py, docs/specs/jobs.md,
      services/jobs/ai_fill_bulk.py, docs/specs/image-pipeline.md,
      docs/specs/PASS-59-326-auto-3d-box.md,
      docs/specs/PASS-59-169-self-updater.md,
      docs/specs/PASS-59-64-launcher.md, services/launcher/base.py,
      docs/specs/PASS-59-183-mobygames-source.md,
      scraper/scrape_thegamesdb.py, docs/specs/trophies.md,
      docs/specs/settings.md, config.example.py, docs/specs/themes.md,
      .claude/rules/js-template-contracts.md
  - **Fix needs a decision first**: A02#5, A09b#1, B01#11
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-code-bugs-perf.json`
    (gitignored, local only).
  Shipped in Batch 34 (0181b6ca). User decisions 2026-12-14: A02#5 the
  migrations rows stop promising a pre-migration backup; A09b#1 the
  unused TheGamesDB bulk, sync and platform functions are deleted.
  A14#22 already right.
  **Layman:** The design documents describe what RetroDB really does, so later work is not built on a wrong picture.
  Kind: doc-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-463] **Clean Missing ROMs never deletes games on an unplugged drive (data loss, MEDIUM).**
  - **Review type**: Test (review-tests missing-test lane, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Problem**: the offline-drive guard skips a game only when its folder
    is gone. ROMs kept directly in a drive's top folder are still deleted
    when the drive is unplugged, because the empty mount folder remains.
    The test for this is in the HIGH missing-tests item (M1#1).
  - **Findings**: M1#1-code
  - **Files**: services/game_cleanup.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped 2026-12-08 in 9a8f2c7a (Data loss batch 2). Every finding
  fixed, each with a red-then-green test; full suite 5237 passed.
  **Layman:** If a USB or network drive is unplugged, Clean Missing ROMs leaves its games alone instead of deleting them.
  Kind: review-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-464] **Backup tests prove the backup is safe while the database is busy and bad settings cannot wipe backups (test, HIGH).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L01#1, L01#6, L01#8
  - **Files**: tests/test_database_backup.py, tests/test_backup_rotation.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 36 (1d679f0e), 2026-12-14: WAL rows only in the -wal
  file must reach the backup; a failed backup leaves the earlier file
  and no .partial; keep 0, -1, -5 delete nothing, keep 1 does.
  **Layman:** The tests for saving a copy of the database would still pass if the copy were taken in the unsafe old way.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-465] **Scraper matching and re-scrape tests prove they would catch a wrong match or a wiped value (test, HIGH).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L05#2, L05#3, L05#4, L05#5, L05#6, L05#7, L05#9, L06#1, L06#2, L06#3
  - **Files**: tests/test_hybrid_scraper.py, tests/test_pass38_ra_check_helper.py,
    tests/test_pass59_214_rescrape_keeps.py,
    tests/test_pass59_206_canonical_labels.py,
    tests/test_official_names.py, tests/test_pass59_189_ai_refusals.py,
    tests/test_pass59_208_wrong_game.py,
    tests/test_pass59_147_ss_title_spelling.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 36 (500b0e35), 2026-12-14: all ten findings fixed,
  each proven red by a production mutation. The 206 test's
  DROPPED_ON_PURPOSE list pins today's dropped genre words (e.g. Family,
  Fall, Plane), not checked against intent.
  **Layman:** Several scraper tests would pass even if the scrape crashed or picked the wrong game.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-466] **Scrape-save tests fail when a scrape crashes before saving (test, HIGH).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L08#1, L08#2, L08#5, L09#2
  - **Files**: tests/test_pass59_242_user_edits.py, tests/test_scrape_fill_only.py,
    tests/test_release_dates.py, tests/test_units_sold.py,
    tests/test_scrape_mobygames.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 36 (28a6a70c), 2026-12-14: scrape helpers assert
  success before checking nothing changed; release dates get a control
  that a source's dates do fill an empty column.
  **Layman:** Several tests start a scrape and only check that nothing changed. A scrape that crashed would leave things unchanged and the tests would pass. The fix is to check that the scrape reported success.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-467] **Play-button and cheat tests prove the launch and cheat rules (test, HIGH).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L10#1, L10#3, L10#4, L10#5, L10#6, L10#7, L10#8
  - **Files**: tests/test_api_games_can_launch.py, tests/test_bios_status.py,
    tests/test_cheats_api.py, tests/test_cheats_player.py,
    tests/test_cheats_data.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 36 (2238914c), 2026-12-14: Play-button tests use real
  ROM files; BIOS, cheat API, cheat data and after-session cheat tests
  gained controls and exact refusal texts.
  **Layman:** The tests for the Play button use games whose files are missing, so they pass whatever the emulator setup is. The cheat and BIOS tests also miss simple controls.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-468] **ROM Tools tests prove duplicates, archives and settings are handled safely (test, HIGH).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L12#1, L12#2, L12#3, L12#6, L13#4, L13#5, L13#6, L13#10, L13#11
  - **Files**: tests/test_pass59_237_disc_files.py,
    tests/test_pass59_119_rom_tools.py,
    tests/test_pass59_285_rom_tools_reset.py,
    tests/test_pass59_rom_tools.py, tests/test_pass59_rom_tools_js.py,
    tests/test_rom_tools_sidebar.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 36 (8d63152a), 2026-12-14: behaviour tests replace
  source greps for the symlink guard and scanner config; the reset test
  no longer reads the owner's rom_tools_config.json. Symlink-guard tests
  re-proven red one at a time by the main session.
  **Layman:** Tests for the duplicate finder, archive playlists and ROM Tools pages can pass while the safety rules are broken, and one reads the owner's real settings file.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-469] **Guard and error-status tests prove the right guard fired (test, HIGH).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L16#1, L16#2, L17#1, L17#9, L18#1, L18#3, L18#5, L18#7, L18#8
  - **Files**: tests/test_pass59_120_error_status.py,
    tests/test_pass59_114_error_status.py,
    tests/test_pass59_246_i18n.py, tests/test_pass59_paths.py,
    tests/test_review_followup_fixes.py, tests/test_routes_smoke.py,
    tests/test_pass59_settings.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 36 (79f5cc9e, plus an order fix), 2026-12-14: exact
  refusal texts and statuses; second admin so only the own-account guard
  refuses. Found PASS-59-733 (missing console answers 200).
  **Layman:** Several tests pass for the wrong reason (a different refusal, or any error), so a missing safety check on setup, rename or delete could go unnoticed.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-470] **Controller catalogue and scan-folder tests exercise the real routes (test, HIGH).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L25#1, L25#2, L25#7
  - **Files**: tests/test_pass59_350_controller_catalog.py,
    tests/test_pass59_284_scan_paths.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 37 (3d28b890), 2026-12-14: catalogue edit/delete
  tests drive the real routes; scan-path page tested for both separators
  (the browser save side stays a source check: no DOM here). Each fix
  proven red by a production mutation.
  **Layman:** Two tests only search source text, so the real behaviour could break unnoticed, including losing a user's controller corrections.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-471] **Scrape, edit, play-time and museum page tests fail when the code under test fails (test, HIGH).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L32#1, L32#3, L32#4, L32#5, L32#6, L32#7
  - **Files**: tests/test_pass59_242_user_edits.py,
    tests/test_pass59_149_no_play_without_rom.py,
    tests/test_pass59_332_play_sessions.py,
    tests/test_hardware_models.py,
    tests/test_pass59_338_bulk_outcomes.py,
    tests/test_pass42_normalize_game_edit.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 37 (148441bc), 2026-12-14: five fixed (L32#1 already
  fixed); save, session record, museum page, bulk outcome reasons and
  rating cross-map now prove their claim. Each fix proven red by a
  production mutation.
  **Layman:** Tests that stay green when a scrape crashes or a save stores nothing.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-472] **Login, password and role tests prove the exact refusal (test, HIGH).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L26#1, L26#2, L26#7, L26#12, L28#3, L29#9, L30#5, L30#6
  - **Files**: tests/test_auth_hardening.py, tests/test_pass41_security.py,
    tests/test_pass45_security.py, tests/test_pass59_auth_api.py,
    tests/test_pass59_297_role_flags.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 37 (ee85c954), 2026-12-14: login, password-length,
  change-password bucket, permission and role-flag tests drive the
  routes with exact refusals. Each fix proven red by a production
  mutation.
  **Layman:** The tests for login, password length and roles often accept almost any answer. They will be changed to demand the exact refusal.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-473] **Build, dependency, proxy and secret-key tests check the real lines, not stray mentions (test, HIGH).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L27#1, L27#3, L27#6, L27#7, L29#10
  - **Files**: tests/test_pass39_supply_chain.py,
    tests/test_pass33_34_hardening.py,
    tests/test_pass35_36_hardening.py, tests/test_pass45_security.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 37 (c6b2ec4d), 2026-12-14: lockfile hashes per
  compile command, ProxyFix gate by AST plus a runtime control, spec
  DATAS parsed, fsync order and secret-key mode checked by calling the
  code. Each fix proven red by a production mutation.
  **Layman:** Several tests find a word anywhere in a file, even in a comment. They will be changed to check the actual setting.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-474] **Browser-code and template tests check the live code (test, HIGH).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L26#9, L27#2, L27#8, L27#9, L28#9, L29#6, L29#7, L29#8
  - **Files**: tests/test_pass40_9_16_security.py,
    tests/test_pass35_36_hardening.py, tests/test_pass41_security.py,
    tests/test_pass45_security.py, tests/test_fu1_csp.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 37 (e37b8401), 2026-12-14: page-code checks look at
  live code: CSP comment filter, toast escaping, storage parsing,
  keydown handlers, _withTimeout run in node, focus-trap and button
  counts. Each fix proven red by a production mutation.
  **Layman:** Tests for the page scripts and templates match one spelling or a loose count. They will check what the code really does.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-475] **Library clean-up, bulk rewrite and archive removal are proven safe (test, HIGH).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: M1#1, M1#2, M1#8, M1#12
  - **Files**: services/game_cleanup.py, services/normalization.py,
    routes/tools.py, routes/settings.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 37 (2ae0a099), 2026-12-14: new
  tests/test_pass59_475_cleanup_routes.py drives Clean Missing ROMs,
  Clear CLZ, Normalize Apply and archive remove-files with control rows.
  Each fix proven red by a production mutation.
  **Layman:** Add tests for the buttons that delete missing games, delete imported games, rewrite genres across the whole library and remove files from archives, so a slip cannot silently wipe data.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-476] **Settings, forced password change and scraper key masking are tested through the real routes (test, HIGH).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: M1#4, M1#5, M1#9
  - **Files**: routes/settings.py, routes/auth.py, routes/scraper.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 38 (06709f99), 2026-12-14: settings save, forced
  password change and scraper key masking now driven through the real
  routes. Removing session.clear() is not observable (the hash change
  already ends the old cookie), so that stays a source check. Each fix
  proven red by a production mutation.
  **Layman:** Add tests that call the real settings, first-login password and scraper settings pages, so a lost check or a leaked API key is caught.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-477] **Game-list filter tests prove each filter really filters (test, MEDIUM).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L01#2, L01#3, L01#4, L01#5
  - **Files**: tests/test_game_query.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 38 (ab79ef43), 2026-12-14: each filter runs against a
  real SQLite table and pins the exact games returned. Each fix proven
  red by a production mutation.
  **Layman:** The tests for the library filters mostly look for words in the query text, so a filter could stop working unnoticed.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-478] **Database upgrade tests prove old data goes to the right user and tokens are kept (test, MEDIUM).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L02#1, L02#2, L02#3, L02#7
  - **Files**: tests/test_migration_038.py, tests/test_migrations.py,
    tests/test_pass31_migrations.py, tests/test_pass59_249_database.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 38 (cb9aa52e), 2026-12-14: token-file,
  admin-backfill, unique-index and missing-helper tests now prove their
  claim. Each fix proven red by a production mutation.
  **Layman:** Several upgrade tests use set-ups that are too easy, so a wrong upgrade could pass.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-479] **Permission, cache and bulk-edit tests prove they catch a broken guard (test, MEDIUM).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L02#4, L02#5, L02#6, L03#2, L03#7
  - **Files**: tests/test_pass59_249_collections.py,
    tests/test_pass59_249_app_core.py,
    tests/test_pass59_249_library_lists.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 38 (4dfd87af), 2026-12-14: scan-task control, cache
  refresh, string-id bulk edit and error-page tests prove the guard. The
  old changelog cache test patched the wrong yaml function and could
  never fail. Each fix proven red by a production mutation.
  **Layman:** Tests for who may control a scan, for caches and for bulk edit check too little, so a broken guard could pass.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-480] **Tests that only look for text in source files check the real behaviour instead (test, MEDIUM).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L01#7, L01#9, L01#10, L03#3, L03#4, L03#5, L03#6, L04#2, L04#5,
    L04#8
  - **Files**: tests/test_spec_migration_sync.py,
    tests/test_search_without_accents.py,
    tests/test_pass59_249_gpu_env.py, tests/test_global_search.py,
    tests/test_ai_official_title.py, tests/test_ai_fill_bulk.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 38 (3e475ae8), 2026-12-14: ten source-text checks now
  run the real code (node for shipped JS, spec without comments, accent
  retry, shutdown). The GPU override stays a syntax-tree check: app.py
  cannot be imported under pytest. Each fix proven red by a production
  mutation.
  **Layman:** Some tests just search a file for a phrase, so the feature could break while the phrase stays.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-481] **Playtime lookup and AI prompt tests prove the alternate-title, sales and web-search paths run (test, MEDIUM).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L04#1, L04#3, L04#4, L04#6, L04#7, L04#9, L05#1
  - **Files**: tests/test_hltb_alt_titles.py, tests/test_hltb_endpoint.py,
    tests/test_ai_claude_provider.py,
    tests/test_bulk_scrape_search_title.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 38 (e6ed8b5f), 2026-12-14: six fixed. L04#9 left:
  proving the source choice needs a production hook that does not exist;
  the per-game re-read is already covered. Each fix proven red by a
  production mutation.
  **Layman:** The tests for HowLongToBeat and the AI sales prompt never reach the code they name.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-482] **Scraper tests stay off the live RetroAchievements service and clean up after themselves (test, MEDIUM).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L09#1, L08#10, L08#11, L09#7, L10#9
  - **Files**: tests/test_pass59_205_esde_merge.py, tests/test_units_sold.py,
    tests/test_psn_new_npsso.py, tests/test_duplicate_entries.py,
    tests/test_pass59_scrapers.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 39 (85ce43a7), 2026-12-14: RetroAchievements lookups
  blocked in test_units_sold; PSN and versions-fixture rows cleaned up
  and checked; spec paths repo-rooted. L09#7 (analytics cache cleanup)
  not proven red. Each fix proven red by a production mutation.
  **Layman:** Some tests could call the real RetroAchievements site with the developer's key, and some leave rows or cached figures behind for later tests.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-483] **Scraper rule checks test behaviour, not source text (test, MEDIUM).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L08#4, L08#6, L08#7, L09#4, L09#5, L07#11, L07#12
  - **Files**: tests/test_pass59_scrapers.py, tests/test_scraper_platform_maps.py,
    tests/test_scraper_settings_cache.py,
    tests/test_pass59_253_steam_profile.py,
    tests/test_pass59_299_company_names.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 39 (fd0a744f), 2026-12-14: seven fixed with real
  runs; the Steam profile check stays template text (no browser here).
  Each fix proven red by a production mutation.
  **Layman:** Several tests search the code text for a phrase. They can pass while the behaviour is broken. They should run the code instead.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-484] **Scraper, matching and service-limit tests prove their claim, not just "nothing broke" (test, MEDIUM).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L07#1, L07#2, L07#3, L07#4, L07#5, L07#6, L07#8, L07#9, L07#10
  - **Files**: tests/test_pass59_article_match.py,
    tests/test_pass59_216_extra_data.py,
    tests/test_pass59_247_scrapers.py, tests/test_pass59_psn_counts.py,
    tests/test_pass59_215_service_limits.py,
    tests/test_pass59_217_identify_by_file.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 39 (7975425b), 2026-12-14: nine fixed; the RAWG
  bad-key call count was not separately proven red. Each fix proven red
  by a production mutation.
  **Layman:** These tests would still pass if the thing they guard did nothing. Each needs one extra check, such as a returned count or a control case.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-485] **Sign-in, import and AI-parser tests check the reply and the exact result (test, MEDIUM).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L08#3, L08#8, L09#3, L09#6, L09#8, L09#9
  - **Files**: tests/test_psn_new_npsso.py, tests/test_ra_sign_in.py,
    tests/test_xbox_openxbl.py, tests/test_units_sold.py,
    tests/test_version_ai_summary.py
  - **Fix needs a decision first**: L09#3
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 39 (96180d19), 2026-12-14: six fixed; L09#3 only
  renamed (the parser is tested elsewhere). Each fix proven red by a
  production mutation.
  **Layman:** These tests skip checking the server reply or accept almost any result, so a rejected save or a parser that drops items would pass.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-486] **Emulator setup tests prove detection, seeding and mappings are right (test, MEDIUM).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L11#2, L11#3, L11#4, L11#5, L11#8, L11#9
  - **Files**: tests/test_emulator_autodetect.py, tests/test_emulator_seeder.py,
    tests/test_emulator_registry_routes.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 39 (6aef232a), 2026-12-14: six fixed: detection,
  seeding, mapping rollback, create args and listing. Each fix proven
  red by a production mutation.
  **Layman:** Several tests of the emulator list pass even when the code they guard is broken. They are tightened so a wrong mapping or lost default is caught.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-487] **Launcher tests prove the server check and sign-in refusal (test, MEDIUM).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L11#6, L11#7, L14#5
  - **Files**: tests/test_launcher.py, tests/test_launcher_factory.py,
    tests/test_routes_launch.py
  - **Fix needs a decision first**: L11#7
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 39 (cbae9d93), 2026-12-14: three fixed; L11#7 was
  already fixed in code, the missing test is added. Each fix proven red
  by a production mutation.
  **Layman:** The check "is RetroDB running" has no test for an error reply, and two launcher tests accept more answers than they should.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-488] **Player tests prove program choice, shader unpacking and sign-in keys are safe (test, MEDIUM).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L13#1, L13#3, L13#7, L13#8, L13#9
  - **Files**: tests/test_retroarch_detect.py, tests/test_player_cores.py,
    tests/test_player_launch.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 40 (63d0c25c), 2026-12-15: detection order, shader
  unpacking, core record, signed-out launch and map_system tests each
  fail on a broken version.
  **Layman:** Several player tests check the wrong folder or too little, so a real fault in program choice, shader unpacking or sign-in handling could slip through.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-489] **Route and compatibility tests prove permissions, error files and pages as the user sees them (test, MEDIUM).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L14#1, L14#2, L14#3, L14#4, L14#6, L14#7
  - **Files**: tests/test_rpcs3_compat.py, tests/test_version_groups_routes.py,
    tests/test_routes_launch.py, tests/test_translate_release.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 40 (de32fe13), 2026-12-15: RPCS3 error file, editor
  permission, editor page, launch side effects, status labels and the
  key-safe request failure are proven.
  **Layman:** Tests for version linking, the game page, launching and RPCS3 status can pass while the real behaviour is broken, and one launch test may touch real files.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-490] **Library filter, settings and listing tests catch wrong answers (test, MEDIUM).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L15#1, L15#3, L15#8, L15#12, L18#4
  - **Files**: tests/test_api_games_multi_filter.py, tests/test_i18n.py,
    tests/test_game_neighbors.py, tests/test_etag_and_gzip.py,
    tests/test_route_review_fixes.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 40 (77ad5cdd), 2026-12-15: comma filter, locale save,
  neighbors 400, gzip status and multi-disc listing are proven.
  **Layman:** Some tests accept any result, so wrong filter or save behaviour could ship.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-491] **Scraper and PS3 helper tests check real values (test, MEDIUM).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L16#3, L16#7, L16#8, L16#9, L16#10, L16#12, L18#2
  - **Files**: tests/test_pass38_run_fallbacks_helper.py,
    tests/test_pass38_normalize_ratings_helper.py,
    tests/test_pass38_save_game_row_helper.py,
    tests/test_pass38_region_helper.py,
    tests/test_review_fixes_gamepage.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 40 (4850ea55), 2026-12-15: filename title, rating
  cross-map, inference skip, title overwrite, region fallback and
  disc-read guard are proven.
  **Layman:** Tests use equal inputs or swallowed errors, so wrong titles, ratings or disc reads could pass.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-492] **Page-code checks look at real behaviour, not just text (test, MEDIUM).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L15#2, L15#4, L15#5, L15#6, L15#7, L15#10, L15#11, L16#5, L16#6,
    L16#11, L16#13, L17#4, L17#5, L17#6, L17#7
  - **Files**: tests/test_pass29_frontend.py, tests/test_modal_plain_text.py,
    tests/test_js_popup_strings.py, tests/test_pass37_a11y.py,
    tests/test_pass52_a11y.py, tests/test_pass59_255_theme_colours.py,
    tests/test_pass59_245_focus.py, tests/test_pass59_frontend.py,
    tests/test_pass59_311_settings_fixes.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 40 (4b6218ca), 2026-12-15: page-code checks match the
  working lines (CSRF, storage parse, focus traps, throttle, Tab,
  popups) and have non-empty floors.
  **Layman:** Many front-end tests only search for a word in the source, so broken pages could stay green.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-493] **Job, launcher and updater tests no longer hang or fail at random on a busy machine (test, MEDIUM).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L20#4, L20#5, L21#1, L21#2, L21#6, L21#10, L22#2, L22#5, L22#9
  - **Files**: tests/test_launcher_local.py, tests/test_pass59_268_ra_queue.py,
    tests/test_pass59_243_jobs.py, tests/test_rembg_worker.py,
    tests/test_upscale_worker.py, tests/test_updater.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 41 (9409f4f9), 2026-12-15: timing guesses replaced by
  events and deadlines; held test port; two race findings had no
  forcible mutation (noted).
  **Layman:** Several tests depend on timing and can fail or hang with no real bug. They get proper waits and time limits.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-494] **Update, installer, cheat and upscaler tests catch the failures they promise to catch (test, MEDIUM).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L21#3, L21#4, L21#13, L21#14, L22#1, L22#4, L22#10, L22#11
  - **Files**: tests/test_updater.py, tests/test_pass59_280_installer.py,
    tests/test_pass59_244_recover.py,
    tests/test_review_fixes_updater.py, tests/test_upscale_worker.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 41 (297c6008), 2026-12-15: cheat take-back, launcher
  venv, update retry, installer Pillow, version mismatch, GitHub errors
  and drafts are proven.
  **Layman:** These tests could stay green after a real break in the update check, the start scripts or the cheat safety net. They get stricter checks.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-495] **PS3 box tests prove the logos and the case choice work (test, MEDIUM).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L23#1, L23#6, L23#7
  - **Files**: tests/test_box_auto.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 41 (bea4eaca), 2026-12-15: PS3 strip logos and the
  unoffered-case save are proven; new console rows are removed.
  **Layman:** Several box tests pass even when the logo is missing or the edit form crashes.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-496] **Image resize, cleanup and upload tests check what they claim (test, MEDIUM).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L23#2, L23#3, L23#4, L23#5, L25#5, L25#6
  - **Files**: tests/test_pass48_media_cleanup.py,
    tests/test_image_resize_names_the_game.py, tests/test_game_logo.py,
    tests/test_image_pipeline.py, tests/test_upload_image_pipeline.py
  - **Fix needs a decision first**: L23#2
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 41 (018cdd2e), 2026-12-15: resize naming, wide logo,
  standardize, raw upload and variants proven; L23#2 cannot fail by
  construction (noted).
  **Layman:** Tests that read back their own values or check things that cannot fail.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-497] **Upscale, box import and WebP conversion tests prove real results (test, MEDIUM).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L24#2, L24#3, L25#3, L25#4
  - **Files**: tests/test_pass59_249_images.py, tests/test_webp_migrate.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 41 (18fa7c7a), 2026-12-15: upscale transparency, box
  import faces, corrupt leftover and the disk guard threshold are
  proven.
  **Layman:** These tests check only the type of the result, not that the picture or file is right.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-498] **Page and save tests check the reply and the stored result (test, MEDIUM).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L24#1, L24#4, L24#5, L24#6, L24#7, L25#8
  - **Files**: tests/test_pass59_238_media.py, tests/test_pass59_175_edit_media.py,
    tests/test_pass59_181_museum_facts.py,
    tests/test_pass59_222_removed_screenshots.py,
    tests/test_pass59_181_museum_seed.py,
    tests/test_pass59_342_scanlines.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 41 (b910de28), 2026-12-15: game page status, edit
  save, museum facts, removed screenshots, seed photos and scanline
  refusal are proven.
  **Layman:** Tests that ignore the page reply or never confirm something was stored.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-499] **Locking, connection and folder-walk tests check each site (test, MEDIUM).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L27#4, L28#4, L28#5, L28#6, L29#11
  - **Files**: tests/test_pass40_9_16_security.py, tests/test_pass41_security.py,
    tests/test_pass45_security.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 42 (8a0b2229), 2026-12-15: lock, request-connection,
  folder-walk, progress-lock and migration BEGIN checks now read the
  code structure at the exact spot.
  **Layman:** Tests that guard locks, database connections and folder walks pass on a loose count. They will check every site.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-500] **Scraper, AI-fill and converter tests prove the guard they name (test, MEDIUM).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L27#5, L27#10, L27#11, L28#1, L28#8, L29#3
  - **Files**: tests/test_pass41_security.py, tests/test_pass45_security.py,
    tests/test_pass40_1_8_security.py,
    tests/test_pass40_9_16_security.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 42 (fe81d435), 2026-12-15: chdman reach, whole
  download, stale-clear guard, ES-DE screenshot append, IGDB 500 and
  critic score are proven.
  **Layman:** Some tests can pass without the guarded code ever running. They will gain a positive check so they fail if the guard goes.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-501] **Upload, validator and sanitiser tests reject bad input for real (test, MEDIUM).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L26#3, L26#4, L26#8, L26#10, L27#12, L28#2, L29#1, L29#2, L29#5
  - **Files**: tests/test_auth_hardening.py, tests/test_pass32_hardening.py,
    tests/test_input_hardening_museum.py,
    tests/test_pass40_1_8_security.py, tests/test_pass41_security.py,
    tests/test_pass45_security.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 42 (ae6d90fd), 2026-12-15: rename traversal, prompt
  sanitiser, SSRF pin, museum upload, validators, task id, bomb log,
  pixel limit and redactor are proven.
  **Layman:** Several input-safety tests check only part of the behaviour or call a helper instead of the route. They will exercise the real path.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-502] **Log-path, cleanup and migration tests prove the real behaviour (test, MEDIUM).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L30#1, L30#7, L30#8, L30#9
  - **Files**: tests/test_pass46_frozen_paths.py,
    tests/test_pass59_destructive_ops.py,
    tests/test_pass59_migrations_dataloss.py
  - **Fix needs a decision first**: L30#9
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 42 (998f7c0a), 2026-12-15: log path, cleanup count,
  real migration runner and bulk-edit append refusal are proven.
  **Layman:** These tests pass on a path that looks right, a zero count, or a copied runner. They will check the real code.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-503] **Background jobs, crash recovery and PSN downloads are tested (test, MEDIUM).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: M1#3, M1#6, M1#7, M1#13, M1#14, M1#15, M1#18, M1#19, M1#20
  - **Files**: services/jobs/base.py, services/jobs/museum.py,
    services/jobs/alt_titles_backfill.py,
    services/jobs/platform_sync.py, routes/trophies.py,
    services/wishlist_scraper.py, services/play_sessions.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 42 (e15a1647, 2bfd0d53), 2026-12-15: PSN image
  downloads, job recovery, progress saving, full PSN sync and the
  museum, alt-title, wishlist, Steam and RA workers now have real tests.
  **Layman:** Add tests for job restart after a crash, saved job progress, PSN image downloads, the museum, alternate-title and wishlist workers, PSN sync and achievement handling.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-504] **Scraper web calls, archive listing, tags and manual search are tested (test, MEDIUM).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: M1#10, M1#11, M1#16, M1#17
  - **Files**: scraper/base_scraper.py, scraper/rom_tools.py,
    routes/collections.py, routes/games_search.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 42 (4acbb87f), 2026-12-15: http retry, 429 wait and
  size cap, archive listing, tag and list routes and the manual search
  reply now have real tests.
  **Layman:** Add tests for the shared web request code scrapers use, the archive content reader, the add-tag and add-to-list buttons and the manual game search.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-505] **Page scripts for merge, update, bulk scrape, box viewer and manuals have behaviour tests (test, MEDIUM).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: M1#js1, M1#js2, M1#js3, M1#js4, M1#js5, M1#js6, M1#js7
  - **Files**: static/js/duplicate-entries.js, static/js/updates.js,
    static/js/bulk-scrape.js, static/js/box-viewer.js,
    static/js/game-box-faces.js, static/js/manual-reader.js,
    static/js/versions.js
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 43 (e9dbc476, 8d3fd2d3), 2026-12-15: merge,
  update/restart, bulk scrape, box viewer, box faces, manual reader and
  versions scripts run in node with behaviour tests.
  **Layman:** Today the browser scripts are only syntax-checked. Add small node-based or source-pinned tests for the riskiest buttons.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-506] **Test suite stops leaving rows behind, hanging threads and timing guesses (test, LOW).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L01#11, L01#12, L03#8, L03#9, L04#10, L05#8, L05#10, L05#11, L05#12
  - **Files**: tests/test_fresh_install_schema.py,
    tests/test_pass59_202_ss_regions.py,
    tests/test_pass59_129_scrape_timing.py,
    tests/test_pass59_249_maintenance.py, tests/test_formatters.py,
    tests/test_ai_claude_provider.py
  - **Fix needs a decision first**: L04#10
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 43 (5b26330b), 2026-12-15: size, scan race, single
  scanner, pause and timer tests proven; leftovers cleared; L04#10
  dropped (first-render warm-up, no test fault).
  **Layman:** Cleanup so tests do not leak state, hang, or depend on timing.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-507] **Tests clean up after themselves so results do not depend on run order (test, LOW).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L11#11, L11#12, L11#13, L13#12, L14#8
  - **Files**: tests/test_emulator_seeder.py, tests/test_launch_resolver.py,
    tests/test_mame_names.py, tests/test_player_cores.py,
    tests/test_rpcs3_compat.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 43 (9d9c941d), 2026-12-15: seeder, keyboard override,
  arcade rows, player_cores.http and compat path cache no longer leak
  between tests.
  **Layman:** A few tests leave leftovers behind, which can make other tests pass or fail by chance.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-508] **Weak launcher and library tests are made real or removed (test, LOW).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L11#10, L12#4, L12#5
  - **Files**: tests/test_launcher_base.py, tests/test_pass59_249_bonus_discs.py,
    tests/test_pass59_205_esde_merge.py
  - **Fix needs a decision first**: L11#10
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 43 (0d0159eb), 2026-12-15: stderr default, bonus-disc
  linking and ES-DE run are proven.
  **Layman:** Three tests cannot fail as written; they are given something to prove, or deleted.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-509] **Test suite cleanup: leaks, empty checks and slow tests (test, LOW).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L15#9, L16#4, L16#14, L16#15, L17#2, L17#3, L17#8, L18#6, L18#9
  - **Files**: tests/test_i18n_longform.py, tests/test_pass38_settings_tabs.py,
    tests/test_pass49_7_review_notes.py, tests/test_pass52_a11y.py,
    tests/test_pass59_frontend.py,
    tests/test_pass59_311_settings_fixes.py,
    tests/test_settings_bind_config.py, tests/test_sidebar_nav.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 43 (5b30d2f0), 2026-12-15: faster YAML and catalogue
  reads, tighter shell ceiling, no skip on a broken import, leaked users
  and theme cleaned, dead handler test removed.
  **Layman:** Housekeeping so tests stay independent and fast.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-510] **Job, launcher and request-logging tests prove what they claim (test, LOW).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L20#1, L20#2, L20#6, L20#7, L20#8, L20#9
  - **Files**: tests/test_observability.py, tests/test_launcher_local.py,
    tests/test_pass38_resume_helpers.py,
    tests/test_graceful_shutdown.py, tests/test_bulk_scrape_job.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 43 (97ac3060), 2026-12-15: slow-request log, stderr
  on wait, singleton call, per-class resume padding, shutdown list and
  distinct job ids are proven.
  **Layman:** Some checks pass even when the thing they guard is broken. They get tighter assertions.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-511] **Tests clean up after themselves and no longer depend on shared state or order (test, LOW).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L20#3, L21#7, L21#8, L21#9, L21#15, L22#8
  - **Files**: tests/test_pass59_241_silent_failures.py,
    tests/test_psn_keepalive.py, tests/test_pass59_243_jobs.py,
    tests/test_pass59_museum_images_job.py,
    tests/test_shutdown_route.py, tests/test_pass59_packaging.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 44 (ed2f721b), 2026-12-15: tests clean up PSN/job
  rows, accept either controller order, ignore personal git config,
  capture only the shutdown route's threads.
  **Layman:** A few tests leave rows or patches behind that can disturb other tests. They get cleanup.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-512] **Tests clean up the GPU flag, trophy path and model list they change (test, LOW).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L32#2, L32#8, L32#9
  - **Files**: tests/test_pass59_63_services.py, tests/test_pass59_118_trophies.py,
    tests/test_hardware_models.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 44 (be9cdde3), 2026-12-15: GPU-hung flag, trophy path
  and copied models.json are restored after the tests.
  **Layman:** Leftovers from a test could change the result of a later one.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-513] **Tests stop leaving rows and settings behind in the shared test database (test, LOW).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L26#5, L26#11, L29#4, L30#2, L30#3, L30#10, L30#11
  - **Files**: tests/test_auth_hardening.py, tests/test_input_hardening_museum.py,
    tests/test_pass45_security.py,
    tests/test_pass59_295_user_key_masks.py,
    tests/test_pass59_trophy_dataloss.py, tests/test_password_floor.py,
    tests/test_pass59_240_secrets.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 44 (11d4edf8), 2026-12-15: user keys, test users and
  renamed admin are restored; config patches go to the object the code
  holds.
  **Layman:** A few tests leave users or keys in the shared test database, or patch the wrong config object. They will clean up after themselves.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-514] **The test run is faster: slow tests trimmed and unused plugins off (test, LOW).**
  - **Review type**: Test (review-tests, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L07#7, L08#9, L09#10, L09#11, L21#5, L21#11, L21#12, L22#3, L22#6,
    L22#7, L26#6, L28#7, L29#12, O-1
  - **Files**: tests/test_pass59_215_service_limits.py,
    tests/test_scrape_mobygames.py, tests/test_scraper_platform_maps.py,
    tests/test_xbox_openxbl.py, tests/test_updater.py,
    tests/test_pass59_244_recover.py, updater_apply.py,
    tests/test_upscale_worker.py, tests/test_rembg_worker.py,
    tests/test_shutdown_route.py, tests/test_pass59_packaging.py,
    tests/test_media_path_isolation.py, tests/test_path_browser.py,
    tests/test_pass45_security.py, pyproject.toml, scripts/ci_local.sh
  - **Fix needs a decision first**: L22#3, L26#6, O-1
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 44 (4d373fa1), 2026-12-15: frozen clocks for the pace
  tests, shared source walks and parses, short sleeps patched from the
  test side, five unused pytest plugins off.
  **Layman:** The checks that run before every push finish sooner, so mistakes show up faster.
  Kind: test.
  Source: review 2026-12-07.

- ✅ [PASS-59-515] **README and CONTRIBUTING answer a newcomer's questions and match the code (docs, MEDIUM).**
  - **Review type**: Docs (review-readme, review-ledger, check-doc-facts, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Known wrong now**: README.md's Xbox row still asks for an Azure app
    (Xbox uses an OpenXBL key since PASS-59-261); CONTRIBUTING.md says
    Python 3.10+ where the installer needs 3.12.
  - **Findings**: RR-R1.1, RR-R1.2, RR-R1.3, RR-R1.4, RR-R2.1, RR-R2.2, RR-R2.3,
    RR-R2.4, RR-R3.1, RR-R3.2, RR-R3.3, RR-R3.4, RR-R4.1, RR-R4.2,
    RR-R4.3, RR-R4.4, RR-R4.5, RR-R4.6, RR-R4.7, RL-F10, RL-F11
  - **Files**: README.md, CONTRIBUTING.md, docs/PROXY-DEPLOY.md
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 34 (0181b6ca). RR-R4.6 already right. The first
  sign-in line now names the setup wizard's account.
  **Layman:** Someone new can install, set up, update and contribute from the README alone, and it no longer gives wrong Xbox or Python facts.
  Kind: doc-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-516] **Roadmap items and spec status lines match what shipped (docs, LOW).**
  - **Review type**: Records (review-ledger, check-doc-facts, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Includes**: PASS-59-169, 351, 329 and 155 marked planned though
    built; spec Status lines still "accepted" for built features; three
    rows in docs/specs/migrations.md with a missing cell.
  - **Findings**: RL-F1, RL-F2, RL-F3, RL-F4, RL-F5, RL-F6, RL-F7, RL-F8, RL-F9,
    RL-C1, CDF-1, CDF-2, CDF-3
  - **Files**: roadmap.md, docs/specs/*.md, docs/specs/migrations.md
  - **Fix needs a decision first**: RL-F8
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-review-tests-docs.json`
    (gitignored, local only).
  Shipped in Batch 35 (6d19116f), 2026-12-14. RL-F8 settled by the user
  2026-12-14: one line in the Done index intro, no backfill. RL-F6
  (padded id 0298) left as is. PASS-59-64's spec line already said built
  in part.
  **Layman:** The to-do list and design documents say truthfully what is built and what is still open.
  Kind: doc-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-517] **Static-analysis leftovers cleared: typos, shell and YAML warnings (chore, LOW).**
  - **Review type**: Tools (check-code, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Details**: list and raw tool output in
    `.review-reports/2026-12-07/check-code.md` (local only).
  - **Findings**: CC-typos, CC-typos-config, CC-SC2015, CC-yamllint, CC-B324, CC-B103,
    CC-B113,
    ShellCheck 0.12 (2026-12-07): 5 new SC2337 warnings (grep -q in
    a pipe under pipefail)
  - **Files**: scripts/ci_local.sh, setup.sh, .github/, services/box3d/build.py,
    services/player_cores.py, services/updater.py
  Shipped in Batch 29 (dbbc20d0): SC2015, SC1091, SC2337 and yamllint
  fixed; B324 usedforsecurity=False; B103 nosec; B113 dismissed (current
  bandit no longer reports it); typos config extended, two test names
  corrected. typos, shellcheck, yamllint, actionlint clean.
  **Layman:** Small warnings from the code-checking tools are fixed or explained, so real problems stand out.
  Kind: chore.
  Source: review 2026-12-07.

- ✅ [PASS-59-518] **Setup finished-check and the scraper settings path each live in one place (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L01-F03, L01-F04, L01-F07
  - **Files**: app.py, services/jobs/platform_sync.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 61, 2026-12-21 (review fixes in the same batch). Full
  suite and pre-push gate passed; interrupted-jobs banner click-tested
  on a scratch server.
  **Layman:** Changing how setup is detected or where scraper settings live now means one edit, not four.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-519] **The job banner and job-type tables are kept in one place (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L01-F05, L01-F10, L01-F11
  - **Files**: app.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 61, 2026-12-21 (review fixes in the same batch). Full
  suite and pre-push gate passed; interrupted-jobs banner click-tested
  on a scratch server.
  **Layman:** Adding a new background job means one entry, and its banner shows a proper name.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-520] **Comments and docstrings in app.py say what the code does (docs, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L01-F01, L01-F09, L01-F12, L01-F23, L01-F24, L01-F25,
    L01-F26, L01-F27, L01-F30
  - **Files**: app.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 22 (be8f8f42), 2026-12-10. app.py comments and
  docstrings corrected (AI Fill limit, serving child, collector rank
  None, registrations, force-password check, get_stats,
  compress_response); dead row branches removed. The missing AI Fill
  hourly cap is filed as PASS-59-720.
  **Layman:** The rate-limit comment and other wrong comments in app.py stop misleading the next person.
  Kind: doc-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-521] **Logging and redaction code and comments say what is true (readability, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L01-F15, L01-F19, L01-F21, L01-F22, L01-F28, L01-C06
  - **Files**: log_manager.py, services/log_redactor.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 61, 2026-12-21 (review fixes in the same batch). Full
  suite and pre-push gate passed; interrupted-jobs banner click-tested
  on a scratch server.
  **Layman:** Log redaction and log reading are easier to change without leaking secrets or losing output.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-522] **Database connection and backup copies point at each other (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L01-F08, L01-F13, L01-F14, L01-F20
  - **Files**: services/database.py, services/jobs/base.py,
    scraper/base_scraper.py, updater_apply.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 61, 2026-12-21 (review fixes in the same batch). Full
  suite and pre-push gate passed; interrupted-jobs banner click-tested
  on a scratch server.
  **Layman:** A fix to database setup or backup is not missed in a second copy.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-523] **Hand-kept settings lists name each other or share one source (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L01-F06, L01-F16, L04-F01, L04-F02, L04-F04, L04-F11,
    L04-F12, L04-F13
  - **Files**: services/settings_validators.py,
    services/scraper_settings_validators.py, routes/scraper.py,
    routes/settings.py, settings_manager.py, docs/specs/themes.md
  - **Fix needs a decision first**: L01-F06
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 57 (2026-12-18, 1d384b00): the retired 'system' log
  category is removed (user's decision 2026-12-18; a saved file holding
  it still loads and drops it); one rawg_key_from helper; allowed
  themes, rating boards and log categories point at or are built from
  one source; true comments. All eight findings fixed.
  **Layman:** Adding a theme, secret key field, rating board or log category no longer fails to save or leaks to the browser.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-524] **Config, port and settings defaults are documented truthfully (docs, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L01-F02, L01-F17, L01-F18, L01-F29
  - **Files**: server_port.py, config.example.py, settings_manager.py,
    app.py
  - **Fix needs a decision first**: L01-F02
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 22 (be8f8f42), 2026-12-10. saved_server_port
  docstring says a missing value reads as the 5000 default (user's
  decision: fix the text). One _env_flag helper; config.example.py
  points to the other RETRODB_ variables; settings_manager comment
  moved.
  **Layman:** Someone changing a default or reading config.example.py is not told something false.
  Kind: doc-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-525] **Migration comments and shared helpers are true and warn about traps (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L04-F05, L04-F06, L04-F07, L04-F08, L04-F09, L04-F10,
    L04-F14, L04-F15, L04-F16, L04-F17, L04-F18, L04-F19, L04-F20
  - **Files**: services/migrations/_helpers.py,
    services/migrations/scripts/
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 61, 2026-12-21 (review fixes in the same batch). Full
  suite and pre-push gate passed; interrupted-jobs banner click-tested
  on a scratch server.
  **Layman:** Someone writing the next migration copies a safe pattern, not a trap.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-526] **Trademark signs are stripped by one shared list (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L04-F03
  - **Files**: services/achievement_linking.py, routes/platform_import.py,
    services/game_query.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-17 with Batch 53: already done in Batch 27 (c85b67d1)
  under PASS-59-527; game_utils.TRADEMARK_SIGNS serves imports, linking
  and the duplicate finder.
  **Layman:** Titles are cleaned the same way on import, in matching and in the duplicate finder.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-527] **Small core bugs: sign stripping, TGDB key name, settings cache copy, partial 007 indexes (bug, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L01-C03, L04-C01, L04-C02, L04-C04
  - **Files**: routes/platform_import.py, services/game_query.py,
    routes/settings.py, settings_manager.py,
    services/migrations/scripts/007_psn_user_id.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-11 in Batch 27 (c85b67d1). One sign set,
  game_utils.TRADEMARK_SIGNS, for imports, linking and PS3 trophies
  (L04-C01, L04-C02). Settings cache hits are deep copies (L01-C03). A
  partial 007 run makes both missing indexes (L04-C04). The TGDB key name
  had already been fixed under PASS-59-418. Tests red first.
  **Layman:** Imported titles match trophies, the settings page shows the TGDB key, and cached settings cannot be changed by a caller.
  Kind: fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-528] **Installer and launcher checks live in one place (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L02-F01, L02-F02, L02-F07, L02-F10
  - **Files**: start.sh, install.py, install_gui.py, installer_core.py
  - **Fix needs a decision first**: L02-F01, L02-F07
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  **Layman:** One rule for the graphics override, bundle check, folder list and pip hint, so installers cannot drift apart.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-529] **build_dist reads the version and the exclusion rules from one place (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L02-F04, L02-F05, L02-F06
  - **Files**: build_dist.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  **Layman:** The ZIP builder uses the same version source and exclusion rules with or without git.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-530] **Updater comments say what is a contract between releases (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L02-F03, L02-F11, L02-F12, L02-F13, L02-F14, L02-F15
  - **Files**: updater_apply.py, services/updater.py,
    release-standalone.sh
  - **Fix needs a decision first**: L02-F03
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  **Layman:** Comments on the update plan version, asset order, protected paths and backup copy tell the next editor what must not change.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-531] **Launcher install script and install window failure path are explained and safe (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L02-F08, L02-F09
  - **Files**: packaging/standalone/install-launcher.sh, install_gui.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  **Layman:** Desktop-entry installers agree and the failed-launch code says why it looks odd.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-532] **The CI gate, workflows and configs name one source for each setting (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L03-F01, L03-F02, L03-F09, L03-F10, L03-F12, L03-F13,
    L03-F17, L03-F21, L03-F22, L03-F23, L03-F24, L03-F25, L03-F26
  - **Files**: scripts/ci_local.sh, .github/workflows/release.yml,
    .semgrep.yml, .pre-commit-config.yaml, .githooks/pre-push,
    pyproject.toml, .github/workflows/ci.yml, .github/dependabot.yml
  - **Fix needs a decision first**: L03-F13, L03-F25
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  **Layman:** Job lists, Python version, semgrep command and hook comments no longer disagree.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-533] **Asset build scripts have true comments and one file list (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L03-F03, L03-F07, L03-F18, L03-F19, L03-F20, L03-F04
  - **Files**: build_js.py, build_css.py
  - **Fix needs a decision first**: L03-F03
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  **Layman:** The JS and CSS build scripts describe what they really do.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-534] **Helper scripts have one rule per idea and honest comments (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L03-F05, L03-F08, L03-F14, L03-F15, L03-F16, L03-F27,
    L03-F28, L03-F29, L03-F30
  - **Files**: scripts/audit_contrast.py,
    scripts/apply_po_translations.py, scripts/export_museum_seed.py,
    scripts/retrodb_launcher.py, scripts/gen_pseudolocale.py,
    scripts/translate_release.py
  - **Fix needs a decision first**: L03-F08
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  **Layman:** Contrast audit, seed export, launcher and translation helpers stop keeping copies of rules.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-535] **The two onnxruntime repair scripts point at each other (readability, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L03-F11
  - **Files**: scripts/fix_onnxruntime_rocm_rocsolver.sh,
    scripts/fix_onnxruntime_rocm_libhipblas.sh
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  **Layman:** Users know which script to run.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-536] **Installer, ZIP builder and updater edge cases fixed (bug, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L02-C01, L02-C02, L02-C04, L02-C06, L02-C07
  - **Files**: build_dist.py, install_gui.py,
    packaging/standalone/install-launcher.sh, updater_apply.py,
    services/updater.py
  - **Fix needs a decision first**: L02-C01, L02-C02, L02-C07
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 28 (d64b2275): installer launch message shows and a
  failed launch adds no poller (L02-C01/C02, traced), dist-named
  checkout packs, psn-npsso.env protected, CPU build updates to CPU
  (L02-C04/C06/C07).
  **Layman:** Correct ZIP version, no-git builds from any folder name, quoted launcher paths, protected credential file.
  Kind: fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-537] **Build and helper scripts no longer go stale or misreport (bug, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L03-C03, L03-C06, L03-C07, L03-C09
  - **Files**: scripts/hook-on-static-asset-edit.sh, build_css.py,
    build_js.py, scripts/translate_release.py,
    scripts/export_museum_seed.py, scripts/audit_contrast.py,
    scripts/retrodb_launcher.py, scripts/fix_onnxruntime_rocm_rocsolver.sh
  - **Fix needs a decision first**: L03-C06, L03-C07
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 28 (d64b2275): build_js watches vendor files,
  rocsolver script survives pipefail, audit_contrast refuses a missing
  theme (L03-C03/C06/C09). L03-C07 dismissed: the libhipblas advice is
  right.
  **Layman:** Reminder hook, font and vendor freshness, seed ids, contrast audit and translation retry behave as described.
  Kind: fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-538] **Reset, bulk clear and delete use one shared column and unlink list (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L05-F01, L05-F09, L05-F14, L07-F25, L14-F06, L14-F07,
    L14-F22
  - **Files**: routes/games.py, routes/games_media.py,
    routes/maintenance.py, services/game_cleanup.py,
    services/game_utils.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 45 (dd50a76b). L05-F01 and L05-F14 were already fixed
  (PASS-59-415; the bulk_scrape query is gone).
  **Layman:** Today three places each keep their own list of what to wipe or unlink when a game is reset or deleted, and the lists have drifted apart.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-539] **Single-game scrape and manual search share one match picker, and the unused route is retired (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L05-F02, L05-F03, L05-F08, L14-F03
  - **Files**: routes/bulk_scrape.py, routes/games_search.py,
    services/game_metadata_service.py
  - **Fix needs a decision first**: L05-F02
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 45 (191a5170, eeda37bd). The unused single-game route
  was already retired (PASS-59-440). L14-F03: the wrapper documents the
  two jobs that bypass it; routing them through it would change
  behaviour.
  **Layman:** One live copy of the match-picking and filename-cleaning rules, so a fix reaches every screen.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-540] **Bonus-disc auto-link uses the same matcher and escaping as the manual link (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L05-F04, L05-F12, L05-F13, L14-F24
  - **Files**: routes/bonus_discs.py, routes/games.py,
    services/game_query.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 45 (d7695445). The copies of the LIKE escaping in
  routes/trophies.py are left for PASS-59-735.
  **Layman:** The sweep follows the same parent-matching rules as the helpers, so improving one improves both.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-541] **Game page code in routes/games.py has one list of editable fields, one card query and no stale comments (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L05-F05, L05-F06, L05-F07, L05-F10, L05-F11, L05-F15,
    L05-F16, L05-F17, L05-F18, L05-F19, L05-F20, L05-F21, L05-F22, L14-F05
  - **Files**: routes/games.py, routes/collections.py, routes/versions.py,
    services/game_query.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 45 (406dfff4). L05-F05, splitting the edit branch of
  game_detail, is left for PASS-59-734.
  **Layman:** Fewer copies of the field list and card query, and comments and dead flags that no longer mislead.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-542] **Reports and filename suggestions share one region vocabulary and one suggestion builder (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L07-F02, L07-F04, L07-F05, L07-F06, L07-F07, L07-F08,
    L07-F09, L07-F10, L07-F11, L14-F04, L14-F01
  - **Files**: routes/reports.py, services/game_metadata_service.py,
    services/game_utils.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  **Layman:** Region tags, the filename builder and the import-prefix list each live in one place, so the reports stop disagreeing.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-543] **ROM Tools has one duplicate finder, one image-hash copy and one task start-up (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L07-F03, L07-F12, L07-F13, L07-F14, L07-F15, L07-F16,
    L07-F17, L07-F18, L07-F19, L07-F20, L07-F21, L07-F22, L07-F23
  - **Files**: routes/tools.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-19 (Batch 59, e1b31f02): the duplicate scan is
  module-level (_run_duplicate_scan and helpers); _start_task/_run_task
  replace five hand-built task records; _requested_root, _inside_root,
  _rejected_outside_library and _enter_file replace repeated guards;
  _dhash deleted for image_dedup.compute_dhash; one _timestamp.
  Behaviour kept.
  **Layman:** The route and the class stop being two diverging copies of the same finder, and repeated guards collapse to one.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-544] **Maintenance, log and analytics code say what they do and keep rules in one place (readability, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L07-F24, L07-F27, L07-F28, L07-F29, L07-F30, L07-F32,
    L07-F26, L07-F31, L07-F33, L07-F34
  - **Files**: routes/maintenance.py, services/analytics.py,
    routes/scrape_logs.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-16 (Batch 51, e46dc662): _game_data_changed clears
  both caches after scan, clean-missing, clear-CLZ and clear-scraped;
  _count_listed_values replaces seven loops; unrated count from
  RATING_SYSTEM_KEYS; _bad_log_name is the one log-name guard (400
  path-like, 403 bad prefix); comments on scores, the Batch N fallback,
  system_ logs and legacy aliases. L07-F24 needed no change (job_reply
  already used).
  **Layman:** Cache clearing, score scaling, filename guards and similar rules are written once or explained.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-545] **Rating, platform and franchise tables in game_utils.py derive from one source (readability, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L14-F08, L14-F09, L14-F10, L14-F14, L14-F15, L14-F18,
    L14-F19, L14-F20, L14-F23, L14-F25, L14-F26
  - **Files**: services/game_metadata_service.py, services/game_utils.py,
    services/game_query.py, services/normalization.py,
    services/version_groups.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 47 (2937b8ce). RATING_SYSTEM_KEYS and the new
  RATING_COLUMNS derive from RATING_SYSTEMS; the retro rating cap covers
  lynx, jaguar, sms, gg, sfc, coleco and bbcmicro; detect_system_type
  takes the longest matching name;
  settings_manager.DEFAULT_REGION_OPTIONS is the one region default.
  L14-F18 had partly changed: the SELECT was already derived, only the
  docstring was wrong. L14-F15 (split game_utils.py) dismissed: the two
  halves share only the file, and a split would touch every importer for
  no behaviour gain. Lists left out: PASS-59-737.
  **Layman:** Adding a rating board or system means one edit, and table headings match their entries.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-546] **Game services have true header comments and no duplicate checkers (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L14-F02, L14-F11, L14-F12, L14-F13, L14-F16, L14-F17,
    L14-F21, L14-F27
  - **Files**: services/version_groups.py, services/play_sessions.py,
    services/game_query.py, services/normalization.py,
    services/duplicate_entries.py, services/game_media_service.py,
    services/game_metadata_service.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-22 (Batch 64). List rules shared by _listed_rules;
  comments true.
  **Layman:** Comments such as "only module that writes" are corrected and small duplicate rules are merged.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-547] **Renaming ROMs and the region check treat multi-region tags, arcade sets and placeholders correctly (bug, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L07-F01, L07-C01, L07-C02, L07-C04, L07-C05
  - **Files**: routes/reports.py, routes/games_media.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 32 (9daf570f).
  **Layman:** Some rename paths can write the word Publisher into a file name, rename arcade sets MAME needs, and miss "(USA, Europe)".
  Kind: fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-548] **Resetting or clearing games keeps arcade titles, removes media, and runs as one step; bonus-disc sweep respects existing discs (bug, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L05-C01, L05-C02, L14-C02, L14-C03, L14-C04
  - **Files**: routes/bonus_discs.py, services/game_utils.py,
    services/game_cleanup.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 25 (4ebb6a69), 2026-12-11. Reset keeps and locks
  an arcade title; Clean Missing ROMs and Clear CLZ Imports delete media
  and refresh filters; the CLZ clear is one transaction; auto-link skips
  a game with its own discs and matches en dashes.
  **Layman:** Clearing data can turn MAME titles into set names, leave orphan files, or half-apply.
  Kind: fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-549] **Filter counts, local search, wishlist priority, bulk append and video uploads handle edge cases (bug, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L05-C03, L05-C04, L05-C08, L14-C01, L14-C05, L14-C06
  - **Files**: routes/games.py, routes/collections.py,
    routes/games_search.py, services/game_media_service.py,
    services/normalization.py, services/game_query.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in f618eff2 (Batch 9).
  **Layman:** Several small wrong results: hidden bonus discs shown in search and counts, a duplicated name, a true priority, owner-only video files.
  Kind: fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-550] **Game page messages are translated, logging and job-control replies match their docs, and dead rating code is removed (i18n, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L05-C05, L05-C06, L05-C07, L14-C07
  - **Files**: routes/games.py, routes/maintenance.py,
    services/analytics.py, services/game_utils.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in f618eff2 (Batch 9). The four ledger findings; no
  job-control or analytics finding was in the ledger for this item.
  **Layman:** Untranslated messages, unlogged edits, refused job controls answering 200, and an unused buggy function.
  Kind: fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-551] **PSN trophy rows and RA progress are each written by one shared function (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L06-F01, L06-F03
  - **Files**: routes/trophies.py, services/jobs/psn_refresh.py,
    routes/achievements.py, services/jobs/ra_sync.py
  - **Fix needs a decision first**: L06-F01
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-17 in Batch 53 (6b85899b). One save_psn_game_trophies
  for single-game sync and bulk refresh (user chose the sync rules,
  2026-12-17); one _upsert_ra_progress keeps stored points when RA sends
  no list. Tests red first.
  **Layman:** Two code paths save the same data with different rules; they should share one.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-552] **Comments in the trophy routes and PSN/RA jobs say what the code really does (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L06-F02, L06-F06, L06-F07, L06-F08, L06-F09, L06-F17,
    L06-F18, L06-F19, L06-F20, L06-F21, L20-F05, L20-F06, L20-F07,
    L20-F08, L31-F18, L31-F19
  - **Files**: routes/trophies.py, routes/achievements.py,
    routes/collector_trophies.py, services/achievement_linking.py,
    services/jobs/psn_refresh.py, services/jobs/psn_keepalive.py,
    services/jobs/ra_sync.py, services/jobs/webp_migrate.py,
    templates/psn_trophy_detail.html, templates/achievements_system.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-17 in Batch 53 (e4e83e77, 1c1d7fe0, 213083a7). L06-F02
  was already true after 551.
  **Layman:** Several comments say something false or old; fix them so the next editor is not misled.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-553] **Trophy and achievement routes keep each shared rule in one place (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L06-F10, L06-F11, L06-F12, L06-F13, L06-F14, L06-F15,
    L06-F16, L06-F22, L06-F23
  - **Files**: routes/trophies.py, routes/achievements.py,
    routes/ra_sync.py, routes/collector_trophies.py
  - **Fix needs a decision first**: L06-F15, L06-F23
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-17 in Batch 53 (1d7e9d86). L06-F15 shared only within
  the trophy and achievement routes (user, 2026-12-17). L06-F23 deferred
  to PASS-59-749.
  **Layman:** Filters, folder lists and settings reads are copied; each should live once.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-554] **Background jobs keep shared rules in one place (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L20-F04, L20-F09, L20-F10, L20-F11, L20-F14, L20-F15,
    L20-F16, L20-F17
  - **Files**: services/jobs/ra_queue.py, services/jobs/ra_sync.py,
    services/jobs/ra_refresh.py, services/jobs/webp_migrate.py,
    services/jobs/museum.py, services/jobs/platform_sync.py,
    services/jobs/psn_refresh.py
  - **Fix needs a decision first**: L20-F04
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  **Layman:** The RA queue matches English text, and provider tables and checkpoints are copied across jobs.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-555] **The long museum and PSN job functions are split into readable steps (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L20-F12, L20-F13
  - **Files**: services/jobs/museum.py, services/jobs/psn_refresh.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  **Layman:** Two very long job functions are hard to follow; split them.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-556] **Trophy and achievement pages share their playtime panel, sync script, colours and header (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L31-F03, L31-F04, L31-F06, L31-F07, L31-F08, L31-F09,
    L31-F10, L31-F11, L31-F12, L31-F13, L31-F14, L31-F16, L31-F17,
    L31-F15, L31-F05
  - **Files**: templates/psn_trophy_detail.html,
    templates/psn_trophies.html, templates/steam_achievements.html,
    templates/xbox_achievements.html, templates/local_trophy_detail.html,
    templates/local_trophies.html, templates/achievement_game.html,
    templates/achievements_system.html
  - **Fix needs a decision first**: L31-F06
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-17 in Batch 53 (1c1d7fe0). L31-F06: only the PSN game
  page Refresh was ungated; now editor-only. F07, F09 and F13 partly:
  RPCS3 playtime keeps its own code, headers differ, PSN grid loader
  twin noted. Walked headless on :5001.
  **Layman:** Copied page code has drifted; share it so a fix lands everywhere.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-557] **Unused trophy and achievement code is removed (dead code, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L06-F05, L31-F20, L31-F21, L06-C05
  - **Files**: scraper/retroachievements.py,
    templates/achievements_system.html, templates/psn_trophies.html,
    routes/trophies.py
  - **Fix needs a decision first**: L06-C05
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-16 (Batch 51, 5451e9f1, 6baa871a, 4dbb13c7): removed
  get_user_game_progress, three unused JS functions and gameProgress on
  the system achievements page, and the unread data-on-error-final
  attribute. L06-C05 decided by the user 2026-12-16: nothing called
  /api/psn/save-hltb, so the route is removed; the psn_games hltb_*
  columns and their data stay.
  **Layman:** Delete code and saved values nothing uses.
  Kind: chore.
  Source: review 2026-12-07.

- ✅ [PASS-59-558] **RA aliases, PSN refresh errors, emoji and small trophy page faults are fixed (bug, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L06-C04, L06-C02, L20-C01, L20-C03, L31-C02, L31-C03,
    L31-C05, L31-C08
  - **Files**: services/achievement_linking.py,
    services/jobs/psn_refresh.py, templates/collector_trophies.html,
    templates/psn_trophies.html, routes/trophies.py,
    templates/psn_trophy_detail.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 15 (1848563e), 2026-12-09.
  **Layman:** Some Mega Drive and 32X games miss file matching; a few small visible and error-text faults.
  Kind: fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-559] **Default-controller code in controllers.py says what it does and has no dead table or twin endpoint (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L08-F01, L08-F03, L08-F10, L08-F20
  - **Files**: routes/controllers.py
  - **Fix needs a decision first**: L08-F03
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-22 (Batch 66). Unused table gone; both endpoints set
  defaults through one helper; storage unchanged.
  **Layman:** Removes an unused table and a misleading "legacy" comment so an edit to the default controllers has an effect.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-560] **Comments on roles, sign-in tokens and launch permissions match the code (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L08-F05, L08-F06, L08-F19, L08-F23, L08-F24, L08-F27
  - **Files**: routes/auth.py, services/auth.py, routes/launch.py,
    routes/emulators.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 57 (2026-12-18, 1d384b00): comments on roles, CSRF at
  login, launch and emulator guards match the code. L08-F24 was already
  fixed (both launch routes call _launch_denied).
  **Layman:** Fixes comments that claim things the code does not do, so nobody deletes needed lines.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-561] **Sign-in session, password rule and last-admin rule each live in one place (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L08-F07, L08-F08, L08-F09, L08-F16, L08-F30
  - **Files**: routes/auth.py, services/security.py, app.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 57 (2026-12-18, 1d384b00): one _start_session for
  login and both password changes; MIN_PASSWORD_LENGTH and
  _password_too_short for every password route in routes/auth.py (setup
  uses the constant); one last-admin rule for delete; user delete also
  clears leftover avatar files; rate-limit keys named key. All five
  findings fixed.
  **Layman:** Three copies of the session reset and several of the password rule have drifted apart.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-562] **Settings and launch routes have true comments and one backup-folder helper (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L08-F11, L08-F12, L08-F17, L08-F18, L08-F21, L08-F22,
    L08-F25, L08-F26
  - **Files**: routes/settings.py, routes/systems.py,
    routes/launch_settings.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 57 (2026-12-18, 1d384b00): one backups_dir() in
  services/database.py for settings and the updater; format_size
  imported, not copied; restore, route and import comments true. All
  eight findings fixed.
  **Layman:** Comments about restore, routes and imports describe code that is gone.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-563] **Security helper comments name what the code really checks (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L08-F13, L08-F14, L08-F15, L08-F28, L08-F29, L08-F31
  - **Files**: services/security.py, services/ssrf.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 57 (2026-12-18, 1d384b00): path-check, login-limiter
  and outbound-URL comments name what the code checks. All six findings
  fixed.
  **Layman:** Comments in the path check, login limiter and outbound-URL check describe lists and calls that do not exist.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-564] **The Museum controller card is built from one source (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L24-F01, L24-F02, L24-F09, L24-F10, L24-F11
  - **Files**: static/js/museum.js,
    templates/museum/_parts/controllers.html
  - **Fix needs a decision first**: L24-F01
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-22 (Batch 66). A rebuilt card carries the name; the
  upload and compare limits each come from one place.
  **Layman:** The JavaScript copy of the card has drifted from the template; limits are typed several times.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-565] **Shared page JavaScript helpers are used instead of hand copies (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L24-F03, L24-F04, L24-F05, L24-F06, L24-F07, L24-F08,
    L24-F12, L24-F13, L24-F14
  - **Files**: static/js/rom-tools.js, static/js/emulators-settings.js,
    static/js/achievements.js, static/js/settings-page.js,
    static/js/hardware-model.js, static/js/ra-sign-in.js
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 54 (2026-12-17, 33fe9812): one scrollToSection in
  utils.js for Settings, Controllers and Emulators; one core-item poll
  (waitForCoreItem); one sync-button reset (RASync.restoreButton);
  unused ProgressTracker removed; CSRF header left to the base.html
  fetch wrapper; true comments. All nine findings fixed (L28-F14 with
  L24-F13). Cheat-pack download progress now names the pack.
  **Layman:** Progress bars, status polling and button resets are written by hand many times with drift.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-566] **Settings page has no dead code and no misleading banners (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L28-F03, L28-F20, L28-F21, L28-F22, L28-F23, L28-F24
  - **Files**: templates/settings.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 57 (2026-12-18, 1d384b00): the dead settings
  scroll-highlight and unused scraper-toggle, status and confirm-modal
  CSS removed; banners and comments true. All six findings fixed.
  **Layman:** Removes an unused scroll-highlight block, unused CSS and wrong comments.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-567] **Settings page repeated rules are written once (readability, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L28-F04, L28-F05, L28-F06, L28-F07, L28-F08, L28-F09,
    L28-F10, L28-F11, L28-F12, L28-F13, L28-F15, L28-F16, L28-F25
  - **Files**: templates/settings.html, templates/_settings_tabs/*.html,
    templates/scraping.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 58 (2026-12-18, bf19f937, 2465786a): account sign-ins
  and data maintenance moved to static/js/settings-accounts.js and
  settings-maintenance.js; setButtonBusy and the result-box helpers
  replace retyped markup; rate limits, scraper names, defaults, log
  categories and the region default each have one source, which the
  route passes in; role_icon is one Jinja global (player keeps the
  viewer icon); the settings tabs check has_perm('manage_settings'). A
  headless click test caught setButtonBusy missing its window export
  before the push. All thirteen findings fixed.
  **Layman:** Scraper lists, limits, defaults, role icons and button resets are typed many times in the page.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-568] **First-run setup shares the folder browser and its rules with the rest of the app (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L28-F01, L28-F02, L28-F17, L28-F18, L28-F19
  - **Files**: templates/setup.html, templates/base.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 58 (2026-12-18, 930a6f52): setup uses the shared
  folder browser in base.html through an endpoint option, so it lists
  Windows drives, traps focus, and both say "1 file" in the page
  language; the step order lives only in setup_steps (stepBy); the IGDB
  and ScreenScraper sign-up links live in _macros/api_links.html.
  L28-F17: neither server route trims a password, so saveUser's browser
  check stopped trimming; setup already matched. All five findings
  fixed.
  **Layman:** Setup has its own copy of the folder browser, which has drifted from the shared one.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-569] **Auto-assign of default controllers handles hand-set defaults and 32x/tg16 folders (bug, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L08-C02, L08-C03
  - **Files**: routes/controllers.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-11 in Batch 27 (c85b67d1). Auto-assign skips a
  hand-set default in system_controllers (L08-C02) and covers 32x and
  tg16 folders (L08-C03). Test red first.
  **Layman:** Auto-assign counts hand-set defaults as missing and skips two folders.
  Kind: fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-570] **Small server slips in settings, launch and emulator routes are fixed (bug, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L08-C05, L08-C08, L08-C09, L08-C10, L08-C11, L08-C12,
    L08-C13
  - **Files**: routes/settings.py, routes/auth.py, routes/emulators.py,
    routes/launch.py, routes/launch_settings.py, services/auth.py,
    services/ssrf.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-09 in Batch 19 (45789a04). L08-C05: /api/settings
  applies logging and path changes at once (_apply_live). L08-C08: an
  unknown role answers 422. L08-C09: the mapping upsert returns its id
  with RETURNING. L08-C10: a portable script must be runnable to be
  offered. L08-C11: kill and disk-next follow launch_required_permission
  (_launch_denied). L08-C12: the sign-in refusal is translated in all 20
  locales. L08-C13: validate_redirect_chain checks every hop for https
  when asked. Tests red on the old code.
  **Layman:** Unreliable saved ids, stuck permissions, untranslated message and loose redirect check.
  Kind: fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-571] **Settings and setup page small bugs are fixed (bug, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L24-C05, L24-C07, L28-C02, L28-C03, L28-C04, L28-C05,
    L28-C06
  - **Files**: templates/settings.html, templates/setup.html,
    templates/_settings_tabs/system.html, static/js/achievements.js,
    static/js/hardware-model.js
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 18 (b03354ea), 2026-12-09.
  **Layman:** System Logs switches do nothing; setup and rate-limit checks have small slips.
  Kind: fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-572] **Names, comments and guards in the museum, scraper and import routes say what the code does (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L09-F01, L09-F11, L09-F12, L09-F13, L09-F14, L09-F21,
    L09-F22, L09-F23, L09-F24
  - **Files**: routes/museum.py, routes/scraper.py,
    routes/platform_import.py, routes/clz_import.py,
    services/museum_views.py, services/museum_seed.py
  - **Fix needs a decision first**: L09-F23
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-22 (Batch 66). Names and comments true; the seed
  builds its placeholders from its column list.
  **Layman:** Several names and comments say the opposite of what the code does. They are corrected so the next person is not misled.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-573] **Storing a museum controller photo and its credit goes through one helper (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L09-F02, L09-F03
  - **Files**: routes/museum.py, services/jobs/museum_images.py,
    tests/test_pass59_350_controller_catalog.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-22 (Batch 66). _store_controller_photo; the credit
  rules were already right and are now tested through the routes.
  **Layman:** Today three places write the controller photo and decide about its credit differently. After this, one helper does it and the caller says whether the credit travels.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-574] **The list of arcade and system types lives in one place (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L09-F04, L34-F06
  - **Files**: routes/museum.py, services/game_utils.py,
    templates/museum/gallery.html, templates/museum/_parts/filters.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-22 (Batch 66). The museum reads SYSTEM_TYPE_MAP, with
  three exceptions (PASS-59-804).
  **Layman:** The museum keeps its own lists of arcade systems and system types, so some arcade boards show as consoles. After this, the shared system map decides.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-575] **AI provider tables and probe requests are written once (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L09-F05, L09-F09, L09-F10, L09-F19, L09-F20, L09-F25,
    L09-F26
  - **Files**: routes/scraper.py, routes/settings.py, routes/museum.py,
    services/jobs/museum.py, scraper/scrape_ai.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 49 (9579f722). One provider table, provider_call()
  and provider_auth_headers(); the Settings key test sends the Gemini
  key in a header, not the address. Limit headers share only the common
  part.
  **Layman:** The provider list, defaults and test-call code are copied in several files and have already drifted. After this, adding a provider is one edit.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-576] **Steam, Xbox and PSN imports share one routine and one permission rule (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L09-F07, L09-F08
  - **Files**: routes/platform_import.py, routes/clz_import.py
  - **Fix needs a decision first**: L09-F08
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-22 (Batch 66). One import loop; the two permission
  rules are kept, each naming the other.
  **Layman:** Three copies of the import steps have drifted apart. One routine means a fix lands everywhere.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-577] **The longest route functions are split into readable steps (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L09-F15, L09-F16, L09-F17, L09-F18
  - **Files**: routes/scraper.py, routes/clz_import.py, routes/museum.py
  - **Fix needs a decision first**: L09-F18
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 49 (9579f722, bb3c73db). Scraper checks and allowance
  are one function per service; CLZ parse and the museum image fetch are
  split into named steps in the same files (user, 2026-12-16).
  **Layman:** Very long functions with deep nesting hide the flow of the code. They are split into named steps.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-578] **System catalog facts and makers are kept in one place (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L15-F01, L15-F02, L15-F03, L15-F11, L15-C02
  - **Files**: services/system_catalog.py, services/formatters.py,
    services/museum_views.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  **Layman:** The same hardware facts are typed several times and a second maker table overrides the catalog. After this, a correction is made once and parsed fields are marked as such.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-579] **Small helper services state plainly what they do (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L15-F05, L15-F07, L15-F08, L15-F09, L15-F10, L15-F16,
    L15-F17, L15-F04
  - **Files**: services/template_filters.py, services/i18n_labels.py,
    services/i18n.py, services/action_names.py,
    services/platform_tokens.py, templates/psn_trophy_detail.html,
    templates/game_detail.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 54 (2026-12-17, 96c61a76): i18n_labels, i18n,
  action_names and platform_tokens comments and docstrings say what the
  code does. L15-F04 and L15-F05 were already fixed (psn_trophy_detail
  uses trophy_type_name; timestamp_to_date is gone).
  **Layman:** Date, trophy-name, language and token helpers have copies, misleading comments or missing notes. They are tidied up.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-580] **The MAME set-name and BIOS rules are written once (readability, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L15-F12, L15-F13, L15-F14, L15-F15
  - **Files**: services/mame_names.py, services/cheats.py,
    routes/games.py, services/game_query.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  **Layman:** The rule for a MAME set name and the BIOS marker are typed in several files. A change would need all of them.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-581] **The Controllers page keeps each list and sequence in one place (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L34-F01, L34-F02, L34-F04, L34-F05, L34-F15, L34-F16,
    L34-F17, L34-F18, L34-F19, L34-F20
  - **Files**: templates/controllers.html,
    docs/mockups/series-timeline/2-family-tree.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  **Layman:** The maker list, jump letters and reload steps are copied inside one page and already differ. Wrong comments also point at tabs and tables that do not exist.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-582] **The museum console pages share their repeated blocks (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L34-F07, L34-F08, L34-F09, L34-F10, L34-F13, L34-F11,
    L34-F12, L34-F14
  - **Files**: templates/museum/gallery_system.html,
    templates/museum/hall_system.html,
    templates/museum/encyclopedia_system.html,
    templates/museum/_parts/browse_foot.html,
    templates/museum/_parts/dialogs.html,
    templates/museum/_parts/model_credit.html
  - **Fix needs a decision first**: L34-F13
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  **Layman:** History, specs, controllers, editor check and the lightbox are copied across the gallery, hall and encyclopedia pages and already differ. Shared parts remove that.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-583] **Small settings, import and logging mistakes are fixed (bug, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L09-C02, L09-C09, L15-C04
  - **Files**: routes/settings.py, routes/museum.py,
    routes/platform_import.py, services/i18n.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-09 in Batch 19 (45789a04). L09-C02: the museum warning
  logs the system_id it was given. L09-C09: a PSN game on an unknown
  console is matched against PS4 games. L15-C04: available_locales()
  keeps its cache only once every language folder holds its catalog. The
  missing config key (L09-C06) shipped in Batch 18; its twin key list is
  PASS-59-713.
  **Layman:** A missing config key, a log line that always says system_id None, an unknown PSN console getting no duplicate check, and a language list that can stay stale.
  Kind: fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-584] **Museum lists, makers and dates show the right things (bug, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L15-C01, L15-C03, L34-C03, L34-C04
  - **Files**: services/system_catalog.py, services/formatters.py,
    templates/museum/_parts/item_attrs.html, templates/controllers.html,
    services/template_filters.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-11 in Batch 27 (c85b67d1). Family lines group by the
  first maker (L15-C01). Steam last played uses the tz filter (L15-C03).
  The # jump button follows the cards' rule (L34-C03). Newest first puts
  undated exhibits last (L34-C04). Checked in headless Chrome.
  **Layman:** Some makers split into separate lines, undated systems sort as newest, the # jump button stays off, and Steam last-played can be a day out.
  Kind: fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-585] **Small scraper download and fallback faults are fixed (bug, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L10-C01
  - **Files**: scraper/metadata_merger.py, scraper/base_scraper.py,
    scraper/hybrid_scraper.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-09 in Batch 13 (d22a679a): base_scraper.download_image
  and metadata_merger._download_and_finalize chmod 0644 before the
  rename (L10-C01). L10-C02 and L10-C03 had shipped in Batch 11 under
  PASS-59-410.
  **Layman:** Picture files get normal permissions, a Full Re-scrape replaces old TheGamesDB art, and fallback ScreenScraper matches use all names.
  Kind: fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-586] **AI Fill bulk reports progress correctly and does not pay twice for the same game (bug, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L19-F01, L19-F04, L19-F05
  - **Files**: services/jobs/ai_fill_bulk.py, services/ai_fill.py
  - **Fix needs a decision first**: L19-F01, L19-F05
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 30 (ce8eb60b), 2026-12-12. L19-F01 (user, 2026-12-12)
  an answer with nothing new leaves an ai_fill history entry, so re-runs
  skip it; L19-F04 the status key is success_count; L19-F05 a resumed
  include_done run skips games done since started_at. Spec row:
  docs/specs/jobs.md (9cef6094). Tests red first:
  tests/test_pass59_batch30_ra_ai.py.
  **Layman:** The progress reply stops reporting failure early, and games the AI had nothing to add for are not asked again.
  Kind: fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-587] **Comments in the scraper core say what the code does (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L10-F01, L10-F03, L10-F14, L10-F16, L10-F18, L10-F22,
    L10-F25, L10-F26, L10-F27, L10-F28, L10-F29, L10-F30, L10-F31, L10-F32
  - **Files**: scraper/hybrid_scraper.py, scraper/scraper_manager.py,
    scraper/metadata_merger.py, scraper/base_scraper.py,
    scraper/title_normalizer.py, scraper/match_scorer.py
  - **Fix needs a decision first**: L10-F03
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 49 (50fce51a). Comments say what the code does
  (scrapers.md line for L10-F01 too); one APOSTROPHES list and rule
  (user, 2026-12-16), match scores pinned unchanged.
  services/achievement_linking.py keeps its own list: PASS-59-741.
  **Layman:** Wrong or stale comments and docstrings in the scraper are corrected, and the apostrophe rule is stated once.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-588] **The scrape function names its flags truthfully and fails on unknown sources (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L10-F02, L10-F08, L10-F11, L10-F17
  - **Files**: scraper/hybrid_scraper.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 49 (df1bc6b0). Fallback helpers take media_force; an
  unknown fallback source raises ValueError.
  **Layman:** media_force is named as such, unknown fallback sources raise, and the long function is easier to follow.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-589] **The scraper core keeps one copy of each repeated rule (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L10-F04, L10-F05, L10-F06, L10-F07, L10-F12, L10-F13,
    L10-F15, L10-F23, L10-F24
  - **Files**: scraper/metadata_merger.py, scraper/base_scraper.py,
    scraper/hybrid_scraper.py, scraper/match_scorer.py
  - **Fix needs a decision first**: L10-F04
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 49 (d3099b8a, e7eb6c40). One downloader core
  _fetch_atomic (fsync, 0644) with the cited names as wrappers (user,
  2026-12-16); base_scraper.download_image kept apart for its SSRF pin
  path. One retry loop, one screenshot loop (TGDB still its own:
  PASS-59-740). ScreenScraper ratings now read the shared table, so they
  are stored in the same form as IGDB.
  **Layman:** Downloaders, retry loops, screenshot blocks, title cleaners, ratings and credentials each live in one place.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-590] **Settings constants and connection setup live in one place (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L10-F09, L10-F10, L10-F19, L10-F20, L10-F21, L19-F15
  - **Files**: scraper/scraper_manager.py, scraper/match_scorer.py,
    scraper/hybrid_scraper.py, services/wishlist_scraper.py,
    services/jobs/base.py, scraper/base_scraper.py, routes/settings.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 49 (ea7eaaa7, 427ba94a). empty_metadata(),
  GAME_DETAIL_FIELDS, MIN_MATCH_SCORE (Settings Reset reads it, pinned),
  configure_connection for all three connection setups.
  **Layman:** The match score default, exact score, IGDB fields, wishlist seed dict and database connection settings are each defined once.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-591] **Job code comments and docs match the code (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L19-F03, L19-F06, L19-F09, L19-F17, L19-F18, L19-F19,
    L19-F20, L19-F21, L19-F22, L19-F23
  - **Files**: services/jobs/bulk_scrape.py, services/jobs/base.py,
    services/jobs/__init__.py, services/jobs/ss_region_repair.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  **Layman:** Comments about job snapshots, locks, statuses and counters are corrected.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-592] **Job code shares one copy of repeated logic (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L19-F02, L19-F07, L19-F10, L19-F11, L19-F13, L19-F14,
    L19-F16, L19-F08, L19-F12
  - **Files**: services/jobs/bulk_scrape.py, services/jobs/hltb_bulk.py,
    services/jobs/alt_titles_backfill.py, services/jobs/base.py,
    routes/bulk_scrape.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  **Layman:** Queue swap/demote, HLTB helpers, worker skeleton and source-name map each exist once.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-593] **One AI-reply reader, one provider list and one failure path (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L11-F02, L11-F07, L11-F15, L11-F20
  - **Files**: scraper/scrape_ai.py, routes/scraper.py,
    services/jobs/museum.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-16 (Batch 50, 439deaea + 5c850d41): public names for
  the AI calls (get_active_provider, call_gemini/openai/claude,
  json_object, official_title_context); museum replies use the shared
  extractor (a one-object list still reads); _reply_data is the one
  failure path; a test pins every PROVIDERS entry is wired everywhere,
  so _ai_test_request keeps its per-provider bodies but cannot miss one.
  **Layman:** The AI code reads replies three ways and lists providers in many places.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-594] **ScreenScraper replies and login are handled in one place each (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L11-F03, L11-F04, L11-F14, L11-F17, L11-F30, L11-F31,
    L11-F32
  - **Files**: scraper/scrape_screenscraper.py, routes/scraper.py
  - **Fix needs a decision first**: L11-F03
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-16 (Batch 50, 4e22084f + 5c850d41): _classify_reply is
  the one reply reader for the live paths; get_game_info and
  parse_game_data left as they are (user, 2026-12-16; PASS-59-217 pins
  them). auth_params shared with routes/scraper.py. Intended change: a
  not-found reply that also names the quota no longer stops
  ScreenScraper (pinned).
  **Layman:** Reading a ScreenScraper reply and building its login are done several ways.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-595] **IGDB search and detail queries share one definition and clear comments (readability, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L11-F05, L11-F09, L11-F11, L11-F29
  - **Files**: scraper/scrape_igdb.py, scraper/hybrid_scraper.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-16 (Batch 51, be5e0df6): search_games split into
  _add_without_version_filter and _format_search_result; the remaster
  retry scorer is named and its constants explained; header says IGDB
  can be primary. L11-F05 needed no change (GAME_DETAIL_FIELDS already
  shared, PASS-59-590).
  **Layman:** The IGDB detail query and retry scoring are copied elsewhere.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-596] **AI fill reads clearly: honest names, one game query, no stray calls (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L11-F10, L11-F12, L11-F18, L11-F21, L11-F22, L11-F23,
    L11-F24
  - **Files**: services/ai_fill.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-16 (Batch 50, 56c733e3 + 5c850d41): fill_game split
  into named steps, the field filter and changed-meanwhile guard run
  after every fix-up; pending renamed answered; load_game moved to
  services/game_query.py and used by its callers; one filter-cache drop;
  tracked/untracked missing lists pinned against AI_FILLABLE_FIELDS.
  **Layman:** AI fill mixes many fix-ups with misleading names.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-597] **The allowed-values vocabulary and ESRB mapping live in one place (readability, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L11-F08, L11-F26
  - **Files**: scraper/scrape_ai.py, scraper/scrape_screenscraper.py,
    services/metadata_normalizer.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-16 (Batch 51, e64407b4, 0e20ee7f, e6c61523): the field
  vocabulary lives in scraper/field_vocabulary.py (scrape_ai
  re-exports); one ESRB_SPELLINGS table feeds the AI, the normalizer and
  ScreenScraper (KA counts as E); not rated means no rating everywhere
  (user, 2026-12-16); docs name the new home.
  **Layman:** ESRB spellings and allowed values are kept apart from each other.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-598] **Comments in the AI scraper and MobyGames say what the code does (readability, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L11-F13, L11-F16, L11-F19, L11-F25, L11-F27, L11-F28
  - **Files**: scraper/scrape_ai.py, scraper/scrape_mobygames.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-16 (Batch 51, e64407b4): scrape_ai and
  scrape_mobygames comments match the code; the AI prompt gives one
  critic-source order.
  **Layman:** Several comments in the AI scraper no longer match the code.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-599] **Small scraper-source bugs fixed: curly quotes, backcover tag, hidden files, filter, count, ratings (bug, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L11-F06, L12-F01, L11-C02, L11-C05, L12-C01, L12-C02,
    L12-C03, L12-C05, L12-C07
  - **Files**: scraper/scrape_igdb.py, scraper/scrape_esde.py,
    services/hltb_service.py, services/wishlist_scraper.py,
    services/ai_fill.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-09 in Batch 13 (d22a679a): IGDB curly quotes as
  escapes; ES-DE reads backcover and boxback; no relative gamelist or
  media guess without a ROM folder; HLTB Approve all / Reject all answer
  400 for a missing or unknown filter; wishlist Scrape all counts only
  successes; AI Fill keeps hand-set ratings. L12-C03 had shipped in
  Batch 11 (PASS-59-409).
  **Layman:** A handful of small bugs in the IGDB, ES-DE, HLTB, wishlist and AI-fill code.
  Kind: fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-600] **The ES-DE importer is split and its comments are true (readability, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L12-F08, L12-F09, L12-F14, L12-F15, L12-F18, L12-F19
  - **Files**: scraper/scrape_esde.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-16 (Batch 52): copy_esde_media helpers are
  module-level; one list of ES-DE folders feeds the gamelist and media
  searches (media search now also checks Windows AppData; AppData
  gamelists are now tried before the legacy EmulationStation folders);
  comments made true. L12-F19 was already fixed on main.
  **Layman:** The ES-DE importer has oversized functions and comments that disagree with the code.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-601] **One writer for an HLTB match and one playtime text (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L12-F03, L12-F04, L12-F16, L12-F02
  - **Files**: services/hltb_service.py, services/jobs/hltb_bulk.py,
    routes/games.py, static/js/game-modals.js
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-16 (Batch 50, 0d00a77e + 1314dbaf): write_match is the
  one HLTB match writer; match_platform_text and playtime_text are
  single copies; formatHltbPlaytime in utils.js is the one page-side
  text, exported on window (a browser walk caught it missing before
  push).
  **Layman:** HLTB match saving and playtime text are written in several copies.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-602] **The HLTB lookup reads clearly and its comments are true (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L12-F10, L12-F11, L12-F13, L12-F22
  - **Files**: scraper/hltb_lookup.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-16 (Batch 50, 28a2c39d): lookup_playtime closures
  became _Ladder; comments on the init token, the players count and the
  current endpoint corrected.
  **Layman:** The HLTB lookup has a stale comment and a long chain of closures.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-603] **The wishlist scraper shares one metadata seed and has true comments (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L12-F05, L12-F12, L12-F20, L12-F21, L12-F23
  - **Files**: services/wishlist_scraper.py, scraper/scrape_thegamesdb.py,
    scraper/scrape_rawg.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-16 (Batch 50, 9932c58c): comments fixed (wishlist
  columns home, highest-scoring result, TGDB title-screen placement,
  RAWG slug vs code). L12-F05 was already fixed by PASS-59-590 (shared
  empty_metadata seed).
  **Layman:** The wishlist scraper copies the main metadata seed and has wrong comments.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-604] **Platform and region tables each have one copy (readability, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L12-F06, L12-F07, L12-F17
  - **Files**: scraper/scrape_esde.py, scraper/scrape_thegamesdb.py,
    services/game_utils.py, config.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-16 (Batch 52): scraper/platform_names.py and
  scraper/filename_regions.py are the one home of the platform-name and
  region tables; TheGamesDB uses the shared region reader (more tags now
  recognised). The two platform tables conflict on 9 keys, so ES-DE
  keeps its own names for those; a fixture test pins every name as
  before. The config TGDB_SYSTEM_MAP was already gone (its test is a
  guard, not red-then-green).
  **Layman:** Platform-name, region and TheGamesDB tables are copied.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-605] **Unused scraper code removed (dead-code, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L11-F33, L12-F25, L11-C06
  - **Files**: scraper/scrape_screenscraper.py, scraper/scrape_esde.py,
    services/wishlist_scraper.py
  - **Fix needs a decision first**: L11-F33
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-16 (Batch 52): scrape(), get_game_info,
  parse_game_data and the helpers only they used are removed from
  scrape_screenscraper.py, with user approval 2026-12-16 (this
  supersedes the PASS-59-594 note that they stay); redundant shutil and
  get_db imports gone. Follow-up: PASS-59-747.
  **Layman:** Unreached scraper functions and redundant imports remain.
  Kind: chore.
  Source: review 2026-12-07.

- ✅ [PASS-59-606] **Archive and ROM-type rules live in one place in the ROM Tools engine (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L13-F02, L13-F03, L13-F04, L13-F07, L13-F27, L13-F28,
    L13-F01
  - **Files**: scraper/rom_tools.py, routes/tools.py,
    templates/archive_scanner.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-19 (Batch 59, f3684c49): DuplicateFinder, CHDConverter
  and CHDVerifier deleted (user decision 2026-12-19: delete, not wire);
  ARCHIVE_TEST_COMMANDS + DELETABLE_TYPES, one ARCHIVE_ROM_EXTENSIONS,
  DEFAULT_UNWANTED_PATTERNS, format_size, _timestamp, _as_globs. L13-F03
  merge and the route/page default lists left open as PASS-59-761.
  **Layman:** The same command tables, file-type lists and junk-file lists are typed in several places and have drifted. Fixing one copy leaves the others.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-607] **The ROM scan has one copy of each shared rule (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L13-F05, L13-F06, L13-F08, L13-F09, L13-F10, L13-F23
  - **Files**: scraper/scan_roms.py, services/rom_scanner.py,
    services/disc_serial.py, services/game_utils.py
  - **Fix needs a decision first**: L13-F06
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-16 (Batch 51, 8be7d793, 44cb9de4, 8a140910, 5898c3e8):
  the scan uses rom_scanner.parse_systeminfo and
  game_utils.derive_title_from_filename (clean_title deleted; L13-F06
  decided by the user 2026-12-16: one cleaner), with is_computer_system
  as Reset Title passes it; strip_rom_tags drops numbered dump marks
  ([b1], [h1C]); one _add_game and _rom_entries replace the three insert
  blocks and the PS3 branch; disc_serial reads cue and m3u through
  disc_files (cue_files keeps unquoted names with spaces; the data file
  is the first BINARY one); mame_names accepts older underscore titles.
  **Layman:** Scanning, renaming and launching each carry their own copy of the type-list, title and disc-sheet rules, and they disagree.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-608] **Comments in the ROM Tools engine and scanner say what the code does (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L13-F11, L13-F12, L13-F13, L13-F14, L13-F15, L13-F16,
    L13-F17, L13-F18, L13-F19, L13-F20, L13-F24, L13-F25, L13-F26, L13-F29
  - **Files**: scraper/rom_tools.py, scraper/scan_roms.py,
    services/rom_scanner.py, services/path_browser.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-19 (Batch 59, f3684c49, 789c1c80, f7de51ff): comments
  and docstrings in rom_tools, rom_scanner, path_browser and scan_roms
  match the code. L13-F24 was already gone.
  **Layman:** Several comments and unused settings promise things the code does not do.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-609] **Swapping a folder into place is one helper that restores the old one on failure (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L18-F01
  - **Files**: services/cheats.py, services/player_cores.py,
    services/player_install.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  **Layman:** Three copies of the folder swap behave differently when something fails.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-610] **Launch code comments and docstrings are true (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L18-F02, L18-F04, L18-F05, L18-F06, L18-F07, L18-F08,
    L18-F09, L18-F10, L18-F15, L18-F16, L18-F17
  - **Files**: services/launch_resolver.py, services/player.py,
    services/emulator_adapters.py, services/launcher/base.py,
    services/launcher/local.py
  - **Fix needs a decision first**: L18-F09
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  **Layman:** Several comments name wrong callers or promise no side effects, so a change could break a running game session.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-611] **Launch settings rules are written once (readability, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L18-F03, L18-F11, L18-F12, L18-F13, L18-F14, L18-F18
  - **Files**: services/standalone_settings.py, services/ra_standalone.py,
    services/cheats.py, services/player.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  **Layman:** Game/system/default choice, settings file names and key patterns are repeated and could drift.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-612] **The Archive Scanner page shares its copies of folder, batch and junk-file logic (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L33-F01, L33-F02, L33-F04, L33-F07, L33-F08, L33-F14,
    L33-F15, L33-F18
  - **Files**: templates/archive_scanner.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-19 (Batch 59, 4d7e1e08): one updateBatchButtons, the
  batch Create M3U shows the skipped-disc warning, getFullPath strips
  leading slashes, chips keep focus and use shared labels, the folder
  field uses the shared locked-path style. L33-F01 was already fixed;
  L33-F04 rest is PASS-59-761.
  **Layman:** The page keeps its own copies of rules that exist elsewhere, and the batch path lacks a warning the single path has.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-613] **The ROM Tools pages share their save-restore, preview and heading code (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L33-F05, L33-F06, L33-F09, L33-F10, L33-F11, L33-F12,
    L33-F13, L33-F16, L33-F17
  - **Files**: templates/duplicate_finder.html,
    templates/chd_converter.html, templates/chd_verify.html,
    templates/screenshot_dedup.html, templates/rom_tools_hub.html,
    templates/multi_disc_organizer.html, templates/rom_tools_settings.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-21 (Batch 60, 66666011): SessionState.loadTask/expire
  in rom-tools.js on five pages, one previewConfirmFix on the hub,
  renames, translated Start Scan. F10 and F17 were already done.
  Settings page keeps its own .page-header CSS (not in F17).
  **Layman:** The same flows are copied across five or more pages and have already drifted.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-614] **ROM Tools settings Save stops overwriting keys it does not control (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L33-F03
  - **Files**: templates/rom_tools_settings.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-21 (Batch 60, 21d6e196): Save sends only the keys the
  page shows; the server already merged, test pins stored archive keys
  surviving.
  **Layman:** Each Save resets five archive settings to fixed values.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-615] **Unused ROM Tools and launch code is removed (dead-code, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L13-F21, L13-F22, L33-F19, L33-F20, L18-C08
  - **Files**: scraper/rom_tools.py, templates/archive_scanner.html,
    templates/chd_converter.html, services/player_bios.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-21 (Batch 60, d6fdd9d6): ArchiveScanner.scan and its
  helpers, batchState fields and CSS removed. L18-C08 refuted:
  emulator_adapters.py calls firmware(optional=False).
  **Layman:** A few methods, fields and CSS rules are never used.
  Kind: chore.
  Source: review 2026-12-07.

- ✅ [PASS-59-616] **ROM Tools and scan edge cases behave correctly (bug, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L13-C02, L13-C03, L13-C04, L13-C05, L13-C06
  - **Files**: scraper/rom_tools.py, scraper/scan_roms.py,
    services/rom_scanner.py, routes/tools.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 21 (04c04ea4), 2026-12-10.
  **Layman:** Playlists, titles with (vol, missing folders and PS3 isos have small wrong behaviours.
  Kind: fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-617] **Cheat import and launch edge cases behave correctly (bug, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L18-C01, L18-C02, L18-C03, L18-C04, L18-C06, L18-C07
  - **Files**: services/cheats.py, services/player_install.py,
    services/launch_resolver.py, services/ra_standalone.py,
    services/emulator_adapters.py
  - **Fix needs a decision first**: L18-C04, L18-C06
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 24 (bcc20b6c), 2026-12-11. A 7-Zip fetch failure
  skips only the MAME archive; import takes FBNeo .ini cheats (user's
  decision, 2026-12-11); DuckStation counts settings.ini beside the
  program as portable (checked in its source); no Scroll Lock hint where
  the player stands in. L18-C02 was already fixed by PASS-59-667.
  **Layman:** Network failures, .ini imports and a few launch hints misbehave.
  Kind: fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-618] **ROM Tools pages show correct progress, text and labels (bug, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L33-C02, L33-C03, L33-C04, L33-C05
  - **Files**: templates/duplicate_finder.html,
    templates/archive_scanner.html, templates/chd_converter.html,
    templates/rom_tools_settings.html, static/js/rom-tools.js
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 21 (04c04ea4), 2026-12-10.
  **Layman:** Log counts, resume after pause, pending status, English text and unnamed toggles on the tool pages.
  Kind: fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-619] **Picture resize and GPU provider rules each live in one place (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L16-F01, L16-F05, L16-F09, L16-F10
  - **Files**: services/image_utils.py, services/jobs/image_resize.py,
    services/rembg_worker.py
  - **Fix needs a decision first**: L16-F10
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-22 (Batch 64). resize_to_standard, gpu_providers.py
  and image_srcset.py; the rest of image_utils.py is not split.
  **Layman:** The same rules are copied in several spots in the picture code, so a fix in one spot misses the other.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-620] **The list of media folders, the safe-write and the safe-path rules live in one place (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L16-F02, L16-F04, L16-F06
  - **Files**: services/media_cleanup.py, services/box_scans.py,
    services/box_faces.py, routes/maintenance.py, services/game_cleanup.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-22 (Batch 64). One list in _media_layout,
  security.safe_file_path, atomic cut-out writes.
  **Layman:** Media types and file-safety rules are typed out in many places; missing one could make cleanup skip or wrongly delete files.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-621] **Comments in the picture and media code say what the code does (readability, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L16-F03, L16-F07, L16-F08, L16-F11, L16-F12, L16-F13,
    L16-F14, L16-F15, L16-F16, L16-F17, L16-F18, L16-F19, L16-C03
  - **Files**: services/image_utils.py, services/media_cleanup.py,
    services/box_faces.py, services/screenshot_fit.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-22 (Batch 65). Comments and two private names in the
  picture code say what it does.
  **Layman:** Several comments and names in the picture code describe something other than what happens.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-622] **The 3D box builder keeps each repeated rule in one place (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L17-F02, L17-F03, L17-F04, L17-F05, L17-F06, L17-F07,
    L17-F16, L17-F17
  - **Files**: services/box3d/jewel.py, services/box3d/overlays.py,
    services/box3d/spine.py, services/box3d/cases.py,
    services/box3d/build.py, services/box3d/faces.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-22 (Batch 64). All 77 cases compared before and after:
  no difference.
  **Layman:** Booklet position, raised lettering, paper sizes and similar values are copied around the 3D box code.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-623] **Comments in the 3D box code are true for RetroDB (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L17-F01, L17-F08, L17-F09, L17-F10, L17-F11, L17-F12,
    L17-F13, L17-F14, L17-F15, L17-F18, L17-F19, L17-F20, L17-F21, L17-F24
  - **Files**: services/box3d/image_ops.py, services/box3d/spine.py,
    services/box3d/jewel.py, services/box3d/overlays.py,
    services/box3d/cases.py, services/box3d/build.py
  - **Fix needs a decision first**: L17-F24
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-22 (Batch 64). Slipcase names kept; a damaged or
  missing case_colors.json is logged.
  **Layman:** Comments describe Slipcase windows, wrong offset directions and tests that do not exist here.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-624] **Unused code in the picture and 3D box files is removed (dead-code, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L17-F22, L17-F23, L17-F25, L17-F26, L16-C06, L16-C07,
    L16-C08
  - **Files**: services/image_utils.py, services/box3d/jewel.py,
    services/box3d/cases.py, services/box3d/spine.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-22 (Batch 65). Unused code removed; one name a test
  uses and two Slipcase names kept.
  **Layman:** A few leftover definitions and imports are never used.
  Kind: chore.
  Source: review 2026-12-07.

- ✅ [PASS-59-625] **Picture and 3D box edge-case bugs are fixed (bug, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L16-C01, L16-C02, L16-C04, L17-C02, L17-C03
  - **Files**: services/image_utils.py, services/box3d/build.py,
    services/box3d/spine.py
  - **Fix needs a decision first**: L16-C04
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 26 (f38f0934), 2026-12-11. A fixed-input upscale
  model gets no tile padding; a controller picture's cropped margin is
  saved inside the size band; a failed custom model address is not
  swapped for the default, the upscale uses Lanczos (user's decision,
  2026-12-11); a year-only 1997 date does not give a two-disc PAL PS1
  game the Multiway case; an unknown platform name and a one-part serial
  shrink to fit the spine.
  **Layman:** Transparent margins are not saved, a failed custom model installs the default, year-only dates pick the wrong case, long names overflow the spine.
  Kind: fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-626] **Library card and filter rules live in one place each (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L21-F01, L21-F02, L21-F03, L21-F04, L21-F05, L21-F06,
    L21-F07
  - **Files**: static/js/all-games-controller.js, static/js/game-modals.js
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 45 (561d3a8c, 7ec345e9: the toggle filters' tag x was
  refused by the handler allowlist until the table held the whole
  attribute).
  **Layman:** Score colours, progress badges, rating columns and toggle filters are each written several times in the Library scripts, so a change reaches only some copies.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-627] **Shared script helpers and job-start steps exist once (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L21-F08, L21-F09, L21-F10, L21-F11, L21-F12, L21-F13,
    L21-F14, L21-F15, L21-F16
  - **Files**: static/js/bulk-edit.js, static/js/ai-fill-bulk.js,
    static/js/mame-names.js, static/js/game-list.js,
    static/js/bulk-scrape.js, static/js/utils.js, static/js/versions.js,
    static/js/duplicate-entries.js
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 45 (6b5eb112, 8d1b1c96). L21-F16 is the same bug as
  PASS-59-420. The getThemedIcon fallback in game-list.js is left for
  PASS-59-736.
  **Layman:** Error messages, job status loops, bulk-mode exit, API helpers and bulk-edit loaders are copied between scripts and have already drifted.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-628] **Comments and names in the Library scripts say what the code does (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L21-F22, L21-F23, L21-F17, L21-F18, L21-F19, L21-F20,
    L21-F21, L21-F24, L21-F25, L21-F26, L21-F27, L21-F28, L21-F29,
    L21-F30, L21-F31
  - **Files**: static/js/all-games-controller.js,
    static/js/bulk-scrape.js, static/js/utils.js, static/js/filters.js,
    static/js/bulk-edit.js
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 46 (b8e989a3, d4b8d90b). selectAllVisible is now
  selectAllMatching; the masonry fallback is a named constant.
  **Layman:** Wrong, garbled or misleading comments and names in the Library scripts would send the next editor to the wrong place.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-629] **Unused code in the Library scripts is removed (dead-code, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L21-F32, L21-F33, L21-F34
  - **Files**: static/js/versions.js, static/js/all-games-controller.js
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 47 with no new code: all three findings were already
  fixed before the batch (totalPages removed in 818b89f9, the repeated
  psn_total check in 561d3a8c, and initReviewPage no longer takes root).
  Re-verified against current source 2026-12-16.
  **Layman:** An unused parameter, an unused variable and a repeated check clutter the Library scripts.
  Kind: chore.
  Source: review 2026-12-07.

- ✅ [PASS-59-630] **Page scripts for search, saving, tags and priorities are shared, not pasted (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L30-F01, L30-F02, L30-F06, L30-F07, L30-F08, L30-F09,
    L30-F10
  - **Files**: templates/list_detail.html, templates/compare_games.html,
    templates/_bulk_edit_modal.html, templates/tags.html,
    templates/lists.html, templates/wishlist.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 46 (58e885b6, d4b8d90b). L30-F01: list_detail already
  had the newest-search guard; compare's error path lacked it, and both
  now share createLatestGuard(). L30-F02: the bulk list already had all
  seven ESRB options; both editors now read one macro.
  **Layman:** The list and compare searches, the failed-load and save code, tag colours and wishlist priorities are copied between pages and have drifted.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-631] **Page markup and styles repeated across templates become shared pieces (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L30-F03, L30-F04, L30-F05, L30-F11, L30-F12, L30-F13,
    L30-F14
  - **Files**: templates/all_games.html, templates/system_games.html,
    templates/systems.html, templates/wishlist.html, templates/tags.html,
    templates/settings.html, templates/_bulk_edit_modal.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 46 (58e885b6, abd96c29). The Library and console
  pages draw their controls from _macros/library_controls.html.
  **Layman:** The Library header and filters, form and dropdown styles, system types, the switch and the ROM Tools header are pasted into many templates.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-632] **Template comments and names are accurate (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L30-F15, L30-F16, L30-F17, L30-F18, L30-F19, L30-F20,
    L30-F21, L30-F22, L30-F23, L30-F24, L30-F25
  - **Files**: templates/systems.html, templates/tags.html,
    templates/system_games.html, templates/wishlist.html,
    templates/mame_names.html, templates/duplicate_entries.html,
    templates/compare_games.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 46 (58e885b6, abd96c29).
  **Layman:** Unexplained numbers, stale or unfinished comments and borrowed class names in page templates mislead the next editor.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-633] **The Library system dropdowns call the Library filter (bug, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L21-C01
  - **Files**: templates/all_games.html,
    static/js/all-games-controller.js, static/js/main.js
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in 6048d0bc (Batch 7).
  **Layman:** On the Library page the system and type dropdowns may run the wrong function and filter nothing.
  Kind: fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-634] **Library and bulk scripts handle hangs, closed windows and refusals (bug, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L21-C02, L21-C05, L21-C07, L21-C09
  - **Files**: static/js/all-games-controller.js, static/js/bulk-edit.js,
    static/js/bulk-scrape.js, static/js/versions.js
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in f618eff2 (Batch 9).
  **Layman:** A hung Library load spins forever, a bulk-edit close can free another window's focus, and the versions count is not updated.
  Kind: fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-635] **Bulk-edit labels and relative times are translated (i18n, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L21-C08, L21-C10
  - **Files**: static/js/bulk-edit.js, static/js/utils.js
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in f618eff2 (Batch 9).
  **Layman:** Bulk-edit dropdown labels and "2 days ago" times stay English on translated pages.
  Kind: fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-636] **List search, bulk ratings, wishlist titles, Systems scroll and dates behave (bug, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L30-C01, L30-C02, L30-C04, L30-C07, L30-C09
  - **Files**: templates/list_detail.html,
    templates/_bulk_edit_modal.html, templates/wishlist.html,
    templates/systems.html, templates/lists.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in 6048d0bc (Batch 7).
  **Layman:** Slow list searches overwrite newer ones, bulk edit lacks three ratings, odd titles break the confirm text, and the Systems scroll and bad dates are wrong.
  Kind: fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-637] **The Lists page pickers announce the chosen option (accessibility, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L30-C08
  - **Files**: templates/lists.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in f618eff2 (Batch 9). The wishlist pickers already set
  aria-pressed; the Lists icon picker now does.
  **Layman:** Screen reader users cannot tell which icon, priority or tab is chosen on the Lists page.
  Kind: accessibility.
  Source: review 2026-12-07.

- ✅ [PASS-59-638] **Sort titles and the play-time panel are built in one place (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L22-F01, L22-F02, L27-F01, L27-F03
  - **Files**: templates/game_detail.html, static/js/game-modals.js
  - **Fix needs a decision first**: L22-F02, L27-F03
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 46 (974eff25). L22-F01 and L27-F01 were already fixed
  by PASS-59-428 and PASS-59-454: sortTitleFor() in game-modals.js is
  the one copy. The play-time panel now has one builder,
  HLTBManager.updateSavedDisplay.
  **Layman:** The game page and the pop-up each make sort titles and the play-time panel their own way, so a fix reaches only one.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-639] **The seven "pick several tags" fields share one helper (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L22-F04, L27-F04, L27-F07
  - **Files**: templates/game_detail.html, static/js/game-modals.js
  - **Fix needs a decision first**: L22-F04
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 47 (ee87eeec). One TagPicker class in
  static/js/game-modals.js, driven by TAG_KINDS, serves the edit pop-up
  and the game page; the pop-up names tests and base.html pin are kept
  (user, 2026-12-16). The dead loadControllerOptions is gone.
  **Layman:** Genre, mode, save type and four more tag fields are written out seven times in two places.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-640] **Rating systems, completion labels, badges and the CSRF helper live in one place (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L22-F05, L22-F06, L22-F07, L22-F18
  - **Files**: static/js/game-modals.js,
    static/js/all-games-controller.js, static/js/game-launch.js
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  **Layman:** Lists repeated across files have already drifted.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-641] **The 3D box viewer code and comments match what it does (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L22-F03, L22-F08, L22-F10, L22-F11, L22-F12, L22-F16
  - **Files**: static/js/box-viewer.js, services/box3d/cases.py
  - **Fix needs a decision first**: L22-F10
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-22 (Batch 64). The record says what a case holds
  (CaseType.holds); insideParts split into named functions.
  **Layman:** Name patterns and a false comment mislead whoever adds a case.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-642] **Launch and relaunch share one reply handler (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L22-F09
  - **Files**: static/js/game-launch.js
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  **Layman:** The relaunch repeats the launch code and is missing a branch.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-643] **PS3 budget cases, relaunch after core install and play-time data after save/clear behave (bug, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L22-C02, L22-C03, L22-C05, L27-C03
  - **Files**: static/js/box-viewer.js, static/js/game-launch.js,
    static/js/game-modals.js, templates/game_detail.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 24 (bcc20b6c), 2026-12-11. PS3 Greatest Hits and
  Platinum boxes are solid (clear_case from the case table); a relaunch
  handles a core download; clearing play time drops the match id and
  players; the saved panel keeps the player count.
  **Layman:** Four small wrong behaviours in the game pop-up, game page and box viewer.
  Kind: fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-644] **The game page style sheet has no duplicate, empty or mislabelled rules (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L27-F05, L27-F06, L27-F11, L27-F12, L27-F13, L27-F14
  - **Files**: templates/game_detail.html,
    templates/_modals/filter_modal.html,
    templates/_modals/select_filter_modal.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 47 (088d71b3). L27-F12 partly: the .modal rules do
  style the cover zoom, which needs them, so the heading says so instead
  of scoping the selector.
  **Layman:** Duplicate and misleading CSS on the game page.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-645] **The game page script uses the server platform names and one reset warning (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L27-F02, L27-F08, L27-F09, L27-F10, L27-F15, L27-F16,
    L27-F17, L27-F18
  - **Files**: templates/game_detail.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 47 (086a4669). PLATFORM_NAME_MAP comes from
  services/game_utils.py through tojson; Clear and Reset share
  confirmClearMetadata, and viewers no longer see Reset; performSearch
  is split; isSessionExpired is the one sign-in check. The unused
  confirmReset in main.js: PASS-59-738.
  **Layman:** Stale copies and unexplained differences in the game page script.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-646] **Small naming and dead-code traps in the game pop-up files are cleared (readability, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L22-F13, L22-F14, L22-F15, L22-F17, L22-F19, L22-F20
  - **Files**: static/js/game-modals.js, static/js/game-box-faces.js
  - **Fix needs a decision first**: L22-F19
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 48 (ef4a5209, e5ac0ea3). The saved platform list comes only
  from getOtherPlatformsValue (the unused hidden field is gone); the 3D box
  function is applyBoxRecord; the file header lists what game-modals.js holds
  (L22-F19 decided 2026-12-16: no split); 32 uncalled window exports removed.
  L22-F13 dismissed: PASS-59-454 made the unknown campaign state real, so the
  toggle stays three-state, now pinned by test_pass59_646_modal_cleanup.py.
  **Layman:** Unused variables and exports mislead readers.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-647] **Job cards, confirm dialogs and filters in the page shell work as described (bug, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L23-F05, L23-C01, L23-C03, L23-C05, L23-C08
  - **Files**: static/js/main.js, static/js/toast-controller.js,
    templates/rom_tools_hub.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 17: HLTB bulk and alt-titles job cards, data-confirm
  loop, no second search filter, callback poll rate kept, themed
  notification colours.
  **Layman:** Two background jobs show no progress card, and a few small shell quirks.
  Kind: fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-648] **Small dashboard, login and base-page slips are fixed (bug, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L29-C01, L29-C02, L29-C04, L29-C08, L29-C09
  - **Files**: templates/dashboard.html, templates/login.html,
    templates/base.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 17: resume label restored, empty-password message,
  Achievements lit from ?from=achievements, unused code removed.
  **Layman:** Wrong button label after failed resume, silent empty password, unlit nav tab, unused code.
  Kind: fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-649] **Help page names Settings sections that exist (docs, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L29-F21
  - **Files**: templates/help.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 32 (9daf570f).
  **Layman:** Help sends readers to Settings pages that do not exist.
  Kind: doc-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-650] **Reports batch rename, tab icons and unused code are fixed (bug, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L32-F20, L32-F21, L32-C01, L32-C05
  - **Files**: templates/reports.html, templates/analytics.html,
    templates/hltb_review.html, templates/logs.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 32 (9daf570f).
  **Layman:** A cancelled batch can overwrite a new one; Sales and Charts share an icon; leftovers.
  Kind: fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-651] **Toast job types are described in one place (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L23-F02, L23-F03, L23-F04, L23-F13, L23-F19
  - **Files**: static/js/toast-controller.js
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 55 (2026-12-17, 9d1b3893): each job type is one
  ToastTypes record (URLs, stack order, stats, detail lines) that
  polling, cancel, pause and the card read; one _cardView for create and
  update; the redraw check uses the drawn values. box-build, hltb-bulk
  and alt-titles-backfill got their own stack positions. All five
  findings fixed.
  **Layman:** Adding a background job means editing many lists that have already drifted.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-652] **Comments in the app-shell scripts say what the code does (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L23-F07, L23-F09, L23-F10, L23-F11, L23-F12, L23-F15,
    L23-F16, L23-F17, L23-F18, L23-F23
  - **Files**: static/js/main.js, static/js/toast-controller.js,
    static/js/theme.js, static/js/log-viewer.js
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 55 (2026-12-17, 7fdeccba): comments in main.js,
  toast-controller.js, theme.js and log-viewer.js say what the code
  does; F10 and F15 comments only, no behaviour change. All ten findings
  fixed.
  **Layman:** Several comments in main.js, toast-controller.js, theme.js and log-viewer.js are wrong or stale.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-653] **Notification styles live only in toasts.css (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L23-F01
  - **Files**: static/js/main.js, static/css/components/toasts.css
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 55 (2026-12-17, 57c810ef): the stylesheet main.js
  injected is gone; toasts.css is the one copy, so pop-ups follow the
  theme (user, 2026-12-17). L23-F01 and L25-F02 fixed.
  **Layman:** A second injected copy overrides the real stylesheet.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-654] **Repeated shell rules are kept in one place each (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L23-F06, L23-F14, L23-F20, L23-F21, L23-F22
  - **Files**: static/js/main.js, static/js/theme.js,
    static/js/apply-progress.js
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 55 (2026-12-17, 57acf27c): one startJobCard for the
  job start sequence; REMOVED_PREVIEW_LIMIT in game_cleanup.py, with
  main.js counting the rest; isErrorLevel in log-viewer.js (CRITICAL
  counts as an error); one Matrix font size; five scripts leave the CSRF
  header to the base.html fetch wrapper. All five findings fixed.
  **Layman:** Job start sequence, preview cap, Matrix sizes and fetch headers are copied several times.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-655] **Repeated page blocks become shared macros (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L29-F03, L29-F04, L29-F05, L29-F06, L32-F06, L32-F08,
    L32-F13, L32-F14
  - **Files**: templates/dashboard.html, templates/analytics.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 55 (2026-12-17, 8deb0448, review fix 6d52c850):
  box-art cell, scraper rows and score bands are macros; one
  initNavScrollSpy for Dashboard, Analytics and Settings; shared chart
  options and one heading rule on Analytics. L32-F06 and L32-F14 partly:
  the JS score-band copy stays as the browser home, and the RA headings
  keep their own look.
  **Layman:** Box-art cell, scraper rows, score bands, scroll highlight and chart options are copied.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-656] **Base and login lists have one copy (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L29-F13, L29-F14, L29-F15, L29-F16, L29-F22, L29-F01
  - **Files**: templates/base.html, templates/login.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 55 (2026-12-17, fc3230f7, 99f660cb): one
  rating_options macro fed by RATING_VALUES; ACHIEVEMENT_TABS in app.py;
  one default region list (default_region_options); login avatar via
  get_avatar_url; readJsonReply for three pages; the game detail and
  edit windows moved out of base.html into _modals/ (user, 2026-12-17).
  All six findings fixed.
  **Layman:** Age ratings, platforms, regions, avatar URL and error handling are retyped; base.html is oversized.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-657] **Reports page has one batch-rename path and one issue-type list (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L32-F01, L32-F02, L32-F03, L32-F04, L32-F15, L32-F16
  - **Files**: templates/reports.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  **Layman:** Near-copy rename functions and hand-kept lists drift.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-658] **Imports, analytics and HLTB review lists have one copy (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L32-F05, L32-F07, L32-F09, L32-F11, L32-F12
  - **Files**: templates/game_imports.html, templates/analytics.html,
    templates/hltb_review.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 47 (afad8596). One fetchLibrary for Steam, Xbox and
  PSN; one radarFields list; one .import-search class;
  HLTB_CONF_HIGH_PCT names the 85.
  **Layman:** Row cells, fetch steps, radar fields and the 85 threshold are repeated.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-659] **Comments in base and dashboard templates are true (readability, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L29-F07, L29-F08, L29-F09, L29-F10, L29-F11, L29-F12,
    L29-F17, L29-F19, L29-F20
  - **Files**: templates/base.html, templates/dashboard.html,
    templates/login.html, templates/_macros/nav_tabs.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 56 (2026-12-17, e872f0ce): comments in base,
  dashboard, login and nav_tabs now match the code; gemTitle became
  gemHeading, the PSN banner is named for a refused token
  (psnRefusedBanner), folderBrowserCallback became folderBrowserInputId,
  and nav_tabs says why it uses has_perm. All nine findings fixed.
  **Layman:** Stale comments mislead.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-660] **Comments and class names in reports, imports and logs templates are true (readability, LOW).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L32-F10, L32-F17, L32-F18, L32-F19
  - **Files**: templates/game_imports.html, templates/logs.html,
    templates/hltb_review.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 48 (25c1cb5c). The shared table comment names Steam, Xbox
  and PSN; REVIEW_CHIP_REASONS lists the reasons that get a chip; the empty
  and error message class is log-empty-message; the Module and Outcome
  dropdowns share log-filter-select, whose rule says so.
  **Layman:** Stale comments and shared class names mislead.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-661] **Each shared style rule is defined once, so edits take effect (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L25-F01, L25-F03, L25-F06, L25-F07, L25-F12, L25-F14,
    L25-F15, L26-F04, L26-F05, L26-F08, L26-F09, L26-F18
  - **Files**: static/css/components/forms.css,
    static/css/features/filters.css, static/css/components/toasts.css,
    static/css/components/tabs.css, static/css/components/modals.css,
    static/css/components/progress.css,
    static/css/features/game-cards.css, static/css/pages/game-list.css,
    static/css/pages/pages.css, templates/systems.html
  - **Fix needs a decision first**: L25-F03, L26-F05
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 56 (2026-12-17, 9848b19c, fed03c86): .filter-select,
  .glass-panel, .game-hero, .game-card-wrapper,
  .game-boxart-placeholder, .card-play-btn, .modal-content and the
  progress bars each have one rule. .glass-panel follows the theme (user
  decision 2026-12-17); toast position is the script's
  (positionContainer), the dead phone CSS is gone. Test:
  tests/test_pass59_661_663_css_single_definitions.py. All twelve
  findings fixed.
  **Layman:** Several page styles are written two or three times, and the last copy silently wins, so changing the first does nothing.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-662] **PSN, achievement and trophy pages use the shared styles instead of their own copies (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L26-F01, L26-F02, L26-F03, L26-F06, L26-F07, L26-F10,
    L26-F17
  - **Files**: static/css/features/trophies.css,
    static/css/features/stat-boxes.css,
    static/css/features/achievements.css, static/css/pages/pages.css,
    templates/psn_trophies.html, templates/psn_trophy_detail.html,
    templates/achievements_system.html, templates/game_detail.html
  - **Fix needs a decision first**: L26-F17
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 54 (2026-12-17, 7188fc61): one copy each of the PSN
  stats bar, filter button and game card (in psn_trophies.html), the
  achievement overview (achievements.css) and the score badge
  (badges.css); unused PSN detail and search styles deleted after a
  search for every use (user decision 2026-12-17). Kept look verified
  identical by computed styles and a before/after screenshot. L26-F06
  closed with 579.
  **Layman:** Some pages carry a private copy of styles that also exist in the shared files, so restyling the shared file misses them.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-663] **Comments in the stylesheets say what the code does (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L25-F04, L25-F05, L25-F08, L25-F09, L25-F13, L25-F16,
    L25-F17, L25-F18, L25-F19, L26-F11, L26-F12, L26-F13, L26-F14,
    L26-F15, L26-F16
  - **Files**: static/css/components/queue-manager.css,
    static/css/layout/responsive.css, static/css/core/variables.css,
    static/css/core/reset.css, static/css/core/themes.css,
    static/css/core/fonts.css, static/css/core/typography.css,
    static/css/effects/backgrounds.css,
    static/css/components/progress.css, static/css/pages/game-list.css,
    static/css/pages/pages.css, static/css/features/game-modals.css
  - **Fix needs a decision first**: L26-F14
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 56 (2026-12-17, 6cdb53bd, fed03c86): stylesheet
  comments corrected (z-index order, responsive.css scope, trophy
  colours, fonts, typography, backgrounds, masonry span, detail-page
  list); dead close-button focus rule and hyphen status selectors
  removed; museum rules moved from pages.css into museum-views.css (user
  decision 2026-12-17); .cards-page width derived from --card-min. All
  fifteen findings fixed.
  **Layman:** Several comments in the CSS files are wrong or missing, so a stranger would trust false statements.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-664] **Theme colours and their tints follow the theme from one place (readability, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: planned. Verified against the code on 2026-12-07.
  - **Findings**: L25-F10, L25-F11
  - **Files**: static/css/core/themes.css, static/css/core/variables.css,
    static/css/components/badges.css
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  **Layman:** Some colours are hand-typed copies, so changing a theme colour leaves parts of the screen on the old one.
  Kind: refactor.
  Source: review 2026-12-07.

- ✅ [PASS-59-665] **Small visible style and text glitches fixed (bug, MEDIUM).**
  - **Review type**: Readability (review-readability, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: L25-C02, L25-C03, L25-C05, L26-C01, L26-C02, L26-C03
  - **Files**: static/css/layout/layout.css,
    static/css/components/forms.css, static/css/components/tags.css,
    static/css/pages/pages.css, templates/game_detail.html
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 17: phone margin, filter arrow, None selected via
  data-empty-label, filter-results-count, back-to-top over game
  lightbox, glow stop.
  **Layman:** A collapsed sidebar leaves a gap on phones, some dropdowns may lack an arrow, and one label cannot be translated.
  Kind: fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-666] **Cheats are found for games whose name starts with "The" (bug, MEDIUM).**
  - **Review type**: Delivery run (verify-delivery, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: VD-M3
  - **Files**: services/cheats.py
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 23 (3ca4a017), 2026-12-10. On the live library copy, 150
  of 400 "The ..." games now find cheats (15 before).
  **Layman:** Games like "The Itchy and Scratchy Game" now get their cheats.
  Kind: fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-667] **The Emulators page checks the built-in player's BIOS folder (bug, MEDIUM).**
  - **Review type**: Delivery run (verify-delivery, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: VD-M2
  - **Files**: services/emulator_adapters.py
  - **Fix needs a decision first**: VD-M2
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 23 (3ca4a017), 2026-12-10 (user's decision: check it).
  The player's BIOS check reads its core's .info, fetched once a run
  where missing.
  **Layman:** The BIOS check on the Emulators page now covers the built-in player.
  Kind: fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-668] **Edit is reachable from an unscraped game's page (bug, MEDIUM).**
  - **Review type**: Delivery run (verify-delivery, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: VD-M6
  - **Files**: templates/game_detail.html
  - **Fix needs a decision first**: VD-M6
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in 8ee35d91 (Batch 8).
  **Layman:** A new game can be edited, and its 3D box imported, before it is scraped.
  Kind: fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-669] **Editors see only buttons they may use, or may use them (bug, LOW).**
  - **Review type**: Delivery run (verify-delivery, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: VD-M7, VD-L11, VD-L12, VD-L13
  - **Files**: routes/games_hltb.py, routes/settings.py,
    routes/maintenance.py, templates/ss_region_repair.html
  - **Fix needs a decision first**: VD-M7, VD-L11, VD-L12, VD-L13
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in f618eff2 (Batch 9). User, 2026-12-08: editors get HLTB
  review, dropdown options and Box Regions; Scan stays admin-only, with
  help saying so.
  **Layman:** Editors no longer click buttons that answer "not allowed".
  Kind: fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-670] **Update release notes show as readable text (bug, MEDIUM).**
  - **Review type**: Delivery run (verify-delivery, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: VD-M4
  - **Files**: static/js/updates.js
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 28 (d64b2275): Settings > Updates shows release notes
  as plain bullet lines (VD-M4).
  **Layman:** The next update's notes show without raw HTML tags.
  Kind: fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-671] **Small bugs from the delivery run are fixed (bug, LOW).**
  - **Review type**: Delivery run (verify-delivery, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: VD-L1, VD-L2, VD-L3, VD-L4, VD-L5, VD-L14, VD-L17,
    VD-L18, VD-L19, VD-L21
  - **Files**: routes/achievements.py, routes/platform_import.py,
    routes/games.py, routes/auth.py, routes/tools.py, routes/trophies.py,
    services/settings_validators.py, services/jobs/platform_sync.py,
    static/js/main.js
  - **Fix needs a decision first**: VD-L3, VD-L4
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 15 (1848563e), 2026-12-09. VD-L3: finishes with a
  note shown as a warning (user, 2026-12-09). VD-L4: closed, matches
  PASS-59-64 §4.2 (user, 2026-12-09). VD-L14 also needed showModal to
  honour {danger: true}.
  **Layman:** A set of rare errors, silent failures and misleading success messages are fixed.
  Kind: fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-672] **Lists either support drag-and-drop ordering or help stops promising it (docs, MEDIUM).**
  - **Review type**: Delivery run (verify-delivery, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: VD-M5
  - **Files**: templates/help.html, routes/collections.py,
    templates/list_detail.html
  - **Fix needs a decision first**: VD-M5
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 32 (9daf570f).
  **Layman:** Help matches what Lists can do.
  Kind: doc-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-673] **Help and specs match the app (docs, LOW).**
  - **Review type**: Delivery run (verify-delivery, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: VD-L10, VD-L24, VD-L25, VD-L26, VD-L27, VD-L28, VD-L29,
    VD-L30
  - **Files**: templates/help.html, docs/specs/api-contracts.md
  - **Fix needs a decision first**: VD-L29
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped in Batch 33 (cb66785f). VD-L29: the spec now follows the code,
  whose reply uses the app-wide envelope. VD-L24 was already right: help
  quotes match routes/auth.py and services/auth.py.
  **Layman:** Help text and specs say what the app really does.
  Kind: doc-fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-674] **Small promised features exist or the promise is dropped (bug, LOW).**
  - **Review type**: Delivery run (verify-delivery, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: VD-L6, VD-L7, VD-L8, VD-L9, VD-L15, VD-L16
  - **Files**: routes/collections.py, routes/games.py,
    templates/system_games.html, templates/steam_achievement_game.html,
    routes/tools.py, routes/scraper.py
  - **Fix needs a decision first**: VD-L6, VD-L7, VD-L8, VD-L9, VD-L15,
    VD-L16
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-08 in 80d00fa6 (Batch 10). User decisions 2026-12-08:
  VD-L6 wishlist auto-link, VD-L7 popup tags/size/path, VD-L8 system
  type badge built; VD-L9 Steam global unlock % dropped from Help,
  building it is PASS-59-686; VD-L15 zip added to the ROM Tools status
  check (spec was already right); VD-L16 MobyGames card added with no
  request spent.
  **Layman:** Wishlist link, game popup fields, badges and similar match their promises.
  Kind: fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-675] **Hard-coded English and a missing singular are translated (i18n, LOW).**
  - **Review type**: Delivery run (verify-delivery, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: VD-L22
  - **Files**: templates/systems.html, templates/settings.html,
    static/js/duplicate-entries.js
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-08 in 80d00fa6 (Batch 10): VD-L22 singular, plus the
  Systems filter count and Settings logo-list strings.
  **Layman:** Systems, Settings and Duplicate Entries show in the chosen language.
  Kind: fix.
  Source: review 2026-12-07.

- ✅ [PASS-59-676] **Settings logos and Box Regions pages load faster (performance, LOW).**
  - **Review type**: Delivery run (verify-delivery, 2026-12-07).
  - **Status**: shipped. Verified against the code on 2026-12-07.
  - **Findings**: VD-L31, VD-L32, VD-L33
  - **Files**: templates/settings.html, templates/ss_region_repair.html
  - **Fix needs a decision first**: VD-L31, VD-L32, VD-L33
  - **Details**: evidence, impact and fix per finding in
    `.review-reports/2026-12-07/close-findings-readability-delivery.json`
    (gitignored, local only).
  Shipped 2026-12-09 in Batch 19 (45789a04), all three as the user
  decided that day. VD-L31: see PASS-59-709. VD-L32: while the region
  fix runs, the Box Regions page asks for the games changed after its
  last count and gets only their cards plus each console's order; it
  falls back to the whole list when a card is missing (walked in
  headless Chrome). VD-L33: measured 2.7-4.6 s on the live library
  (copy); the check now lists each folder once, 0.14 s, with all 77,323
  references answering as before.
  **Layman:** Big pages open quicker on a large library.
  Kind: perf.
  Source: review 2026-12-07.

- ✅ [PASS-59-678] **PSN syncs keep a trophy group name you typed, and still take Sony's renames (data loss, LOW).**
  - **Problem**: psn_trophies has no flag for a name set by hand, so
    trophy_group_name() (routes/trophies.py) treats any non-placeholder
    name as the user's. A Sony rename never lands, and a hand rename of
    the main group ('default') is reset to Base Game by every sync.
  - **Fix**: a migration adding group_name_set_by_hand, set by
    api_psn_edit_group_name and read by trophy_group_name().
  - Found by the batch 4 cold review, 2026-12-08.
  Shipped in 6048d0bc (Batch 7).
  **Layman:** If you rename a PlayStation trophy group, a later sync keeps your name; a name Sony changes still updates.
  Kind: fix.
  Source: review-2026-12-08-batch-4.

- ✅ [PASS-59-679] **ROM tool pages: small leftovers from batch 4 (bug, LOW).**
  - Archive Scanner scrolls sideways at 375 px (scrollWidth 642, the
    tool-tab strip); seen 2026-12-08 on a scratch walk.
  - Duplicate Finder titles "Files Deleted" when every file failed; the
    shared "{count} files could not be deleted." has no plural form.
  - Duplicate Finder lists the server's English failure reasons.
  - Log viewer: after clearing today's log the dropdown size label can
    stay stale until a reload (seen once, not confirmed).
  Shipped in 6048d0bc (Batch 7).
  **Layman:** A few ROM tool messages and the Archive Scanner page on phones get small fixes.
  Kind: fix.
  Source: review-2026-12-08-batch-4.

- ✅ [PASS-59-681] **Game page: viewers see Clear, Scrape and Delete, which fail for them (bug, LOW).**
  templates/game_detail.html header-buttons: Clear (game.scraped only), Scrape and Delete show for every role; only Edit is gated (has_perm('edit'), PASS-59-668). Gate each on the permission its route needs (delete_metadata, scrape, delete_rom). Same kind as PASS-59-456. Check: viewer and editor walk, desktop and 375px.
  Shipped in f618eff2 (Batch 9).
  **Layman:** Viewers stop seeing game-page buttons that only fail for them.
  Kind: review-fix.
  Source: Batch 8 session, 2026-12-08.

- ✅ [PASS-59-682] **Code comments cite review-report ids no one can look up (readability, LOW).**
  Comments such as (B06#8), (B02#2), (B07#17) in templates/game_detail.html, static/js/game-modals.js, static/js/all-games-controller.js, templates/_modals/edit_modal.html and templates/reports.html point into the gitignored .review-reports ledgers. Replace each with its roadmap id (PASS-59-NNN) or drop it where the comment already says why.
  Shipped in Batch 45 (404837e1). Every tag already said why in words,
  so each was dropped; tests/test_pass59_682_no_ledger_refs.py keeps
  them out.
  **Layman:** Code comments point to records anyone can find.
  Kind: refactor.
  Source: Batch 8 session, 2026-12-08.

- ✅ [PASS-59-683] **Locale changelogs: 4.0.0 tags whose English copy no longer matches (docs, LOW).**
  In every data/changelog.<locale>.yaml, the 4.0.0 entry lacks the en: text of four English tags: the How Long to Beat versions line and the museum 3D models line (English reworded since), and the Duplicate Entries page and trademark-sign import lines (no matching en: copy). test_i18n_longform counts tag types only, so it passes. Bring the en: copies and translations in line.
  Shipped in Batch 34 (0181b6ca). Labels were current; only the en:
  copies of four tags were stale or missing.
  **Layman:** Translated release notes match the English ones again.
  Kind: doc-fix.
  Source: Batch 8 session, 2026-12-08.

- ✅ [PASS-59-684] **ROM Tools page: check each card against the role that sees it (bug, LOW).**
  templates/rom_tools_hub.html is login_required and shows most tool cards to every role (Tidy Release Dates, Clear RAWG Pictures, Normalize Images and others). Batch 9 gated only the How Long to Beat cards (PASS-59-669). Check each remaining card against its route's decorator and hide, or open, as PASS-59-456 and 681 did. Check: viewer and editor walk of /tools/.
  Shipped in Batch 21 (04c04ea4), 2026-12-10. Hidden from viewers:
  Archive Scanner, CHD Converter, CHD Verify, Duplicate Finder,
  Screenshot Dedup, Fix Box and Manual Regions (editor actions). Admin
  only: Resize Images, Alt Titles, File Regions, Labels, Release Dates,
  Clear RAWG Pictures. Multi-Disc Organizer, Reports and Settings stay
  open to all.
  **Layman:** Viewers and editors stop seeing ROM Tools cards that only refuse them.
  Kind: review-fix.
  Source: Batch 9 session, 2026-12-08.

- ✅ [PASS-59-690] **The update screen recovers when the server does not come back (bug, LOW).**
  static/js/updates.js waitForRestart: the overlay has no timeout path and never releases its focus trap. Noted by Batch 11 (PASS-59-403 B04#13).
  Shipped in Batch 17: after 8 minutes a Reload button takes focus;
  checks continue every 10 s.
  **Layman:** If the server never restarts after an update, the installing screen stays forever and keeps keyboard focus; it should say so after a while and let you reload.
  Kind: review-fix.
  Source: Batch 11 fixes, 2026-12-08.

- ✅ [PASS-59-691] **Dashboard scraper status badges get a Check now action (enhancement, LOW).**
  templates/dashboard.html scraper status badges call /api/check-scraper without force. Noted by Batch 11 (PASS-59-411 PF03a#1).
  Shipped in Batch 17: admin Check Status Now on the Dashboard sends
  ?force=1.
  **Layman:** The Dashboard reuses scraper status answers for ten minutes like Settings, but only Settings has a button to check again at once.
  Kind: review-fix.
  Source: Batch 11 fixes, 2026-12-08.

- ✅ [PASS-59-692] **ScreenScraper refused-developer-login check matches any reply with the word developer, and reads the whole error body (bug, LOW).**
  scraper/scrape_screenscraper.py _search_once and _dev_creds_rejected: plain word match on "developer"; _dev_creds_rejected reads response.text whole on 401/403 (same class as A09b#10). Noted by Batch 11 (PASS-59-411 PF03a#9).
  Shipped 2026-12-09 in Batch 13 (d22a679a): _names_dev_login phrase
  match at all three sites; _dev_creds_rejected reads at most 4 KiB.
  **Layman:** A ScreenScraper error that merely mentions developers is taken as a refused developer login and now remembered for an hour; and that check reads the whole error page however large.
  Kind: review-fix.
  Source: Batch 11 fixes, 2026-12-08.

- ✅ [PASS-59-693] **AI calls tell a provider outage apart from an empty answer (bug, LOW).**
  scraper/scrape_ai.py _call_* and _post_to_ai return None for both; get_game_details(raise_on_failure=True) raises on both. Noted by Batch 11 (PASS-59-408 A09a#2).
  Shipped 2026-12-09 in Batch 13 (d22a679a): _post_to_ai records an
  outage (no reply or 5xx) per thread; get_game_details raises only on
  that, an empty answer returns None.
  **Layman:** An AI answer that is empty, such as a safety block, counts as the provider being down, so a few such answers can make RetroDB skip the AI for two minutes.
  Kind: review-fix.
  Source: Batch 11 fixes, 2026-12-08.

- ✅ [PASS-59-694] **TheGamesDB, MobyGames and ScreenScraper searches raise on outage so their breakers can open (bug, MEDIUM).**
  Check whether scrape_thegamesdb, scrape_mobygames and scrape_screenscraper search functions return [] on transport or HTTP failure; if so, raise as IGDB and RAWG now do (Batch 11, A09a#2), keeping [] for not found and for service_limits stops.
  Shipped 2026-12-09 in Batch 13 (d22a679a): TGDB, MobyGames and
  ScreenScraper searches raise base_scraper.SourceDown on no reply or a
  server error; MobyGames fallback queues catch-up first; searched_empty
  notes every source unless stopped. Follow-up: PASS-59-704.
  **Layman:** When TheGamesDB, MobyGames or ScreenScraper is down, a bulk scrape may keep asking it for every game, as IGDB and RAWG used to.
  Kind: review-fix.
  Source: Batch 11 fixes, 2026-12-08.

- ✅ [PASS-59-695] **Picture downloads use a connection pool of their own, so a reused connection cannot skip the IP pin (security, LOW).**
  ssrf.pinned_get and the validate_and_pin_url downloads share
  base_scraper._http_session with unpinned API calls (base_scraper
  http_get, scrape_screenscraper _ss_request). A kept-alive connection
  opened unpinned is reused with no DNS lookup, so the pin checks
  nothing. Older than Batch 12; found by its cold review.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** A picture download could reuse a connection that skipped the address safety check; downloads get their own connections.
  Kind: security.
  Source: Batch 12 fixes, 2026-12-09.

- ✅ [PASS-59-696] **ScreenScraper picture downloads and API calls together stay within the account's thread limit (bug, LOW).**
  Media downloads do not take scrape_screenscraper._one_at_a_time, and
  the min(3, maxthreads) limit is per merger call, so two scrapes at
  once, or downloads beside API calls, can pass maxthreads.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** Two scrapes at once can ask ScreenScraper for more at a time than a free account allows.
  Kind: fix.
  Source: Batch 12 fixes, 2026-12-09.

- ✅ [PASS-59-697] **The German Refresh button fits the Analytics page on a phone (bug, LOW).**
  Headless walk 2026-12-09, 375 px, de: the Aktualisieren button in the
  Analytics header reaches 401 px, so the page scrolls sideways.
  Check other locales and every page with the same button.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** In German, the Analytics page is slightly wider than a phone screen because of its Refresh button.
  Kind: fix.
  Source: Batch 12 fixes, 2026-12-09.

- ✅ [PASS-59-704] **ScreenScraper search counts a too-large reply as the service being down (bug, LOW).**
  scraper/scrape_screenscraper.py _ss_request returns None both for no
  reply and for a 200 reply over MAX_API_RESPONSE_BYTES; _search_once
  now raises SourceDown for any None that is not a service_limits stop,
  so five oversized replies in a row would open the breaker. Have
  _ss_request tell the two apart. Noted by Batch 13 (PASS-59-694).
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** A ScreenScraper answer that is too big to read counts as ScreenScraper being down, so a run of them could make RetroDB skip it for two minutes.
  Kind: review-fix.
  Source: Batch 13 fixes, 2026-12-09.

- ✅ [PASS-59-705] **The migration standard says how to fix a shipped migration that stops start-up.**
  docs/RETRODB_DESIGN_STANDARDS.md 25.3 says never edit a shipped
  migration's body. Batch 14 (PASS-59-386) had to edit 007, 009, 020
  and 027: a migration that fails on every boot can only be fixed in
  place, since a later one never runs. Add that exception, and drop
  25.1's stale "at time of writing 012 is the latest" line.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** The rules for database upgrades forbid the kind of fix Batch 14 needed, and quote an old upgrade number.
  Kind: doc-fix.
  Source: Batch 14 fixes, 2026-12-09.

- ✅ [PASS-59-706] **Check that OpenXBL's title history carries achievement counts, so Xbox sync really skips unchanged games.**
  services/jobs/platform_sync.py xbox_unchanged_ids reads
  title['achievement']['currentAchievements' / 'totalAchievements']
  from scrape_xbox.get_title_history. That shape is Microsoft's titlehub
  reply; no live OpenXBL /player/titleHistory reply was seen. Without the
  counts every game is asked about, as before (safe, but no saving).
  Check one live reply with the user's key. Noted by Batch 14
  (PASS-59-393).
  Resolved 2026-12-26: a live OpenXBL reply carries both counts, but gave
  17 of 0 for a game of 56, so that game was never skipped. A total of 0 is
  now read as unknown: the earned count decides, for 30 days after a sync.
  **Layman:** The Xbox sync speed-up only works if Xbox's played-games list includes achievement counts; nobody has checked a real reply yet.
  Kind: investigate.
  Source: Batch 14 fixes, 2026-12-09.

- ✅ [PASS-59-707] **Busy button labels on the trophy and achievement pages are translated.**
  "Refreshing...", "Syncing...", "Starting..." and "Searching..." are
  English literals in the template scripts of achievement_game,
  steam/xbox achievement pages, local_trophy_detail and
  collector_trophies. Batch 15 (L31-C08) translated only the labels
  restored after a failure. PASS-59-437 does not list these pages.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** While a trophy or achievement button is working, its label still shows in English.
  Kind: fix.
  Source: Batch 15 fixes, 2026-12-09.

- ✅ [PASS-59-708] **Measure whether PS3 trophy matching slows the Library page on big libraries.**
  Since Batch 15 (A12#9), build_rpcs3_trophy_map runs
  _ps_match_candidates() on each /games and /system page that shows a PS3
  row, reading every PlayStation-family game, and the game page builds
  the same set for one game. Time it on a large library; if it costs
  more than a few ms, cache the candidates or the finished map.
  Measured 2026-12-26 on a copy of the library: 6 ms a page with 1,708
  PlayStation games, 33 ms with 8,540. Cleaned titles are now
  remembered: 3 ms and 19 ms.
  **Layman:** Check that showing PS3 trophy progress on Library cards has not made the Library slower.
  Kind: investigate.
  Source: Batch 15 /simplify, 2026-12-09.

- ✅ [PASS-59-709] **The Customization tab's logo table asks the server once which logo files exist.**
  - **Files**: templates/settings.html (loadLogoReference,
    checkLogoExists, checkHardwareExists), a settings route.
  - **Now**: the page sends a HEAD request per file extension per
    system logo and hardware image; Batch 16 caps it at 6 systems
    at once, but the total stays up to roughly 250-500 requests.
  - **Fix**: one endpoint returning, per system folder, which logo
    and hardware files exist; the table reads that.
  Shipped 2026-12-09 in Batch 19 (45789a04): GET /api/systems/logo-files
  lists each system's logo and hardware file; the Customization tab's
  Logos table fills from that one call, with no HEAD probes (walked at
  1280 and 375 px).
  **Layman:** Opening the Customization tab would send one request instead of hundreds of small file checks.
  Kind: perf.
  Source: Batch 16 (PASS-59-430 follow-up), 2026-12-09.

- ✅ [PASS-59-710] **Duplicate Finder and Screenshot Dedup log lines are translated (i18n, LOW).**
  templates/duplicate_finder.html and templates/screenshot_dedup.html
  each write eight English lines into the page's log panel with
  addLogEntry('Starting scan on: ...') and similar. Wrap them with
  {{ _()|tojson }} and a {placeholder}. Noticed in Batch 17 (PASS-59-437).
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** The progress log on the Duplicate Finder and Screenshot Dedup pages still shows English in other languages.
  Kind: fix.
  Source: Batch 17 fixes, 2026-12-09.

- ✅ [PASS-59-711] **The shared folder picker's loading and error text is translated (i18n, LOW).**
  templates/base.html openFolderBrowser writes 'Loading...' and
  'Error: ... Unknown error' as English literals (setup.html's copy
  already wraps them). Wrap them with {{ _()|tojson }}. Noticed in
  Batch 18 (PASS-59-384).
  Closed 2026-12-23: already translated; base.html wraps these strings.
  **Layman:** The folder picker says Loading and Unknown error in English in every language.
  Kind: fix.
  Source: Batch 18 fixes, 2026-12-09.

- ✅ [PASS-59-712] **Rate-limit check shows a card when IGDB, RetroAchievements or MobyGames cannot be checked (bug, LOW).**
  templates/settings.html drawRateLimits adds the IGDB, RA and MobyGames
  cards only on a fulfilled, successful reply; a failed request or
  success:false leaves no card at all, so the service silently drops off
  the list. Show a Connection error / reason card as TheGamesDB does.
  Noticed in Batch 18 (PASS-59-571).
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** If one of three services cannot be checked, it simply vanishes from the rate-limit list instead of saying so.
  Kind: fix.
  Source: Batch 18 fixes, 2026-12-09.

- ✅ [PASS-59-713] **Settings page reads scraper keys through get_saved_api_keys (readability, LOW).**
  routes/settings.py settings() builds its own config.py fallback dict for
  scraper api_keys, a second copy of routes/scraper.get_saved_api_keys;
  the two drifted once (TGDB_API_KEY, fixed in Batch 18 PASS-59-418).
  Share the helper. The same file also imports jsonify and json unused.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** Two copies of the same key list can drift apart again; keep one.
  Kind: refactor.
  Source: Batch 18 fixes, 2026-12-09.

- ✅ [PASS-59-714] **Routes use one sign-in decorator each, as the auth spec says.**
  - **Files**: routes/emulators.py, routes/cheats.py, routes/launch.py,
    routes/games.py, routes/launch_settings.py, routes/controllers.py.
  - **Now**: routes there stack @login_required with @admin_required,
    @editor_required or @permission_required; docs/specs/auth.md §4 says
    apply exactly one. Batch 19 fixed the same in routes/scrape_logs.py
    (A14#19). Harmless today: each second decorator also refuses a stranger.
  - **Fix**: drop the extra @login_required from each such route; the
    existing anon-client tests (assert_sign_in_refused) confirm a stranger
    is still refused.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** No visible change: the code that checks who may use each page follows the project's own rule, so a later change to one check cannot be undone by the other.
  Kind: fix.
  Source: Batch 19 sweep, 2026-12-09.

- ✅ [PASS-59-715] **Remove the unused ROM tool classes that copy the live routes.**
  - **Files**: scraper/rom_tools.py (CHDConverter, CHDVerifier,
    DuplicateFinder, ArchiveScanner.scan with _find_archives,
    _process_archive and _is_multi_disc), and the tests that call them.
  - **Now**: no route or job calls them; routes/tools.py runs its own
    workers for CHD convert and verify and for Duplicate Finder. Batch 20
    changed the live paths (one walk, size-first hashing, cue discs by
    their tracks); the copies kept the old behaviour, so a reader can fix
    the wrong one.
  - **Fix**: delete them; keep convert_one_to_chd, which the route uses.
    Point tests/test_pass59_119_rom_tools.py's walk test at
    find_files_by_suffix, and tests/test_pass40_9_16_security.py's
    CHDConverter checks at the route.
  Closed 2026-12-23: the classes went in f3684c49 and d6fdd9d6.
  **Layman:** No visible change: old copies of the ROM tools that nothing runs are removed, so a later fix lands in the code that really runs.
  Kind: refactor.
  Source: Batch 20 sweep, 2026-12-10.

- 🚫 [PASS-59-716] **The ROM Tools tab strip no longer widens the page on a phone.**
  - **Seen**: at 375 px the Archive Scanner page is 603 px wide
    (document.documentElement.scrollWidth, headless Chrome on :5001,
    2026-12-10). The overflow is the .tool-tab links of the ROM Tools
    tab strip, which run past the right edge; the other pages checked
    (Dashboard, Analytics, ROM Tools settings, Duplicate Finder, Systems)
    stay at 375 px.
  - **Rule**: .claude/rules/frontend.md, "Pinned bars on a phone": a tab
    strip becomes one row that swipes sideways inside its own box, listed
    in layout/responsive.css; the page itself must not scroll sideways.
  - **Check**: every ROM tool page that shows the strip, at 375 px.
  Closed 2026-12-23: not reproducible; the page walk at 375px shows no
  overflow.
  **Layman:** On a phone the ROM Tools pages fit the screen; the row of tool tabs swipes sideways instead of pushing the page wider.
  Kind: fix.
  Source: Batch 20 phone walk, 2026-12-10.

- 🚫 [PASS-59-717] **HowLongToBeat lookups fail: the site now puts a browser check in front of its search.**
  Reported by the user 2026-12-10 (Hogwarts Legacy, Lookup HLTB: "HowLongToBeat is
  not answering"). The site works in a browser. Checked 2026-12-10:
  GET /api/search/site/init answers 200 with an HTML page titled
  "Client Challenge" (assets under /_fs-ch-*/) instead of the JSON token,
  so scraper/hltb_lookup.py _get_auth_token gets no token and every
  lookup and the bulk job report "not answering". Not an endpoint rename
  this time; RetroDB should not work around a bot check. Options: a
  message that names the cause (detect the challenge page) and points to
  typing times by hand; watch whether the check is lifted; look for an
  official or permitted data source.
  Closed 2026-12-23: overtaken by PASS-59-786, which turned the lookup
  off. PASS-59-790 is the recheck.
  **Layman:** HowLongToBeat now asks every visitor to pass a browser check, which RetroDB's lookups cannot pass, so How Long to Beat lookups fail until that changes.
  Kind: investigate.
  Source: user-report-2026-12-10.

- ✅ [PASS-59-724] **Four new themes inspired by video games: Arcade Cabinet, Pocket LCD, 16-bit Sunset and Vector Display, plus game-coloured themes the user picks.**
  User, 2026-12-12: build right after Batch 29, in the open 4.0.0 entry. Themes take a game's or an era's colours, as Blade Runner and Elite do. Where a theme uses a game's name, add a note naming the copyright and trademark owners. Each theme: a [data-theme] block in themes.css, ThemeManager.THEMES, ALLOWED_THEMES, themed icons, scripts/audit_contrast.py THEMES with no FAIL or SKIP, docs/specs/themes.md, translations.
  Game picks (user, 2026-12-12): Pac-Man, Castlevania, Metroid, The
  Legend of Zelda, Super Mario Bros., Sonic the Hedgehog, Doom, Wipeout,
  Crash Bandicoot, Spyro the Dragon, Final Fantasy VII, Halo, Gears of
  War, Forza Horizon, Fable. New themes get colours, glow and scanlines
  but no moving canvas background (like Amber); animations are a later
  item.
  Shipped 2026-12-12 (d6a03eb8): 19 themes, contrast audit 26 themes 0
  FAIL 0 SKIP, owners credited under the picker, picker an even grid.
  Headless Chrome on :5001 at 1440 and 375px. Animations: PASS-59-725.
  **Layman:** More colour themes to choose from in Settings, each inspired by video games, with credit to the owners of any game named.
  Kind: feature.
  Source: user request, 2026-12-12.

- ✅ [PASS-59-726] **Xhosa and Zulu manuals show stray code in the Elite theme row (FIX, S).**
  templates/help.xh.html and help.zu.html escape the ampersand in the Elite row of the themes table three times, so the page shows the text amp; instead of the and-sign. Seen by the PASS-59-724 translation lane, 2026-12-12. Check those two files for other triple escapes.
  Closed 2026-12-23: no stray code is left in the xh and zu manuals.
  **Layman:** In the Xhosa and Zulu help pages, one line of the themes table shows stray code instead of an & sign.
  Kind: fix.
  Source: PASS-59-724 translation lane, 2026-12-12.

- 🚫 [PASS-59-727] **HowLongToBeat lookups fail: the site now answers with a bot-check page (FIX, M).**
  Seen 2026-12-14: /api/search/site/init and the home page both return a
  "Client Challenge" HTML page (a JavaScript bot check, assets under
  /_fs-ch-*), so _get_auth_token in scraper/hltb_lookup.py fails to parse
  JSON and every lookup returns nothing. Do not try to get past the
  check. Recommended: read play times from IGDB's official
  game_time_to_beats endpoint (hastily / normally / completely, with a
  count), using the IGDB keys the scraper already has; keep HLTB as a
  second source that fails quietly. The comment in
  scraper/hybrid_scraper.py saying IGDB time_to_beat is deprecated is out
  of date: it moved to its own endpoint. Other routes found: TollBit
  licensing (paid), hosted scrapers (paid).
  User, 2026-12-14: go with IGDB, in 4.0.0. The game page must say where
  each play time came from ("Play times from IGDB", "from
  HowLongToBeat", "entered by hand"), so a stored source per game is
  needed. Pairs with PASS-59-729.
  Closed 2026-12-23: overtaken by PASS-59-786, which turned the lookup
  off. PASS-59-790 is the recheck.
  **Layman:** Play-time lookups from HowLongToBeat stopped working because the site now blocks programs; switch to IGDB's official play-time data instead.
  Kind: fix.
  Source: live probe and web search, 2026-12-14.

- ✅ [PASS-59-729] **Play times cannot be typed in by hand: no field in the edit window (FEATURE, S).**
  Seen by the user 2026-12-14 in the game page's edit window. Checked:
  templates/_modals/edit_modal.html has no play-time field, and
  api_game_edit in routes/games.py does not accept hltb_main,
  hltb_extra or hltb_complete; bulk edit does not either. The only way
  in is the Lookup HLTB button, broken per PASS-59-727. Add the three
  times to the game page's edit window and to the Library and system lists' edit window
  (templates/base.html gem* fields, driven by GameEditModal in
  static/js/game-modals.js),
  call _note_hand_edits, and credit the source as entered by hand
  (PASS-59-727). Ships in 4.0.0 with PASS-59-727.
  Already built as PASS-59-786: both edit windows have Main Story, Main
  + Extras and Completionist boxes, credited as typed by hand. Closed
  2026-12-26.
  **Layman:** Let people type a game's play times themselves in the edit window, and show that they were entered by hand.
  Kind: feature.
  Source: user-report-2026-12-14.

- ✅ [PASS-59-731] **Help's security tips describe the first sign-in as it really is (docs, LOW).**
  templates/help.html, the "Change the default password" tip in the security list, says the default admin password (admin) should be changed on first login. The setup wizard (app.py setup route) sets the admin name and password, and admin/admin exists only until it is finished (services/database_init.py). README.md was corrected in Batch 34. Reword the tip in help.html and all 20 locale manuals.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** Help stops telling everyone to change an admin password that the setup wizard has usually already replaced.
  Kind: doc-fix.
  Source: Batch 34 session, 2026-12-14.

- ✅ [PASS-59-732] **Fold in the two waiting dependency updates: ruff-pre-commit 0.17.7 and the five pip bumps (chore, LOW).**
  User, 2026-12-14: make the bumps of GitHub PRs #40 (ruff-pre-commit
  v0.17.6 to 0.17.7) and #41 (five pip-dependency updates) locally,
  regenerate both lockfiles, run the full suite, and close both PRs when
  the batch is pushed.
  User, 2026-12-16: also fold in PR #42 (8 pip-dependency updates, newer
  than #41); close #40, #41 and #42 when the batch is pushed.
  Closed 2026-12-23: ruff-pre-commit is at v0.17.8 and PRs 40 to 42 are
  closed.
  **Layman:** The code checker and five libraries move to their newest versions, tested here first.
  Kind: chore.
  Source: user-2026-12-14.

- ✅ [PASS-59-733] **Changing a console's type refuses a console that does not exist, in the user's language (fix, LOW).**
  Found 2026-12-14 while fixing PASS-59-469: POST /api/update-system-type
  (routes/systems.py api_update_system_type) runs its UPDATE and answers
  200 "System type updated to " for a system_id no row has. Its
  success message is an f-string outside _(). Fix: 404 when no row
  changed; wrap the message. tests/test_review_followup_fixes.py
  test_null_string_field_is_handled_not_500 pins today's 200 and must
  change with the fix.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** Setting the type of a console that is not there says so, instead of claiming it worked.
  Kind: fix.
  Source: PASS-59-469-helper-2026-12-14.

- ✅ [PASS-59-734] **Split the edit branch of the game page into smaller steps (readability, MEDIUM).**
  L05-F05 (review-readability 2026-12-07): the edit branch of game_detail in routes/games.py still holds about 30 single-use locals and the UPDATE value tuple. Left out of PASS-59-541 as a larger restructure.
  Done 2026-12-26.
  **Layman:** The game page's save code is broken into named steps, so a change to one field does not mean reading 300 lines.
  Kind: refactor.
  Source: Batch 45 session, 2026-12-16.

- ✅ [PASS-59-735] **routes/trophies.py uses the shared LIKE escaping (readability, LOW).**
  L05-F13 and L14-F24 also name inline copies of the LIKE escaping in routes/trophies.py; use services/game_query.escape_like. Left out of PASS-59-540 because the file was outside its list.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** Trophy searches treat % and _ in a title the same way as every other search.
  Kind: refactor.
  Source: Batch 45 session, 2026-12-16.

- ✅ [PASS-59-736] **game-list.js drops its getThemedIcon fallback map (readability, LOW).**
  The _ti fallback in static/js/game-list.js copies the guard PASS-59-627 removed from bulk-scrape.js (L21-F13); getThemedIcon is in the core bundle, which loads first.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** One less copy of the theme icons, so a new icon shows the same everywhere.
  Kind: refactor.
  Source: Batch 45 session, 2026-12-16.

- ✅ [PASS-59-737] **The ScreenScraper rating fill and other partial rating lists read the one board list (readability, LOW).**
  - **Files**: scraper/metadata_merger.py (`_ss_rating_fields`, which also lacks china_rating), services/ai_fill.py, scraper/wishlist_scraper.py, services/bulk_scrape.py.
  - **Fix**: derive from `RATING_COLUMNS` in services/game_utils.py, as PASS-59-545 did elsewhere. Check first whether ScreenScraper ever sends a China rating.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** Adding a rating board should need one edit; these lists were left out of the first pass.
  Kind: refactor.
  Source: Batch 47 sweep 2026-12-16 (PASS-59-545).

- ✅ [PASS-59-738] **main.js drops the unused confirmReset and its third reset warning (dead-code, LOW).**
  - **Files**: static/js/main.js (`confirmReset`, exported on RetroDB and window; no template or script calls it).
  - **Fix**: delete it after a grep of templates, static/js and tests; PASS-59-645 made the game page share one warning.
  Shipped in Batch 48 (26525253). confirmReset and its RetroDB and window
  exports are gone; its two strings left the catalogs.
  **Layman:** An unused reset prompt with its own wording would mislead the next editor.
  Kind: chore.
  Source: Batch 47 sweep 2026-12-16 (PASS-59-645).

- ✅ [PASS-59-739] **build_js.py once kept a stale games.bundle.js after a source edit (bug, LOW)**
  Seen 2026-12-16: static/js/game-modals.js was edited, and a plain
  `python3 build_js.py` about 10 seconds later rewrote games.bundle.js
  (new mtime) with the old code; the next plain run said up to date;
  `--force` built it right. is_output_fresh compares mtimes. Cause not
  found. Fix: find it, or key freshness on content hashes.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** A rebuild of the page scripts can quietly keep old code, so a fix might not reach the browser.
  Kind: fix.
  Source: Batch 48 2026-12-16.

- ✅ [PASS-59-740] **The TheGamesDB screenshot loop joins the shared one and gets the relist fix (bug, LOW)**
  Batch 49 (PASS-59-589, L10-F06) moved five sources onto metadata_merger._fetch_new_screenshots. TGDB kept its own loop because its file name is built inside its downloader, so it still lacks the relist fix (_skip_screenshot). Fix: let the shared loop take a name per candidate, then move TGDB onto it.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** Screenshots from one source can still be downloaded twice when they are already on disk.
  Kind: fix.
  Source: Batch 49 2026-12-16.

- ✅ [PASS-59-741] **services/achievement_linking.py keeps a third apostrophe list and possessive rule (readability, LOW)**
  Batch 49 (PASS-59-587) made title_normalizer.APOSTROPHES the one list for scraper matching. achievement_linking.py has its own list and possessive rule. Fix: use the shared list, pinning current link results first.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** Game titles with apostrophes may be matched one way for scraping and another for achievements.
  Kind: chore.
  Source: Batch 49 2026-12-16.

- ✅ [PASS-59-742] **The RAWG screenshot test again checks that RAWG passes its own screenshot list (tests, LOW)**
  Batch 49 (PASS-59-589) moved the skip into _fetch_new_screenshots; tests/test_pass59_destructive_ops.py TestRawgScreenshotsDoNotCollide no longer checks that the RAWG merger passes existing_ss into it. Restore that check.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** A test lost one check when the screenshot code was shared.
  Kind: chore.
  Source: Batch 49 2026-12-16.

- ✅ [PASS-59-743] **A test catches a shared JS helper the pages call but the bundle does not export (test, LOW).**
  Batch 50 added formatHltbPlaytime to static/js/utils.js and three pages called the bare
  name, but the core bundle wraps utils.js in a function and only window.<name> exports
  are global. Unit tests and a cold review passed; a headless browser walk caught it.
  Want: a test that every utils.js function called by bare name from templates or other
  static/js files is exported on window (or the call goes through RetroDB.).
  Where to anchor it: eslint.config.js declares these shared names as
  readonly globals (the gate failed on formatHltbPlaytime until it was
  added there). A test can check that each readonly global listed there
  is assigned on window by some static/js file, since declaring a name
  to ESLint does not export it.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** A page could call a helper that is hidden inside the bundled script; a test should catch that before a browser does.
  Kind: test.
  Source: batch-50-2026-12-16.

- ✅ [PASS-59-744] **The HLTB bulk job keeps its own copy of the alternate-title reader (refactor, LOW).**
  services/jobs/hltb_bulk.py _extract_alt_titles_list duplicates extract_alt_titles.
  Noted by Batch 50 lane C (PASS-59-601); no finding named it.
  Closed 2026-12-23: the job already uses the shared extract_alt_titles.
  **Layman:** The bulk HLTB job reads alternate titles with its own copy of a shared helper.
  Kind: refactor.
  Source: batch-50-2026-12-16.

- ✅ [PASS-59-745] **An older Xhosa changelog line has a run-together word (doc-fix, LOW).**
  data/changelog.xh.yaml: an older line holds "amagamaeefayile" (found while translating the Batch 51 line, where the same slip was fixed). Fold into the planned native-speaker check of the xh and zu lines.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** One Xhosa release note joins two words, amagamaeefayile; it should read amagama eefayile.
  Kind: doc-fix.
  Source: Batch 51, 2026-12-16.

- ✅ [PASS-59-746] **A bad-dump file can be offered as a regional version of the good one (investigate, LOW).**
  Batch 51 cold review: strip_rom_tags now drops [b1]/[h1C], so "Game [b1]" and "Game (USA)" share a file title, and version suggestions (version_groups, title key from derive_title_from_filename) may pair a bad dump with the good copy. [a] already behaved this way. Check whether suggestions should skip files carrying a dump mark.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** Since titles now drop marks like [b1], a bad copy of a game may be suggested as another region of it.
  Kind: investigate.
  Source: Batch 51, 2026-12-16.

- ✅ [PASS-59-747] **The ScreenScraper merger drops its reads of the old flat record shape (readability, LOW).**
    - **Files**: scraper/metadata_merger.py (apply_screenscraper_to_metadata), tests/test_metadata_merger.py
    - **Details**: PASS-59-605 removed parse_game_data, the only producer of the flat shape (title, description, genres as a string). search_game, get_game_by_id and identify_by_file all return raw jeu records. Remove the flat-key fallbacks and test_parsed_record_shape_applies_text_fields.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** Leftover code reads a ScreenScraper record shape nothing sends any more.
  Kind: chore.
  Source: review 2026-12-16 (Batch 52 cold review).

- ✅ [PASS-59-748] **Unused imports Ruff reports are removed (dead-code, LOW).**
    - **Files**: scraper/metadata_merger.py (requests), scraper/scraper_manager.py (two), services/updater.py (subprocess, timezone)
    - **Details**: found by the Batch 52 helper running Ruff; they predate Batch 52. Check each with rg (a test may patch the name on the module) before removing.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** A few files import things they never use.
  Kind: chore.
  Source: review 2026-12-16 (Batch 52 cold review).

- ✅ [PASS-59-749] **PSN sign-in moves out of the trophy pages file (readability, LOW)**
  routes/trophies.py holds both local RPCS3 trophies and PSN sign-in and sync, and background jobs import PSN sign-in from this routes file. Move the PSN client and token helpers to a service module. Deferred by the user 2026-12-17: it changes how the jobs load that code.
  Done 2026-12-26: services/psn_client.py and services/psn_titles.py.
  **Layman:** Tidy-up: PSN sign-in code moves to its own file so the trophy pages file does one job.
  Kind: refactor.
  Source: review 2026-12-07 (L06-F23), deferred in Batch 53.

- ✅ [PASS-59-750] **PSN sync routes follow the viewer rule; a PSN title with no platform is skipped, not failed (bug, LOW)**
  POST /api/psn/sync, /api/psn/sync/<npwr_id> and /api/psn/bulk-refresh/* are login_required, so a viewer can still sync their own PSN rows although docs/specs/auth.md gives viewers no mutating permission and the PSN game page now hides Refresh from them. Also: a title with no platform raises PSNTrophyListError; the bulk refresh counts it failed and warns on every run, and Refresh answers 502 "try again later" for a condition that never clears. Count it skipped, log at info, and give a message without "try again".
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** Viewers cannot start PSN syncs by any route, and a PSN game with no console listed stops showing as a failure.
  Kind: fix.
  Source: Batch 53 cold review 2026-12-17.

- ✅ [PASS-59-751] **Unused BatchOperations helper leaves rom-tools.js (dead-code, LOW)**
  static/js/rom-tools.js `BatchOperations` appears to have no callers (found by the Batch 54 lane next to L24-F14, which only fixed its comment). Confirm no template or script calls it, then delete it with its export.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** A batch-confirm helper in the ROM Tools script that no page calls is removed.
  Kind: refactor.
  Source: Batch 54 2026-12-17.

- ✅ [PASS-59-752] **PSN profile bar and trophy mini-badges have one style copy (readability, LOW)**
  templates/psn_trophies.html repeats `.psn-profile-bar`, `.psn-avatar` and `.trophy-mini-badge` / `.tmb-*` from static/css/features/trophies.css. Batch 54 left them because merging could change the look; keep the version that wins today, as PASS-59-662 did.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** The PSN page keeps its own copy of two styles that also sit in the shared trophy styles; one copy each stays.
  Kind: refactor.
  Source: Batch 54 2026-12-17.

- ✅ [PASS-59-753] **PSN stats bar trophy counts fit on one line (ui, LOW)**
  Seen in the Batch 54 walk at 1280 px: each `.psn-stat-box` value wraps ("46 / 605" over two lines); the same before the batch. Fit the value on one line (smaller font or wider box) at desktop and 375 px.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** On the PSN trophies page, big counts such as 7 004 / 22 080 break onto two lines inside their boxes, even on a wide screen.
  Kind: fix.
  Source: Batch 54 2026-12-17.

- ✅ [PASS-59-754] **An error pop-up no longer covers a success pop-up shown at the same time (bug, LOW).**
  Found walking Batch 55 headless: errors go to the assertive container (#notification-container-assertive), other types to #notification-container; both sit at the same corner, so the cards overlap. Seen before and after Batch 55 (PASS-59-653). Files: static/js/utils.js showNotification, static/css/components/toasts.css.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** When an error and another message show together, the error sits on top of the other one.
  Kind: fix.
  Source: Batch 55 page walk, 2026-12-17.

- ✅ [PASS-59-755] **Settings builds the default avatar address in its own script (readability, LOW).**
  Rest of L29-F15: login.html now uses app.py get_avatar_url (PASS-59-656); templates/settings.html still rebuilds the default form in script.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** The settings page works out the default profile picture address itself, a third copy of a rule the server already has.
  Kind: refactor.
  Source: Batch 55 lane report, 2026-12-17.

- ✅ [PASS-59-756] **The cross-tab job-completed message is named for what it does (readability, LOW).**
  static/js/toast-controller.js broadcasts job-completed for a job that stopped without completing, so other tabs do one last poll. PASS-59-652 made the comment true; a rename such as job-ended would match the name to the use.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** A message other browser tabs get when a job stops is called job-completed even when the job did not complete.
  Kind: refactor.
  Source: Batch 55 lane report, 2026-12-17.

- ✅ [PASS-59-757] **Afrikaans: check the word for a game controller (translation, LOW)**
  The af catalog translates "Controller" as "Beheerder" and "Controllers"
  as "Beheerders" (museum dialogs and hall_system.html). In Afrikaans
  beheerder usually means a manager or administrator. A native speaker
  should pick the game-controller word; the af changelog lines follow the
  catalog until then.
  User decision 2026-12-23: the word is "speletjiebeheerder". Built on
  branch b74-int (catalog, help, changelog, term list); waits for the
  push gate.
  Shipped 2026-12-23 (12f59a86, 21f40225).
  **Layman:** The Afrikaans screens may call a game controller a "manager".
  Kind: fix.
  Source: translator lane, Batch 56 changelog, 2026-12-17.

- ✅ [PASS-59-758] **Security header names two features Chrome no longer knows (fix, LOW)**
  Headless Chrome logs on every page: Permissions-Policy header: Unrecognized feature 'browsing-topics' and 'interest-cohort'. Drop the two or keep only what current browsers read. scripts/walk_pages.py hides this line (IGNORED_CONSOLE); remove that entry once fixed.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** The browser console shows two warnings on every page; harmless but noisy.
  Kind: fix.
  Source: Batch 57 session, 2026-12-18.

- ✅ [PASS-59-759] **Lock rebuild depends on which Python uv finds (fix, LOW)**
  On this machine uv picks its own Python 3.15 by default, so the documented uv pip compile command drops every python < 3.15 package (onnxruntime) from requirements.lock. Rebuilt with UV_PYTHON=/usr/bin/python3.13 on 2026-12-18. Pin the Python in the documented command (CLAUDE.md, DEPENDENCY_POLICY.md, ci_local.sh) so every run resolves the same way.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** Rebuilding the install list on a different computer could quietly leave out the image upscaler.
  Kind: fix.
  Source: Batch 57 session, 2026-12-18.

- ✅ [PASS-59-760] **CHD Verify says why a file failed and when it timed out (bug, LOW).**
  routes/tools.py chd-verify worker: subprocess.run(capture_output=True, timeout=600) never reads stderr, and TimeoutExpired falls into the broad except as "✗ Error: …". The deleted CHDVerifier class reported both.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** A failed check now shows chdman’s reason, and a check that runs too long says it timed out.
  Kind: fix.
  Source: Batch 59 2026-12-19.

- ✅ [PASS-59-761] **ROM Tools keeps one unwanted-file default, one archive listing and no unread settings (readability, LOW).**
  Left open by Batch 59: routes/tools.py rom_tools_defaults() unwanted list differs from scraper/rom_tools.py DEFAULT_UNWANTED_PATTERNS (decide which a new user gets); get_archive_contents_detailed and _list_archive_contents still separate (L13-F03); archive_scanner.html excludedPaths fallback [mame, ps3, xbox360] vs empty server default (L33-F04); output_path, generate_m3u, remove_unwanted, multi_disc_systems, and (since PASS-59-615) archive_types and verify_integrity are saved but never read.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** Leftovers from PASS-59-606: two different junk-file lists, two archive listers, and settings that are saved but never used.
  Kind: refactor.
  Source: Batch 59 2026-12-19.

- ✅ [PASS-59-762] **Duplicate Finder and Screenshot Dedup tabs show their own page titles (LOW).**
  Page walk 2026-12-19: both show the generic "ROM Tools - RetroDB" title.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** The browser tab says which ROM tool is open, as the other tool pages already do.
  Kind: fix.
  Source: Batch 59 2026-12-19.

- ✅ [PASS-59-763] **CHD Converter uses the right chdman command per system and skips systems that cannot use CHD (bug, MEDIUM).**
  scraper/rom_tools.py convert_one_to_chd always runs `chdman createcd`; routes/tools.py api_chd_converter_scan offers every .iso/.cue/.gdi/.mds under the chosen folder whatever its system. DVD-based systems (PS2, PSP) want createdvd; GameCube, Wii, Xbox and PS3 emulators cannot read CHD at all, yet the source can be deleted after conversion. Also test whether chdman 0.289 createcd accepts .mds at all.
  Shipped in Batch 62, 2026-12-21 (commits 8ccbb33e; review fixes
  2026-12-21 in the "Batch 62 review" commits). Click-tested on a
  scratch server.
  **Layman:** A disc image is converted the way its system needs, and games whose emulator cannot open CHD files are not offered for conversion.
  Kind: fix.
  Source: ROM Tools feature review 2026-12-21.

- ✅ [PASS-59-764] **Multi-Disc Organizer covers every disc-based system, from one list (bug, LOW).**
  routes/reports.py api multidisc-scan hard-codes 13 system folders (psx, ps2, ps3, saturn, segacd, dreamcast, 3do, pcenginecd, pcfx, neogeocd, gc, wii, wiiu); routes/tools.py repeats a list. megacd, amigacd32, cdimono1, psp and other disc systems are skipped. The saved multi_disc_systems setting is never read (PASS-59-761).
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** Multi-disc games on every CD or DVD system are found, not only on 13 named ones.
  Kind: fix.
  Source: ROM Tools feature review 2026-12-21.

- ✅ [PASS-59-765] **ROM Tools deletes go to a recycle bin with Restore (feature, MEDIUM).**
  Duplicate delete, CHD source delete and archive member removal move files to a holding folder kept N days (setting), with a Restore list; today each is os.remove/zip -d with no undo (rom-tools.md §4.2, §13).
  services/rom_recycle.py; page /tools/recycle-bin; setting
  recycle_days.
  **Layman:** Files ROM Tools deletes can be brought back for a while, instead of being gone at once.
  Kind: feature.
  Source: ROM Tools feature review 2026-12-21 (user approved).

- ✅ [PASS-59-766] **CHD Converter can turn a CHD back into its original files (feature, LOW).**
  chdman extractcd / extractdvd (installed, 0.289) from the CHD Converter page; writes beside the CHD, refuses to overwrite.
  CHD Converter, What to do: Turn CHD back into disc files
  (scraper/chd_extract.py).
  **Layman:** You can undo a CHD conversion and get the original disc files back.
  Kind: feature.
  Source: ROM Tools feature review 2026-12-21 (user approved).

- ✅ [PASS-59-767] **Wrong-folder finder lists ROM files in the wrong system folder or of a type the system does not use (feature, MEDIUM).**
  Report only. Reuse rom_type_problem; list files the library scan skipped. Later step: header sniffing (NES, Mega Drive, Game Boy, N64) to name the right system.
  Skipped Files tab in ROM Reports (services/rom_folder_check.py).
  Naming the right system from a file header is a separate item.
  **Layman:** Shows ROM files RetroDB cannot see because they are in the wrong folder or are the wrong type.
  Kind: feature.
  Source: ROM Tools feature review 2026-12-21 (user approved).

- ✅ [PASS-59-768] **Broken disc files report: lone .bin, missing tracks, playlists naming missing discs (feature, LOW).**
  Report only, reusing the cue/gdi track helpers in scraper/rom_tools.py; also empty game folders.
  Broken Discs tab in ROM Reports (services/rom_folder_check.py).
  **Layman:** Finds disc files that would quietly stop a game starting.
  Kind: feature.
  Source: ROM Tools feature review 2026-12-21 (user approved).

- ✅ [PASS-59-769] **Storage report per system with CHD savings estimate (feature, LOW).**
  Files, size, share already compressed, estimated CHD saving for convertible images, free disk space per drive.
  Storage tab in ROM Reports (services/rom_storage.py).
  **Layman:** Shows where your disk space goes and whether converting to CHD is worth it.
  Kind: feature.
  Source: ROM Tools feature review 2026-12-21 (user approved).

- ✅ [PASS-59-770] **ROM Reports lists bad dumps, hacks, betas and prototypes from file names (feature, LOW).**
  Tab for [b] [h] [o] [t] (Beta) (Proto) and similar marks; relates to PASS-59-746.
  Marked Copies tab in ROM Reports. Translations of its new strings and
  the help row follow with the last 4.0.0 batch.
  **Layman:** Lists files marked as bad copies, hacks, betas or prototypes so you can replace them.
  Kind: feature.
  Source: ROM Tools feature review 2026-12-21 (user approved).

- ✅ [PASS-59-771] **ROM Tools hub groups its cards under Your ROM files, Game information and Pictures (feature, LOW).**
  templates/rom_tools_hub.html: three headed groups; mark cards that change files. Fits PASS-59-762 and 716.
  Shipped 2026-12-26: three headed groups, file tools first; the five
  tools that can change ROM files say so to editors.
  **Layman:** The ROM Tools page puts your file tools first, grouped apart from game-information and picture tools.
  Kind: feature.
  Source: ROM Tools feature review 2026-12-21 (user approved).

- ✅ [PASS-59-775] **Duplicate Finder keeps the scan's folder and method after a restore and re-scan (bug, HIGH).**
  duplicate_finder.html restoreScan restores results but not path/method; Method box hard-wired to By Filename (saved duplicate_method unread); after a delete startScan re-runs with the form defaults. In the check a whole-root filename re-scan offered different-byte files and the next delete removed files that were not byte copies.
  Shipped in Batch 62, 2026-12-21 (commits d849b1ab; review fixes
  2026-12-21 in the "Batch 62 review" commits). Click-tested on a
  scratch server.
  **Layman:** After you come back to Duplicate Finder or delete some copies, the next scan uses the same folder and method as before, so it never offers files that are not real copies.
  Kind: fix.
  Source: ROM Tools verify-delivery 2026-12-21.

- ✅ [PASS-59-776] **Screenshot Dedup keeps a screenshot's record when its file could not be deleted (bug, MEDIUM).**
  routes/tools.py api_screenshot_dedup_delete builds new_list without every requested file and updates games.screenshots even when os.remove failed; the message gives a count only, no names or reasons.
  Shipped in Batch 62, 2026-12-21 (commits fc6b3a96; review fixes
  2026-12-21 in the "Batch 62 review" commits). Click-tested on a
  scratch server.
  **Layman:** A screenshot that could not be deleted stays listed on its game, and the message names it and says why.
  Kind: fix.
  Source: ROM Tools verify-delivery 2026-12-21.

- ✅ [PASS-59-777] **ROM Tools shows each role only the buttons and tabs it can use (bug, MEDIUM).**
  _macros/nav_tabs.html tab row offers viewers Archive Scanner, CHD Converter/Verify, Duplicate Finder, Screenshot Dedup, Fix Box and Manual Regions (Scan then 403); multi_disc_organizer.html shows viewers Organize buttons; editors see admin-only Create M3U, Batch Remove, Batch M3U and Tool Settings Save.
  Shipped in Batch 62, 2026-12-21 (commits 7dabf1cd; review fixes
  2026-12-21 in the "Batch 62 review" commits). Click-tested on a
  scratch server.
  **Layman:** People no longer see ROM Tools buttons that only fail with 'not allowed'.
  Kind: fix.
  Source: ROM Tools verify-delivery 2026-12-21.

- ✅ [PASS-59-778] **Pause and Resume buttons on CHD Converter, CHD Verify, Duplicate Finder, Screenshot Dedup and Multi-Disc Organizer (MEDIUM).**
  The server supports pause (_wait_if_paused) but none of the five pages has a control; help promises pause/resume for all ROM tools.
  Shipped in Batch 62, 2026-12-21 (commits 87da8544; review fixes
  2026-12-21 in the "Batch 62 review" commits). Click-tested on a
  scratch server.
  **Layman:** You can pause and resume every long ROM tool, as the help says, not only the Archive Scanner.
  Kind: feature.
  Source: ROM Tools verify-delivery 2026-12-21.

- ✅ [PASS-59-779] **CHD Converter says when it kept the original, why a file failed, and the true space saved (bug, LOW).**
  routes/tools.py: verify off + delete on logs Converted without saying the source was kept; failure shows 'Error processing file' without reason; size tiles count only the .cue (Space saved -119540%); after Cancel a finished file stays Pending.
  Shipped in Batch 62, 2026-12-21 (commits 8ccbb33e; review fixes
  2026-12-21 in the "Batch 62 review" commits). Click-tested on a
  scratch server.
  **Layman:** CHD Converter tells you exactly what happened to each file and how much space you saved.
  Kind: fix.
  Source: ROM Tools verify-delivery 2026-12-21.

- ✅ [PASS-59-780] **Archive Scanner messages and counts match what happened (bug, LOW).**
  Emptying a .zip says 'could not be read again' (rom_tools.py remove_files_from_archive, unzip cannot list an empty zip); Batch Remove counts archives with nothing to clean (archive_scanner.html); row stays with stale count after Remove Selected; Clear Log clears the results table; failed zip removal shows raw zip text; Batch M3U 'Failed: 1' does not name the archive.
  Shipped in Batch 62, 2026-12-21 (commits 050403f2; review fixes
  2026-12-21 in the "Batch 62 review" commits). Click-tested on a
  scratch server.
  **Layman:** The Archive Scanner's messages and counts say exactly what it did.
  Kind: fix.
  Source: ROM Tools verify-delivery 2026-12-21.

- ✅ [PASS-59-781] **ROM Reports rename and naming checks are honest (bug, LOW).**
  reports.html: underscore issue whose suggestion is unchanged says Renamed and changes nothing; ', The (USA)' not flagged as moved article (routes/reports.py); empty search or last filtered row shows 'No naming issues found' while issues remain.
  Shipped in Batch 62, 2026-12-21 (commits 639f3376; review fixes
  2026-12-21 in the "Batch 62 review" commits). Click-tested on a
  scratch server.
  **Layman:** ROM Reports no longer says it renamed a file it did not touch, or that there are no issues when some remain.
  Kind: fix.
  Source: ROM Tools verify-delivery 2026-12-21.

- ✅ [PASS-59-782] **Background tool jobs say when a service is missing or down (bug, MEDIUM).**
  Backfill Alternate Titles ends 'completed' with no key and no answers; Fix Box and Manual Regions shows raw not_running/not_paused and keeps going through every game when ScreenScraper is down, idle line says 'Needs a ScreenScraper account' when one is set; Bulk HLTB live toast says Complete and hides the 'HowLongToBeat is down' stop; a failed AI Fill toast says Complete.
  Shipped in Batch 62, 2026-12-21 (commits b054d719; review fixes
  2026-12-21 in the "Batch 62 review" commits). Click-tested on a
  scratch server.
  **Layman:** Long ROM Tools jobs tell you when a needed account or service is missing or down, instead of saying they finished.
  Kind: fix.
  Source: ROM Tools verify-delivery 2026-12-21.

- ✅ [PASS-59-783] **ROM Tools help and cards promise only what the tools do (docs, LOW).**
  help.html: Archive Scanner 'extract with options' (no such action), 'logged and viewable in the Log Viewer' (task.logs is memory only), Duplicate Finder 'prioritize by region tags', ROM Reports developer column and issue-type sort; Tool Settings card promises archive types. Decide per line: build or reword.
  Shipped in Batch 62, 2026-12-21 (commits 112a63d6, a84e734c; review
  fixes 2026-12-21 in the "Batch 62 review" commits). Click-tested on a
  scratch server.
  **Layman:** The help page and tool cards describe what each ROM tool really does.
  Kind: doc.
  Source: ROM Tools verify-delivery 2026-12-21.

- ✅ [PASS-59-784] **Duplicate Entries keeps keyboard focus on the next card after a merge (bug, LOW).**
  static/js/duplicate-entries.js disables the buttons before DOM.keepFocus runs, so focus lands on the page body.
  Shipped in Batch 62, 2026-12-21 (commits 5d47a8f1, a5669c66; review
  fixes 2026-12-21 in the "Batch 62 review" commits). Click-tested on a
  scratch server.
  **Layman:** After merging or dismissing a pair, keyboard focus moves to the next pair instead of the top of the page.
  Kind: fix.
  Source: ROM Tools verify-delivery 2026-12-21.

- ✅ [PASS-59-785] **Run ROM Tools' two long checks: 30-minute session expiry and the archive unpack limit (test, LOW).**
  verify-delivery skipped both for time: a tool session left 30 minutes, and an archive whose contents exceed the unpack limit. Run overnight on a scratch copy.
  Shipped 2026-12-23 in Batch 72, pushed as 21f40225.
  **Layman:** Two slow safety checks on ROM Tools get run, so we know they behave.
  Kind: chore.
  Source: ROM Tools verify-delivery 2026-12-21.

- ✅ [PASS-59-786] **Play times: replace HowLongToBeat, which now blocks programs (bug, HIGH).**
  howlongtobeat.com now serves a JavaScript 'Client Challenge' page for every request, /api/search/site/init included, so scraper/hltb_lookup.py gets no token and every lookup fails. Do not bypass the challenge. Choose a replacement source (IGDB game_time_to_beats and others, research 2026-12-21) plus hand-entered times; turn the HLTB lookup off and recheck it later.
  Decided by the user 2026-12-21: IGDB game_time_to_beats
  (hastily/normally/completely, seconds) first; RAWG playtime (one
  Steam-based average, hours) when IGDB has none, with RAWG's required
  credit link wherever it shows; hand-entered times in the edit window.
  Runs as its own batch after Batch 62, before Batch 61.
  Shipped in Batch 63, 2026-12-21 (spec
  docs/specs/PASS-59-786-play-time-sources.md; commits
  cae1ef0b..f7628588). IGDB then RAWG, source columns (migration 058),
  hand entry in both edit windows, source line on every page, Play Time
  wording in 20 locales. Opus cold review: 0 HIGH, 3 MEDIUM, 10 LOW, all
  fixed. Click-tested on a scratch server (19 checks).
  **Layman:** Games get play times again from a service that allows it, and you can type in times yourself.
  Kind: fix.
  Source: Live check 2026-12-21.

- ✅ [PASS-59-787] **CHD Converter: check PS2 CD images and PSP block size (bug, LOW).**
  scraper/rom_tools.py chd_command sends every ps2/psp .iso to createdvd. A PS2 game on CD stored as .iso also gets createdvd, and PPSSPP may want a 2048-byte hunk (-hs 2048). Batch 62 checked neither; confirm against PCSX2 and PPSSPP docs and a real conversion.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** PS2 and PSP discs are converted to CHD in the exact form their emulators read best.
  Kind: fix.
  Source: Batch 62 cold review 2026-12-21.

- ✅ [PASS-59-788] **Viewers can open editor-only ROM tool pages by address (bug, LOW).**
  PASS-59-777 hid the tabs and buttons, but /tools/archive-scanner, chd-converter, chd-verify, duplicate-finder and screenshot-dedup are @login_required only, so a viewer typing the address sees a page whose Scan answers 403. Decide: redirect with a message, or keep the page read-only.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** Someone who may only view games is not shown ROM tool pages they cannot use.
  Kind: fix.
  Source: Batch 62 cold review 2026-12-21.

- ✅ [PASS-59-789] **Media cleanup: 13 reported defects, two medium, need checking and fixing (bug, MEDIUM).**
  claude-config's review test (2026-12-21) on services/media_cleanup.py reported 13 defects, each confirmed by a blind checker on copies. Medium: D-01 values starting "images/" or "/" are checked only against IMAGE_PATH's parent, so "images/../x" could delete a file elsewhere under static/ (latent; no writer found); D-04 media_dir_is_healthy counts subfolders and leftovers like Thumbs.db as files, defeating the empty-folder guard. Low: D-02 symlinked value deletes its target; D-03 comma split of single-value fields; D-05 orphan sweep deletes -sm/-md of a shared original; D-06 freed-space counts failed deletes; D-07 one unreadable folder stops the scan; D-08 docstrings say mtime, code uses scan start; D-09 ms race on a new game; D-10 shown_screenshots hides images/... values; D-11 unreadable subfolder makes refs read missing; D-12 games read twice; D-13 isfinite TypeError on non-number override. Verify each (finding-checker or a test) before fixing; full list in the inbox message 3283.
  Shipped 2026-12-23 in Batch 72, pushed as 21f40225.
  **Layman:** The tool that deletes unused pictures gets safer: it cannot remove the wrong file or clear everything when a folder looks empty.
  Kind: fix.
  Source: claude-config review test 2026-12-21.

- ✅ [PASS-59-791] **Play time: RAWG fallback offers a different game as the match (bug, MEDIUM).**
  scraper/playtime_sources.py from_rawg/_pick take RAWG's best candidate whatever its title score. Live checks 2026-12-21: 'NBA Live 10' (PSP) → 'NBA 2K13' at 50%, 'Cabela's North American Adventures' → 'Zwei: The Arges Adventure' at 60%, 'Dragon Defender' → 'Double Dragon' at 43%. The bulk job queues them (below 95), so the review list fills with wrong games, and Other matches offers them as 'The lookup now finds another game'. Add a title-score floor for RAWG (and check IGDB's path), with a test.
  Shipped 2026-12-23 in Batch 72, pushed as 21f40225.
  **Layman:** When IGDB has no play time, RetroDB no longer suggests a different game's time from RAWG.
  Kind: fix.
  Source: Real-key ROM Tools checks 2026-12-21.

- ✅ [PASS-59-792] **Bulk AI Fill counts a game with no such value as failed (bug, LOW).**
  Live run 2026-12-21, Franchise on 3 Xbox One games: Halo MCC filled 'Halo'; Quantum Break and Ryse (no series) logged 'no valid fields parsed from response' and the status said failed: 2. Check what the AI answered; if it said there is none, count it as unchanged, not failed.
  Shipped 2026-12-23 in Batch 72, pushed as 21f40225.
  **Layman:** Bulk AI Fill stops calling a game 'failed' when it simply has no series or value to fill.
  Kind: fix.
  Source: Real-key ROM Tools checks 2026-12-21.

- ✅ [PASS-59-793] **Merging duplicates fails when the removed game is half of a two-version pair (bug, MEDIUM).**
  services/duplicate_entries.py merge: the kept game is in no version group
  and the removed game is in a group of exactly two. Deleting the removed
  row dissolves the group (016 trigger), then the group id is written to the
  kept row: FOREIGN KEY constraint failed, and nothing is merged. Fix: give
  the kept game the group before the delete. INV-9 of the PASS-59-106 spec
  also says only the link route links games; name this write there.
  Shipped 2026-12-22 (Batch 64). The kept game takes the group before
  the delete.
  **Layman:** Merging two copies of a game no longer fails when the copy being removed was linked to one other regional version.
  Kind: fix.
  Source: Batch 64 lane A 2026-12-22.

- ✅ [PASS-59-794] **Settings label clean-up shows a single word as fine that a scrape would drop or move (investigate, LOW).**
  services/normalization.py get_unique_values sends only values with / or |
  through split_labels; a single word skips the allowed values and
  _LABEL_MOVES. Decide whether that is wanted, then share the rule or keep it.
  Shipped 2026-12-23 in Batch 72, pushed as 21f40225.
  **Layman:** The genre and modes clean-up screen should agree with what a scrape would store.
  Kind: investigate.
  Source: Batch 64 lane A 2026-12-22.

- ✅ [PASS-59-795] **A typed release date with a space in it is saved as typed (bug, LOW).**
  services/game_metadata_service.py normalize_game_edit: strptime accepts
  "2024-12- 1" and the text is stored unchanged. Store the parsed date.
  Shipped 2026-12-23 in Batch 72, pushed as 21f40225.
  **Layman:** A date typed as "2024-12- 1" is tidied or refused instead of being saved with the space.
  Kind: fix.
  Source: Batch 64 lane A 2026-12-22.

- ✅ [PASS-59-796] **Merging a bonus disc with its own main game may hide the kept entry (investigate, MEDIUM).**
  From reading, not reproduced: services/duplicate_entries.py merge clears
  parent_game_id when the parent is the removed game but leaves
  is_bonus_disc = 1, so the lists hide the row and no parent shows it.
  Reproduce first; then clear the flag too, or refuse the merge.
  Shipped 2026-12-23 in Batch 72, pushed as 21f40225.
  **Layman:** If you merge a bonus disc with the game it belongs to and keep the disc, the game may vanish from the lists.
  Kind: investigate.
  Source: Batch 64 lane A 2026-12-22.

- ✅ [PASS-59-797] **A merge can link two games the user marked as not versions of each other (investigate, LOW).**
  From reading, not reproduced: when the kept game takes the removed game's
  version group, its own rejections against the other members are not checked.
  Shipped 2026-12-23 in Batch 72, pushed as 21f40225.
  **Layman:** Merging duplicates should respect an earlier "these are not versions" answer.
  Kind: investigate.
  Source: Batch 64 lane A 2026-12-22.

- ✅ [PASS-59-798] **Bulk image resize ignores a photo's rotation and drops a margin crop (bug, MEDIUM).**
  services/jobs/image_resize.py calls image_utils.resize_to_standard with
  its old behaviour kept by parameter. Unlike the single-image call it
  ignores EXIF orientation, does not save a margin crop on a picture already
  the right size, opens any format Pillow knows, and ignores defer_upscale.
  Reproduce the rotation first; then drop each parameter not wanted.
  Shipped 2026-12-22 (Batch 65). The bulk resize runs resize_to_standard,
  as adding one picture does, and counts a failure as failed.
  **Layman:** The bulk resize job should treat a picture the same way as adding it one at a time: a rotated photo stays upright.
  Kind: fix.
  Source: Batch 64 lane B 2026-12-22.

- ✅ [PASS-59-799] **Three 3D cases open as the wrong kind of box (bug, LOW).**
  static/js/box-viewer.js caseKind goes by name: Universal Cart Case is
  cardboard on the server but opens as a plastic keep case; PS1 Multiway
  and PS1 Maxibox have jewel paper but open as keep. Check photos of each
  real case first, then let the server state the kind, as CaseType.holds does.
  Shipped 2026-12-23 in Batch 72, pushed as 21f40225.
  **Layman:** The Universal Cart Case, PS1 Multiway case and PS1 Maxibox should open the way the real ones do.
  Kind: fix.
  Source: Batch 64 lane D 2026-12-22.

- ✅ [PASS-59-800] **A job notice that stays up covers buttons at the bottom of the screen (ux, LOW).**
  #unifiedToastContainer took the clicks meant for Open the box in the 3D
  zoom at 375px wide and for the Merge button on Duplicate Entries at
  1440x900. The notice stays until closed. Leave room under the content, or
  lift the notice clear of the controls.
  Shipped 2026-12-23 in Batch 72, pushed as 21f40225.
  **Layman:** The "Bulk scrape finished" notice can sit over buttons such as Open the box until you close it.
  Kind: ux.
  Source: Batch 64 click test 2026-12-22.

- ✅ [PASS-59-802] **The Dashboard storage figure breaks onto two lines (bug, LOW).**
  Seen in v3.35.4 at 1280x800: format_size puts a plain space before the
  unit, and .stat-card .stat-value (static/css/features/stat-boxes.css) is
  3rem wide text. Not yet reproduced on main. Check a longer value
  (1023.9 GB) and the phone width too, and other cards that show a size.
  Shipped 2026-12-23 in Batch 72, pushed as 21f40225.
  **Layman:** On the Dashboard, a size such as 7.9 GB can split, with GB on its own line; it should stay on one line.
  Kind: fix.
  Source: Website screenshots 2026-12-22.

- ✅ [PASS-59-803] **Steam import says "No Steam key yet" to someone who has a key but no saved Steam ID (bug, LOW).**
  - **Found**: by reading the code, not yet reproduced.
  - **Where**: `api_steam_fetch_library` in routes/platform_import.py.
    `_get_steam_credentials` returns nothing for a non-admin unless both
    the key and the ID are saved, so the ID typed on the page is not enough.
  - **Fix**: use the saved key with the typed ID. An admin with only a key
    of their own falls back to the install-wide pair today; decide that too.
  Shipped 2026-12-23 in Batch 72, pushed as 21f40225.
  **Layman:** Someone who saved a Steam key but not a Steam ID can type the ID on the import page and still be told they have no key.
  Kind: fix.
  Source: Batch 66 fix lanes 2026-12-22.

- ✅ [PASS-59-804] **The home Neo Geo and Visual Pinball are typed Arcade outside the museum (LOW).**
  - **Where**: `SYSTEM_TYPE_MAP` in services/game_utils.py gives Arcade for
    `neogeoaes`, `vpinball` and the bare folder `sega`. The museum excepts
    them in `_NOT_ARCADE_BOARDS` (PASS-59-574).
  - **Fix needs a decision first**: which type each should have. Correcting
    the map would let the museum drop its exception.
  User decision 2026-12-23: the home Neo Geo is Console, Visual Pinball
  is Computer. Built on branch b74-int with migration 059; waits for the
  push gate.
  Shipped 2026-12-23 (734cb173).
  **Layman:** The museum treats these two as not arcade, but the rest of RetroDB sets their system type to Arcade.
  Kind: investigate.
  Source: Batch 66 fix lanes 2026-12-22.

- ✅ [PASS-59-805] **A maker with a partner gets its own colour in the museum (bug, LOW).**
  - **Where**: `add_maker_tones` and the lifespan chart in
    services/museum_views.py use the whole `manufacturer` text; the family
    lines use `lead_maker`.
  - **Fix**: colour by `lead_maker` too.
  **Layman:** In the museum, NEC and NEC / Hudson Soft consoles can have different colours, though they are one maker line.
  Kind: fix.
  Source: Batch 67 fix lanes 2026-12-23.

- ✅ [PASS-59-806] **One error on the Controllers page is always in English (i18n, LOW).**
  - **Where**: "Error loading system controllers" in
    templates/controllers.html. The library list beside it has a
    translated message to copy.
  **Layman:** If the console list on the Controllers page cannot load, the message shows in English in every language.
  Kind: fix.
  Source: Batch 67 fix lanes 2026-12-23.

- ✅ [PASS-59-807] **An old default-controller address has no page using it (LOW).**
  - **Where**: `POST /api/systems/<id>/default-controller` in
    routes/controllers.py. Its last caller, a function nothing ran, went in
    PASS-59-581. Two tests still use it.
  - **Fix needs a decision first**: remove it, or keep it for outside scripts.
  User decision 2026-12-23: remove it. Built on branch b74-int; waits
  for the push gate.
  Shipped 2026-12-23 (449020c7).
  **Layman:** A server address that sets a single default controller is no longer used by any page; decide whether to remove it.
  Kind: investigate.
  Source: Batch 67 fix lanes 2026-12-23.

- ✅ [PASS-59-808] **Titles made from file names keep some country and version tags (bug, LOW).**
  - **Seen**: `strip_rom_tags` in services/game_utils.py returns
    "Game (Netherlands)", "Game (Sweden)", "Game (Canada)" and
    "Game (v1.0.1)"; `extract_filename_hints` reads v1.0.1 as a publisher.
  - **Check first**: the multi-disc scan may ignore (USA, Europe), so two
    releases could be grouped as one game.
  Shipped 2026-12-23 in Batch 72, pushed as 21f40225.
  **Layman:** A game file tagged (Netherlands), (Sweden), (Canada) or (v1.0.1) keeps that tag in its title, unlike (Europe) or (v1.1).
  Kind: fix.
  Source: Batch 70 fix lanes 2026-12-23.

- ✅ [PASS-59-809] **Red and purple text on its own tint is hard to read, mostly in the default theme (accessibility, MEDIUM).**
  - **Where**: accent text on a tint of itself falls below 4.5:1. The
    selectors by theme are in
    `.review-reports/2026-12-07/contrast-below-4.5.md` (local only).
  - **Fix**: give the default theme the lift the others have, through the
    `--*-text` names in `static/css/core/variables.css`, and move the
    remaining selectors onto those names. This changes how the default
    theme looks, slightly.
  Shipped 2026-12-23 in Batch 72, pushed as 21f40225.
  **Layman:** Some red and purple labels and buttons are too dim against their tinted background, most of all in the default theme.
  Kind: accessibility.
  Source: Batches 62-63 lanes and reviews 2026-12-23.

- ✅ [PASS-59-810] **The start-up folder list in app.py overlaps the installers' list (LOW).**
  - **Where**: `app.py` makes its own list of image folders at start-up;
    `installer_core.DIRECTORIES` lacks `controllers`, which that list has.
  - **Check first**: whether `app.py` still starts when a file sits where a
    folder belongs. The launchers now warn and go on in that case.
  - **Also**: `_labels()` in `services/standalone_settings.py` has no
    caller.
  Shipped 2026-12-23 in Batch 72, pushed as 21f40225.
  **Layman:** Two lists say which folders RetroDB needs, and they do not match.
  Kind: refactor.
  Source: Batches 62-63 lanes and reviews 2026-12-23.

- ✅ [PASS-59-811] **The Afrikaans changelog calls cheats two different things (LOW).**
  - **Where**: `data/changelog.af.yaml` has "kuskopie" and "kusargief" for
    cheat copy and cheat archive; the catalog says "kulkodes".
  Shipped 2026-12-23 in Batch 72, pushed as 21f40225.
  **Layman:** The Afrikaans release notes use odd words for cheats where the app says kulkodes.
  Kind: doc-fix.
  Source: Batches 62-63 lanes and reviews 2026-12-23.

- ✅ [PASS-59-812] **Editing a game: a date the form cannot read clears the field without a word (bug, MEDIUM).**
  services/game_metadata_service.py normalize_game_edit: a date such as
  `2024-1-5` that matches no format is stored as empty. Accept it, or refuse
  the save with a message; never drop the old date.
  Shipped 2026-12-23 in Batch 72, pushed as 21f40225.
  **Layman:** Typing a release date in a form RetroDB cannot read should give a message, not wipe the date.
  Kind: fix.
  Source: Batch 72 lanes and click test 2026-12-23.

- ✅ [PASS-59-813] **A duplicate merge can carry over the wrong bonus-disc link and forget "not versions" answers (bug, LOW).**
  From reading, not reproduced. services/duplicate_entries.py: a removed
  bonus disc's parent can be copied onto a kept game that is not a bonus
  disc, and the removed game's "not versions" answers are discarded instead
  of moving to the kept game.
  Shipped 2026-12-23 in Batch 72, pushed as 21f40225.
  **Layman:** After merging duplicates, the kept game should not gain a wrong bonus-disc link, and earlier answers should be kept.
  Kind: fix.
  Source: Batch 72 lanes and click test 2026-12-23.

- ✅ [PASS-59-814] **Bulk AI Fill still counts two harmless answers as failed (bug, LOW).**
  Left from PASS-59-792: an answer whose only value is "other platforms"
  naming the game's own console, and one whose only value is an official
  title the user already rejected, both count as failed.
  Shipped 2026-12-23 in Batch 72, pushed as 21f40225.
  **Layman:** Bulk AI Fill should not say failed when its only answer was one RetroDB rightly ignored.
  Kind: fix.
  Source: Batch 72 lanes and click test 2026-12-23.

- ✅ [PASS-59-815] **ROM Reports flags (Netherlands), (Sweden), (Canada) and (UK) as missing a region (bug, LOW).**
  `REGION_TAG_RE` in routes/reports.py keeps its own shorter list; use the
  shared region list, and amend docs/ROM_NAMING_STANDARD.md, which
  mentions the limit.
  Shipped 2026-12-23 in Batch 72, pushed as 21f40225.
  **Layman:** ROM Reports should accept every country tag RetroDB knows.
  Kind: fix.
  Source: Batch 72 lanes and click test 2026-12-23.

- ✅ [PASS-59-816] **Steam: achievement sync cannot use an ID typed on the import page (bug, LOW).**
  Left from PASS-59-803: sync needs a saved Steam ID, so someone who only
  typed it for the import is told they have no key. Also check a new key
  typed with no ID: it can pair with the saved ID, for an admin the
  install-wide one.
  Shipped 2026-12-23 in Batch 72, pushed as 21f40225.
  **Layman:** After importing with a typed Steam ID, achievement sync should work or say that the ID needs saving.
  Kind: fix.
  Source: Batch 72 lanes and click test 2026-12-23.

- ✅ [PASS-59-817] **Other pop-up windows can sit under a job notice (ux, LOW).**
  Left from PASS-59-800, which moved the page and the cover zoom clear of
  `#unifiedToastContainer`. Other modals do not use `--toast-room`.
  Shipped 2026-12-23 in Batch 72, pushed as 21f40225.
  **Layman:** A job notice should not cover the buttons of any pop-up window.
  Kind: ux.
  Source: Batch 72 lanes and click test 2026-12-23.

- ✅ [PASS-59-818] **The PS1 Multiway case is drawn in pale grey; the real one is black (fix, LOW).**
  services/box3d/cases.py gives it `plastic` (0xC8, 0xCC, 0xD0). psxpaldb's
  photos of the two-disc case show black trays and a black ridged hinge
  strip under a clear lid. Boxes already built keep their colours until
  rebuilt.
  Shipped 2026-12-23 in Batch 72, pushed as 21f40225.
  **Layman:** The multi-disc PlayStation case should be black, like the real one.
  Kind: fix.
  Source: Batch 72 lanes and click test 2026-12-23.

- ✅ [PASS-59-819] **Media cleanup: a link to a file in the same folder, and a warning that says missing for unreadable (bug, LOW).**
  Left from PASS-59-789, from reading. If a media file is a symlink to
  another file in the same folder that no game names, the orphan sweep can
  delete that target. The missing-references warning may say missing or
  empty for a folder that cannot be read.
  Shipped 2026-12-23 in Batch 72, pushed as 21f40225.
  **Layman:** Media cleanup should keep a picture that is used through a link, and say when a folder cannot be read.
  Kind: fix.
  Source: Batch 72 lanes and click test 2026-12-23.

- ✅ [PASS-59-820] **On a phone, Scrape Selected (0) and a job notice's count break into pieces (bug, LOW).**
  A flex row treats each bracket and number as its own item:
  templates/_macros/library_controls.html and `.toast-progress-text` in
  static/js/toast-controller.js. Wrap each count in one span.
  Shipped 2026-12-23 in Batch 72, pushed as 21f40225.
  **Layman:** The numbers on the select buttons and job notices stay together, as in (30%).
  Kind: fix.
  Source: Batch 72 click test 2026-12-23.

- ✅ [PASS-59-821] **A very tall pop-up can run off the screen, and a merge into a bonus disc can lose its version group (investigate, LOW).**
  Both from Batch 72 lanes, not reproduced in the app. Pop-ups: with stand-in
  pages, a very tall custom, bulk scrape or scrape dialog runs past the
  screen and scrolls only while a job notice shows. Merge: a kept bonus
  disc that becomes a main game does not take over the removed game's
  version group (services/duplicate_entries.py).
  Shipped 2026-12-23 in Batch 72, pushed as 21f40225.
  **Layman:** Two small oddities to check: very tall pop-ups, and one rare kind of merge.
  Kind: ux.
  Source: Batch 72 lanes 2026-12-23.

- ✅ [PASS-59-822] **Duplicate Finder can delete the last copy of a game, and a big archive stops unpacking after five minutes (bug, MEDIUM).**
  Found by the PASS-59-785 checks. api_duplicate_finder_delete in
  routes/tools.py did not check that the copy being kept still exists.
  _run_extract in scraper/rom_tools.py timed the whole run, not a stall.
  Shipped 2026-12-23 in Batch 72, pushed as 21f40225.
  **Layman:** Duplicate Finder checks that the copy you keep is still there before deleting the other.
  Kind: fix.
  Source: ROM Tools slow checks 2026-12-23.

- ✅ [PASS-59-823] **After "scan results have expired", Duplicate Finder and Screenshot Dedup keep showing the old results; the archive page shows old rows with no message (bug, LOW).**
  Found by the PASS-59-785 checks. The refusal comes from routes/tools.py;
  the pages do not clear their list when they get it.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** The page clears an out-of-date list and asks for a new scan.
  Kind: fix.
  Source: ROM Tools slow checks 2026-12-23.

- ✅ [PASS-59-824] **The media cleanup help text in Settings says only "missing or empty" folders are protected (LOW).**
  templates/_settings_tabs/system.html. Since PASS-59-795 to 797 a folder
  that cannot be read is protected too. Needs all locales.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** The help text names every case that is protected.
  Kind: doc.
  Source: Batch 72 review 2026-12-23.

- ✅ [PASS-59-825] **Errors from unpacking an archive are English in every language (bug, LOW).**
  The messages built in _run_extract in scraper/rom_tools.py are not wrapped
  for translation.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** Unpacking errors appear in your language.
  Kind: fix.
  Source: Batch 72 review 2026-12-23.

- ✅ [PASS-59-826] **Multi-Disc Organizer moves a loose .cue and can leave its tracks behind (bug, MEDIUM).**
  Found by the Batch 73 ROM tools lane, by reading routes/reports.py. A track
  whose file name has no disc number is not grouped, so the sheet moves
  without it.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** Organizing a multi-disc game moves every file of each disc together.
  Kind: fix.
  Source: Batch 73 fix lanes 2026-12-23.

- ✅ [PASS-59-827] **A multi-disc game with a playlist may not start in an emulator that cannot read playlists (bug, MEDIUM).**
  PCSX2, RPCS3, Cemu and the neocd core list no .m3u support, yet the
  Multi-Disc Organizer writes one for their systems. Launch should hand over
  the first disc of the playlist instead. Found by the Batch 73 cold review.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** A multi-disc game starts from its first disc when the emulator cannot read a playlist.
  Kind: fix.
  Source: Batch 73 review 2026-12-23.

- ✅ [PASS-59-874] **The push check froze for good on the three-games-at-once tests (test, HIGH).**
  2026-12-26: the gate hung for 40 minutes in test_pass55_4_overlap. The
  shared test helper gave three scraper threads one SQLite connection.
  The app opens one per thread, so bulk scrapes were not affected. Three
  threads on one connection crash Python within seconds; with one each,
  16,199 rounds ran clean. pytest now prints every thread and stops when
  one test runs ten minutes.
  **Layman:** A test could freeze and hold up every push; it no longer can, and a stuck test now says where.
  Kind: fix.
  Source: gate run 2026-12-26.

- 📋 [PASS-59-876] **Museum: show how each console evolved, version by version, with what changed outside and inside.**
  User, 2026-12-29: plan a way to show the evolution of consoles and, where
  possible, say what changed in the design of the case and in the hardware.
  PASS-59-355 builds the 3D models; this item is the facts and the page, and
  works with a photo, or with neither, until a model exists.
  First step: the plan and mockups, shown to the user before any code.
  Every stated change needs a named source; one with none is left out.
  Plan, 2026-12-29 (waiting on the user's choice of layout):
  1. Mockups in .hearth/mockups/console-evolution (local): A a row of
     versions with the changes since the one before, B compare any two, C a
     story to scroll. Recommended: A, with B behind its Compare button.
  2. Facts: one file of versions per console, each with year, model number,
     size, weight, power, and its outside and inside changes. Every change
     names its source; what no source states is left out.
  3. Build the page with the PlayStation 2 first, then add consoles a few at
     a time, best known first. A console with one version shows no row.
  4. Photos from Wikimedia Commons, circuit boards too, credited as now.
  5. 3D models join their version as PASS-59-355 builds them.
  Tried on the PlayStation 2: Sony's press releases and manuals gave most
  sizes, weights and power figures; Wikipedia gave the chip changes.
  Shipped so far, 2026-12-30 (fd9c3cde): layout A with B behind Compare (user,
  2026-12-29). PlayStation, PlayStation 2, Game Boy, Nintendo DS, NES and
  Mega Drive (Genesis) are in, with a source for every change. The page walk at
  1440 and 375 px found no problems. The other consoles follow after 4.0.0;
  their facts go in data/museum_versions.json, and need no new code.
  **Layman:** Each console's page shows every version that was sold, side by side, and says what changed in its case and in the hardware inside.
  Kind: feature.
  Source: user-request-2026-12-29.

## 4.0.x — Fixes and new features for the web version

After 4.0.0 the web version still gets bug fixes and, now and then, a good new feature (user, 2026-11-21), always as 4.0.x: the 4.0 updater treats 4.1.0 and up as the desktop app. Most work after 4.0.0 goes to the desktop app.

- ✅ [PASS-59-327] **Similar games on the game page can fail with "escapeHtml is not defined" (FIX, S).**
  - **Seen**: headless Chrome on :5001, /game/4479, console error
    "Similar games failed to load: ReferenceError: escapeHtml is not
    defined" from loadSimilarGames in templates/game_detail.html.
  - **Cause (likely)**: the async IIFE runs at parse time; its fetch can
    resolve before the deferred core.bundle.js defines escapeHtml. The
    load-order contract (.claude/rules/js-template-contracts.md) says to
    wait for DOMContentLoaded.
  - **Fix**: start it on DOMContentLoaded; check the page's other
    parse-time scripts for the same race.
  Shipped 2026-11-21: loadSimilarGames starts on DOMContentLoaded. No
  other parse-time script on game_detail.html. Headless Chrome on :5001
  at 1920/1440/1280/375: 8 similar links, no console errors.
  **Layman:** On a fast server the Similar Games row on a game page can fail to show.
  Kind: fix.
  Source: PASS-59-326 browser walk, 2026-11-21.

- ✅ [PASS-59-330] **Style leftovers from PASS-59-282 that need a design choice (ux, S).**
  - **Why not fixed now**: each is real or likely, but the fix changes how
    a page looks, so it needs a choice and a screen check.
  - **Contrast** (measure first, as PASS-59-281 did): white text on a
    user-picked tag colour (`tags.html` `.tag-pill`); white on
    `--neon-red` (`achievement_game.html` `.trophy-type-label.hardcore`);
    `opacity: 0.4` line numbers (`logs.html` `.log-line-number`).
  - **Drifted copies**: `.section-title` in `typography.css`, `pages.css`
    and `game_detail.html` differ on purpose or by accident; `settings.html`
    page `.form-group` / `.form-label` differ from `forms.css`; two
    `.screenshot-thumb` rules in `game_detail.html` (row and grid) should
    be scoped to their containers.
  - **Cue by opacity only**: `screenshot_dedup.html` `.dup-thumb.delete`
    shows "will be deleted" by fading alone.
  - **Check**: desktop and 375px after each.
  User decision 2026-11-25: I choose each look (readable, matching the
  rest of RetroDB), then show before-and-after pictures for the user to
  approve. No need to ask per fix.
  **Done** (2026-11-25, approved by the user from before/after
  pictures at desktop and 375px): tag pills pick dark or white text by
  contrast; Hardcore label dark on red; log line numbers unfaded.
  `.section-title` is one rule in typography.css (pages.css copy gone;
  game page keeps a smaller size for its Edit dialog). Settings uses the
  shared `.form-group` / `.form-label`. The game page's unused
  `.screenshots-grid` block, which overrode the row thumbs, is gone; the
  thumbs look unchanged. Screenshot Dedup marks a delete with a red
  border and a Delete badge.
  **Layman:** Small look-and-feel clean-ups where someone must first choose how it should look.
  Kind: ux.
  Source: PASS-59-282 Low list, checked 2026-11-23.

- ✅ [PASS-59-332] **Real play moves a game from Not Started to In Progress, and Play-button sessions keep their play time.**
  Today only Steam play time is saved (platform_play_time); a Play-button
  session is not. Save each session's length per user.
  Rule: a session of at least 10 minutes AND (a save file changed OR a
  RetroAchievement was earned) moves Not Started to In Progress. A long
  session with neither asks once, with one click. Never touches Played,
  Completed or a status the user set by hand. Per user.
  Built 2026-11-25 to docs/specs/PASS-59-332-play-sessions.md: a status
  for each person (user_game_status, migration 048; old statuses to the
  first admin), Play sessions recorded by the launcher's stderr thread,
  save check for the built-in player only, the one-click question on the
  game page.
  **Layman:** After you really play a game from RetroDB, it marks the game In Progress for you and remembers how long you played.
  Kind: feature.
  Source: user-request-2026-11-23.

- ✅ [PASS-59-333] **A letter jump to games not yet loaded leaves the first match at the bottom of the screen.**
  Seen 2026-11-23 at 375x812: on Library, pressing C, M or S reloads
  the list from that letter but leaves the page at the top, so the first
  match starts at the bottom edge, behind the phone's bottom bar. The
  reload branch of the letter handler in `static/js/all-games-controller.js`
  never scrolls; the branch for games already loaded does. Fix: after the
  reload, scroll as that branch does.
  Shipped 2026-11-25: the reload branch scrolls to the first card after
  fetchGames resolves, through a shared scrollToJumpTarget. Headless
  Chrome 375x812, letters S and M: first match top 736 px before, 110 px
  after.
  **Layman:** Pressing a letter in the Library's A-Z bar should bring that letter's first game into view, even on a phone.
  Kind: fix.
  Source: PASS-59-167-walk-2026-11-23.

- ✅ [PASS-59-334] **Drop-down arrows follow the theme colour instead of fixed cyan.**
  - **Why**: the select arrows are SVG `data:` URLs with `fill='%234cc9f0'`
    (`forms.css`, and page styles in `all_games.html`, `game_detail.html`,
    `psn_trophies.html`, `settings.html`, `systems.html`). A CSS variable
    cannot reach inside a `data:` URL, so PASS-59-255 left them cyan.
  - **Fix idea**: draw the arrow with a `mask-image` on a pseudo-element
    whose `background` is `var(--primary-cyan)`, or with two
    `linear-gradient` triangles. Then drop the arrows from the exception in
    `docs/specs/themes.md`.
  Shipped 2026-11-25: --select-arrow in core/variables.css (two
  linear-gradient triangles of var(--primary-cyan)) replaces all eight
  SVG data: arrows; themes.md exception removed;
  test_pass59_255_theme_colours now refuses %234cc9f0. Checked in
  headless Chrome on cyberpunk, amber and matrix.
  **Layman:** The little arrow on each drop-down list turns the theme's colour, like the rest of the page.
  Kind: ux.
  Source: PASS-59-255 leftover 2026-11-24.

- ✅ [PASS-59-336] **At 375px the game page and the achievement game page scroll sideways (fix, S).**
  - **Seen**: headless Chrome at 375px, `/game/9` and `/achievements/9`
    report `scrollWidth` 388, before and after PASS-59-330, so it is
    older. Other pages checked stay at 375.
  - **Next**: find the element wider than the screen, fix, recheck at
    375px.
  - **Cause**: the title "Dragonstomper" (game 9) is one word in 2rem
    display type with no break point; `.game-page-title` reached 388px.
  - **Fix**: `.game-page-title` in `static/css/pages/pages.css` now uses
    `clamp(1.5rem, 7vw, 2rem)` and `overflow-wrap: anywhere`. It covers
    every page with that title (game, RA, Steam, Xbox, PSN, local).
  - **Checked** 2026-11-25, headless Chrome on a :5001 scratch copy:
    `/game/9` and `/achievements/9` went from 388 to 375 at 375px;
    `/game/3716`, `/achievements/3716` and `/game/2` stay at 375. At
    1280px the title is still 32px.
  **Layman:** On a phone, two pages are slightly wider than the screen and can slide sideways.
  Kind: fix.
  Source: PASS-59-330 screen check 2026-11-25.

- ✅ [PASS-59-337] **A scrape finds a game whichever way a source spells its accents (Ghost of Yōtei / Ghost of Yotei).**
  MobyGames files "Ghost of Yōtei" and found nothing for "Ghost of
  Yotei"; its longest-word retry ("Ghost") filled the reply with other
  games. Every source's search now asks again without accents when it
  finds nothing (title_normalizer.retry_without_accents), and MobyGames
  asks again with its vowels as '%' before the longest-word retry.
  docs/specs/scrapers.md "Search-time spelling" records both.
  **Layman:** Scraping finds games with accented names on every source, whether the name is typed with the accents or without.
  Kind: fix.
  Source: user-request-2026-11-25.

- 📋 [PASS-59-348] **Export covers to RetroArch, named after each ROM file (feature, M).**
  User, 2026-11-30 (chosen over a script on the RetroArch side; ROMs
  are not renamed to libretro's names). RetroArch matches a cover by
  the playlist label, then the ROM file name, then the title without
  bracketed tags (gfx/gfx_thumbnail.c), so it needs no change.
  Target: <thumbnails_directory>/<playlist name without .lpl>/
  Named_Boxarts/<ROM file name without extension>.png. The user's
  thumbnails_directory: /mnt/Emulators/Multi-System/RetroArch/
  RetroArch-Linux-x86_64.AppImage.home/.config/retroarch/thumbnails;
  playlist names are the .lpl files in ../playlists. In the name each
  of & * / : ` " < > ? \ | becomes _. Formats allowed: png jpg jpeg bmp
  tga webp (PNG safest). Siblings: Named_Snaps, Named_Titles,
  Named_Logos. Fill missing only, never overwrite; report counts per
  system; an archive ROM uses the archive's name. RetroArch questions:
  the retroarch project.
  **Layman:** RetroDB copies the covers RetroArch is missing into RetroArch's own folders, so its menus show them without renaming any ROM.
  Kind: feature.
  Source: user-request-2026-11-30 via retroarch session.

- 📋 [PASS-59-349] **3D box: with no manual scan, the downloaded manual's own pages make the booklet (enhancement, M).**
  User, 2026-11-30. Today static/js/box-viewer.js draws the booklet
  only from a box_scans 'manual' scan (firstOf(scans, 'manual')); with
  none, there is no booklet (a PS2 case shows its memory-card holder).
  Idea: where the game's `manual` media file exists, use its first page
  as the booklet's front (and its last page as the back, if wanted).
  Open: the manual's file formats (PDF and others) and how a page
  becomes a picture on the server; whether it is made once and stored
  like the box faces; that a scan still wins when one arrives.
  **Layman:** When a scrape found the game's manual but no photo of its cover, the 3D box shows the manual's first page as the booklet in the case.
  Kind: enhancement.
  Source: user-request-2026-11-30.

- 📋 [PASS-59-357] **MAME artwork for MAME Curator, looked up by MAME short name.**
  MAME Curator (slug mame-curator) asked on 2026-12-05 for a supported,
  read-only way to fetch art by short name (zip basename, e.g. sf2):
  first choice GET /api/art/mame/<short>?kind=boxart|screenshot|
  fanart|video (file or 404, no login); second, a documented read-only
  view in roms.db (short_name, kind, path). Also wants the terms the art
  may be shown under. User decided (2026-12-05): plan it after the MAME
  scraping finishes; reply to mame-curator with the plan then.
  **Layman:** The MAME Curator app can show the box art and screenshots RetroDB already has for each arcade game.
  Kind: feature.
  Source: peer-request-mame-curator-2026-12-05.

- ✅ [PASS-59-358] **HowLongToBeat: a same-named game on another platform no longer wins; ask when none fits (fix, M).**
  Altered Beast (PS2, 2005, game 3516) got the 1988 arcade game (58 min), shown as "Platform not found 1988 100% match". HLTB lists the PS2 game as "Project Altered Beast" with "Altered Beast" in `game_alias`, which the lookup never read, so the unfiltered search's exact name won.
  Fix: score against `game_alias` too; prefer the game's own platform, then the nearest year; when two or more same-named results exist and none is on the platform, return them as choices and let the user pick (game page, edit modal, local trophy page).
  Shipped 2026-12-05 into the open 4.0.0 entry. Game 3516 now gets
  Project Altered Beast (PS2, 2005, 9.1 h) on a live lookup. The picker
  shows on the game page, the edit form, the
  RetroAchievements/Steam/Xbox/PSN pages (all through HLTBManager) and
  the local trophy page, which also stopped showing every match as 100%
  and now keeps hltb_id and players on save. Limits: the bulk job still
  queues such games as wrong_platform with one candidate; the review
  page shows no list. Walked headless (game page 1400 px and 375 px,
  edit form, local trophy page) with faked replies; the achievement
  pages share the edit form's code and were not opened.
  **Layman:** Looking up play time finds the version of the game for your console, and asks you when it cannot tell.
  Kind: fix.
  Source: user-report-2026-12-05.

- ✅ [PASS-59-359] **HLTB review page: list the same-named games for a queued match (enhancement, S).**
  Follow-up to PASS-59-358: /hltb/review showed one candidate for a
  game queued as wrong_platform. Other matches looks the game up again
  (preview) and lists the same-named games, or the queued match beside
  a different one the lookup now finds; a pick is saved as approved
  (pending approve takes an optional choice). Shipped 2026-12-06 into the
  open 4.0.0 entry. Walked headless on :5001 (scratch DB, faked HLTB
  replies): error, newer-match and same-name lists, a pick saved PS2
  Project Altered Beast; 375 px fits after the buttons wrap.
  **Layman:** On the How Long to Beat review page, an Other matches button now shows the games that share the name, so you can pick the right one.
  Kind: enhancement.
  Source: follow-up-of-PASS-59-358-2026-12-06.

- 📋 [PASS-59-677] **User-made themes: build, export and import theme files safely (feature, L).**
  - **Decisions** (user, 2026-12-08): build after v4.0.0 ships; a theme
    file holds data only, never CSS or JS; the animated background is
    chosen from the built-in effects, never user code.
  - **Shape**: a small text file with name, author, the colour tokens
    every theme must set (docs/specs/themes.md §3), one built-in
    canvas effect, optional background picture.
  - **Import checks**: known keys only (rest ignored); each value a
    valid colour; capped, escaped name and author; size limits; normal
    image types only; contrast check reusing scripts/audit_contrast.py
    logic, warning or refusing unreadable text.
  - **Editor**: Settings theme editor with live preview, Export and
    Import; a short help page on the file and what the checks refuse.
  - **Desktop**: use the same file format as the 5.0.0 app's simple
    skins (PASS-59-270), so themes carry over.
  **Layman:** Make your own colour theme in Settings, save it as a file, and share it with others who can import it.
  Kind: feature.
  Source: user-request-2026-12-08.

- ✅ [PASS-59-680] **Game page: move its inline CSS and JS into cached files (perf, M).**
  game_detail.html carries large inline style and script blocks, re-sent on every game page view. Move them into static/css and static/js files the bundlers build, so the browser caches them. Check: desktop and 375px walk, no console errors.
  Done 2026-12-26 (69bc735b, b9041136): the template fell from 185 KB to
  65 KB.
  **Layman:** Game pages would load a little faster, because the browser could keep their styles and scripts between visits.
  Kind: perf.
  Source: PF09a#5, 2026-12-07 review (PASS-59-429); user chose after 4.0.0, 2026-12-08.

- 📋 [PASS-59-685] **Parental controls for child accounts.**
  Idea from the user, 2026-12-08. A child account sees and plays only
  what its parent allows. Candidate controls (the 2026-04-25
  multi-emulator launch spec listed them as future work, F9):
  age-rating limit per account (ESRB / PEGI etc. already stored),
  hide-from-children flag per game, allow-list mode, daily play-time
  cap and allowed hours (play_sessions already records time),
  and a parent PIN to change them. Needs a spec (role and data-flow
  change). The user chose 4.0.x, after 4.0.0 (2026-12-08).
  Planned 2026-12-26 (user). Nothing blocks it: ratings are stored,
  play_sessions records time, and game pages and lists share one query
  builder. It stays in 4.0.x, after 4.0.0. First step: the spec.
  From the 2026-12-26 survey: a switch to hide games with no rating, the
  limit applied to search, statistics and random pick too (RomM), and a
  kiosk mode with a code to leave it (ES-DE).
  **Layman:** Parents can limit what a child's account sees and plays: by age rating, hidden games, and play-time limits.
  Kind: feature.
  Source: user-request-2026-12-08.

- 📋 [PASS-59-686] **Steam achievement pages show the global unlock percentage.**
  Help promised this but the app never stored it (VD-L9, PASS-59-674).
  The user chose (2026-12-08) to drop the promise from Help for 4.0.0
  and build it later. Steam's public
  GetGlobalAchievementPercentagesForApp needs no key; store the rate
  per achievement at sync and show it on the Steam game page, then
  restore the Help line.
  **Layman:** Each Steam achievement shows what share of all Steam players earned it.
  Kind: feature.
  Source: user-decision-2026-12-08.

- ✅ [PASS-59-687] **Counted messages use each language's plural forms (i18n, LOW).**
  The JS t() helper has no plural support, so count messages use
  '{count} game(s)' or a hand-made singular (Batch 10's Duplicate
  Entries line). Polish, Russian, Ukrainian and Hebrew need more than
  two forms. Add an ngettext-style helper on both sides (Flask-Babel
  ngettext, a JS tn()) and move counted messages to it.
  Done 2026-12-26 (edeea17a): tn() in the browser, ngettext on the
  server; spec i18n.md section 6.
  **Layman:** Messages like '3 games' read correctly in languages with several plural forms.
  Kind: fix.
  Source: noticed-2026-12-08-batch-10.

- ✅ [PASS-59-688] **Help's install lines name the zip program (docs, LOW).**
  ROM Tools now checks for zip (Batch 10, PASS-59-674), but
  templates/help.html's install lines and its tools table still list
  only unzip, 7z, unrar and chdman. Add zip there and in the locale
  manuals.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** The help says to install zip, which removing files from a .zip needs.
  Kind: fix.
  Source: noticed-2026-12-08-batch-10.

- ✅ [PASS-59-689] **Time each scrape step before reordering the backup sources (investigate, MEDIUM).**
  Use the apply_progress timers to split a single-game and a bulk scrape into primary fetch, media download, AI and fallback stages. Ledger: .review-reports/2026-12-07/close-findings-review-code-bugs-perf.json PF02#1.
  Measured 2026-12-26 on 1,742 logged bulk scrapes (four days, about 30
  s a game): search 10%, main source and its pictures 20%, backup
  sources 32%, AI 36%. Decision: leave the order of the sources alone.
  Starting the backups early saves at most 6 s and can change a match;
  overlapping whole games (PASS-55-4) saves more and changes none. The
  timing line of PASS-59-129 had never reached the log; it does now.
  **Layman:** Backup sources wait for the main source to finish before they start. Time each step of a scrape first, then decide with real numbers whether starting them earlier is worth the risk of different matches.
  Kind: investigate.
  Source: Batch 11, finding PF02#1 (user chose measure first, 2026-12-08).

- ✅ [PASS-59-698] **The other picture downloaders make one request per file (performance, LOW).**
  base_scraper.download_image, services/image_utils (validate then GET),
  services/jobs/base and routes/museum still walk redirects with HEAD
  and then GET. Move them to ssrf.pinned_get.
  Done 2026-12-26 (bc5daa20).
  **Layman:** Some picture downloads still ask the site twice per picture.
  Kind: perf.
  Source: Batch 12 fixes, 2026-12-09.

- ✅ [PASS-59-699] **TheGamesDB, IGDB, RAWG and Steam download their pictures a few at a time (performance, LOW).**
  Only the ScreenScraper merger downloads its non-screenshot media in
  parallel (Batch 12, PF03b#2). The other mergers still fetch box art,
  fanart and logos one after another.
  Done 2026-12-26 (c2d69d25): at most three at once per source.
  **Layman:** Applying a scrape from the other sources still waits for each picture in turn.
  Kind: perf.
  Source: Batch 12 fixes, 2026-12-09.

- ✅ [PASS-59-700] **The wishlist first search asks only the three sources it can use (performance, LOW).**
  wishlist_scraper._scrape_wishlist_item: the first search_games asks
  every enabled source, then keeps tgdb, igdb and rawg. Pass
  sources=list(_SUPPORTED_SCRAPERS).
  Done 2026-12-26 (3e4375d2).
  **Layman:** Adding a wish still asks sources whose answers are thrown away.
  Kind: perf.
  Source: Batch 12 fixes, 2026-12-09.

- ✅ [PASS-59-701] **Decide whether linking a rejected pair of versions by hand clears the rejection (investigate, LOW).**
  version_groups: suggestions now respect rejections across whole
  groups (A16#8), but the link route does not check rejections. Decide
  whether a hand link is allowed and clears the rejection, or warns.
  Closed 2026-12-23: answered by PASS-59-813; linking versions by hand
  clears the rejection.
  **Layman:** You can still link two versions you earlier said were not the same game; decide what that should do.
  Kind: investigate.
  Source: Batch 12 fixes, 2026-12-09.

- ✅ [PASS-59-702] **The AI version summary contract gets a spec home (doc, LOW).**
  Blanking MobyGames-credited fields before the prompt and keying the
  summary by the members sent (Batch 12, A16#4, A16#7) are stated in no
  spec; PASS-59-106 lists the AI summary as out of scope (PASS-59-107).
  Shipped 2026-12-26: `docs/specs/PASS-59-106-regional-versions.md`
  §4.7.
  **Layman:** The rules for the AI summary of regional versions are written down nowhere yet.
  Kind: doc.
  Source: Batch 12 fixes, 2026-12-09.

- 🚫 [PASS-59-703] **A refused screenshot address is looked at again after a game's console changes (investigate, LOW).**
  screenshot_sources keeps 'refused' verdicts judged against the game's
  system (screenshot_impossible_for_game). If the system is corrected
  later, the address stays skipped. Check whether a system can change
  with the same game id, and if so drop refused verdicts then.
  Closed 2026-12-23: cannot happen; nothing changes a game's console
  while it keeps its id.
  **Layman:** A screenshot refused for the wrong console may never be tried again after the console is corrected.
  Kind: investigate.
  Source: Batch 12 fixes, 2026-12-09.

- ✅ [PASS-59-718] **Store the figures pages work out again on every visit, with indexes, so pages load fast at any library size.**
  The user's proposal (2026-12-10), after Batch 22 stored games.last_scraped
  (migration 057, kept by triggers) and the dashboard query fell from about
  110 ms to under 0.1 ms on a 12,000-game library. Plan it as a whole: list
  every page and job that derives a value from JSON or whole-table scans on
  each request (scrape_history parsing, counts, totals, per-user figures),
  decide per value whether to store it (a column kept by triggers or by its
  one writer) or cache it, add the indexes the queries need, then re-index
  and measure page times before and after. Needs a plan through write-spec
  --plan before building; the desktop port reads the same database
  (native-port plan), so the schema serves both.
  Measured 2026-12-26 on a copy of the real library (11,954 games) and on the
  same copy grown to 59,770. Everyday pages (dashboard, Library, a console, a
  game, trophies, analytics) answer in 15 to 84 ms at the first size and in at
  most about 200 ms at the second; their database share is 2 to 59 ms. Stored
  figures would save time nobody can see and add triggers to keep right.
  The slow ones are tools, and their time is Python, not SQL: Fix Box Regions
  (631 ms, about halved the same day), version suggestions (557 ms) and the
  maintenance previews (190 to 300 ms). Recommendation: drop the
  stored-figures plan. Waiting for the user's decision.
  User, 2026-12-26: defers to the recommendation. The recommendation to
  drop rested on 59,770 games; the same day the user set the size to plan
  for at 100,000 to 200,000. So: measure the everyday pages at 200,000
  first, fix what is slow there, and drop the rest.
  Measured 2026-12-26 at 203,218 games (this library copied 17 times, test
  client, median of 3): Library 0.79 s, a Library search 0.70 s, Dashboard
  0.66 s, game ids 0.52 s, a console 0.31 s, trophies 0.22 s, a game 0.03 s.
  First visits: Analytics 7.7 s, Library 4.1 s, a console 1.4 s. Tools:
  version suggestions 19 s, bonus-disc detection 8 s, name mismatches 6 s,
  release-date and label previews 5 s, Fix Box Regions 4 s and 20 MB of
  page. So the plan stands, aimed at these: the Library's count and
  version-group query first (0.63 of its 0.65 s is SQL), then the
  Dashboard's play-time sum, then the tools.
  Part 1 built 2026-12-26 (migration 061, three covering indexes; page
  ids picked first; one count query). At 203,218 games: Library 0.88 to
  0.12 s, a Library page of cards 0.71 to 0.04 s, a search 0.72 to 0.10
  s, Dashboard 0.72 to 0.11 s, first Analytics 11.5 to 1.6 s. Cost: the
  database is 14% larger and a scraped game takes about 0.15 ms more to
  save. Part 2 is the tools.
  Part 2 built 2026-12-26, the tools: version suggestions 11 to 5 s,
  bonus-disc detection 5.4 to 2.8 s, release-date preview 4.9 to 1.5 s,
  stored play times 8.3 to 6 s, at 203,218 games. Answers compared
  equal. Nothing is stored that has to be kept right: indexes and less
  repeated work were enough. Left over: PASS-59-850.
  **Layman:** Pages that add up or search the whole library each time they open get their answers kept in the database instead, so they stay fast as the library grows.
  Kind: perf.
  Source: user-request-2026-12-10.

- ✅ [PASS-59-719] **Library pictures are fetched again on every page load: decide how long a browser may keep them.**
  serve_static_image (app.py) sends no Cache-Control and
  SEND_FILE_MAX_AGE_DEFAULT is unset, so each picture is revalidated on
  every page view. Batch 22 removed the two sign-in queries per picture.
  Hazard: a re-scrape or upscale can write a new picture under the same
  file name, so a long max-age would show the old one; options are a short
  max-age, or a version in the picture address (as asset_url does).
  Settled 2026-12-26: keep asking. A picture is not fetched again, only
  checked: the server answers "not changed" in 0.6 ms, about 35 ms for a
  page of 60 covers. A keep time would show the old cover after one is
  replaced.
  **Layman:** Box pictures are checked with the server every time a page opens; letting the browser keep them for a while would make pages quicker.
  Kind: investigate.
  Source: Batch 22, PF01#4, 2026-12-10.

- ✅ [PASS-59-720] **Single-game AI Fill has no hourly cap; decide whether to add the 30 an hour the roadmap once set.**
  app.py rate-limits games_ai.api_game_ai_fill at 10 per minute only. The
  Pass 25.9 comment claimed this met a 30-per-hour target; Batch 22
  corrected the comment. Adding "10 per minute;30 per hour" is one line,
  but it would refuse a household member filling many games by hand in an
  hour, which bulk AI Fill already covers. A user decision.
  Shipped in Batch 23 (3ca4a017), 2026-12-10: the user agreed; single-game
  AI Fill is limited to 10 a minute and 30 an hour.
  **Layman:** AI Fill on one game can be pressed up to 600 times an hour, each one a paid AI request; a lower hourly limit may be wanted.
  Kind: investigate.
  Source: Batch 22, L01-F01, 2026-12-10.

- ✅ [PASS-59-721] **Making a player system folder its own can leave it empty when its link is broken.**
  player_bios._own_folder unlinks the link before it lists the
  linked folder, so a link to a file, or one gone dead since prepare(),
  raises with the link already removed; place_for_launch swallows it.
  List the source first, then swap. Pre-existing; newly reached from
  cheats._place_fbneo (Batch 24).
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** If the link to one of your RetroArch folders is broken, the player can end up with an empty copy of that folder instead of an error.
  Kind: fix.
  Source: Batch 24 cold review, 2026-12-11.

- ✅ [PASS-59-722] **A player system folder made its own stops seeing files the user adds to theirs later.**
  _own_folder turns a link into a folder of links made once; prepare()
  adds links only at the top level, so later files in the user's
  fbneo/cheats or a BIOS subfolder are not linked. Decide whether
  prepare() refreshes owned folders each launch. Found by the Batch 24
  cold review.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** Once the player keeps its own copy of a folder, new files you put in your own RetroArch folder are not seen by the player until that copy is rebuilt.
  Kind: investigate.
  Source: Batch 24 cold review, 2026-12-11.

- ✅ [PASS-59-723] **A job toast covers the 3D box zoom view's Open button.**
  On the game page, with the box zoomed (openBoxartZoom, #boxViewer),
  the unified toast container (#unifiedToastContainer, a bulk scrape
  outcome toast) sits over the "Open the box" button at 1400x900, so a
  click lands on the toast. Seen in the Batch 25 headless walk on a
  :5001 scratch copy. Check the zoom modal and toast stacking, and the
  same for the screenshot viewer.
  Closed 2026-12-23: fixed by PASS-59-800.
  **Layman:** A finished-job message can sit on top of the Open the box button when you zoom into a game's 3D box, so the click hits the message instead.
  Kind: fix.
  Source: Batch 25 browser walk, 2026-12-11.

- 📋 [PASS-59-725] **Moving backgrounds for the game and era themes (FEATURE, M).**
  PASS-59-724 shipped 19 themes with still backgrounds, like Amber. Give each a canvas effect in theme.js (docs/specs/themes.md §10 steps 3-5), e.g. Pac-Man dots, Vector Display line drawings, Pocket LCD pixel flicker.
  **Layman:** The new game and era themes get moving backgrounds like the older themes have.
  Kind: feature.
  Source: PASS-59-724 scope decision, 2026-12-12.

- ✅ [PASS-59-728] **A scrape for the swapped-in system can be queued twice while a swap finishes (FIX, S).**
  From the swap or demote reply until the background hand-off takes up
  the promoted job (up to the 60 s wait for the old worker), that job is
  neither running nor in BulkScrapeJob._queue, so start() for the same
  system and mode passes both duplicate checks and queues a second copy.
  Older than PASS-59-440, which kept the window. Fix: treat the job held
  by the hand-off as running in the duplicate checks.
  Shipped 2026-12-23 in Batch 73, pushed as 21f40225.
  **Layman:** Starting a scrape for a console just as you swap that console's scrape to the front can queue it twice, so its games get scraped twice.
  Kind: fix.
  Source: PASS-59-440 review lane, 2026-12-14.

- 📋 [PASS-59-730] **Lists can be put in order by hand (FEATURE, M).**
  Lists keep no order today: routes/collections.py only adds and
  removes. User, 2026-12-14: remove the help page's drag-and-drop claim
  for 4.0.0 (PASS-59-672) and build ordering later. Needs a position
  column (migration), a reorder route, drag handles that also work by
  keyboard, and a help line once it exists.
  Help's Named Lists section also says lists sort "by custom order or
  alphabetically"; no sort control was found in the list templates
  (2026-12-14). Check it when building this.
  **Layman:** Let people drag games in a List into the order they want.
  Kind: feature.
  Source: user-decision-2026-12-14.

- 📋 [PASS-59-772] **Rename ROM files to official DAT names (feature, LOW).**
  After PASS-59-233 (DAT check): rename matched files through the existing safe rename path in services/rom_rename.py.
  **Layman:** Once files are checked against official lists, they can be renamed to the exact official names.
  Kind: feature.
  Source: ROM Tools feature review 2026-12-21 (user approved).

- 📋 [PASS-59-773] **Repack archives: 7z/rar to zip, loose cartridge ROMs into zips (feature, MEDIUM).**
  zip and 7z installed. Originals go to the recycle bin. TorrentZip skipped.
  **Layman:** Turns archives into the zip format every emulator reads, or zips loose ROMs to save space.
  Kind: feature.
  Source: ROM Tools feature review 2026-12-21 (user approved).

- 📋 [PASS-59-774] **One copy per game (1G1R) set by preferred region (feature, MEDIUM).**
  Acts on Regional Versions groups (PASS-59-106), better with DATs; moves the others to a set-aside folder, never deletes. After the recycle bin and PASS-59-233.
  **Layman:** Keeps your preferred region's copy of each game and sets the others aside.
  Kind: feature.
  Source: ROM Tools feature review 2026-12-21 (user approved).

- ✅ [PASS-59-828] **PCSX2 may not open a .cue file that a PS2 playlist points to (investigate, LOW).**
  PASS-59-827 starts the first disc of a playlist when the emulator cannot
  read playlists. For a PS2 CD game that disc can be a .cue. Check on a real
  game whether PCSX2 opens a .cue, or needs its .bin.
  Done 2026-12-23 in ed5833e1: PCSX2 gets the .bin; proven on a real PS2
  CD game.
  **Layman:** A PS2 game on several CDs may not start in PCSX2 when its playlist points to .cue files.
  Kind: investigate.
  Source: Batches 72 and 73, noted 2026-12-23.

- ✅ [PASS-59-829] **Two ScreenScraper account checks in routes/scraper.py take no connection slot (bug, LOW).**
  PASS-59-696 made picture downloads and API calls share the account's
  thread limit. The two account-information requests in routes/scraper.py do
  not take a slot.
  Done 2026-12-23 in 6ef5fe7f: the account checks hold one of the
  account's connections while they ask.
  **Layman:** Checking your ScreenScraper account during a scrape can go one over the number of connections the account allows.
  Kind: fix.
  Source: Batches 72 and 73, noted 2026-12-23.

- ✅ [PASS-59-830] **Multi-Disc Organizer undoes its moves when the disk fails partway (bug, LOW).**
  After PASS-59-826 the Organizer moves a disc sheet with its tracks, but
  a disk error partway leaves the files already moved where they are. Move
  them back, and say so in the message.
  Done 2026-12-23 in 09f50a6d: Organize puts the files back when it
  fails partway, and says so.
  **Layman:** If the disk fails while discs are being organized, some files stay moved and others do not.
  Kind: fix.
  Source: Batches 72 and 73, noted 2026-12-23.

- ✅ [PASS-59-831] **PSN pages: the user name, level and sync time styles have one copy (readability, LOW).**
  PASS-59-752 merged the profile bar and trophy badges. The user name,
  level and sync time styles still have two copies.
  Done 2026-12-23 in f711bcef: the styles live only in trophies.css.
  **Layman:** Three small styles on the PlayStation pages are written twice, so a change to one can miss the other.
  Kind: refactor.
  Source: Batches 72 and 73, noted 2026-12-23.

- 📋 [PASS-59-832] **Record "What's new" clips for the website after 4.0.0 is published (LOW, S)**
  - Asked by the website session on 2026-12-23, for the user. Brief:
    `~/.local/share/claude-handoff/whats-new-videos-brief-2026-12-23.md`.
  - Three to six clips of 4 to 10 seconds from the published release only,
    with made-up data and the version text in the corner hidden. The user
    has allowed real game art for RetroDB videos.
  - Suggested: search from every page, regional versions shown as one game,
    cheats with on/off switches, RetroDB updating itself.
  - Clips and `notes.md` go to
    `/mnt/Games/Trailers/incoming/retrodb-whats-new/`; then message the
    website session. Record together with PASS-59-112.
  **Layman:** Short clips of the new features, for a video on the project website.
  Kind: marketing.
  Source: peer-request-2026-12-23.
  Priority: 3.

- ✅ [PASS-59-833] **Clean-up tools delete pictures and games that are still wanted (HIGH, M).**
  - Clean Orphaned Media does not read `box_faces` or `box_scans`, so
    after a duplicate merge it deletes pictures the kept game names
    (`services/media_cleanup.py`, `routes/maintenance.py`).
  - Clean Missing ROMs counts a ROM link whose drive is offline, or a
    mount folder holding only a stray file, as missing, and removes the
    games (`services/game_cleanup.py`). Missing means: not found, and
    no link there either.
  - Bulk Clear Scraped Data deletes a file without asking whether another
    row names it (`names_still_used`).
  - Removing a media entry that is a link deletes the link's target
    (`services/game_media_service.py`).
  - Test each on a temporary folder: the file or game must stay.
  Done 2026-12-24 in 2fd12211 (orphan sweep), 4ecdc3d0 (missing ROMs),
  329a9eec (bulk clear) and 4a3f809b (linked media). A folder left with
  only hidden files or `systeminfo.txt` now keeps its games, because it
  looks the same as a drive that is away.
  **Layman:** Three clean-up buttons can remove box pictures still in use, or games whose drive is only unplugged.
  Kind: fix.
  Source: review-code 2026-12-23, confirmed by finding-checker 2026-12-24.
  Priority: 1.

- ✅ [PASS-59-834] **Standalone build: videos survive an update (HIGH, M).**
  - `STATIC_PATH` is inside `_internal` in a packaged build, and an
    update replaces `_internal` whole. The rollback copy goes at the
    update after that.
  - Give videos a `VIDEO_PATH` beside `IMAGE_PATH`, used by every
    reader, writer and the serving route. The updater also moves videos
    out of the old `_internal`, because the old version cannot.
  - Test: a packaged config puts videos outside the bundle, and the swap
    keeps a video placed in the old tree.
  Done 2026-12-24 in 3dc7840d. Older videos are carried out of the old
  bundle and the rollback folders. Checked in tests with a made-up
  packaged layout, not with a real build.
  **Layman:** In the packaged version, game videos are stored where an update replaces them, so they are lost.
  Kind: fix.
  Source: review-code 2026-12-23, confirmed by finding-checker 2026-12-24.
  Priority: 1.

- ✅ [PASS-59-835] **Installer: a half-made .venv no longer blocks every later install (HIGH, S).**
  - `choose_python` in `installer_core.py` accepts any existing
    `.venv`, even one without pip.
  - Remove `.venv` when making it fails, and treat one whose
    `-m pip --version` fails as absent. `start.sh` picks the same one.
  - Test: a `.venv` made without pip is not chosen.
  Done 2026-12-24 in d41e99b6, the desktop launcher too. `start.bat` was
  checked as text only.
  **Layman:** If the first install fails part way, trying again fails too, and the hint shown does not help.
  Kind: fix.
  Source: review-code 2026-12-23, confirmed by finding-checker 2026-12-24.
  Priority: 2.

- ✅ [PASS-59-836] **Scrape, WebP and CHD jobs delete the old file only when the new one is safe (MEDIUM, M).**
  - Full Re-scrape removes the old art before the row is saved
    (`scraper/scrape_esde.py`), and leaves its small copies behind.
  - WebP migration adopts any `.webp` of the same name, so two different
    screenshots become one (`services/jobs/webp_migrate.py`). The rule
    in `docs/specs/image-pipeline.md` 12.1 changes with it.
  - CHD conversion removes the sources without flushing the new file to
    disk first (`scraper/rom_tools.py`). Loss there needs a power cut
    and was not reproduced.
  Done 2026-12-24 in eddb8c34 (re-scrape), d39ec988 (WebP) and 2283eca4
  (CHD). "Same picture" for WebP means same size, nearly the same
  fingerprint and colour.
  **Layman:** Some jobs delete the original picture or disc file a moment too early, so a failure could lose it.
  Kind: fix.
  Source: review-code 2026-12-23, confirmed by finding-checker 2026-12-24.
  Priority: 2.

- ✅ [PASS-59-837] **Sign-in redirect, proxy addresses and outbound URL checks (MEDIUM, M).**
  - After sign-in, accept only a path on this site (`routes/auth.py`,
    `docs/specs/auth.md`).
  - With `RETRODB_TRUST_PROXY=1`, waitress drops the proxy's headers
    before the app reads them, so all visitors share one address
    (`app.py`).
  - `services/ssrf.py` must check the same host name the client connects
    to: refuse odd characters, and convert names once (LOW).
  Done 2026-12-24 in bf1f2568 (sign-in), c616f5ea (proxy), f4547477
  (outbound URLs), and a follow-up that encodes a plain space.
  **Layman:** Closes gaps in how the app checks web addresses and visitors behind a proxy.
  Kind: security.
  Source: review-code 2026-12-23, confirmed by finding-checker 2026-12-24.
  Priority: 2.

- ✅ [PASS-59-838] **Fill Missing no longer skips a game after an empty AI Fill (MEDIUM, S).**
  - `services/jobs/bulk_scrape.py` reads the newest history entry, and
    an AI Fill counts as a scrape that found nothing. Use the newest entry
    that is not an AI Fill.
  - `test_nothing_new_days_reads_utc_and_local_times` uses an AI entry
    and changes with it.
  Done 2026-12-24 in 4474ae81.
  **Layman:** A game that AI Fill could not help is left out of Fill Missing for 30 days.
  Kind: fix.
  Source: review-code 2026-12-23, confirmed by finding-checker 2026-12-24.
  Priority: 3.

- ✅ [PASS-59-839] **A locally built standalone uses the example config (MEDIUM, S).**
  - `build_dist.py` bundles the working `config.py`. The release
    workflow swaps in `config.example.py` first; the local build does
    not. Make it do the same.
  - Waiting-on: user (is any key filled in in your `config.py`, and was
    a locally built standalone ever shared?, 2026-12-24). Recommended:
    do not share the build in `dist/` until this is fixed. The fix
    itself does not wait.
  Fixed 2026-12-24 in a139214b, checked with the build command stubbed.
  The item stays open for the user's answer above, and until the next real
  standalone build has been looked at.
  Answered 2026-12-26 (user): not aware of any filled key or of ever
  sharing a self-built copy. Checked the same day: every key and secret
  field in the working config.py is empty. Left: look at the config.py
  inside the next real standalone build.
  Closed 2026-12-26: a real Linux standalone was built from a folder
  whose config.py held a marker. The marker is in no file of the build,
  and not in the config module inside the program.
  **Layman:** A package built on the developer machine would contain that machine's own settings file.
  Kind: security.
  Source: review-code 2026-12-23, confirmed by finding-checker 2026-12-24.
  Priority: 2.

- ✅ [PASS-59-840] **ROM Tools: duplicate and CHD deletes never take part of another game (HIGH, M).**
  - Name mode compares name and type only: every `disc.gdi` in its own
    folder is one group, and so is one name on two systems. Add the
    system to the key, and the folder's name for a generic file name
    (`routes/tools.py`).
  - The scan walks into folder games such as `.PS3` and offers their
    inner files. Skip those folders, as `scan_roms.py` does.
  - CHD conversion deletes an `.iso` that a `.cue` still names as a
    track. Skip such a source and refuse to delete it
    (`scraper/rom_tools.py`).
  - A playlist line naming a track (`Disc 1.bin`) points at nothing after
    the conversion. Point it at the `.chd`; in a duplicate delete,
    refuse when a playlist names a track.
  - Found by reading the code; not run yet. Each gets a failing test.
  Done 2026-12-24 in c19e4c59 (names, other systems), e400d1ab (folder
  games), f780c680 (a track is not converted) and a773ab2c (playlists).
  Three new messages wait for the translation batch.
  **Layman:** The duplicate finder can offer files of different games for deletion, and a CHD conversion can delete a disc file another file still needs.
  Kind: fix.
  Source: review-code 2026-12-23, checked against the code 2026-12-24.
  Priority: 1.

- ✅ [PASS-59-841] **An unreadable ROM keeps its RetroAchievements link and progress (HIGH, S).**
  - `match_ra_game_for_file` falls back to the title when the file
    cannot be read. With no title match, `save_ra_link` clears the link
    and deletes every user's RetroAchievements progress for that game.
  - Return a "could not read" result, and keep the existing link. All
    callers: refresh job, scrape and the single-game route.
  - Found by reading the code; not run yet.
  Done 2026-12-24 in 31acc5bb. A game with no link yet may still take a
  title match when its file cannot be read.
  **Layman:** If a drive is unplugged during a RetroAchievements refresh, a game can lose its link and everyone's progress.
  Kind: fix.
  Source: review-code 2026-12-23, checked against the code 2026-12-24.
  Priority: 1.

- ✅ [PASS-59-842] **Editing a controller keeps it as a console's default (HIGH, S).**
  - `routes/controllers.py` deletes all console links and adds them back
    without `is_default`. In one transaction, delete only links no
    longer listed and add only new ones.
  - Found by reading the code; not run yet.
  Done 2026-12-24 in 8669eac8.
  **Layman:** Changing any detail of a controller silently removes it as the default controller on its consoles.
  Kind: fix.
  Source: review-code 2026-12-23, checked against the code 2026-12-24.
  Priority: 2.

- ✅ [PASS-59-843] **ROM Tools settings survive an update in the standalone build (MEDIUM, S).**
  - `_rom_tools_config_path` in `routes/tools.py` is built from the
    code's own folder, which is `_internal` in a packaged build. Build it
    from `config.BASE_DIR`, and move an old copy across once.
  - Goes well with PASS-59-834, the same cause for videos.
  Done 2026-12-24 in 8a7001db.
  **Layman:** In the packaged version, ROM Tools settings are lost at every update.
  Kind: fix.
  Source: review-code 2026-12-23, checked against the code 2026-12-24.
  Priority: 2.

- ✅ [PASS-59-844] **Archive scan and CLZ import: healthy files and pages are not refused (MEDIUM, S).**
  - `_verify_archive` in `scraper/rom_tools.py` returns "corrupt" when
    the test program is missing or times out. Report "not checked".
  - `_clz_columns` in `routes/clz_import.py` takes any row holding the
    word "Platform" as the header, a "Platformer" genre too. Ask for both
    a platform and a title heading. No sample PDF was at hand.
  Done 2026-12-24 in 9570cbfc.
  **Layman:** A missing unzip program makes every zip look corrupted, and a CLZ page can be skipped without a word.
  Kind: fix.
  Source: review-code 2026-12-23, checked against the code 2026-12-24.
  Priority: 3.

- ✅ [PASS-59-845] **Work through the medium and low findings of the December code review.**
  - The findings are in `.review-reports/2026-12-23/review-code.md`
    (on this machine only), medium ones first. Check each against the code
    before fixing.
  - The review is not complete: games, scraping, launching, museum,
    trophies, reports, CI, JavaScript, templates and CSS are still to be
    read. The same folder lists them.
  Done so far (2026-12-24, commits named PASS-59-845): the medium findings
  that could lose files or data, in three batches: discs and playlists;
  jobs, settings and merges; updater, player and start-up. All were real.
  Left: the other medium findings (sign-in size limit, setup retry, log
  categories, Windows job locks, CLZ and bonus-disc matching, box scans and
  image checks) and the low ones.
  Every medium finding is now closed (2026-12-24, six batches): fixed, or
  dropped with its reason in the batch reports. Left: the low findings.
  Not tried on a real system: the Windows and systemd parts.
  Review carried on 2026-12-24, 04:02 to about 04:30, then paused to save
  the weekly allowance. Lanes 11 to 17 ran: ten more high findings (reset
  title, screenshot list, video check, rating filter, own platform, wishlist
  match, library path, BIOS folder, crash message, OpenAI search), being
  fixed now. Their medium and low ones are still open. Not reviewed: lanes
  18 to 34 (trophies, reports, CI, 3D box, JS, templates, CSS). Results and
  resume script: scratch folder review-code-2026-12-23-GwA6.
  The serious findings of lanes 11 to 17 are fixed and merged on
  2026-12-24, eleven in all. The rating filter was clicked through in a
  browser at two widths. Not tried on real systems: the BIOS folder on
  Windows, macOS and Flatpak, and the library path in a standalone Linux
  build. Default controllers already stored are not corrected: a library
  where the button was used may still hold wrong ones.
  Waiting-on: user (clear the default controllers the old button set wrongly,
  such as a GameCube pad on TurboGrafx-CD?, 2026-12-24). Recommendation: yes,
  once, only where the stored pad belongs to another console.
  Checked 2026-12-24: the library holds no wrong default controller, so the
  question about clearing them is withdrawn. Nothing waits on the user here.
  All nine batches merged; G9 pages walked at 1440 and 375 px.
  **Layman:** The review also listed smaller problems, which need checking and fixing in batches.
  Kind: review-fix.
  Source: review-code 2026-12-23, checked against the code 2026-12-24.
  Priority: 3.

- 💭 [PASS-59-846] **Skipped Files reads a file header to name the right system (feature, LOW).**
  NES, Mega Drive, Game Boy and N64 files start with a known mark. Would also find
  files whose type the wrong system accepts, such as a Game Boy file in the
  Game Boy Color folder, which the type check cannot see.
  **Layman:** RetroDB could look inside a misplaced game file to say which console it belongs to.
  Kind: feature.
  Source: Later step of PASS-59-767, 2026-12-26.

- 📋 [PASS-12-5] **— FTS5 virtual table for `games.title` + `alternate_titles` (MEDIUM, L)**
  - **Target**: search endpoints (`routes/games_search.py::api_games_find`
    and similar), plus filter pages doing `WHERE title LIKE '%q%'`.
  - **Why**: `LIKE '%q%'` on a 10k-row games table with no index is an
    O(N) scan every time.  SQLite FTS5 with a porter tokeniser brings
    this to sub-20 ms on the same dataset.
  - **Plan**:
    1. Define a virtual table `games_fts(title, alternate_titles, content='games', content_rowid='id')`.
    2. Populate from `games` and keep in sync via INSERT/UPDATE/DELETE triggers.
    3. Replace `WHERE title LIKE` with `WHERE id IN (SELECT rowid FROM games_fts WHERE games_fts MATCH ?)`.
  - **Caveat**: FTS5 doesn't replace prefix LIKE for all cases (autocomplete,
    substring mid-word).  Keep LIKE where required.
  - **Source**: <https://www.sqlite.org/fts5.html>
  - **Status**: deferred — L-sized; gated on a benchmark run that confirms
    `WHERE title LIKE '%q%'` is actually the hot path on a realistic
    10k-row library.  `RETRODB_SLOW_QUERY_MS=100` (Pass 12.4) is the
    instrument to collect that data.
  Moved to 5.0.0 as a note for the native app (user, 2026-11-20); not
  for the web version.
  Reviewed 2026-12-26, left as considered. The measurement it waited for:
  on 11,954 games the title search takes 1 ms, and title plus alternate
  titles 11 to 12 ms (median of 7, sqlite3 directly on a library copy). An
  index would save nothing a person can notice, and would miss text in the
  middle of a word. Recommendation: drop it.
  User, 2026-12-26: do not drop it. RetroDB is for everyone, and a
  library may hold 100,000 to 200,000 games, so size it for that, not for
  this library. Planned for 4.0.x. First step: measure title search at
  200,000 games. FTS5's trigram tokenizer finds text in the middle of a
  word, for three letters or more, which the caveat above did not count on.
  Measured 2026-12-26 at 203,218 games: the game search box answers in
  0.16 s. A Library search takes 0.70 s, but the Library with no search
  takes 0.79 s, so its shared query (PASS-59-718) comes first.
  After PASS-59-718 part 1 (2026-12-26), at 203,218 games: a Library
  search takes 0.10 s against 0.04 s for the same page with no search,
  and the game search box 0.03 s. An index could now save at most about
  0.06 s.
  **Layman:** Faster title search on very large libraries.
  Kind: implement.

- ✅ [PASS-14-2] **— Gradual type hints on high-risk modules (LOW, L)**
  - **Target**: `scraper/metadata_merger.py`, `services/game_query.py`,
    `routes/games.py`.
  - **Why**: largest / most-called modules in the codebase. Type hints on
    function signatures make IDE autocomplete and `mypy` checks meaningful.
    Currently the codebase has ~0% type coverage.
  - **Plan**: adopt one module at a time.  Start with signatures (`-> dict`,
    `-> list[dict]`, `int | None`) then internal variables only where
    they help.  Add `mypy` as a CI-only check (not pre-commit) with
    `--ignore-missing-imports`.
  - **Status**: deferred (LOW priority, L sized — its own pass)

  ---
  Moved to 5.0.0 as a note for the native app (user, 2026-11-20); not
  for the web version.
  Planned 2026-12-26 (user). Nothing blocks it. Of 116 functions in the
  three target files, none has a return type today. It helps the web code
  only; the Rust app would not use it.
  Moved to 4.0.x (user, 2026-12-26).
  Shipped 2026-12-26: scraper/metadata_merger.py, services/game_query.py
  and routes/games.py are fully typed, and mypy checks them in CI and
  the pre-push gate ([tool.mypy] in pyproject.toml). No bug surfaced.
  Add a module to that list to extend it.
  **Layman:** Add type labels to the biggest code files so mistakes show up sooner.
  Kind: implement.

- ✅ [PASS-55-4] **Overlap whole games in the bulk scrape (PERF, L) — NOT STARTED**
  - **Status**: considered, not started 2026-07-05. `BulkScrapeManager._run_scrape`
    processes games one at a time on a single daemon thread; a small worker pool
    (e.g. 3-4 games in flight) is the largest theoretical win. Risk is real:
    ScreenScraper enforces per-account daily quotas + concurrent-thread caps
    (already hard-stops on the daily limit), RAWG self-throttles, and DB writes
    serialise under WAL. Needs quota-aware bounded concurrency, not a blind pool —
    held pending user appetite for the extra complexity.

  ---
  Moved to 5.0.0 as a note for the native app (user, 2026-11-20); not
  for the web version.
  Planned 2026-12-26 (user). The quota-aware limits it waited for exist
  (PASS-59-215, service_limits.wait_for_turn). The loop is now
  services/jobs/bulk_scrape.py _run_scrape. First step: measure how much of
  a game's time is waiting on a service's own spacing, which overlap cannot
  shorten.
  Moved to 4.0.x (user, 2026-12-26).
  Shipped 2026-12-26: three games at once (GAMES_AT_ONCE). In a trial at
  the measured step times, 27.7 s a game became 13.0 s; four at once
  gave 13.0 s too, because MobyGames' spacing is then the limit. Not yet
  run against the live services.
  **Layman:** Scrape several games at once to finish a bulk scrape sooner.
  Kind: implement.

- ✅ [PASS-59-135] **Scrape speed: fetch by stored IGDB or ScreenScraper ID instead of searching (LOW, M).**
  - **Status**: deferred
  - **Where**: `hybrid_scraper.py` writes `igdb_id` and `screenscraper_id`
    but no scrape reads them to skip a search; only
    `services/version_groups.py` does.
  - **Held**: PASS-59-124 found 111 games whose stored IDs pointed at the
    wrong game. Using IDs would repeat those mistakes on every re-scrape.
    Consider only for normal (fill) mode, never Full Re-scrape, and only once
    PASS-59-125 makes the search use the filename.

  ---
  Moved to 5.0.0 as a note for the native app (user, 2026-11-20); not
  for the web version.
  Planned 2026-12-26 (user). Both holds are gone: PASS-59-124 fixed the
  wrong stored IDs and PASS-59-125 searches by file name. About half the
  library holds an ID (5,561 IGDB, 5,776 ScreenScraper of 11,954).
  Fill mode only, never Full Re-scrape.
  Moved to 4.0.x (user, 2026-12-26).
  Shipped 2026-12-26 for MobyGames, whose turns set the pace once games
  overlap. IGDB and ScreenScraper keep searching: their search no longer
  holds anything up, and it guards against a wrong saved id.
  **Layman:** Look up games by their saved IGDB or ScreenScraper ID instead of searching again.
  Kind: implement.

- ✅ [PASS-59-847] **The scan reads a playlist whose files its system can read (fix, S).**
  skipped_files lists 21 .m3u files on this library whose system does not
  list .m3u (20 zxspectrum, 1 gba), though every file they name is a type
  the system reads. Make the scan take such a playlist as the game, and
  make Play hand a core that lists no m3u in its .info the first file that
  exists (_content_path covers three core names today; fuse_libretro is not
  one). Skip macOS leftovers (__MACOSX, ._*) when choosing it: Wario Land 4's
  playlist names one first.
  **Layman:** Playlists of tape sides on systems such as the ZX Spectrum show up in the library as games.
  Kind: fix.
  Source: user-request-2026-12-26.

- ✅ [PASS-59-848] **Broken Discs can repair a playlist whose files were renamed (feature, S).**
  Found on Armored Core - Nexus (the folder was renamed) and Forza
  Motorsport 4 (the files were). When the playlist's own folder, or the
  folder of its name, holds as many disc files as the playlist names and
  they pair up by file name or disc number, show the new lines and rewrite
  on a yes; otherwise offer nothing. Keep the old text for undo.
  **Layman:** One button points a playlist at its renamed disc files, so the game starts again.
  Kind: feature.
  Source: user-request-2026-12-26.

- ✅ [PASS-59-849] **Skipped Files can unpack an archive its system does not read (feature, M).**
  17 .rar and 4 .7z files here. Unpack through the archive reader ROM Tools
  has, only when the archive holds one file the system reads (a multi-disc
  set needs a playlist); send the archive to the Recycle Bin only after the
  unpacked file is checked. When the unpacked game is already there, as with
  Call of Duty - Black Ops II (Xbox 360), offer the Recycle Bin alone. Check
  free space first.
  **Layman:** One button unpacks a .rar or .7z that the console cannot read, so the game appears in the library.
  Kind: feature.
  Source: user-request-2026-12-26.

- ✅ [PASS-59-850] **Fix Box and Manual Regions sends every changed game at once (perf, S).**
  At 203,218 games, 118,881 of them changed, the page is 20 MB and takes 4 to 5 s to build, and a browser must draw a card for each. Send a console's cards when its section is opened, and open sections by default only while the list is short. Found while finishing PASS-59-718.
  **Layman:** In a very large library, the page that lists the games whose box or manual changed opens one console at a time instead of loading everything.
  Kind: perf.
  Source: measurement-2026-12-26.

- 📋 [PASS-59-851] **Smart lists that fill themselves from saved filters (feature, M).**
  Seen in the 2026-12-26 survey of similar products: RomM smart collections, Playnite
  filter presets, Navidrome smart playlists, Calibre virtual libraries.
  The Library filters exist; saving them does not. A smart list sits
  beside the hand-made lists, belongs to its user, and is worked out when
  opened. Must stay quick at 200,000 games.
  **Layman:** Save a filter, such as unplayed SNES role-playing games, as a list that keeps itself up to date.
  Kind: feature.
  Source: user-request-2026-12-26 (survey of similar projects).
  Priority: 1.

- 📋 [PASS-59-852] **A play history page, with times that can be corrected (feature, M).**
  Seen in the 2026-12-26 survey of similar products: Playnite GameActivity (sessions by day,
  week, month and genre); manual play time editing is a voted LaunchBox
  request. play_sessions already records each launch; only a game total
  and the last session are used today. Keep hand-typed, launched and
  Steam time apart, as Grouvee does.
  **Layman:** See what you played, when and for how long, and fix a time that is wrong or add one by hand.
  Kind: feature.
  Source: user-request-2026-12-26 (survey of similar projects).
  Priority: 1.

- 📋 [PASS-59-853] **A year in review page for each person (feature, S).**
  Seen in the 2026-12-26 survey of similar products: Backloggd charges for its yearly
  stats. Built from play history, completion status and achievements, so
  it follows the play history page above.
  **Layman:** A yearly summary: games finished, hours played, favourite system, achievements earned.
  Kind: feature.
  Source: user-request-2026-12-26 (survey of similar projects).
  Priority: 3.

- 📋 [PASS-59-854] **How long the backlog would take to clear (feature, S).**
  Seen in the 2026-12-26 survey of similar products: HowLongToBeat totals a pile at so many
  hours a day. playtime_estimate and completion status are stored. Show
  how many games had no play time, so the figure is honest.
  **Layman:** Say how many hours a week you play, and see how long your unfinished games would take.
  Kind: feature.
  Source: user-request-2026-12-26 (survey of similar projects).
  Priority: 3.

- 📋 [PASS-59-855] **Record the real boxes, cartridges and discs you own (feature, M).**
  Seen in the 2026-12-26 survey of similar products: CLZ, GameEye and RomM. Per copy: parts
  present (box, manual, disc or cartridge), condition, price paid and
  date, sold and for how much. Filter by missing part. A game with no ROM
  must never be reported as a missing file. Prices from PriceCharting need
  a paid key, so values are typed by hand. CLZ import could fill it.
  **Layman:** Note which games you own for real, what is missing, their condition and what you paid.
  Kind: feature.
  Source: user-request-2026-12-26 (survey of similar projects).
  Priority: 2.

- 📋 [PASS-59-856] **Add real games by scanning their barcode with a phone (feature, M).**
  Seen in the 2026-12-26 survey of similar products: CLZ and RomM 5.3. After the real-copies
  item. Two things to settle first: browsers allow a live camera only on
  HTTPS pages, and RetroDB is normally plain HTTP on the home network, so
  try a photo upload or a USB scanner; and which free source turns a
  barcode into a game, with its terms.
  **Layman:** Point your phone at a game box and it is added to your collection.
  Kind: feature.
  Source: user-request-2026-12-26 (survey of similar projects).
  Priority: 3.

- 📋 [PASS-59-857] **Your own notes and guides on a game page (feature, M).**
  Seen in the 2026-12-26 survey of similar products: RomM walkthroughs with reading progress;
  Playnite Play Notes. Notes belong to one user. Guides are files the
  user adds (text or PDF); RetroDB fetches none.
  **Layman:** Keep private notes on a game and attach a walkthrough that remembers where you stopped.
  Kind: feature.
  Source: user-request-2026-12-26 (survey of similar projects).
  Priority: 2.

- 📋 [PASS-59-858] **RetroAchievements sets Finished and Mastered by itself (feature, S).**
  Seen in the 2026-12-26 survey of similar products: RetroAchievements defines beaten as all
  progression achievements and any one win achievement. Fill
  completion status from it, never over a status set by hand. Its Want to
  Play list could also fill a list here.
  **Layman:** Beat or master a game on RetroAchievements and RetroDB marks it for you.
  Kind: feature.
  Source: user-request-2026-12-26 (survey of similar projects).
  Priority: 2.

- 📋 [PASS-59-859] **Export the library to ES-DE, Batocera and Pegasus (feature, M).**
  Seen in the 2026-12-26 survey of similar products: RomM writes gamelist.xml and Pegasus files.
  RetroDB reads ES-DE game lists but writes none. Write to a folder the
  user picks, never over an existing list without a copy. Shares its file
  naming with PASS-59-348.
  **Layman:** Use the details and pictures gathered here in other game front ends.
  Kind: feature.
  Source: user-request-2026-12-26 (survey of similar projects).
  Priority: 2.

- 📋 [PASS-59-860] **Play a fan translation or patch without changing the ROM (feature, M).**
  Seen in the 2026-12-26 survey of similar products: RomM and Igir apply IPS, BPS and similar
  patches and check the checksum of the base file first. The result joins
  the library as another version of the game.
  **Layman:** Add a translation patch to a game; RetroDB makes a patched copy and leaves the original alone.
  Kind: feature.
  Source: user-request-2026-12-26 (survey of similar projects).
  Priority: 3.

- 📋 [PASS-59-861] **A regular health check of the library (feature, M).**
  Seen in the 2026-12-26 survey of similar products: Immich checks nightly for missing, unknown
  and changed files. Read-only. A drive that is not mounted must read as
  offline, never as thousands of missing games. Slow, low priority and
  resumable for 200,000 games.
  **Layman:** RetroDB looks for missing, changed or damaged files on a schedule and tells you before you need them.
  Kind: feature.
  Source: user-request-2026-12-26 (survey of similar projects).
  Priority: 2.

- 📋 [PASS-59-862] **Try Hasheous to match games by file fingerprint (research, S).**
  Seen in the 2026-12-26 survey of similar products: Gaseous matches through Hasheous, which knows
  No-Intro, Redump and TOSEC fingerprints. Read its terms and limits first,
  then measure on a scratch copy how many unmatched games it finds.
  **Layman:** A free service might recognise games from the file itself, without using up scraper limits.
  Kind: research.
  Source: user-request-2026-12-26 (survey of similar projects).
  Priority: 3.

- 📋 [PASS-59-863] **Scans and backups that run by themselves (feature, M).**
  Neither has a schedule today; both start from a button. An admin picks
  how often, and how many backups to keep. Never while a game or a long
  job is running. RomM waits for file copying to settle before it scans.
  **Layman:** New games appear and backups happen without anyone pressing a button.
  Kind: feature.
  Source: Claude suggestion, asked for by the user 2026-12-26.
  Priority: 1.

- 📋 [PASS-59-864] **Undo the last bulk edit, AI Fill or bulk scrape (feature, L).**
  Deleted files have the recycle bin; changed details have nothing but a
  full restore. Keep the old values of each bulk change for some days and
  put back only fields nobody has changed since. Likely needs a spec: it
  spans every bulk writer.
  **Layman:** Changed hundreds of games by mistake? Put them back with one button.
  Kind: feature.
  Source: Claude suggestion, asked for by the user 2026-12-26.
  Priority: 1.

- 📋 [PASS-59-865] **Reading aids: bigger text and descriptions read aloud (accessibility, M).**
  No text size setting exists. Offer sizes up to about 200%, saved per
  user, with every page checked for overflow at each. Browsers have a
  built-in reading voice, so nothing leaves the PC where the voice is a
  local one; check that per browser.
  **Layman:** Choose a larger text size for every page, and have a game description read to you.
  Kind: accessibility.
  Source: Claude suggestion, asked for by the user 2026-12-26.
  Priority: 1.

- 📋 [PASS-59-866] **Why will this game not start? One checklist, with fixes (feature, M).**
  The parts exist apart: BIOS status, core downloads, emulator setup,
  Broken Discs, Skipped Files. Bring them together on the game page: file
  there, format readable, BIOS present, core or emulator installed.
  Batocera lists each missing BIOS with its path and checksum.
  **Layman:** When a game will not play, one list shows what is wrong and offers the button that fixes it.
  Kind: feature.
  Source: Claude suggestion, asked for by the user 2026-12-26.
  Priority: 1.

- 📋 [PASS-59-867] **Pick something for me tonight (feature, S).**
  The dashboard has a random game from the whole library. Add time
  available, players, system, unplayed or unfinished, and suit it to
  child accounts once PASS-59-685 is in.
  **Layman:** Say how long you have and how many are playing, and get three games to choose from.
  Kind: feature.
  Source: Claude suggestion, asked for by the user 2026-12-26.
  Priority: 3.

- 📋 [PASS-59-868] **Find any setting by typing its name (ux, S).**
  Seen in the 2026-12-26 survey of similar products: LaunchBox 14 added a settings search by name
  and related terms. Settings here span several tabs. Must work in every
  language. Search Anywhere could show the results too.
  **Layman:** Type a word such as backup and jump to that setting.
  Kind: ux.
  Source: user-request-2026-12-26 (survey of similar projects).
  Priority: 2.

- 📋 [PASS-59-869] **The household high-score board (feature, S).**
  A person types a score for a game; the page shows the best by each user.
  Hand-typed, so it needs no emulator support.
  **Layman:** Keep the family record for each arcade game, with a photo as proof if you like.
  Kind: feature.
  Source: Claude suggestion, asked for by the user 2026-12-26.
  Priority: 4.

- 📋 [PASS-59-870] **On this day: game anniversaries on the dashboard (feature, S).**
  release_dates and release_date are stored. Only games with a full date
  count, not a year alone. A click opens the game or its museum page.
  **Layman:** The dashboard shows games from your library released on today's date, years ago.
  Kind: feature.
  Source: Claude suggestion, asked for by the user 2026-12-26.
  Priority: 4.

- 💭 [PASS-59-871] **Play games inside the web browser (research, L).**
  Seen in the 2026-12-26 survey of similar products: RomM uses EmulatorJS and calls it central.
  For: works on any device at home. Against: a second player to look
  after, no achievements, weaker on newer consoles, and the desktop and
  Android apps may cover it. The user decides.
  **Layman:** Play older games on a phone or another PC straight from the page.
  Kind: research.
  Source: user-request-2026-12-26 (survey of similar projects).

- 💭 [PASS-59-872] **Saves that follow you between devices with RetroArch cloud sync (feature, L).**
  Seen in the 2026-12-26 survey of similar products: RomM lets RetroArch sync straight to the server.
  After PASS-59-234. A clash must keep both saves, never overwrite. Needs a
  spec: it lets devices write to the PC. May fit the Android app better.
  **Layman:** Start a game on the PC and carry on from the same save on a phone or handheld.
  Kind: feature.
  Source: user-request-2026-12-26 (survey of similar projects).

- 💭 [PASS-59-873] **A jukebox for game music (feature, L).**
  Seen in the 2026-12-26 survey of similar products: RomM plays soundtracks, SPC and VGM files
  included. The user would add the music; RetroDB fetches none.
  **Layman:** Listen to game soundtracks while you browse.
  Kind: feature.
  Source: user-request-2026-12-26 (survey of similar projects).

- 📋 [PASS-59-112] **Remake the trailer for v4.0.0, with a disclaimer (MEDIUM, M)**
  - **Target**: new clips for the Hub website session, which builds the
    trailer (recipe in memory `trailer-footage-owed`).
  - **Why**: the current trailer skips achievements and trophies and much
    else. The user wants one new trailer once v4.0.0 ships.
  - **Plan**: cover achievements and trophies, Play from the library,
    scraping and AI Fill, tools and stats, and regional versions. End on the
    disclaimer card the user approved 2026-10-17 (text in memory
    `trailer-v4-plan`): RetroDB supplies no games, ROMs or BIOS files and does
    not condone piracy; trademarks belong to their owners; online services
    need your own account, some limit free use or charge, AI services charge
    per use.
  - **Status**: todo; blocked by the v4.0.0 release (PASS-59-113).
    Lanes: marketing.
  - **Source**: user, 2026-10-17.

  ---
  2026-12-26: moved to 4.0.x (user): nothing here can finish it before
  4.0.0; it waits on the release itself or on someone else.
  **Layman:** A new trailer for 4.0.0, with a disclaimer.
  Kind: implement.
  Lanes: marketing.

- 📋 [PASS-59-168] **Move Get RetroArch to the next stable release and bind network commands to 127.0.0.1 (MEDIUM, S).**
  - **Status**: planned; waits on upstream's next stable release.
  - **Why**: official 1.22.2 binds network commands on every interface
    while a player launch has them on (all launches on Windows and
    macOS, .m3u games on Linux). Upstream b5172edaa1 adds
    `network_cmd_bind_address`; no release tag holds it yet (checked
    2026-10-23). The RetroArch fork session tells RetroDB when one does.
  - **Do**: bump `VERSION` and the three SHA-256 pins in
    `services/player_install.py`; write `network_cmd_bind_address =
    "127.0.0.1"` in the run layer; amend PASS-59-64 §4.4.
  - **Verify**: a fresh Get RetroArch installs the new version; `ss
    -ulnp` shows the player's port on 127.0.0.1 only; Next disk works.

  ---
  Review 2026-12-07 (A07#13): the built-in player also turns on
  RetroArch's network commands, and RetroArch binds that port on all
  interfaces, not just this machine. `services/player.py` sets
  `network_cmd_enable`. Fix it with this item's 127.0.0.1 binding.
  2026-12-26: moved to 4.0.x (user): nothing here can finish it before
  4.0.0; it waits on the release itself or on someone else.
  **Layman:** Get RetroArch downloads a newer version, and its remote-control commands only listen on this computer.
  Kind: implement.

- 📋 [PASS-59-790] **Recheck HowLongToBeat later and turn it back on if it opens to programs (chore, LOW).**
  PASS-59-786 turned the HLTB lookup off because howlongtobeat.com serves a JavaScript Client Challenge to every request (2026-12-21). scraper/hltb_lookup.py stays in the tree. Recheck with one plain request; if it answers JSON again without a challenge, decide with the user whether HLTB becomes a third source. Never bypass the challenge.
  Rechecked 2026-12-26: howlongtobeat.com still answers a plain request
  with its Client Challenge page. Stays off.
  2026-12-26: moved to 4.0.x (user): nothing here can finish it before
  4.0.0; it waits on the release itself or on someone else.
  **Layman:** We look again later at whether HowLongToBeat lets programs ask for play times.
  Kind: chore.
  Source: PASS-59-786 spec §9, 2026-12-21.

- 📋 [PASS-59-801] **Drop the Pillow security exception once a fixed Pillow is out (security, MEDIUM).**
  CVE-2026-137940 (ImageMath divide crash) covers Pillow up to 13.0.0 with
  no patched version on 2026-12-22. RetroDB uses no ImageMath. The skip was
  agreed by the user on 2026-12-22. When a fixed Pillow is out: bump it,
  regenerate the lock, then remove --ignore-vuln from scripts/ci_local.sh,
  the row in docs/DEPENDENCY_POLICY.md §9 and tests/test_cve_exceptions.py.
  2026-12-26: upstream merged the fix (Pillow PR 10641) but has not
  released it; 13.0.0 is still the newest. The user agreed to wait for
  the release.
  2026-12-26: moved to 4.0.x (user): nothing here can finish it before
  4.0.0; it waits on the release itself or on someone else.
  **Layman:** One Pillow warning is skipped because no fixed version exists yet; update Pillow and remove the skip when one does.
  Kind: security.
  Source: Pre-push gate 2026-12-22.

- 📋 [PASS-59-875] **Check 7-Zip and chdman themselves on a Windows PC (investigate, LOW).**
  The first full test run on a real Windows PC (2026-12-26) had neither
  program installed, and nothing may be installed there without the user.
  Check: a .7z whose members have accented names lists and unpacks; a real
  chdman conversion and a failed verify keep or replace the disc rightly;
  Get RetroArch, a core download and one real Play.
  **Layman:** The Windows test PC has neither 7-Zip nor chdman, so archives with accented names and real disc conversions were only checked with stand-ins.
  Kind: investigate.
  Source: Windows test run, 2026-12-26.

- 🚧 [PASS-59-169] **RetroDB updates itself from GitHub Releases (FEATURE, L).**
  - **Status**: implemented in 3.33.0, not yet tried against a real
    published release.
  - **Asked** (user, 2026-10-27): a self-updater. Decided the same day:
    check plus one-click install (never unattended), GitHub Releases as
    the source, source and standalone installs both, spec then straight
    to code with the code as the review.
  - **Spec**: `docs/specs/PASS-59-169-self-updater.md`.
  - **Shape**: `services/updater.py` checks
    `releases/latest` (drafts stay invisible until published, so
    publishing is the switch), downloads the asset for this install,
    checks it against the release's SHA-256 file and unpacks it safely.
    Install backs up the database and starts the NEW version's helper
    (`updater_apply.py`, or `retrodb --apply-update`), which swaps files
    after RetroDB exits, restarts, waits for `/health` to report the new
    version and otherwise rolls files and database back. Settings >
    System > Updates and an admin dashboard banner (`static/js/updates.js`).
  - **Verify (still to do on real releases)**: publish a release after
    this one ships, then update a source install and a standalone on
    Linux and Windows from it; break one (a release whose program exits
    at once) and see the rollback bring the old version back.

  ---
  2026-12-14: built in 3.33.0 (031d4162) and documented; set to in
  progress because the real-release check under Verify is still owed.
  2026-12-29: moved to 4.0.x (user). The check under Verify needs a published
  release newer than one that has the updater, so it follows 4.0.0.
  **Layman:** RetroDB can download and install its own updates.
  Kind: implement.

- 🚧 [PASS-59-218] **Steam and Xbox imports keep what the services already send (enhancement, M).**
  - **Status**: in-progress
  - **Source**: PASS-59-162, 2026-10-31. Notes: ai_steam_xbox S1 to S7, X1 to X7. The library has no Steam or Xbox rows, and Xbox has no real reply, so the Xbox claims are unproven.
  - **Problem**: `get_app_details` has no callers, so imports stay nearly empty. A title match never links the Steam ID, so no achievements. Play time is fetched then dropped. Xbox may stop at 100 games, and phone and PC titles may be filed as Xbox One.
  - **Needs**: one real Xbox sign-in to test. Steam store data has real board ratings and a Metacritic score.
  - **Decided** (user, 2026-11-02): Steam first, tested with the user's
    own Steam account against a scratch database. Then the user is guided
    through Microsoft's app registration and one Xbox sign-in;
    `xbox_client_id` and `xbox_client_secret` are empty, so registration
    comes first. Xbox fixes wait for real replies.
  - **Progress** (2026-11-02): Steam built and run against the user's real account on a scratch database (8 games). `SteamSyncJob` fills empty fields once per game from the store, keeps play time in `platform_play_time`, and a Steam or Xbox title match now links its ID. Steam's date and genre are left out: DOOM 3 is dated 2007, its Steam release, and 7 of 8 genres are only Action. Also fixed: an admin's Fetch Library sent Steam the masked key.
    - **Not done**: Steam's review summary (`appreviews?json=1`) answered with a web page, not data, so no user scores. S6 (achievement language) and the `hidden` flag are left. The S3 note's example was wrong: `generate_sort_title` pads numbers and does not move "The".
    - **Next**: Xbox X1 to X7, after the user registers a Microsoft app and signs in once.
  - **Progress** (2026-11-09): **Progress** (2026-11-09): X1-X7 carried out in PASS-59-261 (OpenXBL).
    A live Xbox reply is still owed there.

  ---
  **Progress** (2026-11-16): Xbox confirmed live through PASS-59-261
  (a638ecdb). Left: Steam's review summary (Steam answers with a web
  page, not data), S6 achievement language, and the `hidden` flag.
  Waiting-on (2026-12-14): Steam's review summary waits on Steam (it
  answers with a web page, not data). S6 achievement language and the
  hidden flag are not waiting on anything; they are small and still to
  do.
  Achievement text in the user's language and covered hidden achievements:
  5231ebc4 and 35bcb979 (2026-12-24). Two new words wait for the
  translation batch.
  Only Steam's review summary is left, and Steam blocks it (checked
  2026-12-26).
  2026-12-29: moved to 4.0.x (user). Only Steam's review summary is left, and
  Steam blocks it.
  **Layman:** Steam and Xbox imports keep the extra details those services already send.
  Kind: implement.

- 📋 [PASS-59-877] **Museum: some Genesis accessories are listed twice.**
  Seen while adding photos: genesis/menacer-mk-1601 and menacer-1657-mk-1657;
  sega-mouse-mk-1645 and mega-mouse-1658-mk-1658; 3-button-control-pad-1650-
  1653-mk-1650 and sega-control-pad-1650; 6-button-control-pad-1470-1650-mk-1470
  and 6-button-arcade-pad-mk-1470. Check first that each pair is one product,
  and look for the same on other consoles. Merge into one entry, keeping the
  better facts. An entry the user edited or assigned must keep its links.
  **Layman:** The same Genesis pad, mouse and light gun appear twice in the museum under slightly different names.
  Kind: fix.
  Source: PASS-59-353 photo work, 2026-12-30.

- ✅ [PASS-59-878] **An open page keeps the graphics card working.**
  User, 2026-12-30: the card jumped to 99 % when the mouse moved. Measured
  on a copy with the card's own per-program counters at 1920 px: a job
  message's pulsing icon cost 22 % on the museum front page with the mouse
  still and 40 % moving; without it 0 % and 11 %. The glow round a game card
  under the mouse cost 49 %. Both stand still now. The background remover
  did not keep the card busy while it waited, but held about 4.5 GB of its
  memory; it now closes after 30 seconds instead of 120.
  **Layman:** A page left open no longer keeps the graphics card working.
  Kind: perf.
  Source: user-request-2026-12-30.

- ✅ [PASS-59-879] **The trademark line names the companies.**
  A console page names the makers of the console and its accessories; a page
  with many consoles names the best known, with the full list behind a
  button (user's choice, 2026-12-30). A 3D model with no owner listed names
  the maker. Names come from services/trademark_owners.py.
  **Layman:** The note about logos names the companies, such as Nintendo and Sony.
  Kind: enhancement.
  Source: user-request-2026-12-30.

- 📋 [PASS-59-880] **The Xbox Series X|S page in the museum has no history, facts or accessories.**
  data/museum_seed.json has no xboxseriesx entry under systems, and until
  2026-12-31 it had no controllers for it either. The pack-in pad (1914)
  now ships with its photo and 3D model. Add the console's text and
  facts, and its accessories, through the catalogue rules of PASS-59-350.
  **Layman:** Give the Xbox Series X|S museum page a history, key facts and its other controllers, as every other console has.
  Kind: feature.
  Source: session-2026-12-31 museum models.

## Desktop milestone 1 — browse and play

The first piece of the native app (Rust + Slint): the Library, console and game
pages, and launching games. Port plan phases 0 to 2
(docs/plans/PASS-59-270-native-app-port.md).

- 📋 [PASS-59-322] **Plan every part of the desktop app in full before any code is written (research, L).**
  User, 2026-11-18: once the last web update (4.0.0) is out and
  published, plan the whole desktop app before coding starts.
  Extends the existing PASS-59-270 spec and plan; it does not
  replace them. The plan must settle at least:
  - Which files hold settings, and where they live on each system.
  - Where media (box art, screenshots, videos, manuals) goes.
  - Where the museum's history goes. The museum ships with the
    releases so everyone can download it (user, 2026-11-18).
  - How to build the app efficiently (build speed, release builds).
  - How RAM, CPU and GPU stay low at all times.
  - Every other part: one section per subsystem the web app has.
  Blocked by: PASS-59-113 (4.0.0 released). Blocks: PASS-59-270
  phase 0.
  **Also decide** (user, 2026-11-21): what counts as "finished" for the
  desktop app. It ships once, as 5.0.0, with no public releases in
  stages; the milestones are stages of the work. The user may still
  rethink the 5.0.0 number.
  **Layman:** Before building the desktop app, write down exactly how every part of it will work.
  Kind: research.
  Source: user-request-2026-11-18.
  Blocked-by: PASS-59-113.

- 📋 [PASS-59-182] **A missing emulator falls back to a RetroArch that can play the game (ENHANCEMENT, S).**
  - **Report**: Tomb Raider (GBC) failed with "Emulator binary not
    found on PATH: 'mgba-qt'". The user expects RetroArch to play it.
  - **Found** (2026-10-29): gb, gbc and gba default to mGBA, not
    installed. `launch_resolver.pick_launch_mapping` already falls back
    to the player when the default does not resolve, but
    `_player_serves` needs the player's program, and RetroArch
    (RetroDB) is not downloaded yet (no `data/player/`). The user's own
    RetroArch row is never tried.
  - **Target**: (1) the error offers Get RetroArch where the player
    could serve the system; (2) consider the user's own RetroArch with
    a core for the system as a further fallback.
  - **Status**: todo.
  - **Source**: user, 2026-10-29.

  ---
  **Layman:** If a game's emulator is missing, RetroArch plays it instead.
  Kind: implement.

- 📋 [PASS-59-184] **3D box art matches the ROM's region (ENHANCEMENT, M).**
  - **Target**: a game's 3D box shows its own region's case; many
    regions' cases look different.
  - **Open**: which sources give region-tagged 3D boxes, and how the
    region is read (the `region` field, the ROM name's tags). Related:
    PASS-59-162, PASS-59-143.
  - **Status**: todo.
  - **Source**: user, 2026-10-29.

  ---
  **Layman:** A game's 3D box matches its region's case.
  Kind: implement.

- 📋 [PASS-59-191] **Sort and filter the Library by copies sold (feature, S).**
  - **Target**: a Copies sold sort option beside Critic score and User
    score (`templates/system_games.html`, `AllGamesController`, so the
    Library and system pages stay in sync), and a "has a sales figure"
    filter.
  - **Status**: todo.

  ---
  **Layman:** Sort and filter the Library by copies sold.
  Kind: implement.

- 📋 [PASS-59-193] **Best-seller badges on a game's page (feature, S).**
  - **Target**: a badge on the game page from `units_sold`: its rank
    among the system's games with a figure ("#3 best seller on SNES in
    your library"), shown only for the top 10.
  - **Status**: todo.

  ---
  **Layman:** Best-seller badges on a game's page.
  Kind: implement.

- 📋 [PASS-59-230] **Arcade flyers on the game page (enhancement, S).**
  - **Status**: todo
  - **Decided** (user, 2026-11-02): after v4.0.0.
  - **What the sources send**: ScreenScraper `flyer` (documentation only,
    in no sample seen). Check a real arcade answer before building.
  - **Pattern**: the box back (PASS-59-225) — its own column and folder,
    fill-only, and a place on the game page.

  ---
  **Layman:** Arcade flyers on the game page.
  Kind: implement.

## Desktop milestone 2 — edit and scrape

Editing games and filling them from the online sources. Port plan phase 3.

- 📋 [PASS-53-5] **Role-aware rating display in the edit form (UX, S)**
  - **Status**: planned.
  - **Problem**: the Edit form's "Technical" tab stacks all 10 age-rating
    dropdowns — ESRB/PEGI/CERO/USK/ACB/FPB/GRAC/ClassInd (`base.html:1213-1305`) —
    for every user, though almost everyone cares about one region.
  - **Plan** (per user 2026-07-03): **admin** users keep all rating boards visible
    (they curate cross-region data); **every non-admin** user sees ONLY the single
    rating system selected in their Settings (`preferred_rating_system`). Gate the
    extra boards on `current_user.role == 'admin'`; non-admins get one dropdown.
    Cross-mapping / auto-fill (`map_rating`) is unchanged — this is a display
    filter, not a data change.
  - **Est.**: S — a role check + conditional render around the rating block.
  **Layman:** The edit form shows only the age-rating boxes that matter to you.
  Kind: implement.

- 📋 [PASS-53-9] **Deep-link from scrape failure to the API-key form (UX, S)**
  - **Status**: planned.
  - **Problem**: API keys live three levels deep (Settings → Scraping → sub-tab,
    `scraping.html:7,265`), yet skipping them causes silent scrape failures whose
    fix is buried. There's no link from the failure back to the fix.
  - **Plan**: when a scrape fails for a missing / invalid key, surface a direct
    link to the API-keys sub-tab (`/settings#scraping` + sub-nav anchor). Pairs
    with the setup wizard's optional-API-key step (Pass 53.8).
  - **Est.**: S — a targeted link in the failure message / toast.
  **Layman:** A scrape that fails for a missing key takes you straight to where you enter it.
  Kind: implement.

- 📋 [PASS-59-185] **One AI Fill tool in ROM Tools, with a switch for each kind of fill (UX, M).**
  - **Target**: ROM Tools shows two AI tools today, Official Names and
    Backfill Alternate Titles. Merge them into one AI Fill with an
    on/off switch per kind, plus release dates for all regions.
  - **Status**: todo.
  - **Source**: user, 2026-10-29.

  ---
  **Layman:** One AI Fill tool, with a switch for each kind of detail it fills.
  Kind: implement.

- 📋 [PASS-59-220] **Sales figures for 8-bit games: cited numbers and period sources (enhancement, M).**
  - **Status**: todo
  - **Request** (user, 2026-10-31): a Gemini answer listed sources for 8-bit sales figures; see if it can be used.
  - **Measured 2026-10-31**: `units_sold` is empty on every Commodore 64, ZX Spectrum and Atari 5200 game in one library, and on most Atari 2600 games. Only the AI fills it, and `_build_prompt` already names Wikipedia's lists and VGChartz, with nothing for 8-bit computers.
  - **Treat the answer as leads, not data**: checked against Wikipedia, its Pitfall! and Asteroids figures differ (about 4.5m and 4.3m against 4,000,000 and 3,832,886), and Sensible Soccer is not listed for Spectrum or C64.
  - **Plan**: 1. A small shipped table of cited figures, each with its source link, starting with Wikipedia's Atari 2600 list (24 games, each row referenced; text CC BY-SA 4.0, so credit it). It fills `units_sold` fill-only, without paying for AI. 2. For 8-bit systems, add to the AI prompt: the C64 Wiki, Spectrum Computing, World of Spectrum, AtariAge and period magazines on archive.org. Keep "a published figure, never your own estimate", and accept a stated milestone only as that game's figure. 3. Show the source beside the number, with PASS-59-211.
  - **Not planned**: scraping VGChartz, forums or magazine scans; no API, and terms not checked. A forum estimate is not a published figure.
  - **Limit**: most 8-bit games have no published figure, so most stay empty, which is the true answer.

  ---
  **Layman:** Sales figures for 8-bit games, with their sources.
  Kind: implement.

## Desktop milestone 3 — tools, cheats and statistics

Everything else the web version does: long tasks, the image upscaler,
achievements and trophies, cheats, imports, ROM tools, analytics and the museum.
Port plan phase 4.

- 📋 [PASS-53-6] **ROM Tools nav link: hub vs last-visited, as a preference (UX, S)**
  - **Status**: planned (low priority — the maintainer prefers the current
    last-visited behaviour for their own use; kept as an opt-in option, not a
    forced change).
  - **Problem**: the sidebar "ROM Tools" link jumps to the last sub-tool visited
    (`base.html:840-855`) rather than the hub, so the label and destination
    disagree — disorienting for a new user.
  - **Correction** (2026-10-17): the premise is false. The link has always
    opened the hub: `navigateToRomTools` in `base.html` is defined but nothing
    calls it, in the whole git history, so the `lastRomToolsPage` script is
    dead code. A last-visited option would be new behaviour, not a
    preference over existing behaviour. The dead script was removed on 2026-11-20.
  - **Plan**: make it a user preference (Settings): "ROM Tools opens → hub /
    last-visited", defaulting to hub for new users so power users keep the
    shortcut. Small, opt-in; no behaviour forced.
  - **Est.**: S — one setting + a branch in the nav redirect.
  **Layman:** A setting chooses whether the ROM Tools link opens the tool list or the last tool you used.
  Kind: implement.

- 📋 [PASS-53-12] **Persistent inline error state for walk-away operations (UX, S)**
  - **Status**: planned.
  - **Problem**: errors from user-initiated operations surface only as ephemeral
    toasts (e.g. AI-fill error `game-modals.js:2311`). If the user walks away, the
    only record vanishes when the toast times out — no lasting indication on the
    affected item.
  - **Plan**: add a durable inline error indicator on the affected item (game card
    / job row) for scrape / AI-fill / bulk operations, complementing — NOT
    replacing — the toast system. NOTE (user 2026-07-03): toast timeouts are
    already per-category user-editable (success / info / warning / error each
    independently, `notification_timeouts`, injected `base.html:330-335`) — preserve
    that. This item adds durability; it does not change toast timing.
  - **Est.**: S — an inline error state hooked into the existing error paths.
  **Layman:** An error from a long task stays on screen until you have seen it.
  Kind: implement.

- 📋 [PASS-59-171] **Cheats for PSP games in PPSSPP (MEDIUM, S).**
  - **Status**: todo
  - Deferred from PASS-59-155 (user, 2026-10-23: not in v4.0.0).
  - The user's PSP cheat database is in `/mnt/Emulators/Cheats/Sony
    PlayStation Portable/PPSSPP` (`cheat.db`, and per-game `.ini` files
    named by game id). PPSSPP's own enable mechanism: not researched.

  ---
  **Layman:** Cheats for PSP games played in PPSSPP.
  Kind: implement.

- 📋 [PASS-59-172] **Research RPCS3 game patches as cheats (LOW, S).**
  - **Status**: todo
  - Deferred from PASS-59-155 (user, 2026-10-23: research before
    deciding; not committed to v4.0.0).
  - RPCS3 cheats are game patches in `patch.yml`, a different and
    larger format than the other emulators' cheat files.

  ---
  **Layman:** Find out whether RPCS3's game patches can work as cheats.
  Kind: implement.

- 📋 [PASS-59-173] **Cheats when a game runs in the user's own RetroArch (LOW, S).**
  - **Status**: todo
  - Deferred from PASS-59-155 (2026-10-23).
  - The user's RetroArch reads its own `cheat_database_path`; RetroDB
    would write the `.cht` there through the overrides layer
    (`services/launch_resolver.py::_retroarch_overrides`).

  ---
  **Layman:** Cheats for games played in your own RetroArch.
  Kind: implement.

- 📋 [PASS-59-180] **A game series timeline: what changed from game to game, and between regions and consoles (FEATURE, L).**
  - **Target**: a timeline of a series showing what each game changed,
    and how its regional and console versions differ, graphics too.
  - **Mockups**: HTML mockups under `docs/mockups/series-timeline/`,
    for the user to choose from.
  - **Open**: where the change data comes from (AI, scraped, typed in);
    how it ties to franchise/series fields and regional versions
    (PASS-59-106).
  - **Status**: todo.
  - **Source**: user, 2026-10-29.

  ---
  **Layman:** A timeline of a game series showing what changed from game to game.
  Kind: implement.

- 📋 [PASS-59-187] **One place to update RetroDB's RetroArch and its cores, with a dashboard reminder when they are out of date (ENHANCEMENT, M).**
  - **Ask** (user, 2026-10-29): RetroArch downloaded beside RetroDB
    needs a way to stay updated: a dedicated place to run updates, and
    a dashboard note when RetroArch has not been updated in a while.
  - **Today** (read 2026-10-29): RetroArch is pinned per RetroDB
    release (`services/player_install.py` VERSION + SHA-256); "Download
    RetroArch again" reinstalls the pin. "Update cores" in Settings >
    Emulators re-downloads cores whose buildbot CRC changed. Nothing
    says either is due. RetroArch's own Online Updater inside the
    player is untested (it would bypass `cores/installed.json`).
  - **Target**: one Updates card (beside Settings > System > Updates,
    or in Settings > Emulators) showing the installed RetroArch against
    the pin this RetroDB carries, and how many cores have newer builds;
    one button runs both. The dashboard shows a note when the pin is
    newer than the install or cores were last checked long ago.
  - **Open**: how long "a while" is; whether the core check runs
    daily like the RetroDB update check (PASS-59-169).
  - **Status**: todo.
  - **Source**: user, 2026-10-29.

  ---
  **Layman:** One place to update RetroArch and its cores, with a reminder when they are out of date.
  Kind: implement.

- 📋 [PASS-59-190] **A Sales card on the Analytics page (feature, M).**
  - **Target**: a Sales card on `templates/analytics.html` built from
    `games.units_sold`: total copies sold, a bar chart of totals per
    system, the 10 best-selling games (linked), and coverage (games
    with a figure / all games).
  - **Why**: AI Fill and Bulk AI Fill now fill sales figures; nothing
    shows them except the game page.
  - **Status**: todo.

  ---
  2026-12-14: PASS-59-343 built part of this: a Sales section on the
  Analytics page with the count of games with a figure, best sellers
  (linked) and all-console totals. Still to do: total copies sold, and
  the bar chart of totals per system.
  **Layman:** An Analytics card showing how many copies your games sold.
  Kind: implement.

- 📋 [PASS-59-192] **Sales totals by publisher, genre and decade (feature, M).**
  - **Target**: tabs on the Analytics Sales card (PASS-59-190)
    totalling `units_sold` by publisher, by genre (multi-value: a game
    counts under each of its genres, and the card says so) and by
    release decade.
  - **Blocked by**: PASS-59-190.
  - **Status**: todo.

  ---
  **Layman:** Copies sold, added up by publisher, genre and decade.
  Kind: implement.

- 📋 [PASS-59-233] **Check each ROM is a good copy against No-Intro and Redump lists (feature, M).**
  - **When**: after v4.0.0 (user, 2026-11-04).
  - **Why**: a bad dump plays wrongly or not at all, and nothing in
    RetroDB says so today. The CHD check covers CHD files only.
  - **Start from**: `services/rom_identity.py` already gives a file's
    name, size and CRC (PASS-59-217). Compare those to No-Intro and
    Redump DAT files the user supplies.
  - **Open**: where the result shows (ROM Tools, the game page, both),
    and how DAT files reach the app. Ask the user before building.
  - **Status**: todo.

  ---
  User decision 2026-12-23: the result shows in both places, ROM Tools
  for the whole library and each game page for its own game. The user
  adds the DAT files.
  From the 2026-12-26 survey: also list what is missing from a system,
  with a completion figure (Igir, RomVault), and mark lost or unreleased
  dumps so they do not count against it.
  **Layman:** Check each ROM is a good copy against the No-Intro and Redump lists.
  Kind: implement.

- 📋 [PASS-59-234] **Back up and restore each game's saves (feature, M).**
  - **When**: after v4.0.0 (user, 2026-11-04).
  - **Why**: saves live only in each emulator's folders; a lost disk or
    a bad emulator update loses them. Nothing in RetroDB copies them.
  - **Start from**: `services/player.py` names RetroArch's
    `savefile_directory` and `savestate_directory` keys; DuckStation,
    PCSX2 and the other standalone emulators keep their own folders.
  - **Open**: which emulators first, where copies go, and how many
    copies to keep. Ask the user before building.
  - **Status**: todo.

  ---
  User decision 2026-12-23: RetroArch first, other emulators after.
  Copies go to a folder the user chooses, the last 5 per game.
  From the 2026-12-26 survey: let the user name a save, preview before
  restoring, and copy the current save first so a restore can be undone
  (LaunchBox 13.27, RomM).
  **Layman:** Back up and restore each game's saves.
  Kind: implement.

- 📋 [PASS-59-236] **ROCm's roctracer aborts every GPU process at exit: find a fix that needs no copy of ROCm (investigate, S).**
  - **When**: after v4.0.0 (user, 2026-11-04).
  - **Why**: `roctracer` 6.4.0 (openSUSE build) fails an assertion in
    `hsa_support::Finalize` at exit. pytest exits 134, and a plain kill
    of a server writes a core dump of hundreds of MB.
  - **Try, in order**: a newer ROCm; keeping `libroctracer64` from
    loading; reporting it to AMD or openSUSE.
  - **Decided** (user, 2026-11-04): no fork of ROCm. Measured that day
    for this machine's gfx1032 card (run as gfx1030): the ROCm files the
    upscaler loads are 2.48 GB on disk, 534 MB packed with `xz -1`, for
    one card family only.
  - **Status**: todo.
  - **Found** 2026-11-04: installed ROCm is mixed 6.4 (rocblas from AMD's
    SLES 15.6 build in /opt/rocm-6.4.0; roctracer 6.4.0 from OBS
    science:GPU:ROCm; hip 6.4.2), and zypper shows roctracer locked.
    Tumbleweed's main repo has ROCm 7.2.0. Its librocblas5 7.2.0-10.1
    builds for gfx1031 but not gfx1032 (rpm -qlp, 2026-11-04).
    - **Idea** (user, 2026-11-04): ask openSUSE to add gfx1032 to the
    build targets, and report the roctracer abort. Test 7.2 first: a
    report against 6.4 would likely be answered "upgrade". Moving to 7.2
    must keep onnxruntime's ROCm provider working (memories
    onnxruntime_rocm_trap, rocsolver_missing). The user posts any report.
  - **Decided** (user, 2026-11-04): after v4.0.0, draft the openSUSE
    gfx1032 build-target request and test the roctracer abort on 7.2;
    show the user the report text to post.

  ---
  **Layman:** Find a fix for the graphics-card library that crashes every program using it when it closes.
  Kind: implement.

## Desktop milestone 4 — looks and languages

Themes, layouts, plugins and new languages. Port plan phase 5.

- 📋 [PASS-56-2] **Further language packs — Czech, Swedish, Thai, Vietnamese (FEATURE, L)**
  - **Target**: four more locales — **`cs` Czech, `sv` Swedish, `th` Thai,
    `vi` Vietnamese** — the next-highest-value gaps for a retro-gaming audience
    after the Pass 56.1 set.
  - **Why**: all four are widely-spoken, well-resourced for quality translation,
    all left-to-right (no RTL prerequisite, unlike Pass 43.4's Arabic), and absent
    from the current 21-language set. Suggested to and approved by the user
    2026-07-05.
  - **Plan**: identical pipeline to Pass 56.1 — `pybabel init -l <code>` →
    per-locale `{msgid: translation}` JSON → `scripts/apply_po_translations.py`
    (strict: hard-fails on any missing msgid or dropped placeholder) → `pybabel
    compile`; then the 14-entry `data/changelog.<code>.yaml` + the ~2000-line
    `templates/help.<code>.html` (copy-then-translate-prose, anchors byte-identical).
    Zero code changes — `available_locales()` auto-surfaces each new catalog in the
    Settings dropdown / validator / selector. Plural-form counts (from CLDR, set by
    `pybabel init`): `cs` 4, `sv` 2, `th` 1, `vi` 1. Would take the shipped set to
    25 languages.
  - **Verify**: `available_locales()` returns the four new codes; `pybabel compile`
    clean; `scripts/check_i18n_fresh.py` green (msgid set unchanged — locales only);
    each changelog parses at the current recent-entry count; each help file's
    `id`/`href` anchor set + Jinja-token count byte-identical to `help.html`.
  - **Status**: planned (2026-07-05). Not started; a self-contained follow-on to
    Pass 56.1 whenever the user wants the next batch.

  ---
  **Layman:** Czech, Swedish, Thai and Vietnamese translations.
  Kind: implement.

- 📋 [PASS-43-4] **RTL layout support + Arabic (MEDIUM, L)**
  - **Target**: `static/css/core/*.css`, every grid/flex layout, every
    text-align/margin-left utility.
  - **Why**: Arabic and Hebrew are RTL; the current CSS bakes
    left-to-right assumptions deep into the grid/sticky-nav system.
  - **Plan**: switch directional utilities (`margin-left/right`,
    `text-align: left`) to logical properties (`margin-inline-start/end`,
    `text-align: start`).  Add `[dir="rtl"]` overrides where logical
    properties don't reach (icons, chevrons, sortable column arrows).
    `<html dir="rtl">` driven by locale class (`app.py::select_locale` result →
    Babel `Locale.parse(code).text_direction`).  The CSS audit is the bulk:
    ~360 physical `left/right` rules, zero logical, no `[dir]` handling as of
    Pass 56.
  - **Status**: planned — **un-gated (2026-07-05).** Pass 56 shipped a **Hebrew** (`he`)
    catalog — the first RTL `.po`, so the "needs a real RTL user" gate is now met.
    Hebrew currently renders correct Hebrew *text* in the still-LTR layout; this
    pass is what makes the layout mirror properly. **Also add Arabic (`ar`) here:**
    Arabic was deliberately held out of Pass 56's translation batch precisely
    because it needs this layout work first — once RTL layout lands, adding the
    `ar` catalog (same pipeline as Pass 56: `pybabel init` → translate →
    `scripts/apply_po_translations.py` → compile) is translation-only. Scope:
    the CSS logical-property conversion (shared by `he` + `ar`) **plus** the `ar`
    catalog. Bumped priority MEDIUM (was LOW) now that a shipped RTL locale
    depends on it.
  **Layman:** Arabic, with pages laid out right to left.
  Kind: implement.

- 📋 [PASS-59-235] **TV mode: a big-text Library you steer with a game controller (feature, L).**
  - **When**: after v4.0.0 (user, 2026-11-04).
  - **Why**: RetroDB launches games, but choosing one needs a mouse and
    keyboard. No page reads a game controller today (no `getGamepads`
    in `static/js`).
  - **Open**: a separate page or a mode of the Library; which actions it
    offers (browse, details, Play). Likely needs a spec
    (`spec-format.md` §1): it spans pages, input and layout.
  - **Status**: todo.

  ---
  From the 2026-12-26 survey: when idle, show games from the library
  full screen, and start the one shown with a button (Batocera).
  **Layman:** TV mode: a big-text Library you steer with a game controller.
  Kind: implement.

## Desktop milestone 5 — the Android app

RetroDB on an Android phone: on its own, or as a companion to the PC over home
Wi-Fi, with ROMs copied to the phone. Port plan phase 6. Nothing filed here yet.

## 5.0.0 — The desktop app release

The desktop app ships once, as 5.0.0, when it is finished (user, 2026-11-21). The milestones above are stages of the work, not releases. What "finished" means is decided in the PASS-59-322 plan.

- 📋 [PASS-59-270] **Port RetroDB to a native app in Rust + Slint for Windows, Linux, macOS and Android (feature, XL).**
  - **Status**: todo
  Decisions (user, 2026-11-09): Rust + Slint; one codebase for
  desktop and Android; Android runs standalone or as a companion to
  the PC over Wi-Fi, and can copy all or chosen ROMs from the PC to
  the phone for use on the go; WebAssembly plugins; two-level themes
  (skins, layout themes); each screen keeps its state and drops its
  view. Build starts after v4.0.0 ships (PASS-59-113). Spec:
  docs/specs/PASS-59-270-native-app-port.md. Plan:
  docs/plans/PASS-59-270-native-app-port.md.

  ---
  **Layman:** RetroDB becomes a desktop and Android app instead of a web page.
  Kind: implement.

## Ideas, not planned

Considered or dropped. Kept so the reasoning is not lost.

- 🚫 [PASS-49-6] **i18n — inline-`<script>` toast/modal strings untranslatable (MEDIUM, L)**
  - **Status**: deferred — large mechanical sweep (~138 strings across ~20 templates).
  - **Lane**: templates/i18n (Lane 13).
  - **Finding**: `build_js.py` only scans `static/js/*.js`, so toast/modal string
    literals inside template inline `<script>` blocks ride neither the JS `t()`
    path nor `{{ _() }}`; they are permanently English for non-English locales and
    invisible to `pybabel extract` (`game_detail.html`, `settings.html`,
    `dashboard.html`, achievement/trophy/chd templates, …). Plus 4 constrained
    `settings.html` JS-string sites (tz/avatar/role) still want `|tojson` for
    consistency.
  - **Decision**: wrap each inline-`<script>` user-facing string in `{{ _('...') }}`
    (the `wishlist.html` pattern) and regenerate catalogs per `docs/specs/i18n.md`.
  Dropped 2026-11-20 (user): duplicate of PASS-59-278, which translates
  the page scripts.
  **Layman:** Translate pop-up text written inside page scripts.
  Kind: implement.

- 🚫 [PASS-47-5] **Buy Me A Coffee (LOW, S)**
  - **Target**: <https://buymeacoffee.com> profile.
  - **Why**: lowest-friction one-off-tip surface for users without a
    GitHub account or who don't want monthly commitment. Stripe-backed;
    recipient pays standard processing fees (~2.9% + $0.30) plus 5% BMAC
    fee.
  - **Plan**:
    1. Sign up at <https://buymeacoffee.com>; pick a username matching
       the GitHub handle (`milnet01`) for cross-platform consistency.
    2. Add the BMAC URL to `.github/FUNDING.yml` (Pass 47.6) under the
       `custom` field — BMAC isn't a natively-recognised FUNDING.yml
       platform.
    3. **Skip the BMAC "memberships" feature** — that overlaps
       Patreon/Sponsors and fragments the monthly-tier story across
       three platforms. Use BMAC strictly for one-off coffees.
  - **Status**: deferred
  Progress (2026-06-30): Parked by maintainer. Buy Me A Coffee does not support South Africa yet, so this surface can't go live regardless of code. Leave planned; revisit only if/when BMAC adds ZA payouts. GitHub Sponsors already covers the in-app/README/FUNDING donation surfaces, so nothing is blocked on this.
  Dropped 2026-11-20 (user): Buy Me A Coffee does not pay out to South
  Africa.
  **Layman:** A Buy Me A Coffee page for one-off tips.
  Kind: implement.

- 🚫 [PASS-59-131] **Scrape speed: skip a fallback source that cannot fill any field still empty (MEDIUM, M).**
  - **Status**: dropped
  - **Where**: `scraper/hybrid_scraper.py::_run_fallbacks` stops early only
    when every key of the ~40-field metadata dict is filled, including fields
    no source supplies (`edition`, `campaign`, `playtime_estimate`). So every
    enabled source is queried for every game.
  - **Do**: give each source a list of fields it can supply. Skip a source
    when none of the still-empty fields is on its list; stop the loop when no
    remaining source can add anything.
  - **Keeps**: sources still run in Settings priority order and the first
    non-empty value still wins; a skipped source could only have added
    nothing. Manual still never queries an unticked source.
  - **Risk**: a wrong capability list silently drops data. Pin each list
    with a test against the source's apply function.
  - **Progress** (2026-10-21): Dropped 2026-10-21 (user). Every image fallback (TGDB, IGDB, RAWG,
    ScreenScraper) appends screenshots with no cap, so none can be skipped
    without losing screenshots; only AI could be skipped, and it nearly
    always has an empty field. The speed-up moves to PASS-59-132 (parallel
    fetch).

  ---
  Kind: implement.

- 🚫 [PASS-59-196] **Fewer Claude web searches per game, and log how many each uses (perf, S).**
  - **Target**: lower CLAUDE_MAX_SEARCHES in scraper/scrape_ai.py from 5 to 2, and
    log each game's search count from the reply. The changelog's '5 searches, 5
    US cents' wording and test_search_is_capped_per_game move with it.
  - **Why**: nothing records real use. A system with no published sales figures
    probably spends the whole cap and finds nothing (Atari 5200 found none).
  - **Status**: dropped; declined by the user 2026-10-30.
  - **Decision** (user, 2026-10-30): declined. The limit stays at 5
    searches per game and no per-game count is logged.

  ---
  Kind: implement.

- 🚫 [PASS-59-0298] **One spelling per name: "Doom" and "DOOM" become one, and the AI gives official capitals (enhancement, M).**
  - **Why**: found 2026-11-10 (PASS-59-160 live check): case twins
    ("Doom" 14 games, "DOOM" 3) count as two entries in the filter
    window but filter together. Settings > Normalization cannot fix
    them: get_unique_values keys on lower case, so it hides twins, and
    apply_normalization skips a change that only alters capitals.
  - **Agreed** (user, 2026-11-10): (1) AI Fill asks for franchise,
    publisher and developer names with their official capitalisation.
    (2) A saved name equal to a library spelling apart from capitals
    takes the library's spelling. (3) Settings > Normalization lists
    each twin group, most-used spelling pre-selected; the user confirms
    or picks another, then Apply. Nothing changes without the user.
  - **Verify**: on a copy of the live DB, the twins list shows Doom /
    DOOM; applying one spelling leaves one entry with the summed count;
    a scrape bringing "doom" saves the library's spelling.
  - **Status**: todo.
  - **Dropped** (2026-11-10): filed twice; the counter gave this copy a
    padded id. The item is PASS-59-298.
  **Layman:** A franchise, publisher or developer spelled with different capitals shows as one name, spelled the official way.
  Kind: enhancement.
  Source: user-request-2026-11-10.
  Duplicate-of: PASS-59-298.

## Done index

Compact one-liner per landed pass.  Detail lives in git history
(`git log --grep "v2.83"` or similar), in `data/changelog.yaml`, and
in the commit messages themselves.  Listed in version order so the
landing sequence stays legible — Pass numbers reflect planning order
and may jump (e.g. Pass 17 → 16 → 23 → 19) because rows are sorted
by landed version.

LOC numbers in the historical rows below reflect the file size **at
the time the pass landed**, not the current file size.  Subsequent
edits drift the numbers; do not "correct" them — the historical figure
is the audit trail.

Finished items after 3.6.x that have no entry in the blocks above
(about 99 ids, most PASS-59 numbers before the store began) are
recorded only in git history (`git log --grep PASS-59-NNN`) and in
`data/changelog.yaml`.

### v2.83.x — Refactoring waves (Passes 2–10)

- [x] **Pass 2 (waves 1–2)** — `@handle_api_errors` decorator + `success()` /
  `error()` response-builder helpers across 14 fully-swept routes (118
  handlers, 186 jsonify migrations).  Carry-over for partial files in
  Active.  (v2.83.5–7)
- [x] **Pass 3** — HLTB service extraction; `routes/games_hltb.py` 366 → 165
  LOC + new `services/hltb_service.py` (3 classes, typed error surface).
  (v2.83.8)
- [x] **Pass 4** — `routes/maintenance.py` split: 693 → 254 LOC + three
  service modules (`rom_scanner.py`, `media_cleanup.py`,
  `game_cleanup.py`); per-field delete blocks collapsed via `_MEDIA_LAYOUT`.
  (v2.83.10)
- [x] **Pass 5** — `scraper/metadata_merger.py` split: 1293 → 1090 LOC +
  `image_dedup.py` (dHash + post-download dedup) + `metadata_normalizer.py`
  (title/ESRB/alt-titles helpers).  (v2.83.11)
- [x] **Pass 6** — `scraper_manager.py` split: 1022 → 684 LOC + `match_scorer.py` /
  `title_normalizer.py` / `scraper_cache.py`; SS result-parsing flattened
  to `_parse_ss_result` + `_pick_ss_region`.  (v2.83.12)
- [x] **Pass 7 stages 1–3** — `routes/games.py` decomposition: 1373 → 1128
  LOC; carved `game_metadata_service.py`, `achievement_linking.py`,
  `game_media_service.py`; consolidated three normalization regimes;
  unified `apply_metadata_to_game` / `apply_hybrid_metadata_to_game`
  service entry point used by all three call sites.  (v2.83.13/16/19)
- [x] **Pass 8** — `window.API` migration across 13 JS files (83 of 84
  raw `fetch` sites collapsed); bundle 312 KB → 271 KB minified.
  (v2.83.22)
- [x] **Pass 9** — scraper/ filename consistency: `scrape_metadata_igdb.py`
  → `scrape_igdb.py`, `scrape_metadata_thegamesdb.py` →
  `scrape_thegamesdb.py`; 6 import sites updated; standards §24.1
  enforced.  (v2.83.21)
- [x] **Pass 10** — template macros: 6 modal partials extracted from
  `game_detail.html` into `templates/_modals/`; 5904 → 5376 LOC (−8.9%).
  (v2.83.23)

### v2.84.x — Security + DB perf + frontend perf + tests

- [x] **Pass 11 (7 items)** — Security hardening: PBKDF2-SHA256 100k → 600k
  with migrate-on-login, `SESSION_COOKIE_SECURE` env-gate, image-upload
  magic-byte validation, rate-limits on heavy admin routes (+ 2 stale
  endpoint-name fixes), CSRF rationale doc, root-logger `SecretRedactor`
  install.  (v2.84.0)
- [x] **Pass 12 (4 of 5)** — DB perf: per-request + long-lived `PRAGMA
  optimize`, batched job progress connection, `ANALYZE` after
  `CREATE INDEX`, `RETRODB_SLOW_QUERY_MS` query log.  12.5 (FTS5)
  deferred — see Active.  (v2.84.1)
- [x] **Pass 13** — Frontend perf: streaming image downloads
  (`iter_content`), single `app.bundle.js` split into `core.bundle.js` +
  `games.bundle.js` (127 KB savings on non-games pages), per-file
  content-hash cache-busting via `static/asset_manifest.json`.  (v2.84.2)
- [x] **Pass 14 (2 of 3)** — `.pre-commit-config.yaml` (ruff + gitleaks);
  characterisation tests for `metadata_merger.py` (30 tests) and
  `bulk_scrape.py` state machine (24 tests); 145 → 199 tests total.
  14.2 (type hints) deferred — see Active.  (v2.84.3)

### v2.85.x–v2.95.x — A11y, observability, headers, image, ops, migrations, ETag/gzip, CI, input hardening, multi-user

- [x] **Pass 15 (5 items)** — A11y round 1: skip-link, `ModalFocusTrap` (15
  call sites), theme contrast audit (`scripts/audit_contrast.py` +
  `docs/theme_contrast.md`; bladerunner contrast bumped 2.80 → 5.10:1),
  redundant ARIA sweep, keyboard-shortcut overlay refactor.  (v2.85.0)
- [x] **Pass 17 (3 items)** — Observability: `/health` + `/ready` probes,
  request-ID correlation via `setLogRecordFactory`, slow-request logging
  (`SLOW_REQUEST_MS`).  (v2.86.0)
- [x] **Pass 16 (4 items)** — HTTP security headers: drop `X-XSS-Protection`,
  add CSP **Report-Only** (per-request nonce via `secrets.token_urlsafe`),
  add `Permissions-Policy` (11 sensors/APIs), env-gated `Strict-Transport-Security`.
  Enforcing flip tracked as FU.1.  (v2.87.0)
- [x] **Pass 18 (3 items)** — Image pipeline: WebP on ingest
  (`RETRODB_IMAGE_FORMAT` + `finalize_downloaded_image`),
  `loading="lazy" decoding="async"` on every card/grid `<img>`, responsive
  `srcset` + `_make_responsive_variants`.  Grid-card srcset → FU.2.
  (v2.88.0)
- [x] **Pass 23 (9 items)** — Correctness bugfixes from 2026-04-23 review:
  scraper-manager AttributeError fix, RAWG fill-only alignment, rating
  cross-map dedup, set-iter ordering, source=rom paren fix, manuals path
  divergence, GIF animation preservation, `config.example.py` resync,
  hybrid-scraper test pin.  (v2.88.1)
- [x] **Pass 19 (8 items)** — Operational resilience: SQLite online backup
  API + integrity check, SIGTERM/SIGINT graceful shutdown, backup rotation
  (`MAX_BACKUPS`), bulk-scrape swap/demote race fix, MuseumGenerateJob
  brought up to persistence contract + dedup, `JOB_HISTORY_RETENTION_DAYS`
  sweep, `atomic_write_json` for settings, PSN ALTER table-existence
  guard.  (v2.89.0/2.90.0)
- [x] **Pass 20 (2 items)** — Versioned schema migrations: `services/migrations/`
  framework with `PRAGMA user_version`; `database_init.py` 647 → ~115 LOC;
  3 migrations seeded (baseline, normalize_genres, normalize_pegi);
  standards doc §25 added.  (v2.91.0)
- [x] **Pass 21 (2 items)** — Request-level caching: weak ETag on
  `/api/games/card-data` keyed on `MAX(updated_at)` (migration 004 +
  triggers); `compress_response` gzip after_request hook.  (v2.92.0)
- [x] **Pass 22 (8 items)** — CI/CD hardening: dependabot config, `pip-audit`
  in CI, `pytest-cov` reporting, py 3.12+3.13 matrix, semgrep wired to
  `.semgrep.yml`, signed release artifacts (cosign + SLSA + SBOM),
  destructive-endpoint coverage (landed alongside Pass 24), lockfile-drift
  test.  (v2.93.0/2.95.0)
- [x] **Pass 25 (9 items)** — Input hardening / SSRF / size caps: ES-DE
  path-traversal guard, `/api/reports` system-folder whitelist, museum
  Bing-search SSRF (`_is_public_https_url`), museum upload size cap, CLZ
  PDF page cap + scoped dup check, `MAX_VIDEO_SIZE`, response size caps
  on scraper image downloads, `MAX_LIST_ROWS` on list endpoints,
  Flask-Limiter rules on 5 expensive endpoints.  (v2.94.0)
- [x] **Pass 24 (8 items)** — Multi-user authn/authz: passwordless-editor
  bypass closed, `session.clear()` on auth boundary, force-password-change
  middleware pinned, password min 8 → 12 + change-endpoint rate-limit,
  11 destructive endpoints raised to `@editor_required`, Xbox OAuth state
  param, token JSON `0o600`, `SecretRedactor` label-gated token pattern.
  (v2.95.0)

### v2.96.x–v2.99.x — Scraper HTTP, multi-user data ownership, a11y round 2, bugfixes

- [x] **Pass 26 (5 items)** — Scraper HTTP uniformity & API-key hygiene:
  ScreenScraper + RetroAchievements through `base_scraper`, Gemini key
  out of querystring, AI circuit-breaker at call site, unified 5xx retry
  policy, mask API keys on settings GETs.  (v2.96.0)
- [x] **Pass 28 (6 items)** — A11y round 2: `<label for=>` association
  (87 sites), `ModalFocusTrap` on template-local modals, drop positive
  `tabindex` from `_modals/edit_modal.html`, skip-link verification,
  `prefers-reduced-motion` kill-switch on theme canvas, `aria-live="polite"`
  on notifications + loading containers.  (v2.97.0)
- [x] **Pass 27 (3 items)** — Multi-user data ownership round 1: `owner_id`
  on tags / lists / wishlist (migration 005), per-user PSN/Xbox tokens
  (migration 006), platform sync jobs scoped to user.  (v2.98.0)
- [x] **Pass 30 (10 items)** — Correctness bugfixes from 2026-04-24 review:
  fresh-install owner_id ordering, `scrape_history` fallback UPDATE
  removed, IGDB `themes` orphaned key removed, IGDB+TGDB
  `apply_metadata_to_game` COALESCE wrap, dashboard Resume 400s for 3
  job types, SIGTERM `cancelled` → `interrupted` for recovery banner,
  UTC datetime in bulk_scrape, `exc_info=True` in
  `handle_internal_error`, analytics cache invalidation gaps wired,
  TGDB `download_image` rename to disambiguate.  (v2.98.1)
- [x] **Pass 31 (9 items)** — Multi-user data ownership round 2: `user_id`
  on `psn_games` / `psn_trophies` (migration 007), `user_id` on
  `game_achievement_progress` + `steam_achievements` + `xbox_achievements`
  (migration 009), `user_id` on `collector_trophies` (migration 008),
  per-user Steam/PSN sync credentials, owner-scoped + role-gated PSN
  mutation endpoints, role-gated CLZ PDF import, `@editor_required` on
  `POST /game/<id>` write actions, `oauth_state_xbox` cleared across
  login boundary.  (v2.99.0)

### v3.x — Multi-user round 3, frontend defense, auth round 2, data integrity, a11y round 3

- [x] **Pass 32 (15 items)** — Input hardening round 2: filesystem-path
  validation in `api_update_paths`, per-key validators on
  `api_update_all_settings`, `api_restore` close-pool + delete-WAL/SHM,
  `clean_missing_roms` single-txn batched writes, `api_rename_rom` ROM-
  root jail, SSRF gate on `base_scraper.download_image` + media downloads,
  museum SSRF DNS-rebinding pin, CLZ PDF per-cell size cap, atomic
  image-pipeline writes + Pillow FD-leak fixes, format-vs-extension
  validation on image upload, consistent `safe_path` across media helpers,
  `api_games_bulk_edit` field names through `safe_column()`, escape
  user-controlled values in AI prompts, response-size caps on AI + RA
  HTTP, HTTP response hardening in metadata_merger image/video downloads.
  (v3.0.0)
- [x] **Pass 29 (5 items)** — Frontend defense in depth round 1: escape
  user-derived strings in `innerHTML` sinks, CSRF token propagation in
  `API.post` / `API.postForm` (lands with Pass 24 backend CSRF
  middleware), consolidate duplicate keyboard handlers + enforce
  focus-trap stacking, `try/catch` around `JSON.parse` of `localStorage`,
  `AbortController` on search-style API calls.  (v3.1.0)
- [x] **Pass 33 (11 items)** — Auth & session hardening round 2: `ProxyFix`
  env-gated, `safe_filename` on avatar upload, length-check `new_password`
  in `api_update_user`, force password change after admin reset, session
  rotation on password change, full `session.clear()` on logout, require
  Pillow for avatar upload, surface new CSRF token in login response,
  rate-limiter cleanup efficiency, `SecretRedactor` dict/bytes args,
  redact credentials in scraper INFO logs.  (v3.2.0)
- [x] **Pass 34 (7 items)** — Response envelope + observability round 2:
  `app.py` routes via `@handle_api_errors` + `success()` / `error()`,
  `inject_config` cache scraper_settings.json by mtime, delete zombie
  log helpers, rate-limiter view-function lookup hard-fail, log-rollover
  on UTC boundary, `asset_url` double-registration fix, observability on
  mutations in game routes.  (v3.2.0)
- [x] **Pass 35 (5 items)** — Data integrity & backup hardening: backup
  destination `chmod 0o600` + fsync file + parent dir, `atomic_write_json`
  fsync parent directory, `PRAGMA foreign_keys = ON` in migration
  connection, `journal_mode=WAL` / `journal_size_limit` moved to init,
  guard legacy `ensure_user_tables` ALTER blocks via
  `_add_column_if_missing`.  (v3.3.0)
- [x] **Pass 36 (10 items)** — Frontend defense in depth round 2: `escAttr`
  rewritten for JS-string context, escape system name + slug in
  `settings-page.js`, escape controller image filename in `museum.js`,
  escape log-viewer dynamic fields, migrate remaining
  `JSON.parse(localStorage.getItem(...))` sites, AbortController on
  `performGlobalSearch`, `DOM.create()` defaults to `textContent`,
  consolidate six document-level `keydown` handlers, `Storage.clearAll`
  prefix-list sync, notification container aria-live severity split.
  (v3.3.0)
- [x] **Pass 37 (7 items)** — Accessibility round 3: `<label for=>` on
  composite fields, focus trap on PSN trophies modals, reduced-motion
  kill-switch for canvas effects, `rel="noopener noreferrer"` on
  `target="_blank"`, heading hierarchy fixes, `aria-live` status regions
  on flash messages, promote hardcoded colors into variables.  (v3.4.0)
- [x] **Pass 40 (16 items)** — Tier-1 indie-review sweep (2026-04-24
  14-agent review): chdman_path RCE validator + admin gate (40.1),
  CHD convert/verify path traversal (40.2), archive-scanner m3u admin
  gate + per-entry safe_path (40.3), Steam achievements user-scoping
  IDOR (40.4), ETag cache-bleed user-id discriminator (40.5), players
  fill-only invariant + `normalize_players_value` (40.6), TGDB image
  download SSRF gate (40.7), museum job preserves failed status (40.8),
  ImageResizeJob persistence + lock discipline (40.9), shutdown-aware
  rate-limit sleeps across 5 jobs (40.10), CHD conversion atomic + verify
  wired (40.11), toast-controller XSS on system_name (40.12), showModal
  opt-in HTML via options.allowHtml (40.13), PSN trophy-detail
  game-link search XSS (40.14), `download_image` atomic + stale-clear
  race fix (40.15), `docs/PROXY-DEPLOY.md` authored for
  RETRODB_TRUST_PROXY trust contract (40.16).  (v3.4.1 — v3.5.0)
- [x] **Pass 41.1 (3 items)** — Tier-2 auth hygiene: `login_required`
  5-name allow-list bypass dropped, `api_change_password` rate bucket
  re-keyed to `(ip, user_id)` (isolated from `/api/login` and per-user),
  `count_stale_password_hashes()` startup sweep with `logger.warning`
  for active users below the OWASP PBKDF2 floor.  (v3.5.1)
- [x] **Pass 44 (multi-emulator launch — MAJOR FEATURE, 20 sub-tasks)** —
  ▶ Play button on game detail launches games via the right emulator
  (RetroArch with the right core for libretro platforms, DuckStation /
  PCSX2 / RPCS3 / Dolphin / mGBA / melonDS / Citra / PPSSPP / Cemu /
  ScummVM / MAME for standalones).  Schema: migration 010 +
  `emulators` / `system_emulators` tables + 12 emulator + 25 system-mapping
  seed.  New `Player` role + `launch` / `track_progress` permissions.
  Service layer: `services/launcher/` Protocol + LocalLauncher (Popen,
  TERM/KILL escalation, stderr tail) + ProcessRegistry (in-memory, GC TTL).
  `services/launch_resolver.py` turns game_id into argv via
  per-game-override → system-default → fallback chain, RA-special-cased
  for binary + cores dir, token-wise template substitution (no shell
  injection), ROM-path scan-root validation.  Routes: `routes/launch.py`
  (4 endpoints), `routes/emulators.py` (registry CRUD + admin page at
  `/settings/emulators`), `routes/launch_settings.py`
  (`/api/settings/retroarch/detect` probe).  UI: Play button (Jinja
  `has_perm`-gated), Launch section in edit-game modal, Settings →
  Emulators admin page (cyberpunk-themed), floating "now playing"
  indicator with kill popover.  94 new tests across 12 files (607 total,
  was 513).  (v3.6.0)

### v3.5.x — Tier-2 hardening + indie-review-2026-04-25 + refactor wave + CI hardening

The v3.5 line landed the bulk of Pass 41 (tier-2 hardening), Pass 45
(indie-review 2026-04-25 — 20 sub-items), Pass 38/42 (refactor +
consolidation waves), Pass 39 (CI/CD hardening round 2), Pass 46.1/46.2
(vendor third-party assets + pip pin refresh), and partials of Pass
43 (i18n) and Pass 47 (open-source flip prep). Per-version detail is
in `data/changelog.yaml`; per-pass detail is in the Active section of
this file. Each landed-in-v3.5.x pass is annotated with the version
in its **Status** line; `grep "done (v3.5" roadmap.md` enumerates all.

- [x] **Pass 41.2–41.14** — Tier-2 hardening across all 14 subsystems
  (auth, database, app bootstrap, scraper orchestration, scraper
  adapters, jobs, OAuth/trophy parser, achievements/trophies, game
  routes, settings/maintenance/tools, museum, frontend JS, templates
  /a11y, image/media).  See Pass 41.1–41.14 entries above and
  `tests/test_pass41_security.py`.  (v3.5.1 – v3.5.14)
- [x] **Pass 45.1–45.20** — Indie-review 2026-04-25 sweep (post-Pass-41
  cross-cutting themes T1–T14).  See Pass 45.x entries above; tests
  at `tests/test_pass45_security.py`.  (v3.5.15 – v3.5.33)
- [x] **Pass 46.1 + 46.2 + 46.3 part 1** — Vendor Chart.js + 17 WOFF2
  + pip pin refresh (6 packages) + PyInstaller spec scaffolding.  See
  Pass 46.x entries; tests at `tests/test_pass46_*`.  (v3.5.35 –
  v3.5.39)
- [x] **Pass 38 + Pass 42 refactor waves** — `apply_hybrid_metadata`
  partial extraction, scraper-settings consolidation, `installer_core.py`
  extraction, Jinja-macro extraction, removed `app.bundle.js` from
  installers, dead-code sweep, migration-helper dedup, global window
  error/unhandledrejection handler, RA 401 observability, settings.html
  split deferred.  See Pass 38.x / 42.x entries.  (v3.5.41 – v3.5.65)
- [x] **Pass 39.1–39.12** — CI/CD hardening round 2: SHA-pin actions,
  explicit `permissions:`, hard-fail pip-audit + semgrep, hash-locked
  `requirements.lock`, Dependabot lockfile regen workflow,
  env-configurable `STAGING_DIR`, multidisc-scan rate limit, gitleaks
  allowlist for test fixtures, `usedforsecurity=False` MD5/SHA1,
  gitleaks regex allowlist for Claude model literals, re-pin notes,
  Dependabot label scaffolding.  (v3.5.40 / 2026-05-02 dated entries)
- [x] **Pass 47 partials** — Pre-publish hygiene sweep + repo
  visibility flip prep (Pass 47.1–47.2 in flight as of v3.6.x).

### v3.6.x — Multi-emulator launch + test-suite audits + dependency bumps + small fixes

- [x] **Pass 44** — Multi-emulator launch (see entry above).  (v3.6.0)
- [x] **Test-suite audits + hot-fixes + UX fixes + bonus stats opt-in
  + project-path migration follow-through + AMD ROCm helper script**
  — three test-suite audit fix-passes resolving 119 + 100 + 133 raw
  findings (v3.6.8 / v3.6.9 / v3.6.14); two hot-fixes (HLTB endpoint
  `/api/find`→`/api/bleed`, scan 4xx when `rom_path` unset) (v3.6.10–
  v3.6.11); UX fix-pass (v3.6.12); CLAUDE.md staged-tree workflow
  note (between v3.6.13 and v3.6.14); dependency bumps (requests /
  onnxruntime / numpy) (v3.6.13).  See `data/changelog.yaml` for
  per-version detail.  (v3.6.1 – v3.6.14)
- [x] **Pass 47.1** — pre-publish hygiene sweep: gitleaks-all clean
  (0 leaks / 203 commits); every excluded path `git log --all` empty;
  one stray Inkscape host-path stripped from `static/images/systems/cps.svg`;
  `SECURITY.md` authored; `.github/ISSUE_TEMPLATE/` + `PULL_REQUEST_TEMPLATE.md`
  authored; README adds a Status line and a Support-development section
  pointing at GitHub Sponsors. Items 7-screenshots and 8-repo-metadata
  deferred to a maintainer-curation step and Pass 47.2 respectively.
  (v3.6.15)
- [x] **Pass 38.4** — Jinja macros + select-filter modal partial:
  `_macros/breadcrumb.html` (`breadcrumb(items)`; 11 templates
  converted), `_macros/sticky_subnav.html` (`tab_subnav` /
  `subnav_link`; all 6 settings subnav blocks converted),
  `_modals/select_filter_modal.html` ({% include %} partial for
  `all_games.html` + `system_games.html`). Pass 10 closed
  substantively. Suite 1015 → 1039 (+24). (v3.6.16)
- [x] **Pass 38.6** — Split `settings.html` by tab: six panels
  extracted into `_settings_tabs/{account,library,scraping,data,
  customization,system}.html`; shell shrank 7,368 → 5,201 lines.
  Three pre-existing source-grep tests widened via new helper
  `tests._util.read_settings_with_partials()`. Suite 1039 → 1084
  (+45). (v3.6.17)
- [x] **FU.2** — Grid-card boxart srcset: `boxart_dir_listing()`
  request-scoped scandir cache + `boxart_srcset(filename, existing=…)`
  batch mode (no per-card PIL width read); `build_game_card()` emits
  `boxart_srcset` / `boxart_3d_srcset`; `renderGameCard()` clears
  `srcset`/`sizes` in the 3D→2D `onerror` fallback. (v3.6.18)
- [x] **FU.3** — Bulk JPEG/PNG → WebP migration endpoint:
  `services/jobs/webp_migrate.py::WebPMigrateJob` (singleton
  `webp_migrate_job`); `POST /api/maintenance/convert-to-webp/
  {start,status,cancel}` in `routes/maintenance.py`. Worklist covers
  boxart / boxart_3d / fanart / screenshots; manuals + gifs skipped;
  pre-flight disk-space precheck (refuse if `free < 2 × in_scope_bytes`);
  resumes by adopting existing `.webp` siblings; wipes legacy
  `-sm.jpg` / `-md.png` and re-runs `_make_responsive_variants`
  after each conversion. (v3.6.19)
- [x] **FU.1 phase A** — CSP enforcing prep: every inline `onclick=`
  on dialog controls migrated to event-bound listeners + `csp_nonce`
  wired through `base.html`. Phase B (flip CSP to enforcing mode) and
  Phase C (remove `unsafe-inline`/`unsafe-eval`) still active. (v3.6.20)

---

<a id="scope-notes--considered-and-dropped"></a>

## Scope notes — considered and dropped

The following were considered during this planning round and intentionally
not added to the roadmap. Document here so they don't keep re-appearing.

- **Flask-Talisman**: replaces 4-8 lines of manual header setting with a
  dependency. Not worth it.
- **Flask-Migrate / Alembic**: requires SQLAlchemy adoption, which RetroDB
  explicitly doesn't use (raw SQL is part of the design). Pass 20 uses the
  suckless PRAGMA-user_version pattern instead.
- **Progressive Web App / service worker**: no offline story for a
  localhost ROM manager. Adds maintenance burden for zero user benefit.
- **Docker image / container**: `setup.sh` + `install_gui.py` already
  target bare-metal installs. A container would add a distribution surface
  without simplifying anything for current users.
- **API versioning / OpenAPI spec**: API is internal to the app. No
  external consumers to break.
- **Feature flags**: single-user app — no gradual rollouts needed.
- **Python 3.13 free-threaded build**: research confirmed single-threaded
  Flask perf regresses 30-50% in free-threaded mode. Actively avoid — pin
  to the GIL build.
- **Sentry / error tracking SaaS**: exfiltrates stack traces and request
  context to a third party. Local log files are the right place for a
  self-hosted app. Covered by Pass 17.3 instead.
- **Prometheus `/metrics`**: no scraper. Local `/health` + `/ready`
  (Pass 17.1) covers the actual need.
- **Distribution / portfolio website** (per-user landing page hosting
  RetroDB and the user's other apps with download links + donation
  CTAs): a separate, multi-app effort outside RetroDB itself. Tracked
  at the user's portfolio level, not in this roadmap. Pass 47 covers
  donation surfacing inside the RetroDB repo + app — the landing site
  comes later, host TBD (Cloudflare Pages / Netlify / GitHub Pages /
  Vercel are all viable for a static multi-app site). Mentioned here
  so the Pass 47 scope stays sharp and the website doesn't get
  retrofitted into a RetroDB-shaped pass.

---

## Audit hygiene

The 2026-04-21 ants-audit run produced 228 raw findings with only ~3
actionable (~1.3% signal rate).  The remediation belongs on the
**audit-tool side**, not in this project — it's about teaching the
audit tool to respect calibration files that already exist here
(`.semgrep.yml`, `pyproject.toml`'s ruff S-code ignores, `.gitleaks.toml`).

Those recommendations are captured in a standalone document intended
for the Claude Code session maintaining the `/audit` skill:
**`audit_hygiene.md`** (repo root).  That file is portable — it can be
handed to the audit-tool maintainer without any RetroDB-specific
context.

---

<a id="periodic-independent-review"></a>

## Periodic Independent Review

The 2026-04-23 multi-agent sweep that surfaced Passes 23-29 is the
counterweight to the "author marks own homework" problem: an agent that
wrote the code can't write tests that meaningfully vet it, because the
tests encode the same (possibly wrong) understanding.  Dispatching
multiple independent agents — each seeing only a subsystem's code + the
project docs, *not* seeing the orchestrator's prior reasoning — produces
fresh-eyes findings at full-codebase scale.

### Cadence

Re-run the multi-agent sweep:

1. **Every 5 landed passes**, or
2. **Before any minor version bump** (`x.N+1.0`), or
3. **After an architectural change** that touches >3 subsystems
   (migration, auth model change, DB schema reshape).

Whichever comes first.

### How to run

Run the sweep with the `review-code` skill over the source and the
`review-tests` skill over `tests/`. Each skill carries its own reviewer
brief, and each lane reads its files whole. Give it this partition, the
one the 2026-11-04 and 2026-11-09 sweeps used. Put a new file in the
lane that owns its subject. Split a lane when its files will not fit one
careful read; split a big file by concern, on function or block
boundaries.

**Python**

1. **Auth & security** — `services/{auth,security,log_redactor,ssrf,path_browser,platform_tokens,ra_sign_in,ra_standalone}.py`, `routes/auth.py`
2. **Database & schema** — `services/{database,database_init,atomic_io}.py`, `settings_manager.py`, `services/migrations/**`
3. **Scraper orchestration & metadata** — `scraper/{scraper_manager,hybrid_scraper,metadata_merger,metadata_normalizer,match_scorer,title_normalizer,scraper_cache,image_dedup,service_limits}.py`, `services/{game_metadata_service,normalization,field_sources,release_dates,version_groups}.py`, including the mapping tables in `normalization.py`
4. **Per-source scrapers, A** — `scraper/{base_scraper,scrape_igdb,scrape_thegamesdb,scrape_rawg,scrape_screenscraper,ss_regions}.py`, lookup tables included
5. **Per-source scrapers, B** — `scraper/{scrape_esde,scrape_ai,retroachievements,hltb_lookup}.py`, `services/ai_fill.py`, lookup tables included
6. **Platform imports** — `routes/{platform_import,steam_achievements,xbox_achievements,game_imports}.py`, `scraper/{scrape_steam,scrape_xbox,trophy_parser}.py`, `services/playtime.py`, `services/jobs/{platform_sync,psn_keepalive,psn_refresh}.py`
7. **Image pipeline** — `services/{image_utils,game_media_service,media_cleanup,screenshot_fit,box_faces,upscale_queue}.py`, `services/jobs/{image_resize,webp_migrate}.py`
8. **Background jobs** — every other `services/jobs/*.py`, `services/apply_progress.py`
9. **Game routes** — `routes/games*.py`, `routes/{versions,ai_fill_bulk}.py`, `services/{game_query,hltb_service,rpcs3_compat}.py`
10. **Maintenance, settings, systems, reports routes** — `routes/{systems,maintenance,settings,scraper,bulk_scrape,controllers,reports,mame_names}.py`
11. **ROM scanning & validators** — `services/{rom_scanner,game_cleanup,rom_identity,rom_tools_validators,settings_validators,scraper_settings_validators,mame_names,disc_serial}.py`, `scraper/{scan_roms,rom_tools}.py`
12. **Collections, museum, imports** — `routes/{collections,museum,bonus_discs,clz_import}.py`, `services/wishlist_scraper.py`
13. **Achievements, trophies, tools** — `routes/{achievements,trophies,collector_trophies,ra_sync,scrape_logs,tools}.py`, `services/achievement_linking.py`
14. **Core app** — `app.py`, `config.example.py`, `server_port.py`, `log_manager.py`, `platform_utils.py`
15. **Shared utilities & i18n** — `services/{api_helpers,template_filters,formatters,game_utils,analytics,assets,i18n,i18n_labels,service_stop_text}.py`
16. **Launch, cheats, updater** — `updater_apply.py`, `services/{updater,cheats,launch_resolver,player,player_install,retroarch_command}.py`, `routes/{launch,cheats,updates}.py`
17. **Emulator settings** — `services/launcher/*`, `services/{player_cores,standalone_settings,emulator_adapters,emulator_seeder,disc_files}.py`, `routes/{launch_settings,emulators}.py`
18. **Worker processes** — `services/{upscale_worker,rembg_worker,gpu_env}.py`

**JavaScript and templates** (templates under `templates/`, scripts under `static/js/`)

19. **Core JS** — `utils.js`, `main.js`, `global-search.js`, `theme.js`
20. **Shell & jobs** — `toast-controller.js`, `launch-indicator.js`, `game-launch.js`, `apply-progress.js`, `updates.js`, `base.html`, `_macros/*`, `_changelog_entries.html`, `changelog.html`
21. **Game JS & modals** — `game-modals.js`, `game-box-faces.js`, `game-cheats.js`, `game-emulator-settings.js`, `manual-reader.js`, `box-viewer.js`, `versions.js`, `ra-sign-in.js`, `_modals/*`
22. **Game page** — `game_detail.html` markup and inline script
23. **Library** — `all-games-controller.js`, `filters.js`, `bulk-scrape.js`, `bulk-edit.js`, `game-list.js`, `ai-fill-bulk.js`, `all_games`, `system_games`, `_bulk_edit_modal`, `_bulk_scrape_modal`, `ai_fill_bulk`, `compare_games`
24. **Collections pages** — `lists`, `list_detail`, `wishlist`, `tags`, `museum.js`, `museum`, `museum_system`, `versions_review`, `mame_names`, `mame-names.js`
25. **Settings page** — `settings.html` inline script, `settings-page.js`
26. **Settings tabs & sign-in** — `_settings_tabs/*`, `settings_emulators.html`, `emulators-settings.js`, `setup`, `login`, `force_change_password`
27. **ROM tools pages** — `rom-tools.js`, `rom_tools_hub`, `rom_tools_settings`, `archive_scanner`, `chd_verify`, `chd_converter`, `multi_disc_organizer`
28. **Maintenance pages** — `duplicate_finder`, `screenshot_dedup`, `screenshot_review`, `hltb_review`, `logs.html`, `log-viewer.js`, `game_imports`
29. **Achievements pages** — `achievements.js`, `achievements_system`, `achievement_game`, `steam_*`, `xbox_*`, `collector_trophies`, `achievements_ra_empty`
30. **Trophy pages** — `psn_trophies`, `psn_trophy_detail`, `local_trophies`, `local_trophy_detail`
31. **Analytics & reports** — `analytics.html`, `reports.html`
32. **Dashboard, systems, help** — `dashboard.html`, `systems.html`, `help.html`

**CSS** (under `static/css/`)

33. **CSS foundation** — `core/*`, `components/*`, `layout/*`, `effects/*`, `utilities.css`
34. **CSS pages** — `pages/*`, plus the inline style block in `settings.html`
35. **CSS features** — `features/*`, plus the inline style block in `game_detail.html`

**Tooling**

36. **Build, install, CI** — `build_*.py`, `install.py`, `install_gui.py`, `installer_core.py`, `scripts/`, `pyproject.toml`, `.semgrep.yml`, `.gitleaks.toml`, `.pre-commit-config.yaml`, `.github/workflows/*`

**Tests** go to `review-tests`: `tests/`, whole files, packed in name order.

**Not reviewed:** generated output (`core.bundle.js`, `games.bundle.js`, `main.min.css`, `services/js_i18n_strings.py`), vendored code (`static/js/vendor/`), and the translated help copies (`help.<locale>.html`). `static/css/main.css` is not in `build_css.py`'s `CSS_ORDER`, so nothing builds or loads it.

The harness runs at most 20 helpers at once, so the lanes go in waves.

### Triage rules

- Any **CRITICAL runtime bug** across two or more reports → land as the
  next pass.
- **Security findings** → weight against the "single-user localhost"
  threat model documented below; HIGH on SaaS ≠ HIGH here.
- **Consistent drift between CLAUDE.md and code** → either fix the code
  or fix the doc; don't let the claim stand unverified.
- **Findings already on the roadmap** → skip (acknowledge + link to the
  existing pass, don't duplicate).

The resulting triage lives as new numbered passes inserted before the
follow-ups section (see Passes 23-29 for a worked example).

---

## Notes

- Refactor passes that touch `services/*.py` or `scraper/*.py` must run
  `python3 -m pytest` (per CLAUDE.md workflow rule #4).
- Each pass should be its own patch version bump + changelog entry — they
  are behaviour-preserving by design, so `x.y.Z+1` is appropriate.
- Update this file (tick items, add notes) as work lands.
- **Severity calibration** for security items uses the single-user
  localhost threat model documented in `.semgrep.yml`.  Items that would
  be HIGH on a public-facing SaaS (e.g. CSRF, cookie flags) are LOW here;
  see §22 of the design standards doc.
- **Online sources** cited in specific passes are captured at time of
  writing (2026-04-21).  If >6 months old when you pick up the work,
  re-check OWASP / CVE databases for newer guidance.
