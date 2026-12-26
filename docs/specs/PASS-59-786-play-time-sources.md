<!-- ants-spec-format: 1 -->
# PASS-59-786 — Play times from IGDB and RAWG, and typed in by hand

**Status:** built (2026-12-21).
**Kind:** fix.
**Source:** ROADMAP PASS-59-786 (live check and user decision 2026-12-21).

Layman: games get play times again, from IGDB first and RAWG second, both of
which allow programs to ask. You can also type times in yourself. The page
always says where a time came from, with a link to RAWG when the time is
RAWG's.

## 1. Goal

Every play-time lookup (one game, the title search, the bulk job, the review
queue) gets its answer from IGDB's `game_time_to_beats`, then RAWG's
`playtime`, and never from HowLongToBeat. An editor can type the three
times by hand in either edit window. Every page that shows a time says which
source it came from.

## 2. Problem

1. howlongtobeat.com answers every request, `/api/search/site/init`
   included, with a JavaScript "Client Challenge" page (checked live
   2026-12-21). `scraper/hltb_lookup.py::_get_auth_token` gets no token, so
   `lookup_playtime` finds nothing for any game.
2. There is no way to enter a time by hand: the edit window's Quick tab
   (`templates/_modals/game_edit_modal.html`) only runs an HLTB lookup, and
   `templates/_modals/edit_modal.html` has no play-time field.
3. `games` records no source for `playtime_estimate`, so a page cannot
   credit one.

Measured 2026-12-21 on the user's library (`sqlite3 -readonly
database/roms.db "select count(*), sum(igdb_id is not null),
sum(playtime_estimate is not null and playtime_estimate!='') from games"`):
11954 games, 5561 with an IGDB id, 4511 with a stored time.

## 3. Scope decisions (agreed with the user)

- **IGDB first, RAWG when IGDB has no time, hand entry, HLTB off** (user,
  2026-12-21, roadmap body). Getting past HLTB's challenge is not attempted.
- **RAWG's credit link wherever its figure shows** (user, 2026-12-21). The
  sidebar credit in `templates/base.html` stays as well.
- Author's choices:
  - IGDB's three figures map onto the three stored keys: `hastily` → Main,
    `normally` → Main+Extras, `completely` → 100%. A missing figure is
    left out, as today.
  - IGDB figures are shown as IGDB reports them, even when `completely` is
    less than `normally` (IGDB game 358 reports normally 37013 s, completely
    7548 s from 9 reports, probed 2026-12-21). The number of reports is
    shown beside them, so a figure from few reports reads as rough.
  - RAWG's one figure is an average over its users, not a story time, so it
    is stored under its own key, `Average`, and shown as "Average".
  - Existing HowLongToBeat times stay, credited to HowLongToBeat.
  - The visible name "HLTB" becomes "Play time" in every label, button,
    toast and help section. Code names (`/api/hltb-*`, `HLTBManager`,
    `hltb_bulk`, `hltb.css`, the `hltb_*` columns) stay (§8).

## 4. Design

### 4.1 Lookup: `scraper/playtime_sources.py` (new)

`lookup_playtime(game_title, system_folder=None, year=None,
alternate_titles=None, raise_unavailable=False, igdb_id=None)` keeps the
signature of `scraper/hltb_lookup.py::lookup_playtime` plus `igdb_id`, and
returns the same dict (`match_name`, `match_platform`, `confidence`,
`main_story`, `main_plus_sides`, `completionist` in hours,
`platform_mismatch`, `choices`, `search_term_used`,
`matched_via_alternate`, `release_world`), with `game_id` and `players`
carrying the source's game id and report count, plus a new `source`
(`igdb` or `rawg`). Every caller in `services/hltb_service.py` and
`services/jobs/hltb_bulk.py` imports this one instead, so the review queue,
confidence rules and bulk classification keep working unchanged.

Order, stopping at the first answer with at least one figure. A title-search
hit (steps 2 and 3) is dropped when `may_be_same_game` says it is another game:
it scores under `TITLE_FLOOR` and neither title is the other without its
subtitle. When a title search finds a near-exact title, only near-exact
candidates are considered, with or without times: a lesser match never lends
its times to a game whose own entry has none.

1. **IGDB by id.** When the game has `games.igdb_id`, one request:
   `fields game_id,hastily,normally,completely,count; where game_id = N;`
   on `game_time_to_beats` through `scraper/scrape_igdb.py::igdb_request`.
   Confidence 1.0; the match name and platform are the game's own. No title
   search is made when the id is known.
2. **IGDB by title**, only when the game has no IGDB id:
   `scraper/scrape_igdb.py::search_games` (platform-filtered), scored with
   the existing title scorer and alternate-title retry, then one
   `game_time_to_beats` request for the candidates' ids.
3. **RAWG by title**, only when IGDB answered with no time or was skipped
   for missing credentials: `scraper/scrape_rawg.py::search_games`, scored
   the same way; `playtime` (hours, an integer) from the chosen result. A `playtime`
   of 0 is no answer.

