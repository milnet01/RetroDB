# =============================================================================
# RETRODB - Update helper (PASS-59-169)
# =============================================================================
# Run by the OLD RetroDB, from the NEW version's unpacked tree, once the old
# one has been told to stop:
#
#   source:     python <staging>/updater_apply.py <plan.json>
#   standalone: <staging>/retrodb[.exe] --apply-update <plan.json>
#               (app.py hands the flag here before importing anything else)
#
# Waits for the old process to exit, swaps the program files, installs
# changed dependencies (source), starts RetroDB and waits for /health to
# report the new version. Anything that fails puts every file and the
# database back and starts the old version. Standard library only: the
# standalone runs this inside its own bundle, before Flask is imported.
# Contract: docs/specs/PASS-59-169-self-updater.md §5.
# =============================================================================

import errno
import json
import os
import shutil
import stat
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone

# A contract between releases: the installed release writes plan_version into
# the plan (services/updater.py build_plan) and the new release's helper reads
# it. A higher number here makes the helper refuse the plan from every older
# install, so it must go on accepting the numbers they write.
PLAN_VERSION = 1
EXIT_WAIT = 120
HEALTH_WAIT = 180

# Never written from the archive, whatever it holds (spec §5.2). config.py
# is rebuilt from the new config.example.py, keeping the user's keys
# (swap_source).
PROTECTED = frozenset({
    'config.py',
    'data/settings.json', 'data/scraper_settings.json',
    'data/rom_tools_config.json', 'data/psn_tokens.json',
    'data/xbox_tokens.json', 'data/.secret_key', 'docs/psn-npsso.env',
    'data/update_status.json', 'data/update_check.json',
})
PROTECTED_DIRS = ('database/', 'logs/', '.update/')

MANIFEST = os.path.join('.update', 'manifest.json')

# The user's own files that older standalone versions saved inside the bundle,
# which an update replaces whole. Each is a file or a folder, at the same
# relative path in the bundle and beside the program, where it belongs.
BUNDLE_NAME = '_internal'
MISPLACED = (os.path.join('static', 'videos'), os.path.join('data', 'rom_tools_config.json'))
# Written once a start has looked in the rollback folders, so a file the user
# deletes later does not come back from one.
RECOVERED = os.path.join('.update', 'misplaced-recovered')


def is_protected(rel):
    """True for a path (relative, '/'-separated) an update must not write."""
    rel = rel.replace(os.sep, '/')
    return rel in PROTECTED or rel.startswith(PROTECTED_DIRS)


class UpdateFailed(Exception):
    pass


class Log:
    def __init__(self, path):
        self.path = path

    def __call__(self, msg):
        line = f"{datetime.now(timezone.utc).isoformat(timespec='seconds')} updater: {msg}\n"
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path, 'a', encoding='utf-8') as f:
                f.write(line)
        except OSError:
            pass


# -----------------------------------------------------------------------------
# Processes
# -----------------------------------------------------------------------------

