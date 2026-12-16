# Pass 44 — Resolver: game_id -> LaunchContext.
import sqlite3
import sys
from pathlib import Path

import pytest


@pytest.fixture
def tmpdb(monkeypatch, tmp_path):
    """An on-disk SQLite seeded with systems, games, emulators, and a real
    ROM file under a 'scan root' that the resolver will accept."""
    rom_root = tmp_path / 'roms'
    (rom_root / 'psx').mkdir(parents=True)
    rom_file = rom_root / 'psx' / 'crash.bin'
    rom_file.write_text('rom-bytes')
    (rom_root / 'psx' / 'systeminfo.txt').write_text(
        'Supported file extensions:\n.bin .BIN .cue .chd .m3u\n')

    conn = sqlite3.connect(':memory:')
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("CREATE TABLE systems (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, folder TEXT UNIQUE)")
    c.execute("CREATE TABLE games (id INTEGER PRIMARY KEY AUTOINCREMENT, system_id INTEGER, title TEXT, rom_path TEXT UNIQUE, emulator_override_id INTEGER, launch_args_override TEXT)")
    c.execute("CREATE TABLE emulators (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, binary_name TEXT, binary_path_override TEXT, args_template TEXT, is_retroarch INTEGER, description TEXT, enabled INTEGER DEFAULT 1, created_at TEXT, updated_at TEXT)")
    c.execute("CREATE TABLE system_emulators (id INTEGER PRIMARY KEY AUTOINCREMENT, system_id INTEGER, emulator_id INTEGER, is_default INTEGER, retroarch_core TEXT, extra_args TEXT, UNIQUE(system_id, emulator_id))")
    # Seed
    c.execute("INSERT INTO systems (name, folder) VALUES ('Sony PlayStation', 'psx')")
    c.execute("INSERT INTO games (system_id, title, rom_path) VALUES (1, 'Crash', ?)", (str(rom_file),))
    c.execute("INSERT INTO emulators (name, binary_name, args_template, is_retroarch, enabled) VALUES ('DuckStation', 'duckstation-qt', '-batch \"{rom}\"', 0, 1)")
    c.execute("INSERT INTO emulators (name, binary_name, args_template, is_retroarch, enabled) VALUES ('RetroArch', 'retroarch', '-L \"{retroarch_core}\" \"{rom}\"', 1, 1)")
    c.execute("INSERT INTO system_emulators (system_id, emulator_id, is_default) VALUES (1, 1, 1)")
    c.execute("INSERT INTO system_emulators (system_id, emulator_id, retroarch_core, is_default) VALUES (1, 2, 'mednafen_psx_hw_libretro.so', 0)")
    conn.commit()

    # Patch services.launch_resolver.query / execute (it imports from services.database)
    def _query(sql, args=(), one=False):
        cc = conn.execute(sql, args)
        rows = cc.fetchall()
        if one:
            return dict(rows[0]) if rows else None
        return [dict(r) for r in rows]

    monkeypatch.setattr('services.launch_resolver.query', _query, raising=False)
    # The game row is read through game_query.load_game (PASS-59-596).
    monkeypatch.setattr('services.game_query.query', _query)
    # The player's fallback (PASS-59-81) reads the same rows.
    monkeypatch.setattr('services.player_cores.query', _query)

    # Cores dir + binary stubs
    cores_dir = tmp_path / 'cores'
    cores_dir.mkdir()
    (cores_dir / 'mednafen_psx_hw_libretro.so').write_bytes(b'\x7fELF')
    monkeypatch.setattr('services.launch_resolver.get_setting',
                        lambda key, default=None: {
                            'retroarch_binary':    '/usr/bin/retroarch',
                            'retroarch_cores_dir': str(cores_dir),
                        }.get(key, default))
    monkeypatch.setattr('services.launch_resolver.shutil.which',
                        lambda name: f'/usr/bin/{name}')
    monkeypatch.setattr('services.launch_resolver._allowed_rom_roots',
                        lambda: [rom_root])
    overrides = tmp_path / 'retroarch-overrides.cfg'
    # No raising=False: this patch is all that keeps a test off the live cfg,
    # so a renamed constant must fail here, not write data/ (PASS-59-290).
    monkeypatch.setattr('services.launch_resolver._RETROARCH_OVERRIDES', overrides)

    # Same for the keyboard-core file: a new keyboard test must not need its own patch.
    monkeypatch.setattr('services.launch_resolver._RETROARCH_KEYBOARD_OVERRIDES',
                        tmp_path / 'retroarch-overrides-keyboard.cfg')

    yield {'conn': conn, 'rom_file': rom_file, 'cores_dir': cores_dir,
           'overrides': overrides}
    conn.close()


