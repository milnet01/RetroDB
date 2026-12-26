# =============================================================================
# RETRODB - LaunchResolver
# =============================================================================
# Turns a game_id into a fully-resolved LaunchContext (binary path + argv +
# token). It spawns no emulator, but it is not read-only: a RetroArch launch
# writes data/retroarch-overrides*.cfg, and a VICE launch adds pad defaults to
# the user's own core-options files. A bundled-player launch writes the
# profile's settings and the game's record, deletes every run/*.cfg (and may
# write one for this launch), copies cheat files, may fill the profile's
# system folder from the BIOS folder, and may add database mappings.
# _mapping_resolves (the Play button's check) runs `flatpak info`.
#
# Resolution algorithm (PASS-59-64 §4.1):
#   1. Load game; raise if missing.
#   2. Pick emulator: per-game override > system default > first system mapping;
#      the bundled player stands in where that mapping does not resolve and
#      the system is in data/player_cores.json (PASS-59-81 §3.7).
#   3. Verify enabled.
#   4. Resolve binary (RA-special-cased to read settings).
#   5. Resolve RA core (only when is_retroarch=1). The bundled player
#      (is_player=1) branches here: its core is PASS-59-81 §4.3's choice from
#      its own profile, and services/player.py builds its argv (PASS-59-64 §4.4).
#   6. shlex.split the template, then per token: {system_extra_args},
#      {game_extra_args} and {fullscreen_flag} as a whole token expand to
#      their words; {rom},
#      {rom_dir}, {rom_name}, {retroarch_core} substitute via
#      str.format_map(_SafeDict). A parse error names its field.
#   7. Auto-append extra_args / launch_args_override if template lacked tokens.
#   8. Prefix the binary -> argv.
#   9. Validate rom_path under scan roots, and its type against the system's
#      systeminfo.txt list.
#  10. Return LaunchContext.
# =============================================================================

from __future__ import annotations

import logging
import os
import re
import secrets
import shlex
import shutil
import stat
import subprocess
import sys
from pathlib import Path
from typing import Optional

from flask import g, has_request_context
from flask_babel import gettext as _

from services.atomic_io import atomic_write_bytes
from services.child_env import host_env
from services.database import query
from services.disc_files import playlist_discs, sheet_tracks
from services.game_query import load_game
from services.launcher.base import LaunchContext, LaunchResolutionError
from services import cheats, player, player_cores, player_install, ra_sign_in
from services.rom_scanner import parse_systeminfo, rom_type_problem
import config
from settings_manager import get_setting

logger = logging.getLogger(__name__)

# A RetroArch `key = value` line, quotes optional: retroarch.cfg, a core's
# .info and a core-options file. The player's own files are held to the quoted
# form (services/player.py).
LOOSE_CFG_LINE = re.compile(r'^\s*([A-Za-z0-9_]+)\s*=\s*"?([^"\n]*)"?\s*$')

# PASS-59-140 — settings RetroDB lays over the user's own retroarch.cfg on
# every RetroArch launch, so one bad local value cannot break games.
_RETROARCH_OVERRIDES = Path(config.BASE_DIR) / 'data' / 'retroarch-overrides.cfg'
_RETROARCH_KEYBOARD_OVERRIDES = (Path(config.BASE_DIR) / 'data'
                                 / 'retroarch-overrides-keyboard.cfg')

# Cores for home computers whose games are played from the keyboard (VICE C64
# family, Amiga, ZX Spectrum/ZX81, MSX, DOS, Atari 8-bit/ST, Amstrad CPC, PC-98,
# X68000). RetroArch's keyboard hotkeys and RetroPad binds would eat space,
# return, the F-keys and many letters, so these launch in game focus: every key
# goes to the core, and Scroll Lock gives the hotkeys back.
_KEYBOARD_CORE_PREFIXES = (
    'vice_', 'puae', 'fuse_', '81_', 'bluemsx_', 'fmsx_', 'dosbox',
    'atari800_', 'hatari', 'cap32_', 'crocods_', 'np2kai_', 'px68k_',
)


# -----------------------------------------------------------------------------
# Helpers
# -----------------------------------------------------------------------------