Seconds become hours through `_seconds_to_hours` (one decimal), then
`scraper/hltb_lookup.py::format_playtime` writes the text, so the stored
format is unchanged. `format_playtime` and `_seconds_to_hours` move into the new module;
`hltb_lookup.py` stays in the tree for the recheck (§9); the app imports
from it only the platform table that `stored_match_problem` uses to check an
old HowLongToBeat time.

"Not answering" keeps its meaning: an IGDB or RAWG request that fails, or a
`service_limits` stop, with no answer found, raises the same unavailable
error `HLTBNotAnswering` is built from. A RAWG stop alone, after IGDB
answered with no time, is "not answering", not "no match". An IGDB failure or
stop is "not answering" too, and RAWG is not asked, so its average never
stands in for times IGDB may hold. RAWG is asked after IGDB only when IGDB
answered with no time, or had no credentials.

### 4.2 Storage (migration 058)

`games` gains `playtime_source TEXT` (`igdb`, `rawg`, `manual`, `hltb`)
and `playtime_source_id INTEGER` (IGDB or RAWG game id) and
`playtime_reports INTEGER` (IGDB `count`). `hltb_pending_matches` gains
`source TEXT`; its `hltb_id` and `players` hold the source's id and count.
The migration sets `source = 'hltb'` on queued rows, and `playtime_source = 'hltb'`, `playtime_source_id =
hltb_id` and `playtime_reports = hltb_players` on every row with a stored
time. It drops nothing.

`services/hltb_service.py::write_match` stays the one writer of a looked-up
time and writes the three new columns. `clear` and
`services/game_cleanup.py` clear them too.

RAWG's text is `Average: N hrs`. `services/playtime.py::main_story_hours`
reads `Average` when there is no `Main`, so totals, analytics and the
collector trophies count it.

### 4.3 Hand entry

Both edit windows get three boxes, Main, Main+Extras and 100%, in hours
(decimals allowed, 0 to 10000), filled from the stored text. Saving with a
changed box writes `playtime_estimate` through `playtime_text`, sets
`playtime_source = 'manual'`, clears `playtime_source_id` and
`playtime_reports`, sets `hltb_match_reviewed = 1`, and is noted by
`routes/games.py::_note_hand_edits` (which needs `playtime_estimate` in
`HAND_EDITED_FIELDS`, and runs before the write). Emptying all three clears
the time. "Changed" is judged against the text the window showed when it
opened, sent back with the boxes, so a stale window cannot undo a lookup
saved meanwhile. A save that changes no box writes nothing about play time,
and a stored RAWG average, which no box shows, survives a save with empty
boxes.

A typed time is never replaced by the bulk job, `only_missing` or not. A
person choosing a lookup result on that game's page replaces it, because
that is a choice made by hand.

### 4.4 Showing the source