def test_default_emulator_used_when_no_override(tmpdb):
    from services.launch_resolver import resolve_launch_context
    ctx = resolve_launch_context(game_id=1)
    assert ctx.argv[0] == '/usr/bin/duckstation-qt'


def test_per_game_override_takes_precedence(tmpdb):
    tmpdb['conn'].execute("UPDATE games SET emulator_override_id = 2 WHERE id = 1")
    tmpdb['conn'].commit()
    from services.launch_resolver import resolve_launch_context
    ctx = resolve_launch_context(game_id=1)
    assert ctx.argv[0] == '/usr/bin/retroarch'
    joined = ' '.join(ctx.argv)
    assert 'mednafen_psx_hw_libretro.so' in joined


def test_missing_emulator_raises(tmpdb, tmp_path):
    """Game with system that has no emulator mapping."""
    rom = tmp_path / 'roms' / 'jaguar'
    rom.mkdir()
    rom_path = rom / 'foo.bin'
    rom_path.write_text('x')
    tmpdb['conn'].execute("INSERT INTO systems (name, folder) VALUES ('Atari Jaguar', 'jaguar')")
    tmpdb['conn'].execute("INSERT INTO games (system_id, title, rom_path) VALUES (2, 'Foo', ?)", (str(rom_path),))
    tmpdb['conn'].commit()

    from services.launch_resolver import resolve_launch_context
    from services.launcher.base import LaunchResolutionError
    with pytest.raises(LaunchResolutionError, match='No emulator'):
        resolve_launch_context(game_id=2)


def test_unknown_template_var_raises(tmpdb):
    tmpdb['conn'].execute("UPDATE emulators SET args_template = ? WHERE name = 'DuckStation'",
                          ('-foo "{nonexistent}"',))
    tmpdb['conn'].commit()
    from services.launch_resolver import resolve_launch_context
    from services.launcher.base import LaunchResolutionError
    with pytest.raises(LaunchResolutionError, match='Unknown template variable'):
        resolve_launch_context(game_id=1)


def test_path_traversal_rom_rejected(tmpdb, tmp_path):
    """A rom_path outside the configured scan roots is rejected."""
    evil = tmp_path / 'evil.bin'
    evil.write_text('x')
    tmpdb['conn'].execute("UPDATE games SET rom_path = ? WHERE id = 1", (str(evil),))
    tmpdb['conn'].commit()
    from services.launch_resolver import resolve_launch_context
    from services.launcher.base import LaunchResolutionError
    with pytest.raises(LaunchResolutionError, match='outside'):
        resolve_launch_context(game_id=1)


def test_argv_is_shell_quoted_against_injection(tmpdb):
    """A rom_path with shell metacharacters must end up as a single argv token."""
    bad_dir = tmpdb['rom_file'].parent
    bad = bad_dir / 'crash; rm -rf .bin'
    bad.write_text('x')
    tmpdb['conn'].execute("UPDATE games SET rom_path = ? WHERE id = 1", (str(bad),))
    tmpdb['conn'].commit()
    from services.launch_resolver import resolve_launch_context
    ctx = resolve_launch_context(game_id=1)
    # The bad path must appear as one argv entry, not be split on ; or spaces
    assert str(bad) in ctx.argv