# PASS-59-827 — emulators that open no .m3u: the standalones by binary_name
# (no playlist handling in their sources) and the cores whose .info does not
# list m3u.
_NO_PLAYLIST_BINARIES = frozenset({'pcsx2-qt', 'rpcs3', 'cemu', 'PPSSPPSDL'})
_NO_PLAYLIST_CORES = ('neocd_', 'ppsspp_', 'yabasanshiro_')
# PASS-59-828 — PCSX2 lists .cue in its file picker but fails to open one
# ("Unable to identify the ISO image type"); it opens the .bin the sheet names.
_NO_CUE_BINARIES = frozenset({'pcsx2-qt'})


def _content_path(emu, core_path: str, rom_path: Path) -> Path:
    """What the emulator is given: the ROM; for a playlist it cannot open, or
    whose system lists no playlists, the first disc that exists; for a .cue it
    cannot open, the sheet's first track that exists."""
    binary = None if core_path else emu.get('binary_name')
    no_playlist = (Path(core_path).name.startswith(_NO_PLAYLIST_CORES) if core_path
                   else binary in _NO_PLAYLIST_BINARIES)
    if rom_path.suffix.lower() == '.m3u' and (no_playlist or not system_takes_playlists(rom_path)):
        rom_path = _first_on_disk(playlist_discs(str(rom_path)), rom_path)
    if binary in _NO_CUE_BINARIES and rom_path.suffix.lower() == '.cue':
        rom_path = _first_on_disk(sheet_tracks(str(rom_path)), rom_path)
    return rom_path


def system_takes_playlists(m3u) -> bool:
    """False when the playlist's system does not list .m3u. The library holds
    such a playlist for the files it names (rom_scanner.lists_rom), and the
    system's emulators open those, not the playlist (PASS-59-847)."""
    listed = parse_systeminfo(str(Path(m3u).parent))
    return not listed or '.m3u' in listed


def _first_on_disk(paths, otherwise: Path) -> Path:
    return next((Path(p) for p in paths if os.path.exists(p)), otherwise)


def _is_keyboard_core(core: str) -> bool:
    """True for a keyboard computer's core; `core` is a file name or a path."""
    return Path(core).name.startswith(_KEYBOARD_CORE_PREFIXES)


def _retroarch_overrides(core_path: str) -> list:
    """Write the overrides file and return the argv words that load it, or
    [] when it cannot be written: a launch never fails for a settings reason.

    - fastforward_ratio 0 is RetroArch's default (unlimited); 1.0 capped
      fast-forward, including a core's own load warp, at normal speed.
    - input_driver must match the window system RetroArch opens on; "x" on
      a Wayland session leaves the keyboard dead. RetroArch's automatic
      video context picks Wayland whenever WAYLAND_DISPLAY is set.
    - A keyboard computer's core starts in game focus; its settings go to a
      file of their own, so a console launched at the same moment never
      reads them."""
    lines = ['fastforward_ratio = "0.000000"\n']
    if sys.platform.startswith('linux'):
        if os.environ.get('WAYLAND_DISPLAY'):
            lines.append('input_driver = "wayland"\n')
        elif os.environ.get('DISPLAY'):
            lines.append('input_driver = "x"\n')
    path = _RETROARCH_OVERRIDES
    if _is_keyboard_core(core_path):
        lines.append('input_auto_game_focus = "1"\n')
        path = _RETROARCH_KEYBOARD_OVERRIDES
    text = ''.join(lines)
    try:
        if not path.is_file() or path.read_text(encoding='utf-8') != text:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding='utf-8')
    except OSError as e:
        logger.warning("RetroArch overrides not written (%s); launching without", e)
        return []
    return ['--appendconfig', str(path)]


# PASS-59-150 — VICE ships its right stick and Start unmapped, so a pad cannot
# press the cursor keys or F1 that C64 menus ask for.
_VICE_PAD_DEFAULTS = {
    'vice_mapper_ru': 'RETROK_UP', 'vice_mapper_rd': 'RETROK_DOWN',
    'vice_mapper_rl': 'RETROK_LEFT', 'vice_mapper_rr': 'RETROK_RIGHT',
    'vice_mapper_start': 'RETROK_F1',
}


