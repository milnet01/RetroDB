# Scrapers

> **TL;DR** — Ten sources fan into one orchestrator (`hybrid_scraper`), one per-source merger (`metadata_merger`), one scorer (`match_scorer`) and one HTTP base layer (`base_scraper`). Every write is fill-only via `COALESCE(?, column)` so an empty upstream response can never wipe a curated value (Pass 30.4 / 40.6 / 45.3 are all instances of this rule being broken; the contract pins them shut). Image fetches MUST go through `base_scraper.download_image` or `metadata_merger._download_and_finalize` — both gate on SSRF, pin the resolved IP across the redirect chain, stream with a size cap, and write atomically.

---

## 1. Purpose

RetroDB ingests game metadata from a mix of remote APIs (IGDB, TGDB, RAWG, ScreenScraper, RetroAchievements), a local file source (ES-DE `gamelist.xml` + `downloaded_media/`), and a generative AI fallback. Steam and Xbox modules supply per-user library imports and achievement data, not metadata. The scraper subsystem unifies these into a single `games` row: it walks one user-selected primary source, falls back to user-prioritised secondaries to fill any remaining gaps, and writes the result without overwriting a non-empty field, except in the cases §5 lists.

Three contracts pin the subsystem and exist solely because they were broken in the past:

1. **Fill-only writes** — every `?` in a scraper UPDATE is wrapped in `COALESCE(?, column)` (Pass 30.4, Pass 40.6, Pass 45.3).
2. **Hardened image downloads** — SSRF gate + DNS pin + atomic write + size cap on every download path (Pass 40.7, Pass 45.2).
3. **Best-match selection** — title scoring + platform-match boost + region heuristics decide which candidate to apply when multiple results come back, with a minimum-score threshold that rejects wrong-game matches (e.g. "Alan Wake II" when searching "Alan Wake Remastered").

This document codifies all three plus the wiring that holds them together.

See also: CLAUDE.md "Scraper fill-only invariant" and "Schema / data shapes"; [`image-pipeline.md`](image-pipeline.md); `roadmap.md` Pass 30.4 / 40.6 / 40.7 / 41.4 / 41.5 / 45.2 / 45.3 / 45.6; `tests/test_scrape_fill_only.py`.

---

## 2. Source inventory

| Source            | File                              | Kind            | Requires key                                                              | Used for                                                                                          |
|-------------------|-----------------------------------|-----------------|---------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------|
| ES-DE             | `scraper/scrape_esde.py`          | local-gamelist  | No (reads ES-DE folders on disk)                                          | Primary metadata + media when user has scraped via ES-DE; canonical `apply_*` pattern (see §5)    |
| TheGamesDB        | `scraper/scrape_thegamesdb.py`    | remote          | `tgdb_apikey`                                                             | Metadata + boxart + screenshots + fanart; platform-specific covers                                |
| IGDB              | `scraper/scrape_igdb.py`          | remote          | `igdb_client_id` + `igdb_client_secret`                                   | Richest metadata (genres, modes, perspectives, age ratings × 7 systems, franchise, similar games) |
| RAWG.io           | `scraper/scrape_rawg.py`          | remote          | `rawg` (settings key; falls back to `RAWG_API_KEY` in `config.py`)        | Metacritic critic score, user score; background picture as fanart, no boxart. Credits, ESRB and multiplayer modes only from a record on one platform (PASS-59-208); never a player count |
| MobyGames         | `scraper/scrape_mobygames.py`     | remote          | `mobygames_apikey` (each user's own key)                                   | Last online source before AI. Text, credits for this platform only, genre and perspective, the platform's date, `moby_score`, box front and back, screenshots, and every scan of one real box in `games.box_scans` (PASS-59-183) |
| ScreenScraper     | `scraper/scrape_screenscraper.py` | remote          | `screenscraper_username` + `_password` + `_devid` + `_devpassword`        | Retro-specific metadata, regional alt titles, system-specific media (boxart 3D, video, manual)    |
| Steam             | `scraper/scrape_steam.py`         | remote          | `steam_api_key` + `steam_id` (store app details need no key)              | Per-user owned-games import and achievement sync. Not a source in the hybrid walk: `SteamSyncJob` fills an imported game once from its store page, as primary source `steam` with `mark_scraped=False`. It leaves the date and genre to a scrape, because the date is the Steam release and the genre is nearly always Action. A store that says it has no such app (a delisted game) gets an entry that fills nothing, so it is not asked again.                |
| Xbox              | `scraper/scrape_xbox.py`          | remote          | each user's own OpenXBL key (`https://api.xbl.io/v2`, header `X-Authorization`), saved in My Profile | Per-user title import and achievement sync. Not a source in the hybrid walk. |
| RetroAchievements | `scraper/retroachievements.py`    | remote          | `ra_apikey`                                                               | `has_retroachievements`, `ra_game_id`, `ra_achievement_count`, `ra_points` (tail of hybrid apply) |
| AI Fill           | `scraper/scrape_ai.py`            | AI              | One of: `ai_gemini_api_key`, `ai_openai_api_key`, `ai_claude_api_key` (+ optional `ai_gemini_project_id`) | Final gap-fill for text-only fields; never media (see §12)                                        |
| Wikipedia         | `scraper/wikipedia_sales.py`      | remote          | No                                                                        | Copies sold (`units_sold`), from its best-selling games list for the console (PASS-59-344); see §12. Not in the hybrid walk's order |
| Play times        | `scraper/playtime_sources.py`     | remote          | Uses the IGDB and RAWG keys                                               | Play times (main / extra / completionist) from IGDB, else RAWG's average; see Play-time sources   |

**Platform coverage** (user, 2026-10-27). A source is searched only when it maps the game's system to one of its platforms, and every query it sends keeps that platform filter: `scrape_rawg.PLATFORM_MAP` (only platforms RAWG lists; no Intellivision, ColecoVision, PC Engine, arcade, Virtual Boy), `scrape_mobygames.PLATFORM_MAP` (from MobyGames' platform list), `scrape_igdb.get_platform_id`, `scrape_thegamesdb.get_system_id`, `scrape_screenscraper.get_system_id`. An unmapped system gets `[]` without a request: searching without the filter matched games from other platforms. A system's name or folder must match an entry exactly; part of a name is no match. TheGamesDB files Mega Drive and Genesis as two platforms, so a game's own list is searched first and the other only if that finds nothing. Its documented comma-separated platform filter is ignored by the live service, which then returns every platform (tried 2026-10-31). The maps live in the scraper modules, not `config.py`, because an update never rewrites an installed `config.py`. Pinned by `tests/test_scraper_platform_coverage.py` and `tests/test_scraper_platform_maps.py`.

Per-source disable + priority: `data/scraper_settings.json` → `enabled` + `priority`. The first enabled source in priority order whose API key is configured wins as primary when the user picks one; the rest fall back in priority order (see §3).

---

## 3. Hybrid orchestration

Entry point: `scraper.hybrid_scraper.apply_hybrid_metadata(db_game_id, primary_source, primary_id, system_folder, secondary_sources=None, fill_gaps=True, force_overwrite=False, primary_data=None, restrict_to_selected=False, keep_media=False)`.

Two modes:

- **Normal (default; `force_overwrite=False`)** — pre-populate `metadata` from the existing `games` row so every per-source merger sees the current state and only writes into still-empty fields. Stale media references (file deleted but DB still names it) are detected via `os.path.exists` and conditionally NULLed under a `WHERE id = ? AND <field> = ?` guard so a concurrent upload between stat and clear isn't wiped (Pass 40.15).
- **Full Re-scrape (`force_overwrite=True`)** — `metadata` starts empty; every source applies as if the row were new. The row's old box art and 3D box are deleted, with their small copies, only when ES-DE copied a replacement, the save has committed and no row names them; a field another source already filled in this run is left alone. It is one of the fill-only exceptions in §5.
  - TheGamesDB pictures: without Keep existing media, a picture with the same file name is replaced (`overwrite`, through `download_image`'s check-before-replace path).
  - Screenshots from every online source: without Keep existing media, one whose file name is already on disk is downloaded again (`_fetch_new_screenshots(overwrite=True)`), and the old file stays listed when the new one does not arrive.
  - **Keep existing media (`keep_media=True`, bulk mode `full_rescrape_keep_media`)** — seeds each media field whose file is on disk (`_seed_kept_media`), so it is not downloaded again and ES-DE leaves it alone; new screenshots still append (PASS-59-133).

Walk order:

Before step 1, a region tag in the ROM's file name (`filename_regions.extract_region_from_filename`, which TheGamesDB's result titles use too) fills an empty `region`, so no source and no AI answers for it; a stored region stays, Full Re-scrape included (PASS-59-204). AI Fill also leaves `region` alone on a tagged file.

