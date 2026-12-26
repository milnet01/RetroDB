# =============================================================================
# RETRODB - The bundled player's profile (PASS-59-64 §4.4–4.6)
# =============================================================================
# The player is RetroDB's own build of the RetroArch fork. It runs from a
# profile RetroDB owns, `<BASE_DIR>/data/player/`, kept apart from the user's
# own RetroArch. This module writes that profile's settings files before a
# launch, builds the argv the player binds to, and after a session keeps the
# changes the user made in the player's menu as that game's settings.
#
#   launch_args()   base cfg keys, game cfg/.opt, run layer -> argv after binary
#   after_session() absorb menu saves, mark user-set keys, drop the run layer,
#                   keep the in-game cheat switches (PASS-59-155)
#   reset()         Reset to recommended: delete the game's .cfg/.opt/.json
#                   and the FBNeo cheat copy its record names
#
# The recommended settings come from services/player_cores.py (PASS-59-81).
# =============================================================================

from __future__ import annotations

import glob
import json
import logging
import os
import re
import shlex
import socket
import sys
import threading
import time
from pathlib import Path
from typing import Optional

import config
from flask_babel import gettext as _
from services.atomic_io import atomic_write_bytes, atomic_write_text
from services.launcher.base import LaunchResolutionError

logger = logging.getLogger(__name__)

# The quoted form only: _read rejects a whole file on a line that does not
# match. launch_resolver.LOOSE_CFG_LINE takes unquoted values too.
_STRICT_CFG_LINE = re.compile(r'^\s*([A-Za-z0-9_]+)\s*=\s*"([^"\n]*)"\s*$')
_SKIP_LINE = re.compile(r'^\s*(#.*)?$')

# §4.4's base block. Rewritten before every launch; every other line of the
# base cfg is the player's and is kept.
_BASE_KEYS = {
    'config_save_on_exit': 'false',
    'auto_overrides_enable': 'false',
    'game_specific_options': 'false',
    'global_core_options': 'false',
    'quit_on_close_content': '2',     # quit when launched from the CLI
    'confirm_quit': 'false',          # one QUIT must quit (§4.6)
    'ui_companion_start_on_boot': 'false',
    # On only in a launch's run layer, where RetroDB sends a command: official
    # RetroArch 1.22.2 listens on every network interface (PASS-59-139).
    'network_cmd_enable': 'false',
    # Load the game's cheat list, which RetroDB puts in place (PASS-59-155).
    'apply_cheats_after_load': 'true',
}
# The left stick works as the D-pad. Value 1 rather than the forced 3: RetroArch
# drops the mapping when a core asks for analog input, so a game that uses the
# stick keeps it, and no system needs listing.
_BASE_KEYS.update({f'input_player{port}_analog_dpad_mode': '1' for port in range(1, 9)})
# A menu's Save Current Configuration can write the session's sign-in into the
# base cfg; it belongs in the run layer only (PASS-59-240), so these clear it
# before each launch and after each session.
_NO_SIGN_IN = {'cheevos_username': '', 'cheevos_password': '', 'cheevos_token': ''}
# Keys a menu save may never bring back into a game's settings (§4.5).
_PROTECTED_KEYS = set(_BASE_KEYS) | {
    'rgui_config_directory', 'savefile_directory', 'savestate_directory',
    'input_remapping_directory', 'libretro_directory', 'system_directory',
    'core_options_path', 'cheat_database_path',
    # The launching user's RetroAchievements sign-in lives in the run layer
    # only, so a menu save can never copy a token into a game's settings.
    'cheevos_enable', 'cheevos_username', 'cheevos_password', 'cheevos_token',
    'cheevos_hardcore_mode_enable',
}


def uses_network_quit() -> bool:
    """macOS and Windows stop the player with a network QUIT; Linux with
    one SIGTERM (§4.6)."""
    return sys.platform == 'darwin' or sys.platform.startswith('win')