def _vice_option_files(binary_str: str, core_path: str, rom_path: Path) -> list:
    """The core-options files RetroArch reads for a VICE game: the global
    file when global_core_options is on, else the core's own file plus any
    game or folder file that exists. [] for a non-VICE core or when
    RetroArch's config cannot be found. May raise OSError."""
    m = re.match(r'vice_(\w+?)_libretro', Path(core_path).name)
    if not m:
        return []
    # Imported here: emulator_adapters imports this module at load time.
    from services.emulator_adapters import (_cfg, retroarch_cfg, retroarch_folder,
                                            retroarch_path)
    found = retroarch_cfg(binary_str)
    if not found:
        return []
    home, cfg_path = found
    folder = retroarch_folder(binary_str)
    cfg = _cfg(cfg_path)
    if cfg.get('global_core_options') == 'true':
        path = cfg.get('core_options_path') or str(cfg_path.parent / 'retroarch-core-options.cfg')
        return [Path(retroarch_path(path, home, folder))]
    conf_dir = cfg.get('rgui_config_directory', '')
    if not conf_dir or conf_dir == 'default':
        conf_dir = str(cfg_path.parent / 'config')
    core_dir = Path(retroarch_path(conf_dir, home, folder)) / f'VICE {m.group(1)}'
    # A game's own or its folder's options file wins over the core's
    # when game_specific_options is on; map those too where they exist.
    return [core_dir / f'VICE {m.group(1)}.opt'] + [
        p for p in (core_dir / f'{rom_path.parent.name}.opt',
                    core_dir / f'{rom_path.stem}.opt') if p.is_file()]


def _merge_pad_defaults(target: Path) -> None:
    """Add _VICE_PAD_DEFAULTS to one options file, only where a key is absent
    or still "---"; write it only when that changed it."""
    # surrogateescape: bytes that are not UTF-8 are written back as they were.
    def read():
        return target.read_text(encoding='utf-8', errors='surrogateescape')

    lines = read().splitlines(True) if target.is_file() else []
    todo = dict(_VICE_PAD_DEFAULTS)
    for i, line in enumerate(lines):
        km = LOOSE_CFG_LINE.match(line)
        if km and km.group(1) in todo:
            value = todo.pop(km.group(1))
            if km.group(2) == '---':
                lines[i] = f'{km.group(1)} = "{value}"\n'
    if lines and not lines[-1].endswith('\n'):
        lines[-1] += '\n'
    lines += [f'{k} = "{v}"\n' for k, v in todo.items()]
    text = ''.join(lines)
    if not target.is_file() or read() != text:
        # The user's own file: replaced whole, never left half-written, with
        # its mode kept and a link followed (PASS-59-373).
        real = target.resolve()
        mode = stat.S_IMODE(real.stat().st_mode) if real.is_file() else 0o644
        atomic_write_bytes(real, text.encode('utf-8', 'surrogateescape'), mode=mode)


def _vice_pad_defaults(binary_str: str, core_path: str, rom_path: Path) -> None:
    """Set _VICE_PAD_DEFAULTS in the core-options files RetroArch reads for a
    VICE game, so a mapping the user chose stays. Core options live outside
    retroarch.cfg, so --appendconfig cannot carry them. Never fails a launch."""
    try:
        for target in _vice_option_files(binary_str, core_path, rom_path):
            _merge_pad_defaults(target)
    except OSError as e:
        logger.warning("VICE pad mapping not written (%s); launching without", e)


class _SafeDict(dict):
    """str.format_map dict whose missing-key path raises a clear error."""
    def __missing__(self, key):
        raise LaunchResolutionError(
            _('Unknown template variable: %(name)s', name='{' + key + '}'))


_FLATPAK_RE = re.compile(r'^flatpak run [A-Za-z0-9._\-]+$')


def _flatpak_split(binary_str: str) -> list:
    """If binary_str is `flatpak run org.libretro.RetroArch`, return that as
    a 3-element prefix. Anything else is one program: return [binary_str]."""
    if _FLATPAK_RE.match(binary_str):
        return binary_str.split()
    return [binary_str]


def _allowed_rom_roots() -> list:
    """Return the directories where ROMs may live. Reads from RetroDB's
    rom_path setting. Override target for tests via monkeypatch."""
    raw = get_setting('rom_path', '')
    if not raw:
        return []
    if isinstance(raw, list):
        roots = raw
    else:
        roots = [p.strip() for p in str(raw).split(os.pathsep) if p.strip()]
    return [Path(p).expanduser().resolve() for p in roots]


def _resolve_under(path: Path, roots: list) -> bool:
    p = path.resolve()
    for r in roots:
        try:
            p.relative_to(r)
            return True
        except ValueError:
            pass
    return False


def _default_cores_dir() -> str:
    return str(Path('~/.config/retroarch/cores/').expanduser())