1. **Primary fetch** — `_pick_best_secondary` if the user picked from search results, else freshly fetched via the source-specific `fetch_*_extended` / `fetch_*_game_details`. Each primary dispatch is wrapped in `try / except` (Pass 41.4.B) so a malformed response from one provider falls through to gap-fill rather than aborting the whole hybrid apply.
2. **Apply primary** — call the matching `apply_<src>_to_metadata(metadata, data, db_game_id, result, fill_only=False)` from `metadata_merger.py`. `fill_only=False` lets the primary overwrite `title` only (other fields stay fill-only across both modes), unless the title is locked (§ Title lock below).
3. **Gap fill** — compute `missing = [k for k, v in metadata.items() if not v]`. Walk user priority (skipping primary, disabled sources, and sources already applied). When `restrict_to_selected=True`, fallback is further restricted to `secondary_sources` (plus AI); an empty list leaves AI alone. The game page's Apply sets it, passing only the results the user ticked (PASS-59-134). A fallback does not search a source again when the bulk search already asked it for the same title and found nothing (`_fallback_id`, `searched_empty`). A source that was stopped (`service_limits`) is not noted, since a stop also answers empty. Each fallback for **TGDB, IGDB, RAWG, ScreenScraper, and AI** runs under the per-source circuit breaker (`_<src>_breaker` in `scraper_manager`) — five consecutive failures opens the breaker for 120 s. ES-DE has no breaker (see §11). ES-DE merges through `_merge_esde` in both roles, so its values reach `metadata` like any source's. As a fallback it finds the gamelist row for the game's own ROM file first and searches by title only if there is none (PASS-59-205). Steam, Xbox and play times are not part of the fallback walk; RetroAchievements runs only as the tail step (6).
4. **Post-merge passes** — region single-value reduction (`_normalize_region`), save-type detection (`detect_save_type`), controller support detection (`detect_controller_support`), curated DB-default controller override (`get_system_default_controller_name`), rating normalize + cross-map + content-inference (`_normalize_ratings`), `players` integer-coercion via `re.findall(r'\d+', ...)` + `max(...)`, sort-title regeneration.
5. **Single fill-only UPDATE** — one statement with `COALESCE(?, col)` on every column (see §5 for the exact SQL).
6. **RA tail** — `_apply_retroachievements_check` opens its own connection, looks up the game by ROM name, title and alternate titles, and stores the answer with `save_ra_link`: a hit links, a real miss clears, no answer changes nothing (`docs/specs/trophies.md` §4.3). Exceptions are swallowed so a down RA service can't poison the rest of the scrape.

The single UPDATE is **not** wrapped in a try/except fallback: a failure means `metadata` and the binding tuple have diverged (someone added a field but not the column), and the scraper must fail loudly. Per-source primary fetches and the RA check have their own narrow try/except blocks; the UPDATE itself does not.

---

## 4. Merge priority

Priority is the user's configured scraper order (Settings -> Scrapers, `fallback_settings['priority']`, default `scraper_manager.DEFAULT_SCRAPER_PRIORITY`: `screenscraper -> esde -> tgdb -> igdb -> rawg -> mobygames`; a saved list without `mobygames` gets it just before `ai`, else at the end). There is no per-field allow-list. The bulk job asks MobyGames only when no other source's result passes the match filter (`search_games(mobygames_when=...)`); other callers ask it as before. Within a hybrid run:

1. The **primary** source applies first, wherever it sits in that list.
2. The remaining enabled scrapers then run in the user's order, minus the primary and any disabled one (`_run_fallbacks`).
   Every one but AI is searched and fetched at the same time, one thread per source; the records are then applied one by one in that order (PASS-59-132). AI runs at its turn, after the earlier records are applied, because its prompt names the fields still empty.
3. Each per-source merger in `metadata_merger.py` writes a field only while it is still empty (`if not metadata['field']`), so the first source to supply a value keeps it.

Which fields a source can fill is therefore decided by what that source's merger implements.

Fields no scraper supplies:

- `save_type` - the `detect_save_type` post-merge pass, AI fill, or manual entry.
- `china_rating` - inference, AI fill or manual; no Western scraper supplies a CADPA rating.

The per-source mergers write `dimension`, `perspective`, `game_structure`, `edition`, `campaign`, `other_platforms`, `alternate_titles` and `sort_title` themselves.

Tie-breakers:

- **ScreenScraper regions**: `scraper/ss_regions.by_region` is the one order for its names, dates, boxes and manuals (PASS-59-202): this copy's region, then `version_groups.preferred_regions()`, then any country in a language someone who scrapes reads, then the generic `ss` entry, then the rest as listed. Boxes and titles are shared, so the languages are those of every admin and editor: each ticks them under Settings > Account (`user_settings.read_languages`), and ticking none means their screen language (`ss_regions.reading_languages`). A region of several countries, Europe or PAL, ranks only its general code and its countries in those languages, so a Europe copy in an English-reading household takes `eu`, then `uk`, then the region list, before a German box. `ss_regions.own_region` takes this copy's region from its file name's tag, else ScreenScraper's `romregions` for the exact file, else the stored value. Descriptions stay English. The smaller `video-normalized` is tried first and `video` only if that fails. A search result is scored against all its regional names. Games scraped earlier are put right by the job `ss_region_repair` (`jobs.md`).
- **Boxart**: ScreenScraper ships system-specific covers (Saturn JP boxart for a Saturn ROM) where IGDB ships the generic global cover, so order IGDB last if regional covers matter. RAWG has no covers: its `background_image` is wide art or a screenshot, so it fills fanart only, and ROM Tools > Clear RAWG Pictures from Box Art empties covers older scrapes took from it (PASS-59-203). RetroDB's sidebar links to RAWG on every page, as its terms ask. ES-DE ahead of a source means its local cover wins over that source's, as primary or as a fallback (PASS-59-205).
- **Screenshots**: never replaced, always *appended*, then deduped via `image_dedup.compute_dhash` with Hamming-distance threshold 10. Each per-source merger reads existing filenames + their hashes once, then calls `keep_screenshot_if_unique` on each new download. Visual dupes (re-encodes / resizes) are dropped before they reach the UPDATE. A screenshot the user deletes from a game keeps its dHash in `removed_screenshots`; passing `game_id` to `get_existing_screenshot_hashes` adds those, so every merger and the ES-DE copy drop a picture that looks like one removed (PASS-59-222). The Duplicate Screenshots tool records nothing: its user keeps one copy of that picture. Each merger also skips a screenshot address an earlier scrape already judged, before downloading it (`screenshot_sources`, migration 055: kept, duplicate or refused, per game, credentials stripped by `image_dedup.screenshot_url_key`; PASS-59-412). Nothing is skipped while the game lists no screenshot, a kept shot whose file is gone downloads again, Full Re-scrape without "Keep existing media" drops the game's duplicate verdicts, a failed download is not recorded, and the rows go with the game. IGDB and RAWG attach screenshots to the game, not to one platform's version, so on an 8-bit or 16-bit system theirs are taken only when the game lists exactly one platform (`base_scraper.per_game_screenshots_fit`, `screenshot_fit.EIGHT_AND_SIXTEEN_BIT`, PASS-59-161). Newer systems take them regardless, and may show another version's pictures.
- **Empty values never win**: the fill-only invariant (§5) means a later high-priority source filling an empty field always wins, but an empty response from a high-priority source never wipes what came from a lower-priority source.
- **Curated DB defaults always win for controllers**: `get_system_default_controller_name` runs after gap-fill and overrides whatever was scraped/inferred.

---

### Identifying the file (PASS-59-217)

ScreenScraper is asked about the user's own file before a title search, unless a person ticked a result. `scrape_screenscraper.identify_by_file` accepts a reply only when it returns the CRC sent, or when a serial sent with a made-up file name finds a record, and it refuses records marked as no game. A miss falls through to the title search. Contract: [`PASS-59-217-identify-by-file.md`](PASS-59-217-identify-by-file.md).

### Extra data each source gives (PASS-59-216)