def pid_alive(pid):
    if sys.platform == 'win32':
        import ctypes
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(0x1000, False, int(pid))  # QUERY_LIMITED_INFORMATION
        if not handle:
            return False
        try:
            code = ctypes.c_ulong()
            kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
            return code.value == 259  # STILL_ACTIVE
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(int(pid), 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def wait_for_exit(pid, timeout=None):
    deadline = time.monotonic() + (EXIT_WAIT if timeout is None else timeout)
    while time.monotonic() < deadline:
        if not pid_alive(pid):
            return True
        time.sleep(0.5)
    return False


def spawn_detached(argv, cwd, log_path, env=None):
    """Start `argv` so it outlives this helper; output goes to `log_path`."""
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    out = open(log_path, 'ab')
    kwargs = {'cwd': cwd, 'stdin': subprocess.DEVNULL, 'stdout': out,
              'stderr': subprocess.STDOUT, 'env': env, 'close_fds': True}
    if sys.platform == 'win32':
        flags = 0x00000008 | 0x00000200  # DETACHED_PROCESS | NEW_PROCESS_GROUP
        try:
            return subprocess.Popen(argv, creationflags=flags | 0x01000000, **kwargs)  # + BREAKAWAY_FROM_JOB
        except OSError:
            return subprocess.Popen(argv, creationflags=flags, **kwargs)
    return subprocess.Popen(argv, start_new_session=True, **kwargs)


def probe_host(bind):
    """The address to reach a server bound to `bind` (RETRODB_HOST): loopback
    for a wildcard or localhost, otherwise the bound address itself."""
    bind = (bind or '').strip().strip('[]')
    if bind in ('', '0.0.0.0', 'localhost'):
        return '127.0.0.1'
    if bind == '::':
        return '::1'
    return bind


# Never through a proxy: http_proxy in the environment would send the probe
# of a local server elsewhere.
_NO_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def healthy_version(port, host=None):
    host = probe_host(host)
    if ':' in host:
        host = f'[{host}]'
    try:
        with _NO_PROXY.open(f'http://{host}:{port}/health', timeout=3) as r:
            if r.status != 200:
                return None
            return json.loads(r.read().decode('utf-8')).get('version')
    except Exception:
        return None


def wait_healthy(port, version, proc, timeout=None, host=None):
    deadline = time.monotonic() + (HEALTH_WAIT if timeout is None else timeout)
    while time.monotonic() < deadline:
        if healthy_version(port, host) == version:
            return True
        if proc is not None and proc.poll() is not None:
            return False  # exited before it came up
        time.sleep(1)
    return False


def stop(proc):
    if proc is None or proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(15)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(15)


# -----------------------------------------------------------------------------
# File swap with an undo record
# -----------------------------------------------------------------------------

class Swap:
    """Replace files under `install_dir`, keeping what it needs to undo."""

    def __init__(self, install_dir, rollback_dir, log):
        self.install_dir = install_dir
        self.rollback_dir = rollback_dir
        self.log = log
        self.moved = []   # rel paths whose old version sits in rollback_dir
        self.added = []   # rel paths that did not exist before

    def _set_aside(self, rel):
        src = os.path.join(self.install_dir, rel)
        if not os.path.lexists(src):
            return False
        dst = os.path.join(self.rollback_dir, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        os.replace(src, dst)
        self.moved.append(rel)
        return True

    def put(self, rel, new_path):
        """Install `new_path` (file or directory) at `rel`."""
        existed = self._set_aside(rel)
        dst = os.path.join(self.install_dir, rel)
        if not existed:
            # Recorded before the copy, so undo() also removes a copy that
            # died halfway (disk full).
            self.added.append(rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        # shutil.copy, not copy2: a copied file must look newer than any
        # compiled .pyc beside it. Python checks a .pyc by the source's size
        # and whole-second mtime, so carrying over the staged mtime let
        # config.py ("3.33.0" -> "3.33.1", same size) load its stale .pyc.
        if os.path.isdir(new_path):
            shutil.copytree(new_path, dst, symlinks=False, copy_function=shutil.copy)
        else:
            shutil.copy(new_path, dst)

    def remove(self, rel):
        self._set_aside(rel)

    def undo(self):
        for rel in reversed(self.added):
            path = os.path.join(self.install_dir, rel)
            try:
                if os.path.isdir(path) and not os.path.islink(path):
                    shutil.rmtree(path)
                elif os.path.lexists(path):
                    os.remove(path)
            except OSError as e:
                self.log(f'undo: could not remove {rel}: {e}')
        for rel in reversed(self.moved):
            dst = os.path.join(self.install_dir, rel)
            try:
                if os.path.isdir(dst) and not os.path.islink(dst):
                    shutil.rmtree(dst)
                elif os.path.lexists(dst):
                    os.remove(dst)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                os.replace(os.path.join(self.rollback_dir, rel), dst)
            except OSError as e:
                self.log(f'undo: could not restore {rel}: {e}')


def purge_bytecode(root):
    """Remove every __pycache__ under `root` (source installs), so neither
    the new files nor files a rollback put back can run stale bytecode."""
    for dirpath, dirnames, _files in os.walk(root):
        if '__pycache__' in dirnames:
            shutil.rmtree(os.path.join(dirpath, '__pycache__'), ignore_errors=True)
            dirnames.remove('__pycache__')
        dirnames[:] = [d for d in dirnames if d not in ('.update', 'database', 'logs', 'static')]


def tree_files(root):
    """Relative '/'-separated paths of every file under `root`."""
    out = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d != '__pycache__']
        for name in filenames:
            rel = os.path.relpath(os.path.join(dirpath, name), root)
            out.append(rel.replace(os.sep, '/'))
    return sorted(out)


def read_manifest(install_dir):
    try:
        with open(os.path.join(install_dir, MANIFEST), encoding='utf-8') as f:
            files = json.load(f).get('files', [])
        return [p for p in files if isinstance(p, str)]
    except (OSError, ValueError, AttributeError):
        return []


def write_manifest(install_dir, files, version):
    path = os.path.join(install_dir, MANIFEST)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump({'version': version, 'files': files}, f)
    os.replace(tmp, path)


# config.py values a user may have set by hand (config.example.py's
# "user" block). A new config.py keeps each one the old file set as a
# literal, so an update never drops a key kept there.
USER_CONFIG_KEYS = frozenset({
    'ROM_PATH', 'ESDE_GAMELISTS_PATH', 'ESDE_DOWNLOADED_MEDIA_PATH',
    'THEGAMESDB_API_KEY', 'THEGAMESDB_PUBLIC_API_KEY',
    'IGDB_CLIENT_ID', 'IGDB_CLIENT_SECRET', 'RAWG_API_KEY',
    'RETROACHIEVEMENTS_USERNAME', 'RETROACHIEVEMENTS_API_KEY',
    'AI_METADATA_PROVIDER', 'AI_GEMINI_API_KEY', 'AI_OPENAI_API_KEY',
    'AI_CLAUDE_API_KEY',
    'SCRAPER_ESDE_ENABLED', 'SCRAPER_TGDB_ENABLED', 'SCRAPER_IGDB_ENABLED',
    'SCRAPER_RAWG_ENABLED',
})


def _user_config_values(path):
    """The USER_CONFIG_KEYS the config.py at path sets to a literal."""
    import ast
    try:
        with open(path, encoding='utf-8') as f:
            tree = ast.parse(f.read())
    except (OSError, SyntaxError, ValueError):
        return {}
    out = {}
    for node in tree.body:
        if (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id in USER_CONFIG_KEYS
                and isinstance(node.value, ast.Constant)
                and isinstance(node.value.value, (str, bool))):
            out[node.targets[0].id] = node.value.value
    return out


def merged_config(example, old_config, out_path):
    """Write the new config.py to out_path: example with the user's values
    from old_config and the old file's permissions."""
    import re
    with open(example, encoding='utf-8') as f:
        text = f.read()
    for key, value in _user_config_values(old_config).items():
        text = re.sub(rf'^({key}[ \t]*=[ \t]*)(?:"[^"\n]*"|\'[^\'\n]*\'|True|False)',
                      lambda m, v=value: m.group(1) + repr(v), text, count=1, flags=re.M)
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write(text)
    try:
        os.chmod(out_path, stat.S_IMODE(os.stat(old_config).st_mode))
    except OSError:
        os.chmod(out_path, 0o600)


def swap_source(plan, swap):
    staging = plan['staging_dir']
    new_files = [p for p in tree_files(staging) if not is_protected(p)]
    new_set = set(new_files)
    for rel in new_files:
        swap.put(rel, os.path.join(staging, rel))
    # config.py is rebuilt from the new config.example.py, so APP_VERSION and
    # new constants follow the release, keeping the user's own keys and the
    # old file's permissions; the old one stays in rollback_dir.
    example = os.path.join(staging, 'config.example.py')
    if os.path.isfile(example):
        merged = os.path.join(plan['staging_root'], '.config.py.new')
        merged_config(example, os.path.join(plan['install_dir'], 'config.py'), merged)
        swap.put('config.py', merged)
    # Files the previous update installed that this version dropped.
    for rel in read_manifest(plan['install_dir']):
        if rel not in new_set and not is_protected(rel) and '..' not in rel.split('/'):
            swap.remove(rel)
    return new_files


def swap_standalone(plan, swap):
    staging = plan['staging_dir']
    # data/ and static/ are skipped whole, more than PROTECTED names: beside a
    # standalone program they hold the user's writable data, and the shipped
    # copies are inside _internal/.
    for name in sorted(os.listdir(staging)):
        if is_protected(name) or name in ('database', 'logs', 'data', 'static'):
            continue
        swap.put(name, os.path.join(staging, name))


# -----------------------------------------------------------------------------
# The user's files an older standalone kept inside the bundle (PASS-59-834)
# -----------------------------------------------------------------------------

def _misplaced_files(bundle):
    """Relative paths of every MISPLACED file in `bundle`."""
    for rel in MISPLACED:
        path = os.path.join(bundle, rel)
        if os.path.isdir(path):
            for name in tree_files(path):
                yield os.path.join(rel, *name.split('/'))
        elif os.path.isfile(path):
            yield rel


def _place(src, dst, move):
    """Put `src` at `dst`, which does not exist. Without `move` both keep
    it, sharing the disk space, unless the drive has no hard links."""
    if os.path.islink(src):
        # Pointed at its target: a relative link would break in a new folder.
        os.symlink(os.path.realpath(src), dst, target_is_directory=os.path.isdir(src))
        if move:
            os.remove(src)
        return
    if not move:
        try:
            os.link(src, dst)
            return
        except OSError:
            pass
    try:
        os.rename(src, dst)
        return
    except OSError:
        pass    # another drive
    tmp = dst + '.partial'
    try:
        shutil.copy2(src, tmp)
        os.replace(tmp, dst)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    if move:
        os.remove(src)


def carry_out(bundle, base_dir, log, carried, move=False):
    """Put every MISPLACED file of `bundle` at its place under `base_dir`,
    never over a file already there. Adds each (source, destination) to
    `carried`; returns False when one could not be placed, which is logged."""
    before = len(carried)
    ok = True

    def carry(rel):
        src, dst = os.path.join(bundle, rel), os.path.join(base_dir, rel)
        if os.path.lexists(dst):
            return True
        try:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            _place(src, dst, move)
        except OSError as e:
            log(f'could not keep {rel}: {e}')
            return False
        carried.append((src, dst))
        return True

    for rel in MISPLACED:
        # A folder that is itself a link, to another drive say, stays one.
        if os.path.islink(os.path.join(bundle, rel)):
            try:
                os.rmdir(os.path.join(base_dir, rel))
            except OSError:
                pass    # absent, or holds files: then file by file, below
            carry(rel)
    for rel in list(_misplaced_files(bundle)):
        ok = carry(rel) and ok
    if len(carried) > before:
        log(f'kept {len(carried) - before} of your files from {bundle}')
    return ok


def put_back(carried, log):
    """Undo carry_out, once the old bundle is back in place."""
    for src, dst in reversed(carried):
        try:
            if os.path.lexists(src):
                os.remove(dst)
            else:
                os.makedirs(os.path.dirname(src), exist_ok=True)
                os.replace(dst, src)
        except OSError as e:
            log(f'undo: could not put back {src}: {e}')


def rollback_bundles(update_dir):
    """The bundles set aside by past updates, newest first."""
    try:
        folders = [os.path.join(update_dir, name) for name in os.listdir(update_dir)
                   if name.startswith('rollback-')]
        folders.sort(key=os.path.getmtime, reverse=True)
    except OSError:
        return []
    return [os.path.join(folder, BUNDLE_NAME) for folder in folders]


def recover_misplaced(base_dir, bundle_dir, log):
    """At the start of a standalone: move out what a version unpacked over an
    older one finds in its own bundle, and once, what past updates set aside."""
    ok = carry_out(bundle_dir, base_dir, log, [], move=True)
    done = os.path.join(base_dir, RECOVERED)
    bundles = rollback_bundles(os.path.dirname(done))
    if not bundles or os.path.exists(done):
        return
    for bundle in bundles:
        # Linked, not moved: an update still being checked may roll back.
        ok = carry_out(bundle, base_dir, log, []) and ok
    if ok:
        try:
            open(done, 'w').close()
        except OSError as e:
            log(f'could not write {done}: {e}')


def file_digest(path):
    import hashlib
    try:
        with open(path, 'rb') as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return None


def _load_installer_core(tree):
    """`tree`'s own installer_core.py, loaded by path: a plain import would
    reuse whichever copy was imported first."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        '_installer_core_' + str(abs(hash(tree))), os.path.join(tree, 'installer_core.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def lock_changed(plan):
    """Source installs, after the swap: True when the new lockfile differs
    from the one it replaced."""
    new_lock = os.path.join(plan['install_dir'], 'requirements.lock')
    old_lock = os.path.join(plan['rollback_dir'], 'requirements.lock')
    return file_digest(new_lock) != file_digest(old_lock)


def install_dependencies(plan, log):
    """Run the hash-locked pip install of the tree now in install_dir: the
    new one after the swap, the old one again after a rollback.
    Raises UpdateFailed."""
    install_dir = plan['install_dir']
    installer_core = _load_installer_core(install_dir)
    args, source = installer_core.select_pip_args(install_dir)
    if args is None:
        return
    log(f'installing dependencies from {source}')
    # An install already in a system Python keeps updating there. The tree
    # loaded may be an older release's (a rollback), whose pip_install has
    # no system_ok and always allowed it.
    import inspect
    extra = ({'system_ok': True}
             if 'system_ok' in inspect.signature(installer_core.pip_install).parameters
             else {})
    result = installer_core.pip_install(args, install_dir, quiet=True, **extra)
    if result.returncode != 0:
        tail = (result.stderr or '').strip().splitlines()[-3:]
        raise UpdateFailed('dependency install failed: ' + ' | '.join(tail))


def backup_database(plan, log):
    """Copy the database once the old RetroDB has stopped, so the copy holds
    everything it saved while its jobs drained (PASS-59-174). Written
    owner-only and renamed into place only once complete.

    A second copy of services.database.backup_database(): this file stays
    standard-library only (.claude/rules/updater.md), so it cannot import it.
    A hardening change to either goes in both."""
    import sqlite3
    import tempfile
    backup, db = plan.get('db_backup'), plan.get('db_path')
    if not backup or not db:
        return
    if not os.path.exists(db):
        raise UpdateFailed(f'the database {db} was not found, so it could not be copied')
    folder = os.path.dirname(backup) or '.'
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.' + os.path.basename(backup) + '.',
                               suffix='.partial', dir=folder)
    os.close(fd)
    try:
        src = sqlite3.connect(db)
        try:
            dst = sqlite3.connect(tmp)
            try:
                with dst:
                    src.backup(dst)
                ok = dst.execute('PRAGMA integrity_check').fetchone()
            finally:
                dst.close()
        finally:
            src.close()
        if not ok or ok[0] != 'ok':
            raise UpdateFailed('the database copy failed its integrity check')
        os.replace(tmp, backup)
        _fsync_dir(folder)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    log(f'database copied to {os.path.basename(backup)}')


def restore_database(plan, log):
    backup, db = plan.get('db_backup'), plan.get('db_path')
    if not backup or not db or not os.path.exists(backup):
        return
    # Copied beside the database, then renamed over it, so a crash mid-copy
    # never leaves a half-written roms.db.
    tmp = db + '.restore-partial'
    aside = []
    try:
        shutil.copy2(backup, tmp)
        _fsync_file(tmp)
        # The -wal holds the live database's latest writes, and would be
        # replayed into the restored one: aside only while the rename can
        # still fail, then gone.
        for suffix in ('-wal', '-shm'):
            try:
                os.replace(db + suffix, db + suffix + '.aside')
                aside.append(suffix)
            except FileNotFoundError:
                pass
        os.replace(tmp, db)
    except BaseException:
        for suffix in aside:
            os.replace(db + suffix + '.aside', db + suffix)
        if os.path.exists(tmp):
            os.remove(tmp)
        raise
    for suffix in aside:
        try:
            os.remove(db + suffix + '.aside')
        except OSError as e:
            log(f'could not delete {db}{suffix}.aside: {e}')
    _fsync_dir(os.path.dirname(db) or '.')
    log(f'database restored from {os.path.basename(backup)}')


def _fsync_file(path):
    """Write a file through to the disk; raises when the disk fails, and
    lets through a drive that has no fsync."""
    fd = os.open(path, os.O_RDWR)
    try:
        os.fsync(fd)
    except OSError as e:
        if e.errno not in (errno.EINVAL, errno.ENOTSUP, errno.EOPNOTSUPP):
            raise
    finally:
        os.close(fd)


def _fsync_dir(folder):
    """Make a rename in folder survive a power cut (POSIX only)."""
    if sys.platform == 'win32':
        return
    try:
        fd = os.open(folder, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


def write_status(plan, result, **extra):
    data = {'result': result, 'from_version': plan.get('from_version'),
            'to_version': plan.get('to_version'),
            'finished_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
            'helper_pid': os.getpid(), **extra}
    path = plan['status_path']
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f)
    os.replace(tmp, path)


def bind_host(plan):
    """The address RetroDB binds: the plan's, or (a plan written by a
    version before plans carried it) RETRODB_HOST, which the restarted
    server inherits from this helper's environment."""
    return plan.get('host') or os.environ.get('RETRODB_HOST')


def start_app(plan):
    env = dict(os.environ)
    env['RETRODB_OPEN_BROWSER'] = '0'
    env.pop('WERKZEUG_RUN_MAIN', None)
    return spawn_detached(plan['restart_argv'], plan['restart_cwd'], plan['log_path'], env)


def prune_rollbacks(plan):
    """Keep only this update's rollback folder (spec §5.2 step 6), and any
    that holds a user's file which could not be carried out of it."""
    keep = os.path.abspath(plan['rollback_dir'])
    parent = os.path.dirname(keep)
    try:
        names = os.listdir(parent)
    except OSError:
        return
    for name in names:
        path = os.path.join(parent, name)
        if (name.startswith('rollback-') and os.path.abspath(path) != keep
                and os.path.isdir(path) and not os.path.islink(path)
                and all(os.path.lexists(os.path.join(plan['install_dir'], rel))
                        for rel in _misplaced_files(os.path.join(path, BUNDLE_NAME)))):
            shutil.rmtree(path, ignore_errors=True)


def cleanup_after_success(plan):
    shutil.rmtree(plan['download_dir'], ignore_errors=True)
    prune_rollbacks(plan)
    if sys.platform != 'win32':
        # Windows cannot delete the tree this helper runs from; the app
        # removes it once this process is gone (spec §5.2, last paragraph).
        shutil.rmtree(plan['staging_root'], ignore_errors=True)


# -----------------------------------------------------------------------------
# Entry point
# -----------------------------------------------------------------------------

def _restart_old(plan, log):
    """Start the version that was running; best effort. The old app has
    exited by the time the helper gives up, so every early exit calls this
    (PASS-59-244)."""
    try:
        old = start_app(plan)
        ok = wait_healthy(plan['port'], plan.get('from_version'), old, host=bind_host(plan))
        log('old version is running again' if ok else 'old version did not answer /health')
    except (OSError, KeyError, TypeError) as start_err:
        log(f'could not restart the old version: {start_err}')


# What apply() reads before it can roll back; a plan missing one is refused
# like an unknown plan version.
REQUIRED_KEYS = ('pid', 'kind', 'install_dir', 'rollback_dir', 'staging_dir',
                 'staging_root', 'download_dir', 'status_path', 'port',
                 'to_version', 'restart_argv', 'restart_cwd')
UPDATE_LOG_MAX = 5 * 1024 * 1024


def _default_log_path():
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), 'logs', 'update.log')


