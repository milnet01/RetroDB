# PASS-59-64 — Launch contract: resolving, spawning and the bundled player

**Status:** accepted (2026-09-26). The player's clauses (§4.4–4.6) built in v3.31.0 (2026-10-22); only Linux is tested.
Amended by PASS-59-139 (2026-10-23): the player is the official RetroArch,
downloaded by Get RetroArch (`services/player_install.py`; installing again
keeps the files made in the old program's own folders), and network
commands are on only in a launch's run layer, where RetroDB sends a command.
Linux and Windows installs tested; macOS untested.
**Kind:** implement.
**Source:** ROADMAP PASS-59-64 (review-code launch lane 2026-09-01; scope
widened by user decisions 2026-09-26, relayed with the RetroArch fork session).
**Pairs with:** PASS-59-81 (core ranking, per-game settings presets, core
download). **Blocker for:** PASS-59-53, PASS-59-54, PASS-59-55, which implement
clauses of this spec.

Layman: this is the rulebook for how RetroDB starts a game — which program it
runs, what it tells that program, how it stops it — including the bundled
player that sets up cores and settings for you.

## 1. Goal

One contract for the launcher subsystem, so that each module in it can be
reviewed against intent rather than against its own docstrings. After this
ships, three things are true. The resolver's precedence, template expansion
and error reporting are defined and tested. The process registry has a
lifecycle something actually runs. And RetroDB can launch games in a bundled
player built from the RetroArch fork, handing it a core and per-game
settings, with changes the user makes during play kept as that game's
settings.

## 2. Problem

The code cites a spec that was never written:
`services/launch_resolver.py` ("spec §Resolution algorithm"),
`services/launcher/registry.py` ("spec §Future work F1") and
`services/launcher/__init__.py::get_launcher` ("spec §F5"). Against the code
as it stands:

1. **Binary precedence is inverted.** `launch_resolver.py::_resolve_binary`
   returns the `retroarch_binary` setting before it reads the emulator row's
   `binary_path_override`. The AppImage scanner in
   `routes/launch_settings.py::api_emulators_detect` writes an override that
   therefore cannot affect a RetroArch launch, and reports it as applied.
2. **Launch arguments are editor-writable and unchecked** (PASS-59-53).
   `games.launch_args_override` is written by the `edit_metadata` branch of
   `routes/games.py::game_detail`, which needs `edit`, and
   `resolve_launch_context` splits it straight into argv. An appended
   `-L <path>` makes RetroArch load any shared object as the server user.
3. **Three template variables cannot work as documented** (PASS-59-54).
   Substitution is per token after `shlex.split`, so a multi-word value
   becomes one argv element, and an empty one becomes an empty-string
   argument. An unbalanced quote in an extra-args field raises an uncaught
   `ValueError`, which `@handle_api_errors` turns into a 500 on every launch.
4. **`{disc_paths}` is always empty.** `_disc_paths_for_game` queries a
   `bonus_discs` table that no migration creates, and its bare
   `except Exception` returns `[]`. Bonus discs are really linked by
   `games.parent_game_id` and `games.is_bonus_disc`.
5. **The registry never collects garbage** (PASS-59-55).
   `ProcessRegistry.gc` has no production caller, so `_entries` grows for
   the life of the process, and `active()` polls every entry ever launched.
6. **`launcher_backend = 'remote'` is accepted and breaks every launch.**
   `settings_validators._ALLOWED_LAUNCHER_BACKENDS` contains `'remote'`, and
   `get_launcher` raises `NotImplementedError` for it.
7. **There is no player mode.** RetroDB launches the user's own RetroArch
   with `-L <core> <rom>` plus one overrides file (INV-13), so every other
   per-game setting is the user's job, in RetroArch.

## 3. Scope decisions (agreed with the user)

All 2026-09-26, by the user unless marked otherwise.

1. **Platforms:** Linux, Windows and macOS. Only Linux is built and tested
   here; the Windows and macOS clauses are marked *unverified*.
2. **Player argv** is RetroArch's own command line (§4.4). Existing config
   keys are preferred over new flags or fork code.
3. **I/O:** stdin and stdout are null. A fatal player error ends with one
   plain-language stderr line. Exit code 0 means success. Process exit is
   the "game exited" signal.
4. **Closing content quits the player process**, never returning to its
   menu.
5. **Shutdown is per platform** (§4.6). The fork session's source reading
   refined the mechanism: SIGTERM on Linux only, RetroArch's network `QUIT`
   on macOS and Windows.
6. **Ownership:** RetroDB owns the player profile directory, including the
   cores directory. It is kept apart from the user's own
   `~/.config/retroarch`. The player writes its saves, states, remaps and
   menu choices there.
7. **BIOS** is read from the user's existing RetroArch system directory.
   RetroDB never writes it, except FBNeo's cheat file for one session
   (PASS-59-155 §4.9). With a BIOS folder set in Settings > Paths
   (PASS-59-352), the player instead uses `<profile>/system`: links to the
   user's system directory's contents plus each file the core's `.info`
   names, found by name under the BIOS folder (`services/player_bios.py`).
   Where the player keeps a real folder of its own there, each launch also
   links files added to the user's matching folder since. A real file is never
   replaced. Neither of the user's folders is written.
8. **RetroAchievements login belongs to the player.**
9. **Nothing flows back** beyond the exit code, the stderr tail, and the
   settings files §4.5 reads after a session.
10. **The player is the official RetroArch**, downloaded from libretro by
    Get RetroArch and named `RetroArch (RetroDB)`; RetroDB links and
    downloads it and does not redistribute it, and shows no RetroArch logo
    (user, 2026-10-23, PASS-59-139; this replaces the 2026-09-26 choice of
    a renamed fork build). This spec calls it *the player*.
11. **The player is a pinned official stable build**, moved to the next
    stable when it ships (user, 2026-10-23). The command-line contract in
    §4.4 does not change when it does.
12. **RetroDB applies the best settings per game automatically; the user
    can change them.** The ranking and the presets are PASS-59-81's. This
    spec carries them to the player.
13. **Changes made in the player's menu during play are kept** as that
    game's settings, win over RetroDB's recommended ones from then on, mark
    the game *customised*, and are undone by *Reset to recommended*.
14. **`launch_args_override` is admin-only**, like every other argv input.
15. **The player is its own emulator row**, the default wherever it has a
    core. The user's own RetroArch row stays selectable and launches exactly
    as today.
16. **(Author, by deduction from §3.13:)** a game override, a
    content-directory override and a core override saved from the player's
    menu are all absorbed into the launched game's settings. §3.13 says
    in-game changes are kept *as that game's settings*. Applying a core or
    folder save to other games is left out.
17. **(Author, by deduction from §2.4:)** `{disc_paths}` is retired, not
    repaired. No seeded or live template uses it (`grep -c disc_paths
    data/emulator_seeds.json` → `0`; the live `emulators` table holds none),
    and multi-disc games launch through the `.m3u` files RetroDB creates.
18. **(Author, by deduction from §2.1:)** the most specific binary source
    wins: the row's `binary_path_override`, then `retroarch_binary` for
    RetroArch rows, then `PATH`.
19. **(Author, by deduction from §2.6:)** the remote backend (`§F5`) is
    not planned. `'remote'` leaves the allowlist. The registry stays
    in-process (`§F1`); RetroDB's server is one waitress process, so that is
    a stated limit, not a defect.

## 4. Design

### 4.1 Resolution

`services/launch_resolver.py::resolve_launch_context(game_id)` keeps its
shape and its steps. The changes:

- **Binary:** `_resolve_binary` applies §3.18's order. An override that
  is set but not executable still raises `LaunchResolutionError`.
- **Template variables.** Scalar: `{rom}`, `{rom_dir}`, `{rom_name}`,
  `{retroarch_core}`. List: `{system_extra_args}`, `{game_extra_args}`, and
  `{fullscreen_flag}` (PASS-59-91 §4.6; never auto-appended). A
  template token that is *exactly* a list variable expands to zero or more
  argv elements, `shlex.split` of the value. A list variable inside a larger
  token raises `LaunchResolutionError`. `{disc_paths}` is removed, so a
  template using it gets the existing "Unknown template variable" error.
- **Parse errors:** every `shlex.split` (template, `extra_args`,
  `launch_args_override`) converts `ValueError` into a
  `LaunchResolutionError` that names the field. `routes/launch.py` already
  maps that to 422.
- **Auto-append** of extra args when the template lacks the token is kept
  for every row except the player's (§4.4).

### 4.2 Who may write argv inputs

`games.launch_args_override` is written only by a caller holding
`manage_settings`. The `edit_metadata` branch of `routes/games.py::game_detail`
leaves the stored value unchanged when the caller lacks it, and the edit
modal hides the field. Emulator rows (`routes/emulators.py`) and the
`retroarch_*` settings are already admin-only and stay so.

### 4.3 Process registry

- `LocalLauncher.active()` first marks exited every entry whose process has
  ended (`poll()` is not `None`), then calls `ProcessRegistry.gc()`. So an
  entry that exited more than `post_exit_ttl_s` (3600 s) ago is dropped on
  the next nav-badge poll, whether or not anyone polled its status. Today
  only `status()` and `kill()` mark an entry exited, and `gc()` skips any
  entry never marked.
- `routes/launch.py::api_launch_game` keeps finding a running session of the
  game in `launcher.active()`, because that call also marks exits and runs
  their hooks (§4.5). `ProcessRegistry.find_running_by_game` and
  `ProcessRegistry.remove` have no caller and are deleted.
- `LaunchContext` gains `is_player`, so the launcher knows which sessions
  get the post-exit hook.
- `'remote'` is removed from `_ALLOWED_LAUNCHER_BACKENDS`. `get_launcher`
  loses its `remote` branch and treats any stored backend other than
  `'local'` as `'local'`, logging a warning. `get_setting` does not
  validate on read, so a saved `'remote'` reaches `get_launcher` unchanged.

### 4.4 The player: profile, row and argv

**Profile.** A RetroDB-owned directory, `<BASE_DIR>/data/player/`:

```
data/player/
  retroarch.cfg          # base cfg: created by RetroDB, then the player's
  cores/                 # RetroDB-owned; PASS-59-81 fills it
  settings/system/<system folder>.cfg
  settings/game/<game_id>.cfg
  settings/game/<game_id>.opt
  settings/game/<game_id>.json   # RetroDB's record of what it wrote (§4.5)
  config/                # the player's config_directory (its own files)
  rejected/              # override files §6 could not parse
  run/                   # per-launch layers (§4.6)
  saves/  states/  remaps/
```

`BASE_DIR` is `config.BASE_DIR`, which is writable in a frozen build too.

**Row.** A new `emulators` row for the player, marked by a new column
`is_player INTEGER NOT NULL DEFAULT 0` (migration 020). Its name is
`RetroArch (RetroDB)` (migration 022, PASS-59-139), program `retrodb-player`. `GET /api/emulators` leaves the row out while its program is not
found, so Settings > Emulators does not list software the user cannot
have yet (user, 2026-10-22). Author's choices,
because the resolver's RetroArch path cannot serve it:

- `is_retroarch = 0`. The player never reads `retroarch_binary` or
  `retroarch_cores_dir`, which point at the user's own RetroArch.
- **Binary:** the row's `binary_path_override`, else the RetroArch that
  Get RetroArch installed under `<profile>/app/` (PASS-59-139), else
  `binary_name` on `PATH` — §3.18's order with that step in place of
  `retroarch_binary`. The installed Linux program runs with `HOME` set to
  the settings folder libretro ships beside its AppImage, as the AppImage
  itself does.
- **Core:** `<profile>/cores/<system_emulators.retroarch_core>`. The
  player reuses that column for the core file name.
- **argv** is built by an `is_player` branch in `resolve_launch_context`,
  not from `args_template`, in the shape below.

**Who writes what.** Its migration inserts the player's `emulators` row,
with no `system_emulators` rows. PASS-59-81's core installer owns the rest:
when it installs a core for a system, it writes that system's player
`system_emulators` row with `retroarch_core`, makes it the default only
where the system has no default mapping that resolves (PASS-59-81 §3.7),
and writes `settings/system/<folder>.cfg`. Until then the player stands in
at Play for a system in PASS-59-81's table whose default does not resolve.

When the player row becomes `is_default = 1` in `system_emulators` for a
system, the same write sets `is_default = 0` on that system's other rows.
The resolver takes the lowest-id default row, so the RetroArch row would
otherwise keep winning. The user's RetroArch row is otherwise untouched: no
profile, and no `--appendconfig` but INV-13's overrides file.

**Base cfg keys** RetroDB sets before every player launch. It rewrites only
these keys and keeps every other line, so global menu choices the player
saved there survive:

```
config_save_on_exit       = "false"
auto_overrides_enable     = "false"
game_specific_options     = "false"
global_core_options       = "false"
quit_on_close_content     = "2"      # quit when launched from the CLI
confirm_quit              = "false"  # required: see §4.6
ui_companion_start_on_boot = "false"
rgui_config_directory     = "<profile>/config"
savefile_directory        = "<profile>/saves"
savestate_directory       = "<profile>/states"
input_remapping_directory = "<profile>/remaps"
libretro_directory        = "<profile>/cores"
system_directory          = "<the user's RetroArch system dir>"   # <profile>/system with a BIOS folder (§3.7)
cheat_database_path       = "<profile>/cheats"   # PASS-59-155 §4.5
apply_cheats_after_load   = "true"               # PASS-59-155 §4.5
```

Verified by the fork session in its `local/fixes-2026-09` source: with
`config_save_on_exit = "true"`, the player writes the merged settings,
including RetroDB's appended ones, into the base cfg at quit. With
`auto_overrides_enable = "true"`, RetroArch's own override files layer over
RetroDB's settings. With either `.opt` key true, a `.opt` in the config
directory beats `core_options_path`.

These keys would work in an appended layer too. `config_load_file` merges
every `--appendconfig` file into one config before it reads any setting, so
an appended key behaves exactly like a base-cfg key (fork session,
`configuration.c`). They stay in the base cfg because RetroDB resets them
there before every launch.

The base cfg also sets `network_cmd_enable = "false"`. A launch that
sends a command turns it on in its run layer only: on macOS and Windows for
QUIT (§4.6), and for a `.m3u` game on every platform for Next disc
(PASS-59-139). RetroDB never sets it anywhere the user's own RetroArch
reads. Official RetroArch 1.22.2 binds that UDP port on every interface;
a later stable release adds `network_cmd_bind_address` (upstream
`b5172edaa1`), which RetroDB will set to `127.0.0.1` once it pins that
release.

Verified by the fork session in `local/fixes-2026-09` as well:
`quit_on_close_content = "2"` exits when a core or content was given on the
command line, so it applies to RetroDB's `-L` launches but not to the
player opened bare.

**Game cfg.** RetroDB writes `settings/game/<game_id>.cfg` before every
launch. It holds at least
`core_options_path = "<profile>/settings/game/<game_id>.opt"`, plus the
per-game settings PASS-59-81 recommends or the user chose.

**argv** (the contract the fork's player binds to):

```
<player> --config <profile>/retroarch.cfg
         --appendconfig "<settings/system/<folder>.cfg>|<settings/game/<id>.cfg>[|<run/<token>.cfg>]"
         [<system extra args> <game extra args>]
         -L <absolute core path> <absolute content path>
```

The run layer is present when the launch turns network commands on: on
macOS and Windows, and for a `.m3u` game (§4.6). It is also present when the
launching user has signed in to RetroAchievements, and holds their sign-in for
this launch alone (`services/ra_sign_in.py`). Extra args,
when set, are `shlex.split` and placed before `-L`; the auto-append of
§4.1 does not apply to the player.

`--appendconfig` is RetroArch's `RARCH_PATH_CONFIG_APPEND`: a `|`-separated
list applied in order over `--config`, so run beats game beats system beats
base. A
system cfg that does not exist is left out of the list. That is hygiene,
not a requirement: RetroArch skips an unreadable appended file, logs
"Failed to append config", and carries on (fork session,
`config_load_file`). Every path is absolute. No path in the list may
contain `|`.

### 4.5 Keeping in-game changes

- **Core options** changed in the player's menu are written by the player
  to `core_options_path`, the game's `.opt`.
- **Other settings** saved from the menu land as override files under the
  player's `rgui_config_directory` D, in `D/<core>/`: `<content file name
  without extension>.cfg` (game), `<content's parent directory name>.cfg`
  (folder), `<core>.cfg` (core). `<core>` is the core's runtime
  `library_name`, which RetroDB does not predict. After a player session
  exits, RetroDB looks in every subdirectory S of D for
  `S/<content file name without extension>.cfg`,
  `S/<content's parent directory name>.cfg` and `S/<S's own name>.cfg`.
  D is inside the RetroDB-owned profile, so any such file came from the
  player. RetroDB merges whichever exist into
  `settings/game/<game_id>.cfg`, core first, then folder, then game (§3.16),
  and deletes them. A missing file means nothing to absorb. Verified by the fork session: the file holds only the
  user's changes relative to the settings loaded for that launch, never
  RetroDB's own values echoed back. The merge drops every key in §4.4's
  base block and every `network_cmd_*` key, so a menu save cannot re-enable
  what RetroDB requires off.
- **One player session at a time** (author's choice). D is shared, so a
  second session's core or folder override would otherwise be absorbed into
  whichever game exited first. `api_launch_game` refuses a player launch
  with 409 while another player session is running, whatever
  `launch_concurrent_same_game` says. When the other session is another game,
  the reply carries its `existing_token` and a `confirm` sentence naming it,
  which the page asks before stopping it.
- **A restart during play.** The launcher's list and the hook live in memory,
  so each player launch also writes `<profile>/run/session.json` (game, ROM,
  token, process id). A player launch with no player listed, and each start of
  RetroDB, read it: while that process still runs, a launch is refused with
  409; otherwise the hook runs then (`services/player.py::settle_left_session`).
- **When the hook runs.** The post-exit hook runs once per player session,
  synchronously, inside the call that first marks the registry entry
  exited: `status()`, `kill()` or `active()` (§4.3). `api_launch_game`
  calls `active()` before it resolves, so a finished session's hook has
  always run before the next launch writes a game cfg.
- **Customised.** Beside the game's `.cfg` and `.opt`, RetroDB keeps
  `settings/game/<game_id>.json` (author's choice). It records every key and
  value RetroDB last wrote to each file, the keys the user has set, and the
  *customised* mark. After a session, a key whose value differs from what
  RetroDB wrote, or that was absorbed from an override, becomes a user-set
  key and marks the game *customised*. RetroArch writes every core option to
  the `.opt`, defaults included: an option RetroDB never wrote is only noted
  (`seen`) and kept in the file, and becomes user-set when it later differs. From then on RetroDB regenerates
  only the keys that are not user-set. A damaged `.json` is kept beside
  it as `<game_id>.json.corrupt-<time>`. One that cannot be read at that
  moment stops the launch, so an empty record is never saved over it.
- **Reset to recommended** deletes the game's `.cfg`, `.opt` and `.json`,
  and the FBNeo cheat copy that `.json` names (PASS-59-155 §4.9).
  The next launch writes fresh ones. It is
  `POST /api/games/<game_id>/player-settings/reset`, gated on `edit`
  (author's choice).

### 4.6 Output and shutdown

Output is unchanged from `services/launcher/local.py::LocalLauncher`:
`stdin` and `stdout` are `DEVNULL`, and stderr goes to a per-launch file
under the logs folder, never to a pipe: a restart would close its reader and
the running game would die of SIGPIPE. A watcher thread waits for the child,
keeps the file's last `_STDERR_TAIL_BYTES` (4096) to show on exit, and
removes it. For a launch with a `user_id`, the same thread then records the
play session (`docs/specs/PASS-59-332-play-sessions.md` §4.3).

Stopping a player, as the fork session read its source:

- **Linux:** one SIGTERM. RetroArch's handler sets a flag, and the next
  frame runs a normal quit that unloads content and writes SRAM. A
  **second** SIGTERM calls `exit(1)` with no save, and a third calls
  `abort()`. So `kill()` sends SIGTERM **at most once per process**. A
  repeated kill request for a process already signalled only waits out the
  remaining grace, then escalates to SIGKILL. That quit also writes RTC
  data: `path_init_savefile_rtc` puts the `.rtc` file in the same save list
  as SRAM (fork session, `save.c`). The 5 s grace is unmeasured (§15 Q3).
- **macOS:** the fork sets no signal handler, so SIGTERM ends the process
  without a save. RetroDB sends `QUIT` over UDP to `127.0.0.1` on the
  launch's `network_cmd_port`, waits the grace, then SIGKILL. *Unverified at
  runtime.* `QUIT` is the quit key, so it obeys `confirm_quit`. With
  `confirm_quit = "true"`, one `QUIT` only shows "press again to quit",
  which is why §4.4 requires it false (fork session, `command.h`). `QUIT`
  is acted on with the menu open and while paused, except for a few frames
  after the menu opens or closes, when input flushing drops it silently. So
  if the process is still alive 1 s after the first `QUIT`, RetroDB sends
  one more before the grace runs out. With `confirm_quit` false a second
  `QUIT` is harmless (fork session, `runloop_check_state`).
- **Windows:** the same `QUIT`, then `TerminateProcess`, which cannot flush.
  *Unverified.*
- When a launch turns network commands on (§4.4), the port is chosen free
  per launch and written with `network_cmd_enable = "true"` into a last
  `--appendconfig` layer, `<profile>/run/<token>.cfg`, which is deleted
  after the session. The launch keeps the port, and Next disc sends
  `DISK_NEXT` to it (PASS-59-139); only macOS and Windows also quit through
  it. It comes after the game cfg, so a network key
  absorbed into a game's settings cannot override it. RetroArch reads
  an appended `network_cmd_port` like a base-cfg key and builds the command
  interface after loading settings (fork session, `input_driver.c`).
- Every other emulator row keeps SIGTERM, grace, SIGKILL, with the same
  at-most-once SIGTERM: `LocalLauncher.kill` applies it to every process.

## 5. Invariants

- **INV-1** — A RetroArch row with both `binary_path_override` and the
  `retroarch_binary` setting set launches the override.
  *Test:* `tests/test_launch_resolver.py` — both set, assert
  `ctx.binary` is the override.
  *Breaks when:* `_resolve_binary` consults the setting first, as it does
  today.

- **INV-2** — A caller without `manage_settings` cannot change
  `games.launch_args_override`.
  *Test:* `tests/test_routes_launch.py` — an editor posts `edit_metadata`
  with `launch_args_override=-L /tmp/x.so`; the stored value is unchanged.
  *Breaks when:* the `edit_metadata` branch writes the field for `edit`
  alone, as it does today.

- **INV-3** — A template token that is exactly `{game_extra_args}` or
  `{system_extra_args}` expands to one argv element per word, and to none
  when the value is empty.
  *Test:* `tests/test_launch_resolver.py` — `game_extra` of
  `--a --b` with template `{game_extra_args} "{rom}"` gives
  `[..., '--a', '--b', rom]`; empty gives `[..., rom]`.
  *Breaks when:* substitution runs per token without expansion, which
  yields one element `'--a --b'` or an empty-string element.

- **INV-4** — A malformed quote in a template or an extra-args field
  yields a 422 whose message names the field, never a 500.
  *Test:* `tests/test_routes_launch.py` — `launch_args_override` of
  `--renderer "vulkan`; POST launch returns 422 and the message contains
  `launch_args_override`.
  *Breaks when:* a `shlex.split` `ValueError` escapes the resolver.

- **INV-5** — A ROM path containing shell metacharacters reaches the child
  as exactly one argv element, with no shell involved.
  *Test:* `grep -c "shell=True" services/launcher/local.py` → `0`; and
  `tests/test_launch_resolver.py` asserts a `$(x);` path is a single
  element.
  *Breaks when:* `Popen` gains `shell=True`, or the resolver re-splits
  after substitution.

- **INV-6** — An entry that exited more than `post_exit_ttl_s` ago is gone
  from the registry after the next `active()` call.
  *Test:* `tests/test_launcher_registry.py` — register a stub process that
  has exited, never calling `status()` or `kill()`; call
  `LocalLauncher.active()`, move the clock past the TTL, call it again, and
  assert `len(registry) == 0`.
  *Breaks when:* nothing in production calls `gc()`, as today, or
  `active()` does not mark exited entries before collecting.

- **INV-7** — `launcher_backend` accepts `'local'` only, and a stored
  `'remote'` still launches locally.
  *Test:* `tests/test_launch_settings_validators.py` —
  `validate_settings_value('launcher_backend', 'remote')` is rejected; with
  `'remote'` stored, `get_launcher()` returns a `LocalLauncher`.
  *Breaks when:* `'remote'` stays in `_ALLOWED_LAUNCHER_BACKENDS`, or
  `get_launcher` raises on a value the validator no longer allows.

- **INV-8** — A player launch's argv is exactly
  `[player, '--config', base, '--appendconfig', layers, *extras, '-L', core,
  rom]`, with every path absolute. `layers` is the system cfg if it exists,
  then the game cfg, then the run cfg when the session has run keys or a
  command port. `extras`
  is the system then game extra args, split, or nothing.
  *Test:* `tests/test_player_launch.py` — resolve a game whose default row
  is the player, on Linux and on a monkeypatched `darwin`, with and without
  extra args; assert the shape and `os.path.isabs` on every path.
  *Breaks when:* a relative core path, a missing game layer, a system layer
  after the game layer, a run layer before the game layer or with no run keys or port, or extra args after the content path.

- **INV-9** — Before every player launch, the base cfg holds every key in
  §4.4's base block with its stated value, whatever it held before.
  Every other line is kept.
  *Test:* `tests/test_player_launch.py` — write a base cfg with
  `config_save_on_exit = "true"` and `video_driver = "vulkan"`, resolve, and
  read back `"false"` and `"vulkan"`.
  *Breaks when:* RetroDB writes the base cfg once only, so the player's menu
  "save configuration" turns a key back on, or it rewrites the whole file.

- **INV-10** — A player launch whose profile path contains `|` is refused
  with a `LaunchResolutionError`, never spawned.
  *Test:* `tests/test_player_launch.py` — `BASE_DIR` monkeypatched to a
  path containing `|`; POST launch returns 422.
  *Breaks when:* the layer list is joined without the check, so RetroArch
  splits a path in two.

- **INV-11** — After a player session exits, the game's override file is
  merged into `settings/game/<game_id>.cfg` and deleted. No file means no
  change.
  *Test:* `tests/test_player_launch.py` — launch a stub player through
  `LocalLauncher` that writes an override holding
  `video_shader_enable = "true"` and `confirm_quit = "true"` and exits; call
  `active()`; assert the first key is in the game cfg, the second is not,
  and the override is gone. Launch it again writing
  no file and assert the game cfg is unchanged.
  *Breaks when:* the hook is not called on exit, or it overwrites the game
  cfg instead of merging, or merges a §4.4 base-block key.

- **INV-12** — A customised game keeps its user-set keys when RetroDB
  regenerates its recommended settings. *Reset to recommended* removes them.
  *Test:* `tests/test_player_launch.py` — write a game's settings, change
  one core option's value in its `.opt` as the player would, run the
  post-exit hook, regenerate with a different recommendation, and assert
  the user value survives. Reset, regenerate, and assert the recommended value.
  *Breaks when:* regeneration rewrites the whole game cfg.

- **INV-13** — Launching the user's own RetroArch row writes nothing under
  the player profile and passes no `--config`. Its one `--appendconfig` is
  `data/retroarch-overrides.cfg` (PASS-59-140, user 2026-10-21): it sets
  `fastforward_ratio` to RetroArch's default `0`, and on Linux
  `input_driver` to `wayland` or `x` as the session's `WAYLAND_DISPLAY` or
  `DISPLAY` says. A keyboard computer's core (`_KEYBOARD_CORE_PREFIXES`)
  gets `data/retroarch-overrides-keyboard.cfg` instead, which adds
  `input_auto_game_focus = "1"` (PASS-59-151, user 2026-10-21).
  A VICE core's launch also sets `_VICE_PAD_DEFAULTS` (right stick to the
  cursor keys, Start to F1) in the core-options files RetroArch reads,
  only where a key is absent or `"---"` (PASS-59-150, user 2026-10-20).
  A file that cannot be written drops the flag, never the launch.
  *Test:* `tests/test_launch_resolver.py` (`test_inv13_*`) — resolve a game
  on the RetroArch row; assert no `--config`, the overrides file and its
  keys, no flag when it cannot be written, none on other emulators;
  `test_pass_59_150_*` for the VICE pad keys.
  *Breaks when:* player handling keys on `is_retroarch` rather than
  `is_player`.

- **INV-14** — The launcher keeps at most 4096 bytes of a child's stderr,
  and `stdin` and `stdout` are null.
  *Test:* `grep -c "_STDERR_TAIL_BYTES = 4096" services/launcher/local.py`
  → `1`; `tests/test_launcher_local.py` covers the tail.
  *Breaks when:* the constant is raised without a cap, or `stdout` or
  `stderr` is piped to RetroDB.

- **INV-15** — A launched process receives SIGTERM at most once, however
  many kill requests arrive.
  *Test:* `tests/test_launcher_local.py` — a stub child that ignores
  SIGTERM and appends a line to a file on each one it receives; start
  `kill()` with a 2 s timeout on a thread, call `kill()` again while the
  first is inside its grace, and assert the file holds one line.
  *Breaks when:* each `kill()` call sends its own SIGTERM, as today's
  `LocalLauncher.kill` does whenever the process is still running.

- **INV-16** — `network_cmd_enable = "true"` is written only in a player
  launch's run layer, and only on macOS and Windows or for a `.m3u` game;
  the base cfg holds `"false"` after every launch.
  *Test:* `tests/test_player_launch.py` — resolve on each platform
  (monkeypatched `sys.platform`), and on Linux with a `.m3u`, over a base
  cfg holding `"true"`; assert the base reads `"false"` and the run layer
  holds the key only where a command is sent; resolve on the RetroArch row
  and assert the user's RetroArch config directory is untouched.
  *Breaks when:* the key is set on the user's own RetroArch, left on in the
  base cfg for a later launch, or set on a Linux launch that sends no
  command.

- **INV-17** — While one player session runs, a second player launch is
  refused with 409 and nothing is spawned. The check and the spawn run under
  one lock (`routes/launch.py::_launch_lock`), so two launches at once cannot
  both pass it (PASS-59-244).
  *Test:* `tests/test_player_launch.py` — launch a stub player for game A,
  then POST a launch of game B on the player row; assert 409, and one
  registry entry.
  *Breaks when:* only `launch_concurrent_same_game` is consulted, which
  allows a different game.

## 6. Failure modes

- **Player binary missing or not executable** → 422 with `_FIX_HINT`, as
  for any row.
- **Core missing** → 422 naming the file. Downloading it is PASS-59-81's.
- **A settings file unwritable** (disk full, permissions) → 422 naming the
  path; nothing is spawned with a partial layer set.
- **Base cfg deleted by the user** → recreated before the next launch.
- **Player crashes** → non-zero exit; the stderr tail is shown; the
  post-exit hook still runs, because a menu save before the crash is still
  the user's choice.
- **Override file malformed** → the hook absorbs none of its keys,
  logs a warning, moves the file to `<profile>/rejected/`, and does not
  mark the game customised. A file with any line that is neither a
  setting, a comment nor blank counts as malformed. Left in the config directory, the next
  session's scan would absorb it into whichever game ran next.
- **The hook cannot save the game's record** → the override files stay, so
  the menu changes are not lost; the next session's scan absorbs them.
- **Two sessions of one game** → prevented by `launch_concurrent_same_game`
  (`reject` by default). Under `kill_and_relaunch`, `kill()` runs the
  killed session's hook before the new launch writes the game cfg (§4.5).
- **SIGKILL after the grace** → SRAM may be lost. That is the stated cost
  of §4.6 when the player does not exit in time.

## 7. Tests

- `tests/test_launch_resolver.py` — INV-1, INV-3, the list-variable
  refusal, and INV-5's single-element path. Extends the existing file.
- `tests/test_routes_launch.py` — INV-2, INV-4.
- `tests/test_launcher_registry.py` — INV-6.
- `tests/test_launch_settings_validators.py` — INV-7.
- `tests/test_launcher_local.py` — INV-15, with a stub child that ignores
  SIGTERM and counts the signals it receives.
- `tests/test_launch_resolver.py` (extends) — INV-13.
- `tests/test_player_launch.py` (new) — INV-8, INV-9, INV-10, INV-11, INV-12,
  INV-16 and INV-17, with the profile
  under `tmp_path` and a stub player binary. No real RetroArch runs in the
  suite.
- INV-5's and INV-14's grep halves run as written above.

Each new test is run red against the pre-change code before its fix lands.
No test here launches the fork's real player; the player-side behaviour
(§15) is checked by the fork session against its source.

## 8. Alternatives considered (and rejected)

- **Validate launch arguments with a filter instead of an admin gate**
  (PASS-59-53's first option). Rejected by the user: every other argv input
  is admin-only, and a filter is easier to get wrong than a permission.
- **Replace the RetroArch row with the player.** Rejected by the user: it
  removes the choice of launching one's own RetroArch.
- **Repair `{disc_paths}` from `parent_game_id`.** Rejected: nothing uses
  it, and `.m3u` already covers multi-disc launch. Re-adding it later is
  cheap. Carrying a dead variable is not.
- **Put the must-be-false keys in the appended layer** instead of the base
  cfg. Rejected, although an appended key would work: `--appendconfig`
  files merge before settings are read (§4.4). RetroDB resets these keys in
  the base cfg every launch (INV-9), and the §4.5 merge drops them from
  absorbed overrides, so a menu save cannot undo them.
- **Hand the player a temporary copy of the settings each launch.**
  Rejected: it discards in-game changes, and the user chose to keep them.
- **Slim the player now** to hide the override menu. Deferred, not rejected
  (§3.11). Step 1 needs no fork change.

## 9. Out of scope

- Which core runs a system, per-game presets, and core download —
  PASS-59-81.
- Which RetroArch the player downloads, and from where — PASS-59-139
  (`services/player_install.py`): official stable, pinned by SHA-256.
- The slim build — deferred; not yet queued.
- A remote or multi-process launcher backend — not planned (§3.19).
- `.lpl` playlists — RetroDB writes none.

## 10. What checks this

| Rule | What catches a breach |
|------|----------------------|
| INV-1 | `tests/test_launch_resolver.py` |
| INV-2 | `tests/test_routes_launch.py` |
| INV-3 | `tests/test_launch_resolver.py` |
| INV-4 | `tests/test_routes_launch.py` |
| INV-5 | grep in §5 plus `tests/test_launch_resolver.py` |
| INV-6 | `tests/test_launcher_registry.py` |
| INV-7 | `tests/test_launch_settings_validators.py`, `tests/test_launcher_factory.py` |
| INV-8 | `tests/test_player_launch.py` (to add) |
| INV-9 | `tests/test_player_launch.py` (to add) |
| INV-10 | `tests/test_player_launch.py` (to add) |
| INV-11 | `tests/test_player_launch.py` (to add) |
| INV-12 | `tests/test_player_launch.py` (to add) |
| INV-13 | `tests/test_launch_resolver.py` |
| INV-14 | grep in §5 plus `tests/test_launcher_local.py` |
| INV-15 | `tests/test_launcher_local.py` |
| INV-16 | `tests/test_player_launch.py` (to add) |
| INV-17 | `tests/test_player_launch.py` (to add) |
| §4.4 base keys behave as described in the player | **Partial:** INV-9 proves RetroDB writes them; that RetroArch honours them is checked only by the fork session reading its source |
| §4.6 macOS and Windows `QUIT` shutdown | **nothing** — no macOS or Windows build here; marked unverified |

## 11. Cross-doc impact

- `docs/specs/settings.md` — `launcher_backend` loses `'remote'`; the
  default-set list gains nothing new.
- `docs/specs/auth.md` — the `edit` row notes that launch arguments need
  `manage_settings`.
- `docs/specs/migrations.md` — its migration (`emulators.is_player`).
- `docs/specs/api-contracts.md` — `POST /api/games/<game_id>/player-settings/reset`
  (§4.5).
- The module docstrings that cite "spec §…" are repointed at this file's
  sections.
- `data/changelog.yaml` — per release, as each PASS item implements its
  clauses.

## 12. Cold-eyes loop log

Rows live in `../reviews/PASS-59-64-launcher-loop-log.md`.

## 13. Resource cost

- Registry: bounded by launches in the last `post_exit_ttl_s` (3600 s),
  each holding one `Popen` and at most 4096 bytes of stderr.
- Profile: three small text files per launched game plus the player's own
  saves and states. Cores are PASS-59-81's budget.
- No new Python dependency.

## 14. Migration / compatibility

- Its migration adds `emulators.is_player` (default 0), so existing rows
  are unaffected.
- **Behaviour change:** an install with both `retroarch_binary` and a
  RetroArch row override set now launches the override (§3.18). That row's
  Settings entry shows it.
- A template still using `{disc_paths}` now fails with "Unknown template
  variable" instead of passing nothing. No seeded or live template does.
- An install whose `launcher_backend` is `'remote'` could not launch at all;
  the validator now rejects that value, and the saved value is read as
  `'local'`.

## 15. Open questions

The fork session answered the first round from its `local/fixes-2026-09`
source on 2026-09-26; what it could not verify stays here.

- **Q1** — *Resolved:* `quit_on_close_content = "2"` (§4.4).
- **Q2** — *Retired:* RetroDB no longer predicts the override directory's
  name. It scans every subdirectory of the config directory (§4.5).
- **Q3** — *Partly resolved:* the SIGTERM quit writes RTC data (§4.6). How
  long it takes is unmeasured, so the 5 s grace is too.
- **Q4** — *Resolved from source:* `QUIT` obeys `confirm_quit`, and is
  acted on with the menu open and while paused, bar the flush window §4.6
  covers with one resend. macOS and Windows `QUIT` behaviour is untested at
  runtime.
- **Q5** — *Resolved from source:* every build enables `HAVE_NETWORK_CMD` —
  `configure` (`qb/config.libs.sh`), the MSVC projects, and the Xcode
  projects (`pkg/apple/BaseConfig.xcconfig`).