- **Title screens.** ScreenScraper's `sstitle` and TheGamesDB's `titlescreen` join `screenshots`. Each merge takes up to five shots and keeps one place for the title screen. TheGamesDB's has only its documentation behind it: no real reply has been seen.
- **Other titles.** IGDB's `game_localizations` and TheGamesDB's `alternates` join `alternate_titles`. TheGamesDB does not say where a title was used.
- **Other consoles.** IGDB's `platforms`, less this console, fill an empty `other_platforms`, spelled by `scrape_ai.known_platforms`. A name the schema lacks is left out. One platform writes nothing: IGDB can miss a version, so it does not prove `Exclusive`.
- **ES-DE's `rating`.** It fills `user_score` only when no online source gave one, and before the AI is asked. ES-DE does not record who set it; it may be the owner's own.
- **Logos (PASS-59-224).** `game_logo` is filled from ES-DE's `marquee` tag or `marquees/` folder, ScreenScraper's `wheel-hd` then `wheel`, TheGamesDB's `clearlogo` (same Images request), IGDB artwork type 7 then 5 (never 6, black), and Steam's `logo.png`. IGDB fanart skips logo, infographic and icon artworks. A record with no `game_logo` key, such as the wishlist's, gets no logo downloaded. Spec: `PASS-59-224-game-logos.md`.
- **Box backs (PASS-59-225).** `boxart_back` is filled from ES-DE's `backcovers/` folder, ScreenScraper's `box-2D-back` nearest the game's region, and TheGamesDB's boxart `side: back` (same request as the front). A back never stands in for a missing front. It is not a Fill Missing gap, so a game without one is not scraped again for it. It is separate from Slipcase's `box_faces`. The wishlist's record has no `boxart_back` key and downloads none.

## 5. Fill-only invariant

**The rule (scraper UPDATEs):** every `?` bound to a metadata-source value
in a scraper `UPDATE games` statement MUST be wrapped in
`COALESCE(?, column_name)` so an empty value from the upstream preserves
whatever's already in the column. One place owns a direct `UPDATE games`
for a scrape: the hybrid orchestrator's composite UPDATE,
`hybrid_scraper._save_game_row`. Every source writes through
`scraper/metadata_merger.py::apply_*_to_metadata`, which feeds into it; ES-DE
merges through `hybrid_scraper._merge_esde`.

**Audit-column exception.** A handful of columns are bare by design,
because they're status / audit data — overwriting them is the point. As
of the current code base that means `scrape_history = ?` in the hybrid
UPDATE. Leave it bare. `scraped` is written as `COALESCE(?, scraped)`, so a
scrape no source answered leaves it as it was.

**AI Fill is a separate path.** `services/ai_fill.py` does **not** use the
COALESCE wrapper. It builds the `UPDATE games` with bare `field = ?`
clauses and protects the fill-only contract one layer up via a
`should_apply` pre-filter plus the Pass 45.3 "skip int=0" guard
(`int(float("0"))` and similar empty-int sentinels are filtered before
the clause is appended). Don't wrap the AI Fill UPDATEs in COALESCE —
that would block the cross-map / rating-inference paths that intentionally
overwrite (because the user opted into AI fill).

**The bug class scraper-COALESCE prevents:** bare `publisher = ?, developer = ?` in a scraper UPDATE means that a source's response that didn't return publisher/developer (very common — partial records) will silently NULL the column on every re-scrape. Pass 30.4 fixed the original instance for `publisher`/`developer`. Pass 40.6 closed the variant on `players` where the dict was initialised to `1` (so `COALESCE(1, players)` always returned 1 — the `COALESCE` was correct, the initialiser was wrong; fixed via `normalize_players_value` returning `int|None`). Pass 45.3 closed the same shape in AI Fill where bare `field = ?` writes after `int(float("0"))` were clobbering curated `players=4` with `0` — fixed by the `should_apply` skip-empty-int guard, not by adding COALESCE.

**Canonical site:** `scraper/hybrid_scraper.py::_save_game_row`, which every scrape's save goes through. This SQL keeps an old value only when the new one is empty:

```sql
UPDATE games SET
    title       = CASE WHEN title_locked = 1 THEN title ELSE COALESCE(?, title) END,
    publisher   = COALESCE(?, publisher),
    developer   = COALESCE(?, developer),
    release_date= COALESCE(?, release_date),
    genre       = COALESCE(?, genre),
    players     = COALESCE(?, players),
    modes       = COALESCE(?, modes),
    description = COALESCE(?, description),
    boxart      = COALESCE(?, boxart),
    boxart_3d   = COALESCE(?, boxart_3d),
    screenshots = COALESCE(?, screenshots),
    fanart      = COALESCE(?, fanart),
    game_logo   = COALESCE(?, game_logo),
    boxart_back = COALESCE(?, boxart_back),
    video       = COALESCE(?, video),
    manual      = COALESCE(?, manual),
    region      = COALESCE(?, region),
    ...
WHERE id = ?
```

The hybrid orchestrator's UPDATE (`hybrid_scraper.py::_save_game_row`) is the same pattern across its columns.

**Edits made during a scrape stay** (PASS-59-242). Just before the save, `hybrid_scraper._what_to_write` re-reads the row. A field the scrape left as it found it, or one changed in the row since the scrape read it, is sent as None, so COALESCE keeps what is there now. Name tidying (`canonicalize_metadata`, PASS-59-206) renames a stored genre, mode, perspective, dimension or game structure but never empties it, and the players-and-modes check never changes a stored value (its `keep` argument).

**Arcade sets** (PASS-59-227). In `services.game_utils.ARCADE_SET_FOLDERS` a file name is MAME's identity for a game. ROM Tools > MAME Names (`services/mame_names.py`) sets the title from MAME's list and locks it. A bulk scrape then searches by that title without its brackets, not by the file name. ScreenScraper's `identify_by_file` sends the zip's name as `romnom` and accepts a reply only if `romfilename` matches. ROM Reports will not rename these files.

**Title lock** (PASS-59-159 §4.3). `games.title_locked = 1` means no scraper writes `title` or `sort_title`, in normal or Full Re-scrape mode. Both sites above write `title` as `CASE WHEN title_locked = 1 THEN title ELSE COALESCE(?, title) END`; `_save_game_row` writes `sort_title` the same way. Scrapers still search with a locked title. The edit windows set the lock when a title is changed, and their "Keep this title when scraping" tick box sets or clears it; the per-game Reset clears it. `tests/test_official_names.py` pins it.

**Exceptions.** Five writes break or tighten fill-only:

- **AI Fill corrects scraped values** (PASS-59-211). In `services/ai_fill.py`, a field in `VALIDATE_FIELDS` in `scraper/field_vocabulary.py` that was not edited by hand takes the AI's value when it differs. The old value is kept under `replaced` in that run's `scrape_history` entry.
- **An own-region date fills out a stored one** (PASS-59-207). `metadata_merger._fill_release_date` lets an IGDB or ScreenScraper date for the game's own region replace a stored year or month it agrees with (§12 "How exact a date is").
- **Full Re-scrape** (`force_overwrite=True` in `hybrid_scraper`) overwrites any field a source provides; the user opted in. A field no source fills keeps its value (PASS-59-214). ES-DE in this mode replaces old box art only with a copy of its own; the old files go after the save. Box scans are replaced per source: a source that answers replaces its own scans, and the others stay. A sort title is regenerated only when the title changes or none is stored, so a typed one stays.
- **AI Fill renames to the official title** (§12 "Official title"). The replaced name is kept as an alternate title.
- **A locked title is never written** (Title lock above). With `title_locked = 1`, no scrape writes `title` or `sort_title`, Full Re-scrape included.

**Source ids are stricter.** `hybrid_scraper._save_source_ids` stores the IGDB and ScreenScraper game ids a scrape used, as regional-version signals (PASS-59-106 §4.5). It writes `COALESCE(igdb_id, ?)`: a stored id is kept, because a later wrong match would otherwise relink a game. Full Re-scrape writes `COALESCE(?, igdb_id)`. A ScreenScraper record for this exact file replaces the stored `screenscraper_id` (PASS-59-217). Pinned by `tests/test_scrape_fill_only.py::test_source_ids_fill_only`.

**Test pin:** `tests/test_scrape_fill_only.py` runs a real hybrid scrape over a populated row with a source that has nothing, and asserts the values survive. It also asserts that the IGDB and TheGamesDB merges keep stored media and add screenshots. AI Fill is not covered by it.

