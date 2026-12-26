# =============================================================================
# RETRODB - Per-game settings for standalone emulators (PASS-59-91 §4.6)
# =============================================================================
# DuckStation, PCSX2 and RPCS3 read per-game settings from a file named by the
# disc serial. At launch RetroDB writes its managed keys (resolution scale,
# aspect ratio, and RPCS3's fullscreen) into that file, line by line, leaving
# every other line alone. A key the user set inside the emulator is theirs:
# RetroDB rewrites a key only where the file still holds what RetroDB last
# wrote (`emulator_written_settings`). Choices: the game's, else the system's,
# else the table's default (data/standalone_settings.json).
#
# The bundled player's choices live in the same table and serve the same
# routes (PASS-59-81 §4.6); its settings come from services/player_cores.py.
#
# Nothing here raises into a launch: a missing data dir, an unreadable serial
# or two PCSX2 candidates leave the file alone and the launch goes ahead (§6).
# =============================================================================

from __future__ import annotations

import json
import logging
import os
import re
from functools import lru_cache
from pathlib import Path
from typing import Optional

from flask_babel import lazy_gettext as _

from services.database import query, get_db_with_context
from services.disc_serial import CRC_RE, SERIAL_RE, read_disc_ids

logger = logging.getLogger(__name__)

TABLE_PATH = Path(__file__).resolve().parent.parent / 'data' / 'standalone_settings.json'


@lru_cache(maxsize=1)
def _table() -> dict:
    with open(TABLE_PATH, encoding='utf-8') as f:
        return {k: v for k, v in json.load(f).items() if not k.startswith('_')}


def settings_for(binary_name: str) -> dict:
    """{setting: spec} RetroDB manages for this emulator; {} if none."""
    return _table().get(binary_name or '', {})


def choice_keys(spec: dict) -> list:
    return list(spec['flag'] if 'flag' in spec else spec['values'])


def flag_args(spec: Optional[dict], choice: Optional[str]) -> list:
    """{fullscreen_flag}'s argv words: the adapter's flag for the effective
    choice, or none for an emulator with no flag (§4.6, INV-17)."""
    if not spec or 'flag' not in spec:
        return []
    value = choice if choice in spec['flag'] else spec['default']
    return [spec['flag'][value]]


# -----------------------------------------------------------------------------
# Choices
# -----------------------------------------------------------------------------

def _choices(emulator_id, system_id, game_id, table) -> dict:
    """{setting: (value, source)} from the game and system scopes. A value
    `table` no longer offers is skipped, so it cannot hide the other scope's."""
    rows = query("""
        SELECT scope, setting, value FROM emulator_setting_choices
        WHERE emulator_id = ? AND ((scope = 'system' AND scope_id = ?)
                                   OR (scope = 'game' AND scope_id = ?))
    """, (emulator_id, system_id, game_id or -1))
    out = {}
    for scope in ('system', 'game'):          # game wins (INV-13)
        for r in rows:
            spec = table.get(r['setting'])
            if r['scope'] == scope and spec and r['value'] in choice_keys(spec):
                out[r['setting']] = (r['value'], scope)
    return out


def effective(spec, chosen) -> tuple:
    """(choice, source) — the chosen value if still offered, else the default."""
    if chosen and chosen[0] in choice_keys(spec):
        return chosen
    return spec['default'], 'default'


def _player_table(folder) -> dict:
    """The player's settings in this module's shape: `core` from the
    system's ranked list, then the managed settings the system has."""
    from services import player_cores
    cores = player_cores.cores_for(folder)
    if not cores:
        return {}
    table = {'core': {'values': {c: c for c in cores},
                      'default': player_cores.auto_core(folder) or cores[0]}}
    for setting, default in player_cores.system_settings(folder).items():
        table[setting] = {'values': {v: v for v in player_cores.setting_values(setting)},
                          'default': default}
    return table


def _scope_folder(scope, scope_id) -> str:
    """The folder of the system a choice's scope belongs to, or ''."""
    if scope == 'game':
        row = query("SELECT s.folder FROM games g JOIN systems s "
                    "ON s.id = g.system_id WHERE g.id = ?", (scope_id,), one=True)
    else:
        row = query("SELECT folder FROM systems WHERE id = ?", (scope_id,), one=True)
    return row['folder'] if row else ''