def test_extra_args_auto_appended(tmpdb):
    """system_emulators.extra_args is appended when template has no token."""
    tmpdb['conn'].execute("UPDATE system_emulators SET extra_args = '-renderer vulkan' WHERE emulator_id = 1")
    tmpdb['conn'].commit()
    from services.launch_resolver import resolve_launch_context
    ctx = resolve_launch_context(game_id=1)
    assert '-renderer' in ctx.argv and 'vulkan' in ctx.argv


def test_launch_args_override_appended(tmpdb):
    """games.launch_args_override (per-game arg suffix) must be appended
    to the resolved argv. The tmpdb fixture seeds this column but no test
    previously exercised the code path that reads it (test-audit c-003
    LOW coverage_gaps)."""
    tmpdb['conn'].execute(
        "UPDATE games SET launch_args_override = '--fullscreen --no-throttle' "
        "WHERE id = 1"
    )
    tmpdb['conn'].commit()
    from services.launch_resolver import resolve_launch_context
    ctx = resolve_launch_context(game_id=1)
    assert '--fullscreen' in ctx.argv, (
        f"launch_args_override tokens missing from argv: {ctx.argv!r}"
    )
    assert '--no-throttle' in ctx.argv


def test_disc_paths_is_retired(tmpdb):
    """PASS-59-64 §4.1: `{disc_paths}` is removed (it read a table no
    migration creates), so a template using it fails like any unknown
    variable instead of passing nothing."""
    tmpdb['conn'].execute(
        "UPDATE emulators SET args_template = ? WHERE name = 'DuckStation'",
        ('-batch "{rom}" {disc_paths}',),
    )
    tmpdb['conn'].commit()
    from services.launch_resolver import resolve_launch_context
    from services.launcher.base import LaunchResolutionError
    with pytest.raises(LaunchResolutionError, match='Unknown template variable'):
        resolve_launch_context(game_id=1)


def _set_template(tmpdb, template):
    tmpdb['conn'].execute(
        "UPDATE emulators SET args_template = ? WHERE name = 'DuckStation'",
        (template,))
    tmpdb['conn'].commit()


@pytest.mark.parametrize('column,table,var', [
    ('launch_args_override', 'games', 'game_extra_args'),
    ('extra_args', 'system_emulators', 'system_extra_args'),
])
def test_list_variable_expands_one_element_per_word(tmpdb, column, table, var):
    """PASS-59-64 INV-3: a token that is exactly a list variable expands
    to one argv element per word."""
    _set_template(tmpdb, '{%s} "{rom}"' % var)
    tmpdb['conn'].execute(f"UPDATE {table} SET {column} = '--a --b'")
    tmpdb['conn'].commit()
    from services.launch_resolver import resolve_launch_context
    ctx = resolve_launch_context(game_id=1)
    assert ctx.argv[1:] == ['--a', '--b', str(tmpdb['rom_file'])]


@pytest.mark.parametrize('var', ['game_extra_args', 'system_extra_args'])
def test_empty_list_variable_expands_to_nothing(tmpdb, var):
    """PASS-59-64 INV-3: an empty list variable adds no argv element,
    not an empty-string one."""
    _set_template(tmpdb, '{%s} "{rom}"' % var)
    from services.launch_resolver import resolve_launch_context
    ctx = resolve_launch_context(game_id=1)
    assert ctx.argv[1:] == [str(tmpdb['rom_file'])]


def test_list_variable_inside_a_token_is_refused(tmpdb):
    """PASS-59-64 §4.1: a list variable inside a larger token cannot
    expand to several elements, so it is refused."""
    _set_template(tmpdb, '--opts={game_extra_args} "{rom}"')
    from services.launch_resolver import resolve_launch_context
    from services.launcher.base import LaunchResolutionError
    with pytest.raises(LaunchResolutionError, match='game_extra_args'):
        resolve_launch_context(game_id=1)