def needs_commands(rom_path: Path) -> bool:
    """Whether a launch turns network commands on: for QUIT (macOS,
    Windows), or for DISK_NEXT through a .m3u disc list (PASS-59-139)."""
    return uses_network_quit() or rom_path.suffix.lower() == '.m3u'


# -----------------------------------------------------------------------------
# Paths
# -----------------------------------------------------------------------------

def profile_dir() -> Path:
    """The player's profile. Read per call so a test can move BASE_DIR."""
    return Path(config.BASE_DIR).resolve() / 'data' / 'player'


def core_file(retroarch_core: str) -> Path:
    """Where the player's core lives: the profile's own cores directory."""
    return profile_dir() / 'cores' / retroarch_core


def _game_file(game_id: int, ext: str) -> Path:
    return profile_dir() / 'settings' / 'game' / f'{game_id}.{ext}'


def _retroarch_place(binary) -> Optional[tuple]:
    """(cfg files to try, its own config folder) for a RetroArch that keeps
    both apart from ~/.config: a Flatpak, and the Windows and macOS builds.
    None for any other."""
    from services.launch_resolver import _FLATPAK_RE
    if binary and _FLATPAK_RE.match(binary):
        base = Path.home() / '.var/app' / binary.split()[2] / 'config/retroarch'
        return [base / 'retroarch.cfg'], base
    if sys.platform == 'darwin':
        base = Path.home() / 'Library/Application Support/RetroArch'
        return [base / 'config/retroarch.cfg', base / 'retroarch.cfg'], base
    if sys.platform == 'win32' and binary:
        base = Path(binary).parent
        return [base / 'retroarch.cfg'], base
    return None


def _user_system_dir() -> str:
    """The user's RetroArch system (BIOS) directory, which the player reads
    and never writes (§3.7): from the user's RetroArch row's retroarch.cfg,
    else RetroArch's default."""
    # Imported here: launch_resolver imports this module at load time.
    from services.database import query
    from services.emulator_adapters import _cfg, retroarch_cfg, retroarch_path
    from services.launch_resolver import _resolve_binary
    row = query("SELECT * FROM emulators WHERE is_retroarch = 1 ORDER BY id LIMIT 1",
                one=True)
    try:
        binary = _resolve_binary(row, None) if row else None
    except LaunchResolutionError:
        binary = None
    place = _retroarch_place(binary)
    if place:
        cfg_files, base = place
        cfg_path = next((p for p in cfg_files if p.is_file()), None)
        found = (Path.home(), cfg_path) if cfg_path else None
        default = base / 'system'
    else:
        found = retroarch_cfg(binary) if binary else None
        default = Path('~/.config/retroarch/system').expanduser()
    if found:
        home, cfg_path = found
        value = _cfg(cfg_path).get('system_directory', '')
        if value and value != 'default':
            # ":" is RetroArch's own folder on Windows; "/var/config" is how
            # a Flatpak sees its config folder.
            if place and value.startswith(':'):
                return str(place[1] / value[1:].lstrip('\\/').replace('\\', '/'))
            if place and value.startswith('/var/config/'):
                return str(place[1].parent / value[len('/var/config/'):])
            return retroarch_path(value, home)
    return str(default)


def _system_dir(core_path: str) -> str:
    """The system (BIOS) folder a launch uses: the player's own, filled from
    the BIOS folder in Settings > Paths when one is set (PASS-59-352), else
    the user's RetroArch system folder."""
    from services import player_bios
    from services.emulator_adapters import _cfg
    user = _user_system_dir()
    folder = player_bios.bios_folder()
    if folder is None:
        return user
    from services import player_cores
    info_path = player_cores.info_file(core_path)
    if info_path is None and player_cores.fetch_info_backing_off():
        info_path = player_cores.info_file(core_path)
    info = _cfg(info_path) if info_path else {}
    try:
        return player_bios.prepare(profile_dir() / 'system', user, player_bios.firmware(info), folder)
    except OSError as e:
        logger.warning("BIOS folder not used for this launch: %s", e)
        return user


# -----------------------------------------------------------------------------
# cfg files
# -----------------------------------------------------------------------------