def _cfg_cores_dir(binary) -> str:
    """The cores folder a RetroArch's own retroarch.cfg names, read against
    its home: a portable AppImage's own, else ~. Where it names none, the
    `cores` folder a Windows or macOS build keeps; '' for any other."""
    if not binary:
        return ''
    # Imported here: emulator_adapters imports this module at load time.
    from services.emulator_adapters import (_cfg, retroarch_cfg, retroarch_folder,
                                            retroarch_path)
    try:
        found = retroarch_cfg(binary)
        value = _cfg(found[1]).get('libretro_directory', '') if found else ''
    except OSError:
        return ''
    own = retroarch_folder(binary)
    if value in ('', 'default') and own:
        value = ':/cores'
    # ":" is RetroArch's own folder, unknown on Linux; a folder that is not
    # there would hide every Play button, so the default is tried then.
    if value in ('', 'default') or (value.startswith(':') and not own):
        return ''
    folder = retroarch_path(value, found[0] if found else Path.home(), own)
    return folder if Path(folder).expanduser().is_dir() else ''


def core_file(retroarch_core: str, binary: Optional[str] = None) -> Path:
    """Where a RetroArch core file lives: the `retroarch_cores_dir` setting,
    else the folder the RetroArch's own retroarch.cfg names (`binary`, else
    the `retroarch_binary` setting), else RetroArch's default cores folder.
    For a RetroArch row, the launch, the Play button's check and the BIOS
    check find a core here. The bundled player's cores are in its own
    profile: see player.core_file."""
    cores_dir = (get_setting('retroarch_cores_dir', '')
                 or _cfg_cores_dir(binary or get_setting('retroarch_binary', ''))
                 or _default_cores_dir())
    return Path(cores_dir).expanduser() / retroarch_core


def _split(value: str, field: str) -> list:
    """shlex.split, with a parse error reported against the field it came
    from so the route answers 422 instead of 500 (PASS-59-64 §4.1)."""
    try:
        return shlex.split(value)
    except ValueError as e:
        raise LaunchResolutionError(_('Cannot parse %(field)s %(value)s: %(error)s',
                                      field=field, value=repr(value), error=e)) from e


def _fix_hint():
    return _('Set the path at /settings/emulators (Edit row → Binary path '
             'override) or click Auto-detect, or install the emulator with your '
             'package manager so it is on PATH.')


def _resolve_binary(emu_row, sys_emu_row) -> str:
    """Apply the resolver's binary lookup chain: the row's own override,
    then the `retroarch_binary` setting for RetroArch rows, then for the
    player the program Get RetroArch installed, then PATH (PASS-59-64
    INV-1)."""
    if emu_row.get('binary_path_override'):
        path = emu_row['binary_path_override']
        if os.path.isdir(path) and path.rstrip('/').lower().endswith('.app'):
            # Imported here: emulator_adapters imports this module at load time.
            from services.emulator_adapters import app_program
            path = str(app_program(Path(path)) or path)      # a macOS bundle
        if not (os.path.isfile(path) and os.access(path, os.X_OK)):
            raise LaunchResolutionError(
                _('The binary path override is not a program that can run: %(path)s.',
                  path=path) + ' ' + _fix_hint())
        return path
    if emu_row['is_retroarch']:
        ra_setting = get_setting('retroarch_binary', '')
        if ra_setting:
            return ra_setting
    if emu_row.get('is_player'):
        installed = player_install.program()   # Get RetroArch (PASS-59-139)
        if installed:
            return str(installed)
    found = shutil.which(emu_row['binary_name'])
    if not found:
        raise LaunchResolutionError(
            _('Emulator program not found on PATH: %(name)s.',
              name=repr(emu_row['binary_name'])) + ' ' + _fix_hint())
    return found


def _pick_mapping(system_id, emulator_override_id, system_name=''):
    """Return (emulator row or None, system_emulators row or None): the game's
    override emulator with its system's row for it, else the system's default
    row, else its lowest-id row. Raises when the system has no row at all."""
    if emulator_override_id:
        emu = query("SELECT * FROM emulators WHERE id = ?",
                    (emulator_override_id,), one=True)
        # Per-game override may still need a system_emulators row for
        # retroarch_core / extra_args.
        sys_emu = None
        if emu:
            sys_emu = query("""
                SELECT * FROM system_emulators
                WHERE system_id = ? AND emulator_id = ?
                LIMIT 1
            """, (system_id, emu['id']), one=True)
        return emu, sys_emu
    sys_emu = query("""
        SELECT * FROM system_emulators
        WHERE system_id = ? AND is_default = 1
        ORDER BY id LIMIT 1
    """, (system_id,), one=True)
    if not sys_emu:
        sys_emu = query("""
            SELECT * FROM system_emulators
            WHERE system_id = ? ORDER BY id LIMIT 1
        """, (system_id,), one=True)
    if not sys_emu:
        raise LaunchResolutionError(
            _('No emulator configured for system %(system)s', system=repr(system_name)))
    emu = query("SELECT * FROM emulators WHERE id = ?",
                (sys_emu['emulator_id'],), one=True)
    return emu, sys_emu