def table_for(emulator_id, scope, scope_id) -> dict:
    """{setting: spec} RetroDB manages for this emulator at this scope."""
    emu = query("SELECT * FROM emulators WHERE id = ?", (emulator_id,), one=True)
    if not emu:
        return {}
    if emu.get('is_player'):
        return _player_table(_scope_folder(scope, scope_id))
    return settings_for(emu['binary_name'])


def set_choice(emulator_id, scope, scope_id, setting, value) -> None:
    """Record a choice; `value` None removes it. Raises ValueError for a
    setting or value the table does not offer. A player game choice wins
    back the keys the user set in the player's menu (PASS-59-81 INV-10)."""
    spec = table_for(emulator_id, scope, scope_id).get(setting)
    if not spec:
        raise ValueError(f'unknown setting {setting!r}')
    if value is not None and value not in choice_keys(spec):
        raise ValueError(f'unknown value {value!r} for {setting}')
    with get_db_with_context() as conn:
        if value is None:
            conn.execute("""DELETE FROM emulator_setting_choices WHERE emulator_id = ?
                            AND scope = ? AND scope_id = ? AND setting = ?""",
                         (emulator_id, scope, scope_id, setting))
        else:
            conn.execute("""
                INSERT INTO emulator_setting_choices (emulator_id, scope, scope_id, setting, value)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT (emulator_id, scope, scope_id, setting) DO UPDATE SET value = excluded.value
            """, (emulator_id, scope, scope_id, setting, value))
        conn.commit()
    emu = query("SELECT * FROM emulators WHERE id = ?", (emulator_id,), one=True)
    if scope == 'system' and emu.get('is_player') and setting == 'core':
        from services import player_cores
        player_cores.sync_system_core(scope_id)
    if scope == 'game' and emu.get('is_player') and setting != 'core':
        from services import player, player_cores
        player.release_keys(scope_id, player_cores.setting_keys(setting))


# -----------------------------------------------------------------------------
# File editing — line by line, never through configparser or PyYAML
# -----------------------------------------------------------------------------

def _ini_find(lines, section, key):
    """(index of the [section] line or None, index of the key line or None,
    index to insert a new key at)."""
    sec_idx, key_idx, insert = None, None, None
    key_re = re.compile(rf'^\s*{re.escape(key)}\s*=')
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith('[') and stripped.endswith(']'):
            if sec_idx is not None:
                break
            if stripped[1:-1] == section:
                sec_idx, insert = i, i + 1
            continue
        if sec_idx is not None:
            if stripped:
                insert = i + 1
            if key_re.match(line):
                key_idx = i
    return sec_idx, key_idx, insert


def _yaml_find(lines, block, key):
    blk_idx, key_idx, insert = None, None, None
    key_re = re.compile(rf'^  {re.escape(key)}:(\s|$)')
    for i, line in enumerate(lines):
        if blk_idx is None:
            if line.rstrip() == f'{block}:':
                blk_idx, insert = i, i + 1
            continue
        if line.strip() and not line.startswith(' '):
            break
        if line.strip():
            insert = i + 1
        if key_re.match(line):
            key_idx = i
    return blk_idx, key_idx, insert


def _where(spec):
    return ('yaml', spec['path'][0], spec['path'][1]) if 'path' in spec \
        else ('ini', spec['section'], spec['key'])


def read_value(lines, spec) -> Optional[str]:
    """The text after `=` or `:` for this setting, trimmed; None if absent."""
    kind, block, key = _where(spec)
    _start, idx, _end = (_yaml_find if kind == 'yaml' else _ini_find)(lines, block, key)
    if idx is None:
        return None
    return lines[idx].split(':' if kind == 'yaml' else '=', 1)[1].strip()


def _eol(lines) -> str:
    """The line ending the file uses."""
    return '\r\n' if any(line.endswith('\r\n') for line in lines) else '\n'


def write_value(lines, spec, raw) -> list:
    kind, block, key = _where(spec)
    find = _yaml_find if kind == 'yaml' else _ini_find
    eol = _eol(lines)
    new = f'  {key}: {raw}{eol}' if kind == 'yaml' else f'{key} = {raw}{eol}'
    head, idx, insert = find(lines, block, key)
    lines = list(lines)
    if idx is not None:
        lines[idx] = new
    elif head is not None:
        lines.insert(insert, new)
    else:
        if lines and not lines[-1].endswith('\n'):
            lines[-1] += eol
        if lines and lines[-1].strip() and kind == 'ini':
            lines.append(eol)
        lines += [f'{block}:{eol}' if kind == 'yaml' else f'[{block}]{eol}', new]
    return lines