def _read(path: Path) -> Optional[dict]:
    """A `key = "value"` file as a dict; {} when absent, None when a line
    is neither a setting, a comment nor blank."""
    if not path.is_file():
        return {}
    out = {}
    for line in path.read_text(encoding='utf-8', errors='replace').splitlines():
        m = _STRICT_CFG_LINE.match(line)
        if m:
            out[m.group(1)] = m.group(2)
        elif not _SKIP_LINE.match(line):
            return None
    return out


def _write(path: Path, values: dict, mode: int = 0o644) -> None:
    atomic_write_text(path, ''.join(f'{k} = "{v}"\n' for k, v in values.items()),
                      mode=mode)


def _set_keys(path: Path, values: dict) -> None:
    """Set `values` in a cfg the player also writes: rewrite only those keys'
    lines, append the missing ones, keep every other line (INV-9), bytes that
    are not UTF-8 included."""
    lines = (path.read_text(encoding='utf-8', errors='surrogateescape').splitlines(True)
             if path.is_file() else [])
    todo = dict(values)
    for i, line in enumerate(lines):
        m = _STRICT_CFG_LINE.match(line) or re.match(r'^\s*([A-Za-z0-9_]+)\s*=', line)
        if m and m.group(1) in values:
            lines[i] = f'{m.group(1)} = "{values[m.group(1)]}"\n' if m.group(1) in todo else ''
            todo.pop(m.group(1), None)
    if lines and not lines[-1].endswith('\n'):
        lines[-1] += '\n'
    lines += [f'{k} = "{v}"\n' for k, v in todo.items()]
    atomic_write_bytes(path, ''.join(lines).encode('utf-8', 'surrogateescape'))


# -----------------------------------------------------------------------------
# The game's record (§4.5): what RetroDB wrote, and what the user set.
# services/cheats.py keeps three keys here too: cheat_source, cheats_library
# and fbneo_cheats. Deleting the record forgets which cheat copy to remove.
# -----------------------------------------------------------------------------

def _record(game_id: int) -> dict:
    """The game's record, empty when it has none. A damaged one is moved
    aside. One that cannot be read now raises OSError: the caller would save
    an empty record over the user's settings (PASS-59-845)."""
    path = _game_file(game_id, 'json')
    try:
        rec = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(rec, dict):
            raise ValueError('not a record')
    except FileNotFoundError:
        rec = {}
    except ValueError as e:
        kept = path.with_name(f'{path.name}.corrupt-{time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())}')
        path.replace(kept)
        logger.warning("Player settings of game %s are damaged (%s); kept as %s, starting "
                       "from the recommended ones", game_id, e, kept)
        rec = {}
    rec.setdefault('seen', {})     # core options the player added on its own
    for part in ('written', 'user'):
        rec.setdefault(part, {}).setdefault('cfg', {})
        rec[part].setdefault('opt', {})
    rec.setdefault('customised', False)
    return rec


def _save_record(game_id: int, rec: dict) -> None:
    rec['customised'] = bool(rec['user']['cfg'] or rec['user']['opt'])
    atomic_write_text(_game_file(game_id, 'json'), json.dumps(rec, indent=1, sort_keys=True))


def _regenerate(game_id: int, rec: dict, part: str, recommended: dict) -> None:
    """Write the game's .cfg or .opt: its user-set keys as they are, then
    every recommended key the user has not set (INV-12)."""
    user = rec['user'][part]
    rec['written'][part] = {k: v for k, v in recommended.items() if k not in user}
    if part == 'opt':
        for key in rec['written'][part]:
            rec['seen'].pop(key, None)
    _write(_game_file(game_id, part), _compose(rec, part))


def _compose(rec: dict, part: str) -> dict:
    """A game file's content: the user's keys, then RetroDB's; for core
    options also the values the player wrote on its own, so they last."""
    seen = rec['seen'] if part == 'opt' else {}
    return {**seen, **rec['user'][part], **rec['written'][part]}


# Held over each read-then-write of a game's record.
record_lock = threading.RLock()