def rotate_log(path):
    """Start a fresh update.log once it passes UPDATE_LOG_MAX, keeping one
    old copy. The restarted server writes its output there for its whole
    life, so the file would otherwise only grow."""
    try:
        if os.path.getsize(path) > UPDATE_LOG_MAX:
            os.replace(path, path + '.1')
    except OSError:
        pass


def apply(plan):
    log = Log(plan.get('log_path') or _default_log_path())
    if plan.get('plan_version') != PLAN_VERSION:
        log(f"unknown plan version {plan.get('plan_version')}")
        if plan.get('pid') is None or wait_for_exit(plan['pid']):
            _restart_old(plan, log)
        return 2
    missing = [k for k in REQUIRED_KEYS if k not in plan]
    if missing:
        reason = f"the update plan lacks {', '.join(missing)}"
        log(reason)
        try:
            write_status(plan, 'failed', reason=reason)
        except (OSError, KeyError):
            pass
        if plan.get('pid') is None or wait_for_exit(plan['pid']):
            _restart_old(plan, log)
        return 1
    # An older release's plan can hold RETRODB_DB_PATH as typed, relative to
    # the folder RetroDB runs in; this helper runs in another.
    for key in ('db_path', 'db_backup'):
        if plan.get(key):
            plan[key] = os.path.join(plan['restart_cwd'], plan[key])
    log(f"updating {plan.get('from_version')} -> {plan.get('to_version')} ({plan.get('kind')})")

    if not wait_for_exit(plan['pid']):
        log('the running RetroDB did not stop; nothing changed')
        write_status(plan, 'failed', reason='RetroDB did not stop')
        return 1
    # The old server, which held update.log open, has exited.
    rotate_log(log.path)

    carried = []
    try:
        backup_database(plan, log)
        if plan['kind'] == 'standalone':
            # Before the swap takes the old bundle away, and before anything
            # deletes a rollback folder: an older helper left files there.
            for bundle in [os.path.join(plan['install_dir'], BUNDLE_NAME),
                           *rollback_bundles(os.path.dirname(plan['rollback_dir']))]:
                carry_out(bundle, plan['install_dir'], log, carried)
        shutil.rmtree(plan['rollback_dir'], ignore_errors=True)
        os.makedirs(plan['rollback_dir'], exist_ok=True)
        swap = Swap(plan['install_dir'], plan['rollback_dir'], log)
    except Exception as e:
        # Nothing swapped yet: say why and bring the old version back.
        reason = f'could not prepare the update: {e!r}'
        log(reason)
        put_back(carried, log)
        try:
            write_status(plan, 'failed', reason=reason)
        except (OSError, KeyError):
            pass
        _restart_old(plan, log)
        return 1
    proc = None
    new_files = None
    packages_changed = False
    try:
        if plan['kind'] == 'standalone':
            swap_standalone(plan, swap)
        else:
            new_files = swap_source(plan, swap)
            purge_bytecode(plan['install_dir'])
            if lock_changed(plan):
                packages_changed = True   # before pip: a half-done install counts
                install_dependencies(plan, log)
        log('files swapped; starting the new version')
        proc = start_app(plan)
        if not wait_healthy(plan['port'], plan['to_version'], proc, host=bind_host(plan)):
            raise UpdateFailed('the new version did not start')
    except Exception as e:
        reason = str(e) or type(e).__name__
        log(f'rolling back: {reason}')
        stop(proc)
        swap.undo()
        put_back(carried, log)
        if plan['kind'] != 'standalone':
            purge_bytecode(plan['install_dir'])
        if packages_changed:
            # The old lockfile is back in place: reinstall what it pins.
            try:
                install_dependencies(plan, log)
            except Exception as pip_err:
                log(f'could not put the old packages back: {pip_err}')
        if proc is not None:
            # Only a started new version can have changed the database.
            try:
                restore_database(plan, log)
            except OSError as db_err:
                log(f'database restore failed: {db_err}')
        _restart_old(plan, log)
        write_status(plan, 'rolled_back', reason=reason)
        return 1

    if new_files is not None:
        # Only now: a rolled-back update must leave the old list in place.
        # The new version is already running: a failed write is logged, never
        # raised past the success below.
        try:
            write_manifest(plan['install_dir'], new_files, plan['to_version'])
        except OSError as e:
            log(f'could not write the update manifest: {e}')
    log('update finished')
    write_status(plan, 'updated')
    cleanup_after_success(plan)
    return 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == '--apply-update':
        argv = argv[1:]
    if len(argv) != 1:
        print('usage: updater_apply.py <plan.json>', file=sys.stderr)
        return 2
    with open(argv[0], encoding='utf-8') as f:
        plan = json.load(f)
    return apply(plan)


if __name__ == '__main__':
    sys.exit(main())