def _mapping_resolves(emu, sys_emu) -> bool:
    """PASS-59-91 §4.3: the emulator is enabled, its binary exists and is
    executable (or is a `flatpak run <id>` that `flatpak info` accepts), and
    a RetroArch row's core file exists. `_resolve_binary` returns the
    `retroarch_binary` setting unchecked, so not raising is not enough."""
    if not emu or not emu.get('enabled'):
        return False
    try:
        binary_str = _resolve_binary(emu, sys_emu)
    except LaunchResolutionError:
        return False
    if _FLATPAK_RE.match(binary_str):
        flatpak = shutil.which('flatpak')
        if not flatpak:
            return False
        try:
            done = subprocess.run([flatpak, 'info', binary_str.split()[2]],
                                  capture_output=True, timeout=10, check=False, env=host_env())
        except (OSError, subprocess.TimeoutExpired) as e:
            logger.warning('flatpak info did not answer: %s', e)
            return False
        if done.returncode != 0:
            return False
    elif not (os.path.isfile(binary_str) and os.access(binary_str, os.X_OK)):
        return False
    if emu.get('is_player'):
        return bool(sys_emu) and player_cores.can_serve(_system_folder(sys_emu['system_id']))
    if emu.get('is_retroarch'):
        if not sys_emu or not sys_emu.get('retroarch_core'):
            return False
        return core_file(sys_emu['retroarch_core'], binary_str).exists()
    return True


def _system_folder(system_id) -> str:
    row = query("SELECT folder FROM systems WHERE id = ?", (system_id,), one=True)
    return (row or {}).get('folder') or ''


def _player_serves(system_id, achievements=False):
    """(player row, its system row or None) when the player can stand in for
    this system: its row is enabled, its program is found and the system is
    in the core table, for an achievements-only system only on a game with
    achievements. None otherwise."""
    folder = _system_folder(system_id)
    if not player_cores.entry(folder):
        return None
    if player_cores.achievements_only(folder) and not achievements:
        return None
    emu = player_cores.player_row()
    if not emu or not emu.get('enabled'):
        return None
    try:
        _resolve_binary(emu, None)
    except LaunchResolutionError:
        return None
    sys_emu = query("SELECT * FROM system_emulators WHERE system_id = ? AND emulator_id = ?",
                    (system_id, emu['id']), one=True)
    return emu, sys_emu


def pick_launch_mapping(system_id, emulator_override_id, system_name='', achievements=False,
                        resolves=None):
    """_pick_mapping, with the player standing in where the game has no
    override and the system's default does not resolve (PASS-59-81 §3.7,
    §4.5). On an achievements-only system (the arcade folders) a game with
    `achievements` and no override goes to the player first, as
    RetroAchievements supports FBNeo there and not MAME (PASS-59-318). The
    player's system row may be None until a core is installed. `resolves`
    stands in for _mapping_resolves, for a caller that keeps its answers."""
    resolves = resolves or _mapping_resolves
    if (achievements and not emulator_override_id
            and player_cores.achievements_only(_system_folder(system_id))):
        found = _player_serves(system_id, achievements=True)
        if found:
            return found
    try:
        emu, sys_emu = _pick_mapping(system_id, emulator_override_id, system_name)
    except LaunchResolutionError:
        found = None if emulator_override_id else _player_serves(system_id, achievements)
        if found:
            return found
        raise
    if emulator_override_id or (emu and emu.get('is_player')) or resolves(emu, sys_emu):
        return emu, sys_emu
    return _player_serves(system_id, achievements) or (emu, sys_emu)