@pytest.mark.parametrize('column,table,field', [
    ('launch_args_override', 'games', 'launch_args_override'),
    ('extra_args', 'system_emulators', 'extra_args'),
    ('args_template', 'emulators', 'args_template'),
])
def test_unbalanced_quote_names_the_field(tmpdb, column, table, field):
    """PASS-59-64 §4.1: a shlex ValueError becomes a LaunchResolutionError
    naming the field, so the route answers 422 rather than 500."""
    tmpdb['conn'].execute(f"UPDATE {table} SET {column} = ?",
                          ('--renderer "vulkan',))
    tmpdb['conn'].commit()
    from services.launch_resolver import resolve_launch_context
    from services.launcher.base import LaunchResolutionError
    with pytest.raises(LaunchResolutionError, match=field):
        resolve_launch_context(game_id=1)


def test_metacharacter_rom_path_stays_one_element(tmpdb):
    """PASS-59-64 INV-5: list expansion must not re-split a scalar
    variable's value."""
    bad = tmpdb['rom_file'].parent / '$(x); y.bin'
    bad.write_text('x')
    tmpdb['conn'].execute("UPDATE games SET rom_path = ?, "
                          "launch_args_override = '--a' WHERE id = 1",
                          (str(bad),))
    tmpdb['conn'].commit()
    _set_template(tmpdb, '{game_extra_args} "{rom}"')
    from services.launch_resolver import resolve_launch_context
    ctx = resolve_launch_context(game_id=1)
    assert ctx.argv[1:] == ['--a', str(bad)]


def test_token_is_random_per_call(tmpdb):
    from services.launch_resolver import resolve_launch_context
    a = resolve_launch_context(game_id=1)
    b = resolve_launch_context(game_id=1)
    assert a.token != b.token


def test_disabled_emulator_raises(tmpdb):
    tmpdb['conn'].execute("UPDATE emulators SET enabled = 0 WHERE name = 'DuckStation'")
    tmpdb['conn'].commit()
    from services.launch_resolver import resolve_launch_context
    from services.launcher.base import LaunchResolutionError
    with pytest.raises(LaunchResolutionError, match='turned off'):
        resolve_launch_context(game_id=1)


def test_missing_rom_file_raises(tmpdb):
    """rom_path that doesn't exist on disk is rejected at launch time."""
    tmpdb['conn'].execute("UPDATE games SET rom_path = '/roms/psx/missing.bin' WHERE id = 1")
    tmpdb['conn'].commit()
    from services.launch_resolver import resolve_launch_context
    from services.launcher.base import LaunchResolutionError
    with pytest.raises(LaunchResolutionError, match='not found'):
        resolve_launch_context(game_id=1)


def test_rom_of_a_type_the_system_does_not_list_is_refused(tmpdb):
    """PASS-59-95: the launcher hands the emulator only a file whose type is
    on its system's systeminfo.txt list, the list the library scan uses."""
    cfg = tmpdb['rom_file'].parent / 'crash.cfg'
    cfg.write_text('not a rom')
    tmpdb['conn'].execute("UPDATE games SET rom_path = ? WHERE id = 1", (str(cfg),))
    tmpdb['conn'].commit()
    from services.launch_resolver import resolve_launch_context
    from services.launcher.base import LaunchResolutionError
    with pytest.raises(LaunchResolutionError, match=r"\.cfg"):
        resolve_launch_context(game_id=1)


def test_rom_type_check_ignores_case(tmpdb):
    upper = tmpdb['rom_file'].parent / 'CRASH.CHD'
    upper.write_text('rom')
    tmpdb['conn'].execute("UPDATE games SET rom_path = ? WHERE id = 1", (str(upper),))
    tmpdb['conn'].commit()
    from services.launch_resolver import resolve_launch_context
    assert resolve_launch_context(game_id=1).argv[-1] == str(upper)


def test_rom_in_a_subfolder_uses_its_system_list(tmpdb):
    """Multi-disc games keep discs in a subfolder; the list is the system
    folder's, one level above."""
    sub = tmpdb['rom_file'].parent / 'Crash (Disc 1)'
    sub.mkdir()
    disc = sub / 'disc.cue'
    disc.write_text('cue')
    tmpdb['conn'].execute("UPDATE games SET rom_path = ? WHERE id = 1", (str(disc),))
    tmpdb['conn'].commit()
    from services.launch_resolver import resolve_launch_context
    assert resolve_launch_context(game_id=1).argv[-1] == str(disc)