**When adding a new field** to the metadata dict in `hybrid_scraper.apply_hybrid_metadata`, add the corresponding column to the UPDATE binding tuple AND wrap the `?` in COALESCE in the same commit, and add a regression case to `tests/test_scrape_fill_only.py`. The UPDATE has no try/except fallback, so a wrong binding count, a missing column or a missing required key fails loudly. A key in the metadata dict that the UPDATE does not name is dropped without an error, which is why the column goes in by hand and a regression case in the same commit.

---

## 6. Match scoring

`scraper/match_scorer.py::calculate_title_match_score(result_title, search_title) -> int` is the shared title scorer for every source. It runs both titles through `title_normalizer.strip_title_noise` (drops region tags, disc markers, edition tags, version tags), `services/game_utils.py::normalize_article_for_comparison` (moves a trailing article to the front: `Legend of Zelda, The` and `Legend of Zelda, The: Ocarina of Time` compare as `The Legend of Zelda…`; English `The`/`A`/`An` only) drops trademark signs, accents on Latin letters (Japanese voicing marks stay), apostrophes and the marks `.`, `!` and `?` (`Pokémon` is `Pokemon`, `Conker's` is `Conkers`, `R.B.I.` is `RBI`), then `normalize_for_matching` (lowercases, reads `&` as `and`, replaces colons/dashes/slashes with spaces, normalises Roman numerals II/VII → 2/7) before comparing. A title left empty by that (it was only tags, such as `(USA)`) scores 0.

Score ladder (pure title similarity, 0-350; the bands below are maxima, not floors):

1. Raw exact match before noise strip → **350**
2. Exact normalised match → **300** (+50 if raw exact)
3. Search words ⊆ result words → up to **280** (fewer extras score higher; "Rogue" finds "Assassin's Creed Rogue")
4. Result words ⊆ search words → up to **100** (penalised — missing terms; "Assassin's Creed" should NOT beat "Assassin's Creed Rogue" when searching the latter)
5. Partial overlap → up to **120** (Jaccard-weighted by search coverage)
6. + word-order LCS bonus → **0-40**

A different sequel number caps a non-exact match at **40** (PASS-59-208): `Doom` and `Doom II`, `FIFA 98` and `FIFA 99`. A `1` does not count. A number only one title has is forgiven when the words after it are all in the other title, because sources drop it from a subtitle (`Golden Sun 2 - The Lost Age`, `Golden Sun: The Lost Age`). ES-DE's search has its own scoring and leaves such a game out with `sequel_numbers_agree`.

Per-source extras layer on top via `calculate_<src>_score`:

- **+150 if `platform_match=True`** — the result's platform matched the system we searched on. This is the dominant signal; without it, even a perfect title from the wrong platform sits below a fuzzy match on the right platform.
- **+10 if `release_date` present** — completeness signal, the same for every source.
- **+10-20 for region** — `match_scorer.region_bonus`: +20 for the user's `default_region` or World, +10 for the next region in `version_groups.preferred_regions()` (by default Europe for a USA user). TGDB names and ScreenScraper codes (`us`, `eu`, `uk`, `jp`, `wor`) map to the setting names first. IGDB has no region signal in search.

No source earns more for being richer (PASS-59-208), so equal titles on one platform are decided by the user's order.

The editor's match search (`/api/games/search`) waits at most `SEARCH_DEADLINE_S` (`routes/games_search.py`) and returns, as `late`, the sources still searching; the page names them (PASS-59-387). The scrape jobs pass no deadline and wait for every source.

After per-source scoring, `ScraperManager.search_games` adds a **priority boost** based on the user's `priority` list: `boost = (len(priority) - idx) * 10` — first source +50, second +40, third +30, etc. for a five-source priority list. Meaningful enough to break ties, not large enough to override a clear title/platform mismatch.

Selection thresholds:

- `match_scorer.MIN_TITLE_SCORE` (80) — the title score a match must reach on its own. `_pick_best_fallback` uses it for fresh fallback searches, and never picks a result whose `platform_match` is false.
- `_pick_best_secondary(candidates, target_title, min_title_score=100)` — used when the user pre-selected secondaries in the search modal; threshold 100 because the user already endorsed *some* result from this source, so we expect a closer match.
- `scraper_manager.MIN_MATCH_SCORE = 200` — the bulk-scrape auto-selection floor (the "score" mode in match settings). Below this, the bulk scraper does not auto-accept the top match. The result must also reach `MIN_TITLE_SCORE`, because platform and bonus points alone can reach 200.
- IGDB's search leaves out DLC, expansions, bundles, mods, episodes, seasons, forks, packs and updates (`game_type`) unless the title is exact, so a ROM that is itself a hack still finds its record.

---

### Play-time sources

`scraper/playtime_sources.py` answers every play-time lookup: the game page, the edit windows, the trophy and achievement pages, the title search, `HLTBBulkLookupJob` and the review queue. It asks, in order, and stops at the first answer with a figure:

1. **IGDB by id.** A game with `games.igdb_id` asks IGDB's `game_time_to_beats` for that id alone, at confidence 1.0. `hastily`, `normally` and `completely` (seconds) are stored as Main, Main+Extras and 100%, in hours. IGDB's figures are kept as reported, even when 100% is less than Main+Extras; the number of reports (`count`) is stored beside them.
2. **IGDB by title**, when the game has no IGDB id: a platform-filtered IGDB search, scored as below, then one `game_time_to_beats` request for the candidates.
3. **RAWG by title**, when IGDB has no time: RAWG's `playtime` is one average over its users, in hours, stored as `Average`, never as Main. A `playtime` of 0 is no answer. RAWG's credit link shows wherever the figure does. In steps 2 and 3, a near-exact title, when one is found, shuts out the lesser ones, so their times are never lent to it.
4. **Hand entry.** The two edit windows take the three times by hand, stored with source `manual` (`services/hltb_service.py::save_manual_times`).

HowLongToBeat is not asked. It answers every request with a JavaScript "Client Challenge" page (checked 2026-12-21), and getting past a control the site put there on purpose is not attempted. `scraper/hltb_lookup.py` stays in the tree, used by nothing; recheck is roadmap PASS-59-790.

`playtime_sources.title_score` scores on a 0-to-1 scale: characters compared on the scorer's cleaned title, with a different sequel number capped below every bar. Titles differing only in spacing never count as different numbers. Among near-exact titles the game's own platform wins, then the nearest year. When two or more near-exact titles exist and none is on the platform, the lookup returns them as `choices`, and the game page, the edit form and the trophy and achievement pages list them for the person to pick (PASS-59-358). On `/hltb/review`, Other matches looks a queued game up again and lists them, or the queued match beside a different one the lookup now finds; a pick is saved as approved (PASS-59-359). The lookup asks the primary title, then at most `MAX_ALTERNATES` alternate titles, skipping one whose `canonical_title` matches a title already asked.

The bulk job applies a match only at or above its threshold, on the game's own platform, and no more than a year later than the game. A port comes after its original, so an earlier release passes. Everything else waits on `/hltb/review`, with the time unsaved. The job leaves a game whose time was typed by hand alone, `only_missing` or not. A game found by neither source is left unmarked, and a later run asks again.

A lookup whose request fails, or whose source is stopped (`service_limits`), with no answer from the other, is "not answering" (`HLTBUnavailable`), not "no match", and writes nothing.

Saved matches are checked only when a person presses Check Saved Play Times in ROM Tools (`stored_match_problem`). No game changes until a person decides: Approve keeps the time and sets `games.hltb_match_reviewed`, so the check does not ask again; Reject clears it. The platform check applies only to a time from HowLongToBeat, whose platform names it reads.

`games.playtime_estimate` is text. Anything adding it up uses `services/playtime.py`, which counts `Average` when there is no `Main`.