def _fullscreen_flag(emu, system_id) -> list:
    """{fullscreen_flag}: the emulator's flag for the system's choice, else
    the table default; no element for an emulator with no flag (INV-17).
    A flag is an argv input, so it is set per system only."""
    from services.standalone_settings import flag_args, settings_for
    spec = settings_for(emu.get('binary_name')).get('fullscreen')
    if not spec or 'flag' not in spec:
        return []
    row = query("""
        SELECT value FROM emulator_setting_choices
        WHERE emulator_id = ? AND scope = 'system' AND scope_id = ? AND setting = 'fullscreen'
    """, (emu['id'], system_id), one=True)
    return flag_args(spec, row['value'] if row else None)


def _build_args(emu, sys_emu, game, rom_path_obj: Path, core_path: str) -> list:
    """The argv words after the program: emu's args_template with every
    variable filled in.

    {rom}, {rom_dir}, {rom_name} and {retroarch_core} substitute inside a
    word. {system_extra_args}, {game_extra_args} and {fullscreen_flag} must
    each be a whole word, and expand to zero or more words. The two extra-args
    variables are appended at the end when the template does not name them;
    {fullscreen_flag} never is (PASS-59-91 §4.6)."""
    # Strategy: parse the template ONCE with shlex.split (outer quotes strip),
    # then substitute literal values into each argv token via format_map.
    # No re-splitting after substitution -> shell metacharacters in rom_path
    # cannot escape into multiple argv tokens.  This is stronger than the
    # shlex.quote-then-split round-trip suggested by the spec, which produced
    # paths wrapped in literal single-quotes that confused emulators.
    system_extra = (sys_emu.get('extra_args') if sys_emu else None) or ''
    game_extra = game.get('launch_args_override') or ''

    vars_dict = _SafeDict(
        rom=str(rom_path_obj),
        rom_dir=str(rom_path_obj.parent),
        rom_name=rom_path_obj.stem,
        retroarch_core=core_path,
    )
    # Appended when the template lacks them.
    appendable = {
        '{system_extra_args}': _split(system_extra, 'extra_args'),
        '{game_extra_args}': _split(game_extra, 'launch_args_override'),
    }
    list_vars = dict(appendable)

    template = emu['args_template']
    if '{fullscreen_flag}' in template:
        list_vars['{fullscreen_flag}'] = _fullscreen_flag(emu, game['system_id'])
    substituted = []
    for tok in _split(template, 'args_template'):
        if tok in list_vars:
            substituted.extend(list_vars[tok])
            continue
        for name in list_vars:
            if name in tok:
                raise LaunchResolutionError(
                    _('%(name)s must be a whole argument in args_template, not part of %(token)s',
                      name=name, token=repr(tok)))
        try:
            substituted.append(tok.format_map(vars_dict))
        except (ValueError, IndexError, TypeError, AttributeError) as e:
            raise LaunchResolutionError(_('Cannot read args_template at %(token)s: %(error)s',
                                          token=repr(tok), error=e)) from e

    for name, words in appendable.items():
        if name not in template:
            substituted.extend(words)
    return substituted


# -----------------------------------------------------------------------------
# Public
# -----------------------------------------------------------------------------

def rom_launch_problem(rom_path):
    """Why the ROM at `rom_path` cannot be launched, or None. The checks
    resolve_launch_context applies: the file exists, sits under a scan root,
    and is a type its system lists (PASS-59-95). A folder passes the same
    type check, since a PS3 disc game is a `.PS3` folder (PASS-59-91).
    Shared with the library cards' Play button, so a card offers Play only
    where the launch would get past them."""
    return rom_problem_checker()(rom_path)


def rom_problem_checker():
    """rom_launch_problem for one request's many ROMs: the scan roots are
    read, and each system's systeminfo.txt parsed, once (PASS-59-376)."""
    roots = _allowed_rom_roots()
    extensions = {}

    def problem_of(rom_path):
        rom_path_obj = Path(rom_path or '')
        if not rom_path or not rom_path_obj.exists():
            return _('ROM file not found: %(path)s', path=rom_path_obj)
        if not (rom_path_obj.is_file() or rom_path_obj.is_dir()):
            return _('ROM path is not a file or folder: %(path)s', path=rom_path_obj)
        if roots:
            root = next((r for r in roots if _resolve_under(rom_path_obj, [r])), None)
            if root is None:
                return _('ROM path is outside the configured scan folders: %(path)s', path=rom_path_obj)
            # PASS-59-95 — only a file type the system's own list allows.
            problem = rom_type_problem(str(rom_path_obj), str(root), extensions)
            if problem:
                return _('Not launching %(name)s: %(problem)s', name=rom_path_obj.name, problem=problem)
        return None
    return problem_of