def _ini_section(lines, section) -> tuple:
    """(index of the [section] line or None, index of the line after it)."""
    start = None
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith('[') and stripped.endswith(']'):
            if start is not None:
                return start, i
            if stripped[1:-1] == section:
                start = i
    return start, len(lines)


def read_values(lines, section, key) -> list:
    """Every value of a key that repeats in one ini section, such as
    `[Cheats] Enable = <name>` (PASS-59-155 §4.5)."""
    start, end = _ini_section(lines, section)
    if start is None:
        return []
    key_re = re.compile(rf'^\s*{re.escape(key)}\s*=')
    return [lines[i].split('=', 1)[1].strip() for i in range(start + 1, end)
            if key_re.match(lines[i])]


def write_values(lines, section, key, values) -> list:
    """write_value's multi-line form: [section] ends up holding exactly one
    `key = value` line per value, where the first old one was; every other
    line stays."""
    start, end = _ini_section(lines, section)
    eol = _eol(lines)
    new = [f'{key} = {v}{eol}' for v in values]
    lines = list(lines)
    if start is None:
        if not new:
            return lines
        if lines and not lines[-1].endswith('\n'):
            lines[-1] += eol
        if lines and lines[-1].strip():
            lines.append(eol)
        return lines + [f'[{section}]{eol}'] + new
    key_re = re.compile(rf'^\s*{re.escape(key)}\s*=')
    old = [i for i in range(start + 1, end) if key_re.match(lines[i])]
    if old:
        at = old[0]
    else:
        at = start + 1
        for i in range(start + 1, end):
            if lines[i].strip():
                at = i + 1
    if at == len(lines) and lines and not lines[-1].endswith('\n'):
        lines[-1] += eol
    kept = [ln for i, ln in enumerate(lines) if i not in old]
    return kept[:at] + new + kept[at:]


def write_lines(path: Path, lines) -> None:
    """Replace a file the emulator owns in one step, so it never reads half.

    A symlink stays one: its target is written. The file keeps its mode, and
    bytes that are not UTF-8 go back as they came (PASS-59-244)."""
    from services.atomic_io import atomic_write_bytes
    target = Path(os.path.realpath(path))
    try:
        mode = target.stat().st_mode & 0o777
    except OSError:
        mode = 0o644
    data = ''.join(lines).encode('utf-8', 'surrogateescape')
    atomic_write_bytes(str(target), data, mode=mode)


# -----------------------------------------------------------------------------
# Which file (§4.6 "Which file")
# -----------------------------------------------------------------------------

def disc_ids(game) -> tuple:
    """(serial, crc), read from the disc and stored the first time."""
    # A blank stored for a PS2 CHD may predate reading DVD ones: read it again.
    stale = (game.get('disc_serial') == '' and game['system_folder'] == 'ps2'
             and str(game['rom_path']).lower().endswith('.chd'))
    if game.get('disc_serial') is not None and not stale:
        return game['disc_serial'], game.get('disc_crc')
    serial, crc = read_disc_ids(game['rom_path'], game['system_folder'])
    # '' means "read, none found". A file that is not there was not read.
    if not serial and not os.path.exists(game['rom_path'] or ''):
        return serial, crc
    with get_db_with_context() as conn:
        # Only for the disc that was read: the path may have changed since.
        conn.execute("UPDATE games SET disc_serial = ?, disc_crc = ? "
                     "WHERE id = ? AND rom_path = ?",
                     (serial, crc, game['id'], game['rom_path']))
        conn.commit()
    return serial, crc


def _unmanaged():
    return _('RetroDB manages per-game settings for DuckStation, PCSX2 and RPCS3 only.')