def test_game_stored_as_a_folder_launches_with_the_folder(tmpdb):
    """PASS-59-91: a PS3 disc game is a `.PS3` folder, which the scan admits
    and RPCS3 boots; the launcher hands the emulator the folder."""
    info = tmpdb['rom_file'].parent / 'systeminfo.txt'
    info.write_text('Supported file extensions:\n.bin .ps3 .PS3\n')
    game = tmpdb['rom_file'].parent / 'Crash (USA).PS3'
    (game / 'PS3_GAME').mkdir(parents=True)
    tmpdb['conn'].execute("UPDATE games SET rom_path = ? WHERE id = 1", (str(game),))
    tmpdb['conn'].commit()
    from services.launch_resolver import resolve_launch_context, rom_launch_problem
    assert rom_launch_problem(str(game)) is None
    assert resolve_launch_context(game_id=1).argv[-1] == str(game)


def test_folder_of_a_type_the_system_does_not_list_is_refused(tmpdb):
    folder = tmpdb['rom_file'].parent / 'Crash (Disc 1)'
    folder.mkdir()
    tmpdb['conn'].execute("UPDATE games SET rom_path = ? WHERE id = 1", (str(folder),))
    tmpdb['conn'].commit()
    from services.launch_resolver import resolve_launch_context
    from services.launcher.base import LaunchResolutionError
    with pytest.raises(LaunchResolutionError, match='not a ROM type'):
        resolve_launch_context(game_id=1)


def test_missing_type_list_is_refused_naming_the_file(tmpdb):
    """PASS-59-95, user decision 2026-10-15: no list, no launch."""
    info = tmpdb['rom_file'].parent / 'systeminfo.txt'
    info.unlink()
    from services.launch_resolver import resolve_launch_context
    from services.launcher.base import LaunchResolutionError
    with pytest.raises(LaunchResolutionError, match='systeminfo.txt'):
        resolve_launch_context(game_id=1)


def _fullscreen_db(tmpdb, template, binary_name='duckstation-qt', choice=None):
    conn = tmpdb['conn']
    conn.execute("CREATE TABLE IF NOT EXISTS emulator_setting_choices (id INTEGER PRIMARY KEY, "
                 "emulator_id INTEGER, scope TEXT, scope_id INTEGER, setting TEXT, value TEXT)")
    conn.execute("UPDATE emulators SET args_template = ?, binary_name = ? WHERE id = 1",
                 (template, binary_name))
    if choice:
        conn.execute("INSERT INTO emulator_setting_choices (emulator_id, scope, scope_id, "
                     "setting, value) VALUES (1, 'system', 1, 'fullscreen', ?)", (choice,))
    conn.commit()


def test_inv17_fullscreen_flag_follows_the_system_choice(tmpdb):
    """PASS-59-91 INV-17: {fullscreen_flag} is a list variable."""
    from services.launch_resolver import resolve_launch_context
    _fullscreen_db(tmpdb, '-batch {fullscreen_flag} "{rom}"', choice='off')
    argv = resolve_launch_context(game_id=1).argv
    assert '-nofullscreen' in argv and '' not in argv


def test_inv17_fullscreen_flag_defaults_on(tmpdb):
    from services.launch_resolver import resolve_launch_context
    _fullscreen_db(tmpdb, '-batch {fullscreen_flag} "{rom}"')
    assert '-fullscreen' in resolve_launch_context(game_id=1).argv


def test_inv17_no_flag_emulator_gets_no_element(tmpdb):
    from services.launch_resolver import resolve_launch_context
    _fullscreen_db(tmpdb, '-b {fullscreen_flag} -e "{rom}"', binary_name='dolphin-emu')
    argv = resolve_launch_context(game_id=1).argv
    assert argv[1:] == ['-b', '-e', str(tmpdb['rom_file'])]