def launch_checker():
    """Return can_launch(system_id, emulator_override_id, achievements) ->
    bool for one request, resolving each distinct combination once
    (PASS-59-91 §4.5), and each mapping once: for a Flatpak that starts
    `flatpak info` (PASS-59-406). The caller checks the launch permission."""
    cache = {}
    resolved = {}

    def resolves(emu, sys_emu):
        key = ((emu or {}).get('id'), (sys_emu or {}).get('id'))
        if key not in resolved:
            resolved[key] = _mapping_resolves(emu, sys_emu)
        return resolved[key]

    def can_launch(system_id, emulator_override_id, achievements=False):
        key = (system_id, emulator_override_id, bool(achievements))
        if key not in cache:
            try:
                emu, sys_emu = pick_launch_mapping(system_id, emulator_override_id,
                                                   achievements=achievements,
                                                   resolves=resolves)
                if emu and emu.get('is_player') and not sys_emu:
                    cache[key] = (_player_serves(system_id, achievements) is not None
                                  and player_cores.can_serve(_system_folder(system_id)))
                else:
                    cache[key] = resolves(emu, sys_emu)
            except LaunchResolutionError:
                cache[key] = False
        return cache[key]
    return can_launch


def keyboard_core(system_id, emulator_override_id, achievements=False) -> bool:
    """True when the game would launch in a RetroArch keyboard computer's
    core, so its hotkeys wait behind Scroll Lock (PASS-59-152): the mapping
    Play picks, so not where the player stands in."""
    try:
        emu, sys_emu = pick_launch_mapping(system_id, emulator_override_id,
                                           achievements=achievements)
    except LaunchResolutionError:
        return False
    return bool(emu and emu.get('is_retroarch') and sys_emu
                and _is_keyboard_core(sys_emu.get('retroarch_core') or ''))


def launch_emulator_name(system_id, emulator_override_id, system_name='',
                         achievements=False) -> Optional[str]:
    """The name of the emulator Play would use; None when none is set up
    (PASS-59-197)."""
    try:
        emu, _sys_emu = pick_launch_mapping(system_id, emulator_override_id, system_name,
                                            achievements)
    except LaunchResolutionError:
        return None
    return emu['name'] if emu else None


def has_achievements(game) -> bool:
    """The game row is linked to RetroAchievements; it then plays in the
    player on an achievements-only system (PASS-59-318)."""
    return bool(game.get('has_retroachievements'))


def _launching_user_id():
    """Who pressed Play: None outside a request."""
    user = getattr(g, 'user', None) if has_request_context() else None
    return user['id'] if user else None


def _player_context(game, emu, sys_emu, binary_argv_prefix, rom_path_obj) -> LaunchContext:
    """The player's launch (PASS-59-64 §4.4): the core PASS-59-81 §4.3 picks,
    from the player's profile, and argv from services/player.py, never from
    args_template. The settings it writes come after every check, so a
    refused launch writes none. A core not installed yet raises CoreMissing,
    which the route turns into a download (§4.5)."""
    folder = game.get('system_folder') or ''
    if not player_cores.entry(folder):
        raise LaunchResolutionError(
            _('The player has no core for system %(system)s',
              system=repr(game['system_name'])))
    core = player_cores.chosen_core(folder, game['system_id'], game['id'], emu['id'])
    if core is None:
        raise LaunchResolutionError(
            _('No core for %(system)s is built for this computer.',
              system=game['system_name']))
    core_path_obj = player.core_file(player_cores.core_file_name(core))
    if not core_path_obj.exists():
        raise player_cores.CoreMissing(core, game['system_id'], game['system_name'],
                                       core_path_obj)
    content = _content_path(emu, str(core_path_obj), rom_path_obj)
    problem = rom_launch_problem(rom_path_obj) or rom_launch_problem(content)
    if problem:
        raise LaunchResolutionError(problem)
    token = secrets.token_urlsafe(12)
    rom_abs = content.resolve()
    player.check_launch(game, sys_emu, rom_abs)
    try:
        if not sys_emu:
            # Installed for another folder sharing the core (same_as).
            player_cores.map_system(game['system_id'], core)
        player_cores.write_system_cfg(folder, game['system_id'], emu['id'])
    except OSError as e:
        raise LaunchResolutionError(
            _("Cannot write the player's settings (%(file)s): %(error)s",
              file=e.filename, error=e.strerror or e)) from e
    recommended = player_cores.game_recommended(folder, game['id'], emu['id'], core)
    words, port = player.launch_args(game, sys_emu, str(core_path_obj), rom_abs, token,
                                     recommended, core=core,
                                     session_keys=ra_sign_in.launch_keys(_launching_user_id()))
    return LaunchContext(
        game_id=game['id'],
        emulator_id=emu['id'],
        binary=Path(binary_argv_prefix[0]),
        argv=list(binary_argv_prefix) + words,
        token=token,
        env=player_install.launch_env(binary_argv_prefix[0]),
        is_player=True,
        quit_port=port if player.uses_network_quit() else None,
        command_port=port,
        on_exit=lambda: player.after_session(game['id'], rom_abs, token),
        on_start=lambda pid: player.note_session(game['id'], rom_abs, token, pid),
        save_check=player.save_watch(rom_abs),
    )