def release_keys(game_id: int, keys) -> None:
    """A choice saved in RetroDB's panel wins these keys back from the
    player's menu: the next launch writes RetroDB's value (PASS-59-81 §4.6)."""
    with record_lock:
        rec = _record(game_id)
        if [k for k in keys if rec['user']['cfg'].pop(k, None) is not None]:
            _save_record(game_id, rec)


def is_customised(game_id: int) -> bool:
    try:
        return _record(game_id)['customised']
    except OSError as e:
        logger.warning("Player settings of game %s cannot be read now: %s", game_id, e)
        return False


def reset(game_id: int) -> None:
    """Reset to recommended: the next launch writes fresh files. The FBNeo
    cheat copy the record names goes first, as only the record finds it."""
    try:
        placed = _record(game_id).get('fbneo_cheats')
    except OSError:
        placed = None    # unreadable: it is deleted below all the same
    if placed:
        Path(placed).unlink(missing_ok=True)
    for ext in ('cfg', 'opt', 'json'):
        _game_file(game_id, ext).unlink(missing_ok=True)


# -----------------------------------------------------------------------------
# Before a launch
# -----------------------------------------------------------------------------

def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


def check_launch(game: dict, sys_emu: Optional[dict], rom_path: Path) -> list:
    """The checks launch_args makes before it writes anything, so a caller
    can make them before its own writes: a path holding `|` (INV-10) and
    extra arguments that do not parse. Returns those extra words."""
    for path in (profile_dir(), rom_path.parent):
        if '|' in str(path):
            raise LaunchResolutionError(
                _("The player cannot use a path containing '|': %(path)s", path=path))
    extras = []
    for value, field in (((sys_emu or {}).get('extra_args') or '', 'extra_args'),
                         (game.get('launch_args_override') or '',
                          'launch_args_override')):
        try:
            extras += shlex.split(value)
        except ValueError as e:
            raise LaunchResolutionError(_('Cannot parse %(field)s %(value)s: %(error)s',
                                          field=field, value=repr(value), error=e)) from e
    return extras


def launch_args(game: dict, sys_emu: Optional[dict], core_path: str,
                rom_path: Path, token: str, recommended: Optional[dict] = None,
                core: Optional[str] = None, session_keys: Optional[dict] = None) -> tuple:
    """Write the profile's settings for one launch and return (argv words
    after the binary, network command port or None). `recommended` is
    {'cfg': {...}, 'opt': {...}} from PASS-59-81; `core` (its id) names
    the folder the game's cheats go in (PASS-59-155); `session_keys` are for
    this launch alone and go only in the run layer. Raises
    LaunchResolutionError when a file cannot be written (§6) or a path
    holds `|` (INV-10)."""
    profile = profile_dir()
    extras = check_launch(game, sys_emu, rom_path)

    base = profile / 'retroarch.cfg'
    system_cfg = (profile / 'settings' / 'system'
                  / f"{game.get('system_folder') or ''}.cfg")
    game_cfg = _game_file(game['id'], 'cfg')
    keys = dict(_BASE_KEYS,
                rgui_config_directory=str(profile / 'config'),
                savefile_directory=str(profile / 'saves'),
                savestate_directory=str(profile / 'states'),
                input_remapping_directory=str(profile / 'remaps'),
                libretro_directory=str(profile / 'cores'),
                system_directory=_system_dir(core_path),
                cheat_database_path=str(profile / 'cheats'),
                **_NO_SIGN_IN)
    port = _free_port() if needs_commands(rom_path) else None
    rec_values = recommended or {}
    try:
        for sub in ('config', 'saves', 'states', 'remaps', 'cores'):
            (profile / sub).mkdir(parents=True, exist_ok=True)
        _set_keys(base, keys)
        with record_lock:
            rec = _record(game['id'])
            _regenerate(game['id'], rec, 'cfg', dict(
                rec_values.get('cfg', {}),
                core_options_path=str(_game_file(game['id'], 'opt'))))
            _regenerate(game['id'], rec, 'opt', rec_values.get('opt', {}))
            _save_record(game['id'], rec)
        layers = [str(system_cfg)] if system_cfg.is_file() else []
        layers.append(str(game_cfg))
        # One player session at a time (INV-17), so any run layer still here
        # is one an earlier session failed to delete, and may hold a token.
        for stale in (profile / 'run').glob('*.cfg'):
            stale.unlink(missing_ok=True)
        run_keys = dict(session_keys or {})
        if port is not None:
            run_keys.update(network_cmd_enable='true', network_cmd_port=str(port))
        if run_keys:
            run_cfg = profile / 'run' / f'{token}.cfg'
            _write(run_cfg, run_keys, mode=0o600)   # it can hold a sign-in token
            layers.append(str(run_cfg))
    except OSError as e:
        raise LaunchResolutionError(
            _("Cannot write the player's settings (%(file)s): %(error)s",
              file=e.filename or profile, error=e.strerror or e)) from e
    if core:
        from services import cheats
        cheats.place_for_launch(game['id'], core, rom_path, profile,
                                Path(keys['system_directory']))
    return (['--config', str(base), '--appendconfig', '|'.join(layers),
             *extras, '-L', core_path, str(rom_path)], port)