# PASS-59-140 — RetroArch launches carry RetroDB's overrides file, so a bad
# local setting cannot break games: the input driver follows the desktop
# session, and fast-forward is unlimited (RetroArch's own default).

def _retroarch_argv(tmpdb, monkeypatch, env):
    for name in ('WAYLAND_DISPLAY', 'DISPLAY'):
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    tmpdb['conn'].execute("UPDATE games SET emulator_override_id = 2 WHERE id = 1")
    tmpdb['conn'].commit()
    from services.launch_resolver import resolve_launch_context
    return resolve_launch_context(game_id=1).argv


@pytest.mark.parametrize('env, driver', [
    ({'WAYLAND_DISPLAY': 'wayland-0', 'DISPLAY': ':0'}, 'wayland'),
    ({'DISPLAY': ':0'}, 'x'),
])
def test_inv13_retroarch_gets_the_overrides_file(tmpdb, monkeypatch, env, driver):
    argv = _retroarch_argv(tmpdb, monkeypatch, env)

    assert '--config' not in argv
    path = argv[argv.index('--appendconfig') + 1]
    assert path == str(tmpdb['overrides'])
    text = tmpdb['overrides'].read_text(encoding='utf-8')
    assert 'fastforward_ratio = "0.000000"\n' in text
    if sys.platform.startswith('linux'):
        assert f'input_driver = "{driver}"\n' in text


@pytest.mark.parametrize('core, focus', [
    ('vice_x64sc_libretro.so', True),
    ('mednafen_psx_hw_libretro.so', False),
])
def test_inv13_keyboard_computers_start_in_game_focus(tmpdb, monkeypatch, tmp_path,
                                                      core, focus):
    # RetroArch's keyboard hotkeys (space, enter, F1-F9, many letters) eat
    # the keys a C64 game needs; game focus sends every key to the core.
    (tmpdb['cores_dir'] / core).write_bytes(b'\x7fELF')
    tmpdb['conn'].execute("UPDATE system_emulators SET retroarch_core = ? "
                          "WHERE emulator_id = 2", (core,))

    argv = _retroarch_argv(tmpdb, monkeypatch, {'WAYLAND_DISPLAY': 'wayland-0'})

    text = Path(argv[argv.index('--appendconfig') + 1]).read_text(encoding='utf-8')
    assert 'fastforward_ratio = "0.000000"\n' in text
    assert ('input_auto_game_focus = "1"\n' in text) is focus


def test_inv13_no_display_sets_no_input_driver(tmpdb, monkeypatch):
    _retroarch_argv(tmpdb, monkeypatch, {})

    assert 'input_driver' not in tmpdb['overrides'].read_text(encoding='utf-8')


def test_inv13_unwritable_overrides_still_launch(tmpdb, monkeypatch, tmp_path):
    blocker = tmp_path / 'not-a-dir'
    blocker.write_text('')
    monkeypatch.setattr('services.launch_resolver._RETROARCH_OVERRIDES',
                        blocker / 'retroarch-overrides.cfg')

    argv = _retroarch_argv(tmpdb, monkeypatch, {'DISPLAY': ':0'})

    assert '--appendconfig' not in argv and argv[0] == '/usr/bin/retroarch'


def test_inv13_other_emulators_get_no_overrides(tmpdb):
    from services.launch_resolver import resolve_launch_context
    assert '--appendconfig' not in resolve_launch_context(game_id=1).argv


# PASS-59-150 — VICE ships the right stick and Start unmapped ("---"), so a
# pad cannot press the cursor keys or F1 that C64 games ask for. A launch
# maps them in the core's options file, keeping any mapping the user chose.