def launches_on_player(game_id) -> bool:
    """True when the game's launch would pick the bundled player, so the
    route can hold it to one player session at a time (PASS-59-64 §4.5)."""
    game = query("SELECT * FROM games WHERE id = ?", (game_id,), one=True)
    if not game:
        return False
    try:
        emu, _mapping = pick_launch_mapping(game['system_id'], game.get('emulator_override_id'),
                                            achievements=has_achievements(game))
    except LaunchResolutionError:
        return False
    return bool(emu and emu.get('is_player'))


def resolve_launch_context(game_id: int) -> LaunchContext:
    """Work out how to launch one game: the emulator, its program, the RetroArch
    core and the full argv, as the header's algorithm sets out. Raises
    LaunchResolutionError with a message for the user when it cannot."""
    # g.*: a table without has_retroachievements (a test's) still resolves.
    game = load_game(game_id)
    if not game:
        raise LaunchResolutionError(_('Game %(id)s not found', id=game_id))

    # ---- pick emulator -------------------------------------------------------
    emu, sys_emu = pick_launch_mapping(game['system_id'], game.get('emulator_override_id'),
                                       game['system_name'], has_achievements(game))
    if not emu:
        raise LaunchResolutionError(_('The emulator chosen for this game no longer exists'))
    if not emu.get('enabled'):
        raise LaunchResolutionError(_('The emulator %(name)s is turned off',
                                      name=repr(emu['name'])))

    # ---- binary --------------------------------------------------------------
    binary_str = _resolve_binary(emu, sys_emu)
    binary_argv_prefix = _flatpak_split(binary_str)
    # The program argv[0] runs: for a Flatpak launch that is `flatpak`
    # itself, not the emulator.
    binary_path = Path(binary_argv_prefix[0])

    # ---- core (RA only) -----------------------------------------------------
    core_path = ''
    if emu.get('is_retroarch'):
        if not sys_emu or not sys_emu.get('retroarch_core'):
            raise LaunchResolutionError(
                _('RetroArch is chosen for system %(system)s, but no RetroArch core is set for it',
                  system=repr(game['system_name'])))
        core_path_obj = core_file(sys_emu['retroarch_core'], binary_str)
        if not core_path_obj.exists():
            raise LaunchResolutionError(
                _('RetroArch core not found: %(path)s', path=core_path_obj))
        core_path = str(core_path_obj)

    rom_path_obj = Path(game['rom_path'])
    if emu.get('is_player'):
        return _player_context(game, emu, sys_emu, binary_argv_prefix, rom_path_obj)
    content = _content_path(emu, core_path, rom_path_obj)
    substituted = _build_args(emu, sys_emu, game, content, core_path)

    # ---- validate rom_path under scan roots ---------------------------------
    # Before any settings file is written, so a refused launch writes none.
    problem = rom_launch_problem(rom_path_obj) or rom_launch_problem(content)
    if problem:
        raise LaunchResolutionError(problem)
    leading_args = _retroarch_overrides(core_path) if emu.get('is_retroarch') else []
    if cheats.is_mame(emu):
        # Before the template, so a -plugin the user typed there wins.
        leading_args = cheats.mame_launch_args()
    argv = list(binary_argv_prefix) + leading_args + substituted
    if core_path:
        _vice_pad_defaults(binary_str, core_path, rom_path_obj)

    return LaunchContext(
        game_id=game['id'],
        emulator_id=emu['id'],
        binary=binary_path,
        argv=argv,
        token=secrets.token_urlsafe(12),
    )