def _save_times(rom_path: Path) -> dict:
    """{path: modified time} of the game's save files and save states: any
    file under the profile's saves/ or states/ named after the ROM."""
    profile = profile_dir()
    prefix = f'{rom_path.stem}.'
    times = {}
    for sub in ('saves', 'states'):
        folder = profile / sub
        if not folder.is_dir():
            continue
        for path in folder.rglob(glob.escape(prefix) + "*"):
            try:
                times[str(path)] = path.stat().st_mtime
            except OSError:
                pass
    return times


def save_watch(rom_path: Path):
    """Note the game's save files now; the returned check says whether one
    is new or newer when it is called (PASS-59-332 §4.3)."""
    before = _save_times(rom_path)

    def changed() -> bool:
        return any(before.get(p, -1) < t for p, t in _save_times(rom_path).items())
    return changed


# -----------------------------------------------------------------------------
# After a session (§4.5)
# -----------------------------------------------------------------------------

def _overrides(rom_path: Path) -> list:
    """Override files the player saved this session, core first, then
    folder, then game, from every subdirectory of its config directory."""
    conf = profile_dir() / 'config'
    found = []
    subdirs = sorted(p for p in conf.iterdir() if p.is_dir()) if conf.is_dir() else []
    for name in ('core', 'folder', 'game'):
        for sub in subdirs:
            stem = {'core': sub.name, 'folder': rom_path.parent.name,
                    'game': rom_path.stem}[name]
            path = sub / f'{stem}.cfg'
            if path.is_file() and path not in found:
                found.append(path)
    return found


def after_session(game_id: int, rom_path: Path, token: str) -> None:
    """Keep what the user changed during play as the game's settings. Runs
    once per player session, from the launcher, whatever the exit code.
    The run layer is deleted even when the rest fails: it can hold a sign-in
    token (PASS-59-240)."""
    with record_lock:
        try:
            _keep_session_changes(game_id, rom_path, token)
        finally:
            (profile_dir() / 'run' / f'{token}.cfg').unlink(missing_ok=True)
            _clear_saved_sign_in()
            _forget_session(token)


# -----------------------------------------------------------------------------
# A session RetroDB restarted during
# -----------------------------------------------------------------------------
# The end hook lives in memory. This file says which session is open, so one
# whose RetroDB went away is still settled.

def _session_file() -> Path:
    return profile_dir() / 'run' / 'session.json'


def note_session(game_id: int, rom_path: Path, token: str, pid: int) -> None:
    """Record the player session just started. Never raises."""
    try:
        atomic_write_text(_session_file(), json.dumps(
            {'game_id': game_id, 'rom': str(rom_path), 'token': token, 'pid': pid}))
    except OSError as e:
        logger.warning("Player session not recorded: %s", e)