def _target(binary_name, data_dir: Path, serial, crc) -> dict:
    """{'file': Path or None, 'reason': str or None, 'candidates': [str]}."""
    if not SERIAL_RE.match(serial or ''):
        return {'file': None, 'candidates': [],
                'reason': _("RetroDB could not read this disc's serial, so it cannot "
                             "name the emulator's per-game settings file.")}
    candidates = []
    if binary_name == 'duckstation-qt':
        path = data_dir / 'gamesettings' / f'{serial}.ini'
    elif binary_name == 'pcsx2-qt':
        found = sorted((data_dir / 'gamesettings').glob(f'{serial}_*.ini'))
        candidates = [str(p) for p in found]
        if len(found) > 1:
            return {'file': None, 'candidates': candidates,
                    'reason': _('PCSX2 has two or more settings files for this game; '
                                 'remove the ones you do not use.')}
        if found:
            path = found[0]
        elif CRC_RE.match(crc or ''):
            path = data_dir / 'gamesettings' / f'{serial}_{crc}.ini'
        else:
            return {'file': None, 'candidates': [],
                    'reason': _("RetroDB could not read this disc's boot file, so it "
                                 "cannot name PCSX2's per-game settings file.")}
        candidates = []
    elif binary_name == 'rpcs3':
        path = data_dir / 'custom_configs' / f"config_{serial.replace('-', '')}.yml"
    else:
        return {'file': None, 'candidates': [], 'reason': _unmanaged()}
    try:
        path.resolve().relative_to(data_dir.resolve())
    except ValueError:
        return {'file': None, 'candidates': [], 'reason': _('Settings path outside the data folder.')}
    return {'file': path, 'reason': None, 'candidates': candidates}


def _context(game_id) -> dict:
    """Everything a view or a launch needs: the game, the emulator the
    resolver would pick, its settings table, data dir and file."""
    from services.emulator_adapters import adapter_for, find_data_dir
    from services.launch_resolver import (
        LaunchResolutionError, _resolve_binary, has_achievements, pick_launch_mapping,
    )
    from services.game_query import load_game
    game = load_game(game_id)
    if not game:
        return {'game': None}
    ctx = {'game': game, 'emulator': None, 'table': {}, 'file': None,
           'reason': None, 'candidates': [], 'serial': game.get('disc_serial')}
    try:
        emu, sys_emu = pick_launch_mapping(game['system_id'], game.get('emulator_override_id'),
                                           game['system_name'], has_achievements(game))
    except LaunchResolutionError:
        ctx['reason'] = _('No emulator is set up for this system.')
        return ctx
    ctx['emulator'] = emu
    if emu and emu.get('is_player'):
        ctx['table'] = _player_table(game['system_folder'])
        return ctx
    ctx['table'] = settings_for(emu['binary_name'] if emu else '')
    if not ctx['table']:
        ctx['reason'] = _unmanaged()
        return ctx
    adapter = adapter_for(emu)
    try:
        binary = Path(_resolve_binary(emu, sys_emu))
    except LaunchResolutionError:
        binary = None
    data_dir = find_data_dir(adapter, binary) if adapter and binary else None
    if data_dir is None:
        ctx['reason'] = _('Run %(name)s once so it creates its settings, '
                           'then play again.', name=emu['name'])
        return ctx
    ctx['data_dir'], ctx['binary'] = data_dir, binary
    serial, crc = disc_ids(game)
    ctx['serial'], ctx['crc'] = serial, crc
    ctx.update(_target(emu['binary_name'], data_dir, serial, crc))
    return ctx


def _read_lines(path: Path) -> list:
    if not path.exists():
        return []
    # surrogateescape: a file that is not UTF-8 is read, and written back as it was.
    # newline='': each line keeps its own ending, so a Windows-style file is
    # written back as it was.
    with open(path, encoding='utf-8', errors='surrogateescape', newline='') as f:
        return f.readlines()


def _written(path: Path) -> dict:
    rows = query("SELECT setting, written FROM emulator_written_settings WHERE file_path = ?",
                 (str(path),))
    return {r['setting']: r['written'] for r in rows}


# -----------------------------------------------------------------------------
# Public
# -----------------------------------------------------------------------------

def apply_for_launch(game_id) -> Optional[str]:
    """Write RetroDB's managed keys into the game's per-game file, before the
    emulator starts. Returns the file written, or None. Never raises."""
    try:
        ctx = _context(game_id)
        path = ctx.get('file')
        if not path:
            return None
        emu = ctx['emulator']
        lines = _read_lines(path)
        before = list(lines)
        written = _written(path)
        chosen = _choices(emu['id'], ctx['game']['system_id'], game_id, ctx['table'])
        records = []
        for setting, spec in ctx['table'].items():
            if 'flag' in spec:
                continue
            current = read_value(lines, spec)
            if current is not None and written.get(setting) != current:
                continue                     # the user's own (step 1)
            value, _src = effective(spec, chosen.get(setting))
            raw = spec['values'][value]
            if current != raw:
                lines = write_value(lines, spec, raw)
            records.append((setting, raw))
        # The record first, the file inside the same transaction: keys in the
        # file with no record would read as the user's own from then on.
        with get_db_with_context() as conn:
            conn.executemany("""
                INSERT INTO emulator_written_settings (emulator_id, file_path, setting, written)
                VALUES (?, ?, ?, ?)
                ON CONFLICT (file_path, setting) DO UPDATE SET written = excluded.written,
                                                               emulator_id = excluded.emulator_id
            """, [(emu['id'], str(path), s, raw) for s, raw in records])
            existed = path.exists()
            if lines != before:
                write_lines(path, lines)
            try:
                conn.commit()
            except Exception:
                if lines != before:
                    if existed:
                        write_lines(path, before)
                    else:
                        path.unlink()
                raise
        return str(path)
    except Exception as e:  # noqa: BLE001 — a settings problem never stops a launch (§6)
        logger.warning(f"standalone settings: not written for game {game_id}: {e}")
        return None