Everywhere a time shows (`templates/_macros/game_page.html::hltb_panel`,
`templates/game_detail.html`'s play-time section,
`templates/psn_trophy_detail.html`, `templates/local_trophy_detail.html`,
the edit window's Quick tab), one line under the times:

| Source | Line |
|---|---|
| igdb | "Times from IGDB (N reports)" |
| rawg | "Average play time from RAWG", a link to `https://rawg.io/` |
| manual | "Typed in by hand" |
| hltb | "From HowLongToBeat" |
| none (old row) | nothing |

The lookup reply and the search reply carry `source`, so a result shown
before saving carries the same line.

## 5. Invariants

- **INV-1** — A game with an IGDB id is looked up by that id alone.
  *Test:* `tests/test_pass59_786_playtime_sources.py::test_igdb_id_skips_title_search`
  — `igdb_request` stubbed; the id request answers with times.
  *Breaks when:* the id is not passed through, or a title search runs first.
- **INV-2** — IGDB seconds land in the stored keys: 12600, 36075, 43800 s
  (Super Metroid, probed 2026-12-21) store `Main: 3.5 hrs | Main+Extras:
  10 hrs | 100%: 12.2 hrs`, source `igdb`, reports 8.
  *Test:* same file, `test_igdb_seconds_to_stored_text`.
  *Breaks when:* the key mapping or the unit is wrong.
- **INV-3** — RAWG is asked only when IGDB has no time, and its figure is
  stored as `Average` with source `rawg`.
  *Test:* same file, `test_rawg_only_after_igdb_empty` — two fixtures: IGDB
  answers (RAWG stub must not be called), IGDB empty (RAWG answers 25).
  *Breaks when:* RAWG is asked first, always, or stored as Main.
- **INV-4** — Every page in §4.4 shows the RAWG link for a RAWG time and no
  RAWG link for an IGDB time.
  *Test:* same file, `test_rawg_credit_on_every_page`, rendering each.
  *Breaks when:* any listed page drops the line.
- **INV-5** — The bulk job never writes over a typed time.
  *Test:* same file, `test_bulk_skips_manual`, with `only_missing=False`
  and a lookup that would auto-apply.
  *Breaks when:* the job's selection or `write_match` lacks the manual
  guard.
- **INV-6** — A hand-entered time is stored with source `manual` and noted
  as a hand edit; emptying all three boxes clears it; an unchanged save
  leaves source and text alone.
  *Test:* same file, `test_hand_entry_save` (three fixtures).
  *Breaks when:* the save path writes the text without the source, or
  always writes.
- **INV-7** — No lookup path reaches howlongtobeat.com.
  *Test:* same file, `test_hltb_never_called` — `http_get`/`http_post`
  stubbed to fail on any howlongtobeat.com address, then the single lookup,
  search and bulk job each run once.
  *Breaks when:* any caller still imports `hltb_lookup.lookup_playtime`.
- **INV-8** — Migration 058 credits every existing time to HowLongToBeat
  and changes no stored time.
  *Test:* same file, `test_migration_058_backfill`.
  *Breaks when:* a row with a time is left without a source, or a column is
  dropped.
- **INV-9** — `main_story_hours` counts an `Average` time when there is no
  `Main`, and prefers `Main` when both are present.
  *Test:* same file, `test_main_story_hours_average`.
  *Breaks when:* the regex ignores `Average`.
- **INV-10** — When IGDB and RAWG do not answer, a lookup reports "not
  answering" and writes nothing.
  *Test:* same file, `test_not_answering`.
  *Breaks when:* a failure is read as "no match", or a stale value is written.

## 6. Failure modes

- IGDB credentials missing: `igdb_auth` raises; the lookup goes on to RAWG.
  With RAWG's key missing too, the lookup reports "not answering".
- RAWG's monthly allowance runs out: `service_limits` stops RAWG; games
  without an IGDB time are reported "not answering" and are tried again on
  the next run.
- A wrong IGDB id on the game gives that game's times at confidence 1.0.
  Accepted: the id is the same one every scrape trusts.

## 7. Tests

`tests/test_pass59_786_playtime_sources.py` holds INV-1 to INV-10; each is
seen red before its change. Existing HLTB tests that stub
`hltb_lookup.lookup_playtime` or `_search_hltb` move their stubs to
`playtime_sources`; tests that pin the visible word "HLTB" change with
the labels.

## 8. Alternatives considered (and rejected)

- **Getting past HLTB's challenge with a headless browser**: refused by the
  user 2026-12-21; it defeats a control HLTB put there on purpose.
- **Renaming code names to drop "hltb"**: the routes, job type, JS object,
  CSS file and columns are named in dozens of tests and three rule files,
  and the desktop port (5.0.0) rewrites this code anyway. The visible text is
  what a person reads, so only it changes.
- **Storing RAWG's average as Main**: it would read as a story time.
- **Filling play time during every scrape**: a second writer beside
  `write_match`; not asked for. Out of scope (§9).

## 9. Out of scope

- Re-checking HowLongToBeat later, and turning it back on if it opens to
  programs: a new roadmap item.
- Filling play time during a normal scrape.

## 10. What checks this

| Rule | What catches a breach |
|------|----------------------|
| INV-1 | `tests/test_pass59_786_playtime_sources.py::test_igdb_id_skips_title_search` |
| INV-2 | `tests/test_pass59_786_playtime_sources.py::test_igdb_seconds_to_stored_text` |
| INV-3 | `tests/test_pass59_786_playtime_sources.py::test_rawg_only_after_igdb_empty` |
| INV-4 | `tests/test_pass59_786_playtime_sources.py::test_rawg_credit_on_every_page` |
| INV-5 | `tests/test_pass59_786_playtime_sources.py::test_bulk_skips_manual` |
| INV-6 | `tests/test_pass59_786_playtime_sources.py::test_hand_entry_save` |
| INV-7 | `tests/test_pass59_786_playtime_sources.py::test_hltb_never_called` |
| INV-8 | `tests/test_pass59_786_playtime_sources.py::test_migration_058_backfill` |
| INV-9 | `tests/test_pass59_786_playtime_sources.py::test_main_story_hours_average` |
| INV-10 | `tests/test_pass59_786_playtime_sources.py::test_not_answering` |
| A real IGDB and RAWG answer matches the stubs | **nothing** automatic — one live lookup on a scratch copy |
| The wording and placement of the source line | **nothing** — seen in the browser |

## 11. Cross-doc impact

- `docs/specs/scrapers.md`: the source table and "### HowLongToBeat"
  become play-time sources; the service-limits table.
- `docs/specs/migrations.md`: migration 058.
- `docs/specs/jobs.md`: the bulk job's name and what it asks.
- `.claude/rules/data-contracts.md`: a line on `playtime_source`.
- `LEGAL.md`: IGDB and RAWG as play-time sources; HowLongToBeat no longer
  asked.
- `templates/help.html` and its locale copies, section `#hltb` (anchor
  kept).
- `data/changelog.yaml` and the locale changelogs.

## 12. Cold-eyes loop log

Rows live in `../reviews/PASS-59-786-play-time-sources-loop-log.md`. The
contract gate is cancelled for this project (`CLAUDE.md` § Contract
Reviews), so no review is planned.

## 14. Migration / compatibility

Migration 058 is additive. Old rows keep their text and are credited to
HowLongToBeat; a downgrade ignores the new columns.