def _vice_launch(tmpdb, monkeypatch, tmp_path, opt_text=None, core='vice_x64sc_libretro.so',
                 cfg_extra=''):
    home = tmp_path / 'home'
    ra = home / '.config/retroarch'
    ra.mkdir(parents=True, exist_ok=True)
    (ra / 'retroarch.cfg').write_text(
        'rgui_config_directory = "~/.config/retroarch/config"\n' + cfg_extra)
    monkeypatch.setenv('HOME', str(home))
    opt = ra / 'config/VICE x64sc/VICE x64sc.opt'
    if opt_text is not None:
        opt.parent.mkdir(parents=True, exist_ok=True)
        opt.write_text(opt_text)
    (tmpdb['cores_dir'] / core).write_bytes(b'\x7fELF')
    tmpdb['conn'].execute("UPDATE system_emulators SET retroarch_core = ? "
                          "WHERE emulator_id = 2", (core,))
    _retroarch_argv(tmpdb, monkeypatch, {})
    return opt


def test_pass_59_150_vice_unmapped_pad_keys_are_mapped(tmpdb, monkeypatch, tmp_path):
    opt = _vice_launch(tmpdb, monkeypatch, tmp_path,
                       'vice_mapper_ru = "---"\nvice_mapper_rd = "RETROK_s"\n'
                       'vice_mapper_x = "RETROK_SPACE"\n')

    text = opt.read_text()
    assert 'vice_mapper_ru = "RETROK_UP"\n' in text
    assert 'vice_mapper_rd = "RETROK_s"\n' in text          # the user's choice stays
    assert 'vice_mapper_x = "RETROK_SPACE"\n' in text
    for key, value in (('rl', 'RETROK_LEFT'), ('rr', 'RETROK_RIGHT'),
                       ('start', 'RETROK_F1')):
        assert f'vice_mapper_{key} = "{value}"\n' in text


def test_pass_59_150_vice_options_file_is_created(tmpdb, monkeypatch, tmp_path):
    opt = _vice_launch(tmpdb, monkeypatch, tmp_path)

    assert 'vice_mapper_start = "RETROK_F1"\n' in opt.read_text()


def test_pass_59_150_global_core_options_file(tmpdb, monkeypatch, tmp_path):
    _vice_launch(tmpdb, monkeypatch, tmp_path, cfg_extra='global_core_options = "true"\n')

    text = (tmp_path / 'home/.config/retroarch/retroarch-core-options.cfg').read_text()
    assert 'vice_mapper_ru = "RETROK_UP"\n' in text


def test_pass_59_150_other_cores_untouched(tmpdb, monkeypatch, tmp_path):
    _vice_launch(tmpdb, monkeypatch, tmp_path, core='mednafen_psx_hw_libretro.so')

    assert not (tmp_path / 'home/.config/retroarch/config').exists()


def test_pass_59_150_game_options_file_is_mapped_too(tmpdb, monkeypatch, tmp_path):
    game_opt = (tmp_path / 'home/.config/retroarch/config/VICE x64sc'
                / f"{tmpdb['rom_file'].stem}.opt")
    game_opt.parent.mkdir(parents=True)
    game_opt.write_text('vice_mapper_ru = "---"')
    _vice_launch(tmpdb, monkeypatch, tmp_path, opt_text='')

    assert game_opt.read_text().startswith('vice_mapper_ru = "RETROK_UP"\n')


def test_pass_59_150_any_script_beside_an_appimage_uses_its_home(tmp_path):
    # The maintainer's retroarch-fork.sh sets HOME to the AppImage's .home,
    # as retroarch-portable.sh does; both must find that retroarch.cfg.
    from services.emulator_adapters import retroarch_cfg
    (tmp_path / 'RetroArch.AppImage').write_text('')
    cfg = tmp_path / 'RetroArch.AppImage.home/.config/retroarch/retroarch.cfg'
    cfg.parent.mkdir(parents=True)
    cfg.write_text('')
    for script in ('retroarch-portable.sh', 'retroarch-fork.sh'):
        assert retroarch_cfg(tmp_path / script) == (cfg.parents[2], cfg)