`games.playtime_source` names where the time came from (`igdb`, `rawg`, `manual`; `hltb` for a time stored before this), with `playtime_source_id` (the IGDB or RAWG game id) and `playtime_reports` (IGDB's report count). A time from HowLongToBeat keeps its own game ID (`games.hltb_id`), which links to its page, and `games.hltb_players`. Every page that shows a time names its source in one line.

---

## 7. Title normalization

Two distinct passes, both lossless and idempotent:

- **`scraper/title_normalizer.py`** — the *match-time* normalizer. Strips noise (`strip_title_noise`) and produces a word-set comparison string (`normalize_for_matching`). Never touches the title we save to the DB; lives in the scoring path only.
- **`scraper/metadata_normalizer.py::normalize_title(title)`** — the *save-time* normalizer. Converts "Call of Duty - World at War" → "Call of Duty: World at War" when the dash looks like a subtitle separator, collapses ` : ` / ` ,` spacing, applies the user's article-placement setting (`The Witcher` ↔ `Witcher, The`). Runs once per source merger before the value lands in `metadata['title']`.

**Search-time spelling is per source** (probed live, PASS-59-147). TGDB, RAWG and ES-DE get the title as written; IGDB strips quotes and query-syntax characters itself (`scrape_igdb.search_games`). ScreenScraper finds nothing for a subtitle unless its colon has a space before it, so `scrape_screenscraper.search_queries` sends `A : B` (a spaced dash counts as a colon), then `A` alone if that finds nothing. Every other character is left as written: dropping an apostrophe, hyphen, `&`, `*` or accent made ScreenScraper find nothing. `tests/test_pass59_147_ss_title_spelling.py` pins these. Sources spell accents differently: MobyGames files `Ghost of Yōtei`, which `Ghost of Yotei` does not find. So every source's search is wrapped in `title_normalizer.retry_without_accents`: a title with accents that finds nothing is asked once more without them. MobyGames' `%` stands for any letters, so `scrape_mobygames.search_games` asks a title that finds nothing again with its vowels as `%` (`Gh%st%f%Y%t%`), before its longest-word retry. A manual search (`mobygames_single_try`, from `routes/games_search.py`) asks once, with neither retry; a bulk scrape keeps them. `tests/test_search_without_accents.py` and `tests/test_scrape_mobygames.py` pin these.

Integration with scoring: `calculate_title_match_score` always runs `strip_title_noise`, then `normalize_article_for_comparison`, then `normalize_for_matching` on both inputs before comparing — callers never need to pre-normalise. Roman-numeral normalisation in `normalize_for_matching` uses `base_scraper.normalize_roman_numerals` (II-XX → 2-20; deliberately excludes solo "I" and "X" because they're common as a pronoun and as a brand suffix respectively).

---

## 8. Per-field normalization

Multi-value text columns are comma-separated; the canonical forms are pinned by `scraper/field_vocabulary.py::FIELD_SCHEMAS` and `services/game_utils.py` (CLAUDE.md "Schema / data shapes"):

A word in these columns ends as a `FIELD_SCHEMAS` value or one added to the field's dropdown; any other word is dropped (PASS-59-206). `metadata_merger.fill_labels` converts each source's text, so a source whose words are all dropped leaves the field open for the next. Words belonging in another field (`FPV`, `3D`, `Sandbox`) fill it only when empty. `canonicalize_metadata` runs once more after the merge, for values already stored and to make `players` and `modes` agree. A `normalization_rules` row whose target is not such a value is ignored. The Tidy Genres, Perspectives and Modes card applies the same conversion to stored rows.

- **`genre`** — hyphenated, mapped to a fixed allowlist (`First-Person-Shooter`, `Shoot-em-up`, `Beat-em-up`, `Hack-n-Slash`, `Board-Card`, etc.). `services/normalization.py::normalize_genre` runs at every entry point that writes genre.
- **`dimension`** — `2D`, `2.5D`, `3D`, `AR (Augmented Reality)`, `FMV (Full Motion Video)`, `Pseudo-3D`, `VR`.
- **`perspective`** — `First-Person`, `Isometric`, `Side-Scroller`, `Third-Person`, `Top-Down`, `Vertical-Scroller`.
- **`modes`** — `Single-Player`, `Local Co-op`, `Online Multiplayer`, `Split-Screen`, `Versus`, etc. `services/normalization.py::normalize_modes` collapses scraper variants to this set.
- **`game_structure`** — `Open-World`, `Linear`, `Metroidvania`, `Roguelike`, `Sandbox`, etc.
- **`save_type`** — `Battery-Backed RAM`, `Memory Card`, `Cloud Save`, `Password`, `None`, etc. `hybrid_scraper.detect_save_type` provides a system-folder-based fallback when no source supplied a value.

Single-value:

- **`region`** — single-value dropdown driven by `region_options` in settings (default `['USA', 'Europe', 'Japan', 'World']`). `_normalize_region` reduces multi-value scraped values to one (pick the first that matches a configured option, else the first part, as a single unlisted value is kept; PASS-59-247). An empty region gets the user's `default_region`.
- **`players`** — INTEGER. Scraper ranges like `"1-4"` are normalised to the max via `re.findall(r'\d+', ...)` + `max(int(n) for n in nums)` immediately before save. The `services/game_utils.py::normalize_players_value` helper does the same coercion in the route layer so JSON-edit and form-POST paths can't smuggle a string into an INTEGER column (Pass 40.6).

Ratings: see §4 for the 8-system precedence; `services/game_metadata_service.cross_map_ratings` fills empty ratings by mapping from any present rating via the maturity-tier table in `services/game_utils.py`. `normalize_esrb_rating` collapses legacy values (`KA` → `E`, `E10` → `E10+`) before cross-mapping fires.

Sort title: `services/game_utils.py::generate_sort_title` runs in the post-merge pass — strips leading articles, lowercases, collapses whitespace.

---

## 9. Image pipeline integration

The scraper subsystem ends at the file on disk and the filename written to the DB column. Everything downstream — responsive variants (`-sm`, `-md`, `-lg`), WebP re-encoding, dHash-based dedup recompute, ESRGAN upscale — is owned by `services/image_utils.py`. See [`image-pipeline.md`](image-pipeline.md) for the full chain.

Hand-off points:

- **Download** — `base_scraper.download_image` and `metadata_merger._download_and_finalize` both call `services.image_utils.finalize_downloaded_image(dest_path, parent_dir)` immediately after `os.replace`. This re-encodes to match the destination extension (so `dest_path=*.webp` becomes actual WebP bytes), standardises size, and generates responsive variants. If `finalize_downloaded_image` raises, the downloader deletes the on-disk file and returns `False` so the caller does NOT set `metadata[field]` to a broken filename.
- **Screenshot dedup** — `scraper/image_dedup.py::compute_dhash` returns a 64-bit difference hash; `get_existing_screenshot_hashes` reads existing files; `keep_screenshot_if_unique(new_path, filename, existing_hashes, source)` gates whether the new screenshot is appended (threshold = Hamming distance 10). `Image.DecompressionBombError` is caught alongside `OSError`/`ValueError` (Pass 41.14.A / 45.6) so one bomb image doesn't abort the dedup loop for the whole game. `get_existing_screenshot_hashes` reads each file once per version of it (path, mtime, size), so the mergers of one scrape do not decode the same pictures again.
- **Bomb protection** — `services/image_utils` sets `Image.MAX_IMAGE_PIXELS` globally (Pass 45.6); PIL raises `DecompressionBombError` rather than allocating a gigabyte of RAM for a maliciously-crafted dimensions header.

---

## 10. HTTP base contract

`scraper/base_scraper.py` is the only sanctioned HTTP layer for the `scraper/` package. Every adapter (TGDB, IGDB, RAWG, ScreenScraper, AI, RA, Steam, Xbox) goes through it (Pass 41.5 / 41.5.B closed most carry-overs; Xbox followed in Pass 59.26). The key and status probes in `routes/scraper.py` (`api_check_scraper`, `api_scraper_allowance`) call `requests` directly and are outside this contract: a probe must not wait out a 429 backoff.

`scraper/service_limits.py` (PASS-59-215) sets the gap between calls to each service and holds each service's stop. A stopped service's sender returns its usual nothing without calling, and a caller that must tell "no answer" from "no such game" asks `stopped()`. A stop lives in memory: a restart forgets it, and saving API keys lifts it (`clear_stops`) but keeps each call waiting its turn. The Settings and Dashboard checks (`routes/scraper.py`) do not wait out a stop (decided 2026-11-05, PASS-59-247): a check is how a person learns whether a stop has cleared, so holding it behind that stop would defeat it. MobyGames' check still takes its place in line (`take_turn`), because MobyGames refuses a request sooner than its pace and the next search would then find nothing.

| Service | Gap between calls | Stops when | For |
|---|---|---|---|
| ScreenScraper | The reply's `maxrequestspermin`; doubled on a 429. One call at a time. API calls and downloads from screenscraper.fr addresses together hold at most `maxthreads` thread slots, across all scrapes (`scrape_screenscraper.thread_slot`, PASS-59-696). Its media downloads run at most `min(3, maxthreads)` at once, and so does the screenshot pool (`account_max_threads`: 1 until a reply gives `maxthreads`) | A 430 or 431, a reply in words naming a quota, or a reply at its daily limit | One hour: the service does not say when its day ends |
| TheGamesDB | None; the limit is monthly | A reply shows a key spent, or a 403 or 429: that key is passed over. All keys passed over stops the service | The reply's refresh timer, or one day |
| RAWG | 0.3 s | A 401, 403 or 429 naming a limit, or `X-RateLimit-Remaining` at zero | One day |
| IGDB | 0.26 s: its limit is 4 a second | Never; a 429 raises, as other errors do | - |
| MobyGames | The reply's `ratelimit-policy` rate plus half a second, counted from the reply; 5.5 s until a reply says | `ratelimit-remaining: 0` or a 429; a 401 or 403 is a refused key; no reply or a 5xx is not answering (10 minutes) | The reply's `ratelimit-reset` or `retry-after`, else one hour. A game passed over for the hour is listed in `mobygames_pending`, and `MobyGamesCatchUpJob` asks about it after the reset (PASS-59-183 §4.6) |
| RetroAchievements | None | A failed game-list call, so a bulk scrape asks once, not once per game | 120 seconds |
| Steam store | 1.5 s: its limit is undocumented, about 200 calls in five minutes as usually reported | A 403 or 429 | Five minutes; the sync carries on, and the next one asks about games it missed |
| Wikipedia | 10 s | A page that cannot be read | One hour; a page already kept serves meanwhile |
| OpenXBL (Xbox), per key | None. A free key allows 150 calls an hour, and every call counts, so none is retried | A 429 | One hour; the bulk Xbox sync stops, and its next run starts with the games not synced yet |
| Gemini, OpenAI, Claude (PASS-59-189), per provider | 1 s | A 401 or 403 (key refused), a 402 (payment needed) or a 429 after `http_post`'s retries | One hour, or 15 minutes for a 429. A bulk scrape carries on without the AI; a bulk AI Fill ends; a single AI Fill or scrape says why |

A bulk scrape carries on with its other sources and leaves a game found nowhere unstamped, so a later run asks again. A scrape no source answered (`result['no_source']`) does not mark the game scraped. The play-time bulk job and Fix Box and Manual Regions' jobs end. Each status reply has `service_stops`, sentences from `services/service_stop_text.py`. Media downloads are not paced or stopped. Each AI provider has a pace too (1 s in `_DEFAULT_PACE`). ScreenScraper's refusal of a developer login is kept for an hour, for that developer id (`service_limits.remember` / `remembered`) and cleared when keys are saved.

A TheGamesDB or IGDB detail fetch that gets no reply or a server error raises too.
Every online source's search (TheGamesDB, IGDB, RAWG, MobyGames, ScreenScraper) raises when the service is down, times out or answers with a server error, and returns empty only for "not found" or a `service_limits` stop, so the breakers (§11) count a dead source and skip it for two minutes (`base_scraper.SourceDown`, PASS-59-694). `scrape_ai.get_game_details(raise_on_failure=True)` raises only when the provider sent no reply or a server error; an empty answer, such as a safety block, returns `None` (PASS-59-693). A MobyGames fallback that finds the service down still puts the game on the catch-up list before it raises. The Settings and Dashboard status results of `/api/check-scraper` are cached for ten minutes (`STATUS_CACHE_SECONDS`); saving keys clears them and `?force=1` checks again.

The Settings allowance check calls TheGamesDB's `/v1/API/Limit`, which its documentation says does not count. The key test still calls `/v1/Platforms`: how `/v1/API/Limit` answers a bad key has not been seen.

`http_get(url, params=None, headers=None, timeout=30, retries=2, max_bytes=None)` and `http_post(url, data=None, json_data=None, headers=None, timeout=30, retries=2, max_bytes=None)`:

- Shared `requests.Session` for connection pooling. Downloads of addresses a scraper was handed use a second one (`base_scraper._download_session`), only inside `pin_host_ip`, so a kept-alive connection opened without the pin is never reused for them (PASS-59-695).
- Exponential backoff with jitter on transient failures: `(2 ** attempt) + random.random()` seconds, max 2 retries (Pass 26.4). 429 respects `Retry-After` header (capped at 60 s). 500/502/503/504 retried; other 4xx returned to caller.
- `max_bytes` cap on response body (Pass 32.14) — checks `Content-Length` first, then `len(response.content)`. Applied on AI + RA paths where the body is otherwise unbounded.

`download_image(url, dest_path, timeout=15)` is the only sanctioned image downloader (with `metadata_merger._download_and_finalize` as its functional twin used inside per-source mergers — same hardening, same contract):

- **SSRF gate** (Pass 32.6) — `services.ssrf.validate_outbound_url` rejects a malformed URL, one holding a backslash, control character, user name or password (a plain space is encoded, as requests does), non-http(s) schemes and any host that resolves to private/loopback/link-local/metadata IPs (`169.254.169.254`, `127.0.0.1`, `10/8`, …). An attacker-controlled upstream metadata record (TGDB, RAWG, etc.) cannot otherwise steer the scraper into the cloud-metadata endpoint. A Unicode host is converted once, as requests converts it, and that form is checked, pinned and requested.
- **Redirect-chain validation + DNS pin** (Pass 32.7, Pass 45.2, PASS-59-412) — `ssrf.pinned_get` makes one streamed request per hop with `allow_redirects=False`: each hop passes the SSRF gate and connects inside `pin_host_ip(host, ip)`, which forces every `getaddrinfo` for that hostname in the calling thread to return the address just checked — defeating DNS rebinding between validate and fetch. It raises `BlockedURL` for a refused hop, a redirect with no `Location`, or too many redirects. `metadata_merger._download_and_finalize` and `download_ss_media` use it, both through the one fetch core `_fetch_atomic` (streamed, size-capped, fsynced, chmod 0644, atomic rename). `base_scraper`, `image_utils`, `jobs/base` and `routes/museum` use it too (PASS-59-698), so a download costs one request per hop.
- **Streaming with size cap** (Pass 25.7) — `MAX_MEDIA_DOWNLOAD_BYTES` (default 50 MB). `Content-Length` rejected pre-stream; running total checked per 8 KB chunk and aborted on overflow.
- **Atomic write** (Pass 40.15) — `tempfile.mkstemp` in the same directory, `f.flush() + os.fsync()`, then `os.replace(tmp, dest)`. The previous version streamed directly to `dest_path`; any mid-stream exception (connection reset, OOM, SIGKILL) left a partial file at `dest_path`, and the `if os.path.exists(dest_path)` short-circuit then treated the corrupt bytes as "already downloaded" forever. Tempfile is cleaned up in `finally:` on every exit path.
- **No SSRF bypass survived Pass 40.7** — `_download_tgdb_image` used to call `http_get` + raw `open(local).write(r.content)` with no SSRF / no streaming / no cap. It now delegates to `base_scraper.download_image`; the wrapper only contains TGDB-specific URL absolutisation and filename construction.

---

## 11. Caching

Two layers, both bounded:

- **`scraper/scraper_cache.py`** — ScreenScraper search-result cache. Keyed `f"{game_id}:{system_id}"`, TTL 10 minutes, hard cap 500 entries (evicts expired entries first, then oldest by timestamp). Thread-safe (`_cache_lock`). Saves a request between the user picking a result and `apply_screenscraper_to_metadata` running. On a miss, `hybrid_scraper._ss_record_by_id` asks for that game with `scrape_screenscraper.get_game_by_id` (`jeuInfos` with `gameid`), so a pick is never swapped for another game.
- **`scraper_manager._settings_cache`** — 30 s cache on `data/scraper_settings.json`. `load_scraper_settings` returns the cached dict if `(now - cache_time) < 30`. Avoids re-parsing settings JSON on every per-game scrape inside a bulk run.

Circuit breakers (`circuitbreaker` package, see `scraper_manager`): 5 consecutive failures (a raised search, not an empty one) opens the breaker for 120 s. Active on TGDB, IGDB, RAWG, MobyGames, ScreenScraper, AI. When `circuitbreaker` is not installed, `_<src>_breaker` is a no-op decorator (`_noop_breaker`).

---

## 12. AI Fill specifics

`scraper/scrape_ai.py` is a multi-provider AI scraper (Google Gemini, OpenAI, Anthropic Claude). Public surface:

```python
get_game_details(game_id, title, system_name, system_folder, existing_metadata) -> dict | None
check_api_status() -> dict
```

Text-only. AI never returns images, screenshots, videos, or manuals — `AI_FILLABLE_FIELDS` is the explicit allowlist.

**What AI Fill corrects** (PASS-59-242). In `VALIDATE_FIELDS` it replaces a stored value it disagrees with, once both are in stored form (`1-4` players is 4; a list compares as a set). A value credited `manual` is never replaced (user, 2026-11-04). A value credited `MobyGames` is neither shown to the AI nor replaced, because MobyGames' Terms of Use forbid grounding an AI with its content (user, 2026-11-23); pinned by `tests/test_pass59_242_user_edits.py`. Every edit path credits a person for each changed field of `field_sources.HAND_EDITED_FIELDS` through `routes/games.py::_note_hand_edits`.

**`FIELD_SCHEMAS`** pins canonical values for every dropdown-style field (`genre`, `game_structure`, `perspective`, `dimension`, `modes`, `save_type`, `other_platforms`, every rating system). The AI prompt presents these allowlists to the model; the response validator enforces them post-call (drops or maps unknown values). The full schema lives in `scraper/field_vocabulary.py` and the prompt construction in `scraper/scrape_ai.py` — do not duplicate the strings here, they drift.

**`PLATFORM_ALIASES`** maps non-canonical platform names the AI may produce (`ps1` → `PlayStation`, `playstation portable` → `PSP`).

**Integer-column trap (Pass 45.3):** AI Fill writes through `services/ai_fill.py`. The integer columns (`players`, `critic_score`, `critic_score_count`, `user_score`, `user_score_count`, `units_sold`) coerce via `int(float(value))`. If the AI returns `"0"`, that becomes `0` — and a bare `field = ?` UPDATE then clobbers a curated `players=4` with `0`. Fix: any integer coerce to `0` is **skipped** entirely from the UPDATE clause (chosen over `COALESCE(NULLIF(?, 0), col)` because the existing `should_apply` filter already guarantees we only reach the int-coerce on values worth writing). Regression tests in `tests/test_pass45_security.py::TestPass45_3*`.

**Sales (`units_sold`):** Wikipedia's best-selling games lists fill it first, in the scrape's gap-fill and in AI Fill (`wikipedia_sales`, PASS-59-344): one page per console, `PAGES`, kept a month in `data/wikipedia_sales.json` and matched to the title here, so only the page's name is sent. A title the page lists with two figures is left out. The AI then fills it for a game no list has; no API scraper publishes sales. A figure still empty is asked in a call of its own (`scrape_ai._sales_prompt`), never inside the combined prompt, and with web search where the provider has it (PASS-59-343). It asks for lifetime copies sold on the row's platform from free published sources, and separately for a total published only across several platforms. That total goes to `games.sales_all_platforms` as JSON `{"units", "platforms"}`, fill-only, and shows on the analytics page alone; `units_sold` stays empty (user, 2026-11-25). `parse_units_sold()` turns what a model writes (`"2.4 million"`, `"~850k"`, `"2,400,000"`) into an integer and drops anything above 500 million; an answer it refuses is logged as written.

**Release dates by region (`release_dates`):** IGDB and ScreenScraper fill it from their per-region dates, and the AI fills it when no source has, in the scrape's AI gap-fill and in AI Fill. A stored region keeps its date; a source only adds regions it lacks (`release_dates.merge_release_dates`). The prompt asks for an object keyed by region code (`NA`, `EU`, `JP`, `AU`, `KR`, `CN`, `TW`, `BR`, `AS`, `WW`) with `YYYY-MM-DD`, `YYYY-MM` or `YYYY` dates. `services/release_dates.parse_release_dates()` also takes region names (`"Japan"`, `"PAL"`) and a list of `{region, date}`, drops unknown regions and impossible dates, and the column stores compact JSON in region order. `release_date` stays the date of the row's own release.

**How exact a date is (PASS-59-207).** `release_date` holds `YYYY-MM-DD`, `YYYY-MM` or `YYYY`, as much as the source knows.

- **IGDB**: `release_dates` entries for this console, read with their `date_format`. `first_release_date` is never stored: it is the earliest for any console or region, and a year-only one reads as 31 December. A record with no entry for this console gives no date. The Famicom and Super Famicom count as the NES and SNES, because IGDB files Japanese releases under them.
- **Which region**: `release_dates.pick_release_date`: this copy's region, a worldwide release, the user's preferred regions, then the earliest.
- **Padded dates**: `release_dates.source_date` turns `YYYY-01-01` into `YYYY` for every source but IGDB, and for ES-DE the first of any month into `YYYY-MM`. 1 January 1970 is dropped.
- **RAWG**: this console's `released_at`, else the record's `released`.
- **Filling out**: a date for this copy's own region replaces a stored year or month it agrees with, such as `1987-06-14` over `1987`. This comes only from IGDB and ScreenScraper, and is the one way a scrape changes a filled date outside Full Re-scrape. RAWG, TheGamesDB and ES-DE never do it, as they cannot say the day belongs to this region.
- **Disagreements**: a date over a year from the regional date of the copy's region is logged and left, as neither is proof.
- **Older rows**: ROM Tools > Tidy Release Dates (`game_cleanup.fix_release_dates`) cuts stored dates back by the source `scrape_history` credits. A date no scrape credits stays, except 1 January 1970.

**Franchise (PASS-59-212).** Only a source that names a series fills it: IGDB (`franchise`, `franchises`, then `collections`), ScreenScraper (`familles`, a repeated name kept once) and the AI. TheGamesDB and RAWG name none, and nothing derives one from a title.

**Full Re-scrape keeps what no source gave (PASS-59-214).** Before the derived steps run, `region`, `save_type`, `controller_support` and every rating no source filled are seeded from the row, so cross-mapping, inference and the folder guess have nothing to write over. A curated system controller still wins. If the merged scrape fails unexpectedly, the scrape reports failure and writes nothing; no single-source route takes over.

**Clean text (PASS-59-213).** `canonicalize_metadata` cleans what is about to be saved, from any source.

- **Descriptions**: `normalization.clean_description` removes web codes, Windows line endings, heading and bullet marks, and footnote marks. ScreenScraper's is taken only in a wanted language, so a French-only one leaves the field for the next source. IGDB's `summary` comes before `storyline`.
- **Companies**: `normalization.COMPANY_ALIASES` holds plainly one company under several spellings. Separate companies stay separate. A suffix after a comma ("Co., Ltd.", ", Inc.") belongs to the name before it: `normalization.split_names` splits a name list, and the Library cards' `firstCompany` keeps the same suffix list (PASS-59-299). A comma inside brackets is part of the name, in both (PASS-59-301). The user merges look-alikes in Settings > Normalization: `normalization.company_lookalike_groups` suggests them and `merge_companies` rewrites both fields and saves `company` rules in `normalization_rules`, which `company_aliases` lays over `COMPANY_ALIASES`. Nothing merges by itself (PASS-59-300).
- **One spelling per name (PASS-59-298)**: a new franchise, publisher or developer that differs from a library name only in capitals takes the library's most-used spelling (`normalization.use_library_spellings`, run by the scrape save and AI Fill); a company alias wins over it, and a game's own stored name is not changed. The AI is asked for official capitals. Spellings already saved change only when the user picks one in Settings > Normalization.
- **Alternate titles**: IGDB's executable names are skipped; RAWG's are used only from a one-console record.
- **Region**: `_normalize_region` keeps one value from `USA/Europe` and turns `North America` into `USA`. A single value outside the options stays, as `France` is true and the default would not be.

**AI answers are checked and marked** (PASS-59-211).

- A score needs a stated scale or a value above 10: `8.5/10` becomes 85, a bare `7` is refused, and so is anything above 100. A sales range, a sum of money or a figure under 1,000 is refused. A list answer is joined, a placeholder such as `N/A` is dropped, and a game's own system is removed from `other_platforms`.
- A score count is written only with an AI score from the same answer. `services/field_sources.py::ai_marks` also hides a stored AI count beside another source's score.
- A scrape gap-fill asks only about empty fields. With no search tool, the prompt says so and asks for remembered published figures only.
- AI Fill keeps a value it replaces under `replaced` in its history entry.
- The per-system save type guess is gone for cartridge systems, and AI Fill no longer writes `Standard Edition` by default.

**AI age ratings** (user, 2026-11-02). They stay, new and stored. The game page marks each `AI guess`, and says it is based on the game's content and when each board started. A rating credited `AI` or `ratings (inferred from content)` is marked; a scraper's value or a person's edit is not. A cross-mapped rating is marked when every rating it could come from is a guess (PASS-59-242). Only the game page carries marks; the library cards do not.

Start years in `RATING_SYSTEMS`, checked 2026-11-02:

| Board | Year | Source and strength |
|---|---|---|
| ESRB | 1994 | esrb.org |
| PEGI | 2003 | secondary sources agree |
| CERO | 2002 | secondary source |
| USK | 1994 | secondary sources agree |
| ACB | 1994 | when game classification began; secondary sources agree |
| FPB | 1998 | when the board began work, including games; one source |
| GRAC | 2006 | founded as the Game Rating Board; secondary sources agree |
| ClassInd | 2001 | when games began; one weak source |
| CADPA | 2020 | standard released December 2020, in force July 2021 |

**Official title** (user, 2026-10-27). For a game with a ROM and an unlocked title, `get_game_details` also asks for `official_title` (the title as released in the ROM's region) and `old_title_region`. Both are outside `AI_FILLABLE_FIELDS`; `_validate_all_fields` keeps them after `_clean_official_title`. `metadata_merger.apply_ai_to_metadata` (manual and bulk scrape) and `services/ai_fill.py` (the AI Fill button and Bulk AI Fill) rename the game to it, keeping the replaced name as an alternate title tagged with `old_title_region`. It is an exception to fill-only for `title`, as the user asked. A locked title is never asked about, and `_save_game_row` never writes one. Pinned by `tests/test_ai_official_title.py`.

**Circuit breaker:** `_ai_breaker` (5 failures / 120 s recovery) wraps `fetch_ai_metadata` calls from `hybrid_scraper` so a repeatedly-failing provider doesn't burn a quota on every gap-fill attempt.

---

## 13. Adding a new source

End-to-end checklist for a new remote source `foo`:

1. **Create `scraper/scrape_foo.py`** with:
   ```python
   def search_games(title, system_name=None, limit=10) -> list[dict]:
       # Returns list of {id, name, source: 'foo', scraper: 'foo',
       #                  release_date?, platform?, platform_match?, region?, ...}
       ...

   def fetch_game_details(game_id) -> dict | None:
       # Returns the canonical record fetched by ID.
       ...

   ```
   All HTTP calls go through `base_scraper.http_get` / `http_post`. All image downloads go through `base_scraper.download_image` or `metadata_merger._download_and_finalize`. No bare `requests.get` calls.

2. **Add an `apply_foo_to_metadata(metadata, foo_data, db_game_id, result, fill_only=False)`** in `scraper/metadata_merger.py`. Pattern: title is `if not metadata['title'] or not fill_only`; every other field is `if not metadata['field']`. Append `f'<field> (FOO)'` to `result['filled_fields']` on each fill. Use `normalize_title`, `normalize_genre`, `normalize_modes`, `normalize_esrb_rating` for canonical values. For images, call `_download_and_finalize` and only set `metadata[field] = filename` on `True`. For screenshots, use `keep_screenshot_if_unique` against `get_existing_screenshot_hashes`.

3. **Wire into `hybrid_scraper.apply_hybrid_metadata`**:
   - Add an `elif primary_source == 'foo':` branch wrapped in `try / except` (Pass 41.4.B pattern; log + fall through to gap-fill on exception).
   - Add an `elif fallback_source == 'foo':` branch in the gap-fill loop with `if secondary_sources` shortcut + fresh-search path (use `_pick_best_secondary` / `_pick_best_fallback`).

4. **Wire into `scraper_manager.ScraperManager.search_games`**:
   - Import `search_games` as `search_foo`.
   - Add a `FOO_AVAILABLE` try/except import flag.
   - Add a search block (mirror the TGDB block) that calls `_foo_breaker(search_foo)` and sets `result['source'] = 'foo'`, `result['score'] = calculate_foo_score(result, title)`.
   - Add `'foo'` to `source_map` for the priority boost.
   - Add a `calculate_foo_score` in `scraper/match_scorer.py` mirroring the existing per-source scorers (title score + platform-match +150 + region bonus).

5. **Settings**:
   - Add `'foo'` to the default `priority` list and `enabled` dict in `scraper_manager.load_scraper_settings`.
   - Add the API key under `api_keys` in `data/scraper_settings.json` and route it via `get_api_key('foo_apikey', 'FOO_API_KEY_CONFIG_NAME')`.
   - Add a `SCRAPER_FOO_ENABLED` default in `config.py` + `config.example.py`.

6. **Tests** (required for landing):
   - `tests/test_scrape_fill_only.py` — add `apply_foo_to_metadata` to the media tests, so stored media stays and empty media fills.
   - `tests/test_hybrid_scraper.py` — pin per-source scoring extras against `scraper/match_scorer.py`.
   - `tests/test_pass40_9_16_security.py` (the Pass 40 SSRF tests) — if `foo` downloads images, add SSRF + redirect-chain tests asserting it goes through `base_scraper.download_image`.

7. **Docs** — extend §2 source inventory; add `foo` to the §4 default priority order if it ships enabled; update CLAUDE.md "Scraper fill-only invariant" only if `foo` introduces a new exception (it shouldn't).

---

## 14. Known invariants

- Every `?` in a scraper UPDATE is wrapped in `COALESCE(?, column)` (Pass 30.4 / 40.6 / 45.3).
- Fill-only across every source; the documented exceptions are the list in §5.
- Screenshots are always *appended*, never replaced. Dedup via dHash with Hamming threshold 10.
- ScreenScraper, TheGamesDB, IGDB and RAWG downloads pass the game id as `screenshot_of`; `services/screenshot_fit.py` refuses a Game Boy original with too many colours (PASS-59-161). It decides by exact colour count, only on an unscaled lossless original, and before finalizing. ZX Spectrum and C64 are not refused: real originals overlap other systems' shots. ES-DE copies and manual uploads are not checked.
- Media fields (`boxart`, `boxart_3d`, `boxart_back`, `fanart`, `game_logo`, `video`, `manual`) are filled only when empty; clear them via the edit modal to force a re-fetch.
- Stale media references (file deleted, filename still in DB) are detected pre-merge and conditionally NULLed under `WHERE id = ? AND <field> = ?` (Pass 40.15).
- Every image download MUST go through `base_scraper.download_image` or `metadata_merger._download_and_finalize` — both gate on SSRF, walk the redirect chain, pin the resolved IP, stream with `MAX_MEDIA_DOWNLOAD_BYTES` cap (50 MB default), and write atomically (Pass 25.7, 32.6, 32.7, 40.7, 40.15, 45.2).
- Every API call from a `scraper/` module goes through `base_scraper.http_get` / `http_post` — backoff with jitter on 429/5xx, optional `max_bytes` cap (Pass 26.4, 32.14). Route-level key and status probes in `routes/scraper.py` are exempt (§10).
- `players` is INTEGER; ranges like `"1-4"` are normalised to the max (4) via `re.findall + max` before save. `normalize_players_value` is the canonical helper for route-layer writes (Pass 40.6).
- `genre` values are hyphenated and constrained to `FIELD_SCHEMAS` in `field_vocabulary.py`. New genres added to either list must be added to both.
- Curated DB-default controllers always override scraped/AI controller values (`get_system_default_controller_name`), never one a person typed (credited `manual`, PASS-59-242).
- Per-source primary fetches are wrapped in `try / except`; on failure the orchestrator logs and falls through to gap-fill (Pass 41.4.B). The final UPDATE is **not** wrapped — drift between the metadata dict and the binding tuple must fail loudly.
- ScreenScraper search results are cached for 10 min. Settings JSON is cached for 30 s. Per-source circuit breakers open after 5 failures, recover after 120 s.
- AI Fill is text-only; never writes media. Integer-column writes skip the UPDATE clause when the coerced value is `0` (Pass 45.3).
- Sort title is auto-generated from title via `services/game_utils.py::generate_sort_title` during scrape and AI Fill.
- Rating cross-mapping fills empty rating systems from any present rating via the maturity-tier table in `services/game_utils.py`; content inference is the final fallback when no rating system is filled at all.