def _player_view(game, emu, table, game_id) -> list:
    """The player's settings rows: game choice, else system choice, else the
    table default; a key set in the player's menu shows as `emulator`."""
    from services import player, player_cores
    folder, sid = game['system_folder'], game['system_id']
    chosen = _choices(emu['id'], sid, game_id, table)
    user = player._record(game_id)['user']['cfg'] if game_id else {}
    rows = []
    for setting, spec in table.items():
        value, source = effective(spec, chosen.get(setting))
        if setting != 'core':
            mine = player_cores.value_of(setting, user)
            if mine:
                value, source = mine, 'emulator'
        rows.append({'setting': setting, 'value': value, 'source': source,
                     'values': choice_keys(spec), 'per_game': True})
    return rows


def game_view(game_id) -> Optional[dict]:
    """GET /api/games/<id>/emulator-settings; None when the game is missing."""
    ctx = _context(game_id)
    if not ctx.get('game'):
        return None
    emu = ctx['emulator']
    if emu and emu.get('is_player'):
        from services import player
        return {
            'supported': bool(ctx['table']),
            'reason': None if ctx['table'] else str(_('The player has no core for this system.')),
            'candidates': [], 'serial': None,
            'emulator': {'id': emu['id'], 'name': emu['name']},
            'file': str(player._game_file(game_id, 'cfg')),
            'customised': player.is_customised(game_id),
            'settings': _player_view(ctx['game'], emu, ctx['table'], game_id),
        }
    settings = []
    if emu and ctx['table']:
        chosen = _choices(emu['id'], ctx['game']['system_id'], game_id, ctx['table'])
        path = ctx.get('file')
        lines = _read_lines(path) if path else []
        written = _written(path) if path else {}
        for setting, spec in ctx['table'].items():
            value, source = effective(spec, chosen.get(setting))
            current = read_value(lines, spec) if 'flag' not in spec else None
            if current is not None and written.get(setting) != current:
                raw_to_key = {raw: k for k, raw in spec['values'].items()}
                value, source = raw_to_key.get(current, current), 'emulator'
            settings.append({'setting': setting, 'value': value, 'source': source,
                             'values': choice_keys(spec), 'per_game': 'flag' not in spec})
    return {
        'supported': bool(ctx.get('file')),
        'reason': None if ctx.get('file') or not ctx.get('reason') else str(ctx['reason']),
        'candidates': ctx.get('candidates', []),
        'emulator': {'id': emu['id'], 'name': emu['name']} if emu else None,
        'serial': ctx.get('serial') or None,
        'file': str(ctx['file']) if ctx.get('file') else None,
        'settings': settings,
    }


def system_view(system_id, emulator_id) -> Optional[dict]:
    """GET /api/systems/<sid>/emulator-settings/<eid>."""
    emu = query("SELECT * FROM emulators WHERE id = ?", (emulator_id,), one=True)
    if not emu:
        return None
    table = table_for(emulator_id, 'system', system_id)
    if emu.get('is_player'):
        game = {'system_id': system_id, 'system_folder': _scope_folder('system', system_id)}
        return {'supported': bool(table), 'emulator': {'id': emu['id'], 'name': emu['name']},
                'settings': [{k: r[k] for k in ('setting', 'value', 'source', 'values')}
                             for r in _player_view(game, emu, table, None)]}
    chosen = _choices(emulator_id, system_id, None, table)
    return {
        'supported': bool(table),
        'emulator': {'id': emu['id'], 'name': emu['name']},
        'settings': [dict(zip(('value', 'source'), effective(spec, chosen.get(setting))),
                          setting=setting, values=choice_keys(spec))
                     for setting, spec in table.items()],
    }