# PASS-59-152 — the game page hints Scroll Lock only where the game would
# start in a keyboard computer's core.
def test_pass_59_152_keyboard_core_follows_the_picked_mapping(tmpdb):
    from services.launch_resolver import keyboard_core
    conn = tmpdb['conn']
    assert keyboard_core(1, None) is False                  # DuckStation default
    assert keyboard_core(1, 2) is False                     # RetroArch, console core
    conn.execute("UPDATE system_emulators SET retroarch_core = "
                 "'vice_x64sc_libretro.so' WHERE emulator_id = 2")
    conn.commit()
    assert keyboard_core(1, 2) is True                      # per-game override
    assert keyboard_core(1, None) is False                  # default is not RA
    conn.execute("UPDATE system_emulators SET is_default = 1 - is_default")
    conn.commit()
    assert keyboard_core(1, None) is True                   # system default
    assert keyboard_core(99, None) is False                 # no mapping at all


def test_inv1_binary_path_override_beats_retroarch_setting(tmpdb, tmp_path):
    """PASS-59-64 INV-1: a RetroArch row's own binary_path_override wins
    over the global `retroarch_binary` setting."""
    from services.launch_resolver import resolve_launch_context
    override = tmp_path / 'my-retroarch'
    override.write_text('#!/bin/sh\n')
    override.chmod(0o755)
    tmpdb['conn'].execute(
        "UPDATE emulators SET binary_path_override = ? WHERE id = 2",
        (str(override),))
    tmpdb['conn'].execute("UPDATE games SET emulator_override_id = 2 WHERE id = 1")
    ctx = resolve_launch_context(game_id=1)
    assert str(ctx.binary) == str(override)


def test_refused_retroarch_launch_writes_no_overrides(tmpdb, monkeypatch, tmp_path):
    """A launch refused for its ROM writes no RetroArch settings file, as a
    refused VICE launch writes no pad defaults."""
    evil = tmp_path / 'evil.bin'
    evil.write_text('x')
    tmpdb['conn'].execute("UPDATE games SET rom_path = ? WHERE id = 1", (str(evil),))
    tmpdb['conn'].commit()
    from services.launcher.base import LaunchResolutionError
    with pytest.raises(LaunchResolutionError, match='outside'):
        _retroarch_argv(tmpdb, monkeypatch, {'DISPLAY': ':0'})
    assert not tmpdb['overrides'].exists()


# PASS-59-197 — the game page names the emulator Play would use.
def test_pass_59_197_launch_emulator_name_follows_the_picked_mapping(tmpdb):
    from services.launch_resolver import launch_emulator_name
    assert launch_emulator_name(1, None) == 'DuckStation'   # system default
    assert launch_emulator_name(1, 2) == 'RetroArch'        # per-game override
    assert launch_emulator_name(999, None) is None          # nothing set up


# PASS-59-313 — standalone MAME starts with its cheat plugin reading
# RetroDB's store, once a cheat collection has been imported.

def test_mame_launch_carries_the_cheat_plugin(tmpdb, monkeypatch, tmp_path):
    import config
    monkeypatch.setattr(config, 'BASE_DIR', str(tmp_path / 'app'))
    from services import cheats
    cheats.mame_dir().mkdir(parents=True)
    (cheats.mame_dir() / 'cheat.7z').write_bytes(b'7z')
    _fullscreen_db(tmpdb, '-rompath "{rom_dir}" "{rom_name}"', binary_name='mame')
    from services.launch_resolver import resolve_launch_context
    argv = resolve_launch_context(game_id=1).argv
    assert argv[1:5] == ['-plugin', 'cheat', '-cheatpath', str(cheats.mame_dir())]
    assert argv[-1] == 'crash'


def test_mame_launch_without_a_collection_is_unchanged(tmpdb, monkeypatch, tmp_path):
    import config
    monkeypatch.setattr(config, 'BASE_DIR', str(tmp_path / 'app'))
    _fullscreen_db(tmpdb, '-rompath "{rom_dir}" "{rom_name}"', binary_name='mame')
    from services.launch_resolver import resolve_launch_context
    argv = resolve_launch_context(game_id=1).argv
    assert argv[1:] == ['-rompath', str(tmpdb['rom_file'].parent), 'crash']