def _open_session() -> Optional[dict]:
    try:
        noted = json.loads(_session_file().read_text(encoding='utf-8'))
        return noted if {'game_id', 'rom', 'token', 'pid'} <= set(noted) else None
    except (OSError, ValueError, TypeError):
        return None


def _forget_session(token: str) -> None:
    if (_open_session() or {}).get('token') == token:
        _session_file().unlink(missing_ok=True)


def settle_left_session() -> bool:
    """For a session this process is not watching: True while its player
    still runs; otherwise run its end hook now. Never raises."""
    with record_lock:
        noted = _open_session()
        if noted is None:
            return False
        if _still_running(noted['pid'], noted['rom']):
            return True
        try:
            after_session(noted['game_id'], Path(noted['rom']), noted['token'])
        except Exception:  # noqa: BLE001 — a damaged session never blocks Play
            logger.exception("Player session of game %s not settled", noted['game_id'])
            _forget_session(noted['token'])
        return False


def _still_running(pid: int, rom: str) -> bool:
    """Is process `pid` still the player on `rom`? Where its command line
    cannot be read, a live process with that id counts."""
    if sys.platform == 'win32':
        import ctypes
        kernel = ctypes.windll.kernel32          # os.kill would end it there
        handle = kernel.OpenProcess(0x1000, False, pid)   # query, limited
        if not handle:
            return False
        code = ctypes.c_ulong()
        kernel.GetExitCodeProcess(handle, ctypes.byref(code))
        kernel.CloseHandle(handle)
        return code.value == 259                 # STILL_ACTIVE
    try:
        # A restart by exec keeps the player as our child: reap it if ended.
        if os.waitpid(pid, os.WNOHANG)[0] == pid:
            return False
    except (ChildProcessError, OSError):
        pass
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    try:
        return os.fsencode(rom) in Path(f'/proc/{pid}/cmdline').read_bytes()
    except FileNotFoundError:
        return True
    except OSError:
        return True


def _clear_saved_sign_in() -> None:
    base = profile_dir() / 'retroarch.cfg'
    try:
        if base.is_file():
            _set_keys(base, _NO_SIGN_IN)
    except (OSError, UnicodeError) as e:
        logger.warning("Could not clear the sign-in from %s: %s", base, e)


def _keep_session_changes(game_id: int, rom_path: Path, token: str) -> None:
    from services import cheats
    cheats.take_back(game_id, rom_path, profile_dir())
    rec = _record(game_id)
    absorbed = []
    for part in ('cfg', 'opt'):
        current = _read(_game_file(game_id, part)) or {}
        for key, value in current.items():
            if key in rec['user'][part]:
                rec['user'][part][key] = value
            elif rec['written'][part].get(key) != value and key not in _PROTECTED_KEYS:
                # RetroArch writes every core option with its default. One
                # RetroDB never wrote counts as the user's only once it
                # differs from the value first seen.
                if part == 'opt' and key not in rec['written'][part] \
                        and rec['seen'].get(key, value) == value:
                    rec['seen'][key] = value
                    continue
                rec['user'][part][key] = value
                rec['written'][part].pop(key, None)
                rec['seen'].pop(key, None)
    for path in _overrides(rom_path):
        values = _read(path)
        if values is None:
            dest = profile_dir() / 'rejected' / f'{token}-{path.parent.name}-{path.name}'
            dest.parent.mkdir(parents=True, exist_ok=True)
            path.replace(dest)
            logger.warning("player override %s could not be read; moved to %s",
                           path, dest)
            continue
        for key, value in values.items():
            if key in _PROTECTED_KEYS or key.startswith('network_cmd_'):
                continue
            rec['user']['cfg'][key] = value
            rec['written']['cfg'].pop(key, None)
        absorbed.append(path)
    if rec['user']['cfg']:
        _write(_game_file(game_id, 'cfg'), _compose(rec, 'cfg'))
    _save_record(game_id, rec)
    # Only once their values are saved: a failed write loses nothing.
    for path in absorbed:
        path.unlink()
