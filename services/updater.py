# =============================================================================
# RETRODB - Self-updater (PASS-59-169)
# =============================================================================
# Checks GitHub Releases for a newer RetroDB, downloads and verifies the
# release for this install, and hands over to the new version's helper
# (updater_apply.py), which swaps the files, restarts and rolls back on
# failure. Admin-only; installing always takes a click.
#
#   status()          what the Settings card and dashboard banner show
#   check(force)      query GitHub (cached for CHECK_INTERVAL)
#   job.start()       download + verify (checksum, then signature) + unpack
#   install()         back up the DB, write the plan, start the helper
#
# Contract: docs/specs/PASS-59-169-self-updater.md.
# =============================================================================

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import stat
import sys
import threading
import time
import zipfile
from datetime import datetime
from typing import Optional

import requests

import config
from services.database import backups_dir

logger = logging.getLogger(__name__)

RELEASES_REPO = 'milnet01/RetroDB'
RELEASES_URL = f'https://api.github.com/repos/{RELEASES_REPO}/releases?per_page=30'
# 4.0.x is the last web line; 4.1.0 and up is the desktop and Android app
# (its pieces ship as 4.x.0, then 5.0.0), which this app links to and never
# installs (PASS-59-271).
WEB_LAST_LINE = (4, 0)
DOWNLOAD_PREFIX = f'https://github.com/{RELEASES_REPO}/releases/download/'
MAX_RELEASE_PAGES = 10
CHECK_INTERVAL = 24 * 3600
CHECK_RETRY = 3600          # after a failed check: try again sooner
MAX_DOWNLOAD = 3 * 1024 ** 3
MAX_UNPACKED = 8 * 1024 ** 3
MAX_CHECKSUM_FILE = 64 * 1024
MAX_BUNDLE_FILE = 256 * 1024
# A release's files are signed by release.yml running on that release's tag
# (keyless cosign: GitHub's OIDC token names the workflow and the ref).
SIGNER_ISSUER = 'https://token.actions.githubusercontent.com'
_CHUNK = 1024 * 1024


class UpdateError(Exception):
    pass


# -----------------------------------------------------------------------------
# Paths
# -----------------------------------------------------------------------------

def _base():
    return config.BASE_DIR


def update_dir():
    return os.path.join(_base(), '.update')


def _paths():
    root = update_dir()
    return {
        'root': root,
        'download': os.path.join(root, 'download'),
        'staging': os.path.join(root, 'staging'),
        'plan': os.path.join(root, 'plan.json'),
        'check': os.path.join(_base(), 'data', 'update_check.json'),
        'status': os.path.join(_base(), 'data', 'update_status.json'),
        'log': os.path.join(_base(), 'logs', 'update.log'),
    }


# -----------------------------------------------------------------------------
# Versions, install kind, asset choice
# -----------------------------------------------------------------------------

def parse_version(text) -> Optional[tuple]:
    """'v3.33.0' / '3.33.0' -> (3, 33, 0); None when it is not X.Y.Z."""
    m = re.fullmatch(r'v?(\d+)\.(\d+)\.(\d+)', str(text or '').strip())
    return tuple(int(p) for p in m.groups()) if m else None


def is_newer(latest, current) -> bool:
    a, b = parse_version(latest), parse_version(current)
    return a is not None and b is not None and a > b


def host_platform() -> Optional[str]:
    if sys.platform.startswith('linux'):
        return 'Linux'
    if sys.platform == 'darwin':
        return 'macOS'
    if sys.platform == 'win32':
        return 'Windows'
    return None


_CGROUP_FILE = '/proc/self/cgroup'


def _is_systemd_service() -> bool:
    """Whether a systemd service runs this server. Its stop kills every process
    in the service, the update helper among them, and its restart would race
    the swap. A desktop's own app-*.service and user@ units are not services
    in that sense."""
    if not os.environ.get('INVOCATION_ID'):
        return False
    try:
        with open(_CGROUP_FILE, encoding='utf-8') as f:
            lines = f.read().splitlines()
    except OSError:
        return False
    for line in lines:
        hierarchy, _sep, rest = line.partition(':')
        controllers, _sep, path = rest.partition(':')
        if hierarchy == '0' or controllers == 'name=systemd':
            unit = path.rsplit('/', 1)[-1]
            if unit.endswith('.service') and not unit.startswith(('app-', 'user@')):
                return True
    return False


def install_kind() -> tuple:
    """(kind, reason): kind is 'source' / 'standalone', or None with the
    reason one-click install is not offered here."""
    if os.environ.get('LWSM_MANAGED') == '1' or _is_systemd_service():
        return None, 'managed'
    if getattr(sys, 'frozen', False):
        return 'standalone', None
    if os.path.exists(os.path.join(_base(), '.git')):
        return None, 'git'
    return 'source', None


# build_dist.py writes this file beside the CPU-only standalone executable.
CPU_MARKER = 'CPU-BUILD'


def is_cpu_build() -> bool:
    return os.path.exists(os.path.join(os.path.dirname(sys.executable), CPU_MARKER))


def asset_names(version, kind, platform) -> list:
    """Release asset names for this install, most preferred first: a
    standalone build keeps its own kind (full or CPU-only), falling back to
    the other when only that one is published."""
    if kind == 'source':
        return [f'RetroDB-v{version}-{platform}.zip']
    names = [f'RetroDB-v{version}-{platform}-Standalone.zip',
             f'RetroDB-v{version}-{platform}-CPU-Standalone.zip']
    return names[::-1] if is_cpu_build() else names


def pick_asset(release, kind, platform) -> Optional[dict]:
    """{'name', 'url', 'size', 'checksum_url', 'bundle_url'} for this
    install, or None. A download without its checksum file or its signature
    bundle is never offered."""
    if not kind or not platform:
        return None
    assets = {a.get('name'): a for a in release.get('assets') or [] if isinstance(a, dict)}
    # A GitHub release (`tag_name`) or this module's cached summary (`tag`).
    version = '.'.join(map(str, parse_version(release.get('tag_name') or release.get('tag')) or ()))
    for name in asset_names(version, kind, platform):
        asset = assets.get(name)
        if not asset:
            continue
        checksum = assets.get('SHA256SUMS.txt' if kind == 'source' else f'{name}.sha256')
        bundle = assets.get(f'{name}.cosign.bundle')
        if not (checksum and bundle):
            continue
        urls = [a.get('browser_download_url') for a in (asset, checksum, bundle)]
        if not all(map(_allowed_url, urls)):
            continue
        return {'name': name, 'url': urls[0], 'size': asset.get('size') or 0,
                'checksum_url': urls[1], 'bundle_url': urls[2]}
    return None


def _allowed_url(url) -> bool:
    return isinstance(url, str) and url.startswith(DOWNLOAD_PREFIX) and '..' not in url


def signer_identity(version) -> str:
    """The certificate identity that may sign release `version`'s files."""
    return (f'https://github.com/{RELEASES_REPO}/.github/workflows/release.yml'
            f'@refs/tags/v{version}')


def verify_signature(path, bundle_json, version, offline=False) -> None:
    """Raise UpdateError unless `bundle_json` (a cosign bundle) is a valid
    Sigstore signature of the file at `path` by `signer_identity(version)`."""
    try:
        from sigstore.errors import Error as SigstoreError
        from sigstore.hashes import Hashed
        from sigstore.models import Bundle
        from sigstore.verify import Verifier, policy
        from sigstore_models.common.v1 import HashAlgorithm
    except ImportError:
        raise UpdateError('the sigstore package is missing, so the download cannot be checked') from None
    identity = policy.Identity(identity=signer_identity(version), issuer=SIGNER_ISSUER)
    try:
        bundle = Bundle.from_json(bundle_json)
        # The digest, not the bytes: an archive can be larger than memory.
        digest = hashlib.sha256()
        with open(path, 'rb') as f:
            for chunk in iter(lambda: f.read(_CHUNK), b''):
                digest.update(chunk)
        hashed = Hashed(algorithm=HashAlgorithm.SHA2_256, digest=digest.digest())
        Verifier.production(offline=offline).verify_artifact(hashed, bundle, identity)
    except (SigstoreError, ValueError) as e:
        raise UpdateError(f'the download failed its signature check: {e}') from e


def checksum_for(text, name) -> Optional[str]:
    """The SHA-256 a `sha256sum`-style file gives for `name`. A one-line
    file naming no file (a bare hash) counts for any name."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    for line in lines:
        parts = line.split()
        digest = parts[0].lower()
        if not re.fullmatch(r'[0-9a-f]{64}', digest):
            continue
        if len(parts) == 1 and len(lines) == 1:
            return digest
        if len(parts) >= 2 and os.path.basename(parts[-1].lstrip('*')) == name:
            return digest
    return None


# -----------------------------------------------------------------------------
# Checking
# -----------------------------------------------------------------------------

_check_lock = threading.Lock()
# {'checked_at': ts, 'release': {...} | None, 'desktop': {'version', 'url'} | None,
#  'error': str | None}
_check_cache = None


def _http_get(url, **kwargs):
    """The one network call; tests replace it."""
    headers = {'User-Agent': f'RetroDB/{config.APP_VERSION}',
               'Accept': 'application/vnd.github+json'}
    return requests.get(url, headers=headers, timeout=kwargs.pop('timeout', 15), **kwargs)


def _load_check():
    global _check_cache
    if _check_cache is None:
        try:
            with open(_paths()['check'], encoding='utf-8') as f:
                _check_cache = json.load(f)
        except (OSError, ValueError):
            _check_cache = {}
        if not isinstance(_check_cache, dict):
            _check_cache = {}
    return _check_cache


def _save_check(data):
    global _check_cache
    _check_cache = data
    try:
        from services.atomic_io import atomic_write_json
        atomic_write_json(_paths()['check'], data)
    except Exception as e:
        logger.debug(f"could not save update check: {e}")


def _summarise(release) -> dict:
    return {
        'version': '.'.join(map(str, parse_version(release.get('tag_name')))),
        'tag': release.get('tag_name'),
        'notes': (release.get('body') or '')[:20000],
        'url': release.get('html_url') if str(release.get('html_url') or '').startswith(
            f'https://github.com/{RELEASES_REPO}/') else None,
        'published_at': release.get('published_at'),
        'assets': [{'name': a.get('name'), 'browser_download_url': a.get('browser_download_url'),
                    'size': a.get('size')}
                   for a in release.get('assets') or [] if isinstance(a, dict)],
    }


def _is_fresh(cached) -> bool:
    """A cached check still stands: CHECK_INTERVAL after a success,
    CHECK_RETRY after a failure (offline, rate limit), so a failed check
    is retried within the hour rather than the next day."""
    if not cached:
        return False
    wait = CHECK_RETRY if cached.get('error') else CHECK_INTERVAL
    age = time.time() - (cached.get('checked_at') or 0)
    # A stamp in the future (the clock went back) counts as stale.
    return 0 <= age < wait


def _newest_by_line(releases) -> tuple:
    """(newest web release, newest desktop release) among published X.Y.Z
    releases; either may be None. A version whose major.minor is at most
    WEB_LAST_LINE is the web app, anything later the desktop app (PASS-59-271)."""
    web = desktop = None
    for release in releases if isinstance(releases, list) else []:
        if not isinstance(release, dict) or release.get('draft') or release.get('prerelease'):
            continue
        version = parse_version(release.get('tag_name'))
        if not version:
            continue
        if version[:2] <= WEB_LAST_LINE:
            if not web or version > parse_version(web['tag_name']):
                web = release
        elif not desktop or version > parse_version(desktop['tag_name']):
            desktop = release
    return web, desktop


def _fetch_releases() -> tuple:
    """(last response, releases), reading pages until one holds a web
    release: desktop releases pile up above the web line's fixes."""
    url, releases, r = RELEASES_URL, [], None
    for _page in range(MAX_RELEASE_PAGES):
        r = _http_get(url)
        if r.status_code != 200:
            break
        page = r.json()
        releases += page if isinstance(page, list) else []
        url = (getattr(r, 'links', None) or {}).get('next', {}).get('url')
        if _newest_by_line(releases)[0] or not str(url).startswith('https://api.github.com/'):
            break
    return r, releases


def check(force=False) -> dict:
    """Ask GitHub for its releases; cached (see _is_fresh)."""
    with _check_lock:
        cached = _load_check()
        if not force and _is_fresh(cached):
            return cached
        data = {'checked_at': time.time(), 'release': None, 'desktop': None, 'error': None}
        try:
            r, releases = _fetch_releases()
            if r.status_code == 404:
                data['error'] = 'no published release'
            elif r.status_code != 200:
                data['error'] = f'GitHub answered {r.status_code}'
            else:
                web, desktop = _newest_by_line(releases)
                if web:
                    data['release'] = _summarise(web)
                if desktop:
                    summary = _summarise(desktop)
                    data['desktop'] = {'version': summary['version'], 'url': summary['url']}
                if not web and not desktop:
                    data['error'] = 'no published release'
        except (requests.RequestException, ValueError) as e:
            data['error'] = 'could not reach GitHub'
            logger.info(f"update check failed: {e}")
        if data['error'] not in (None, 'no published release'):
            # A failed check does not forget an update already known.
            data['release'] = cached.get('release')
            data['desktop'] = cached.get('desktop')
        _save_check(data)
        return data


def _background_check_if_due():
    try:
        import settings_manager
        if not settings_manager.get_setting('update_check_auto', True):
            return
    except Exception:
        pass
    if _is_fresh(_load_check()):
        return
    if _check_lock.locked():
        return
    threading.Thread(target=check, name='update-check', daemon=True).start()


# -----------------------------------------------------------------------------
# Download, verify, unpack
# -----------------------------------------------------------------------------

def safe_extract(zip_path, dest) -> None:
    """Unpack `zip_path` into `dest`: no member may escape `dest`, symlinks
    are refused, Unix permission bits are kept. Raises UpdateError."""
    dest_real = os.path.realpath(dest)
    total = 0
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            name = info.filename
            mode = info.external_attr >> 16
            if stat.S_ISLNK(mode):
                raise UpdateError(f'the archive holds a link: {name}')
            if name.startswith(('/', '\\')) or re.match(r'^[A-Za-z]:', name):
                raise UpdateError(f'the archive holds an absolute path: {name}')
            target = os.path.realpath(os.path.join(dest_real, name))
            if target != dest_real and not target.startswith(dest_real + os.sep):
                raise UpdateError(f'the archive path leaves its folder: {name}')
            total += info.file_size
            if total > MAX_UNPACKED:
                raise UpdateError('the archive unpacks larger than 8 GiB')
        for info in zf.infolist():
            path = zf.extract(info, dest_real)
            mode = (info.external_attr >> 16) & 0o777
            if mode and not info.is_dir() and os.name != 'nt':
                os.chmod(path, (mode & 0o755) | stat.S_IRUSR | stat.S_IWUSR)


def _read_app_version(tree) -> Optional[str]:
    try:
        with open(os.path.join(tree, 'config.example.py'), encoding='utf-8') as f:
            m = re.search(r'^APP_VERSION\s*=\s*["\']([^"\']+)["\']', f.read(), re.M)
        return m.group(1) if m else None
    except OSError:
        return None


def program_name() -> str:
    return 'retrodb.exe' if sys.platform == 'win32' else 'retrodb'


def validate_tree(tree, kind, version) -> None:
    if kind == 'source':
        if not os.path.isfile(os.path.join(tree, 'app.py')) or \
                not os.path.isfile(os.path.join(tree, 'updater_apply.py')):
            raise UpdateError('the download is not a RetroDB source release')
        if _read_app_version(tree) != version:
            raise UpdateError('the download is not the expected version')
    else:
        if not os.path.isfile(os.path.join(tree, program_name())) or \
                not os.path.isdir(os.path.join(tree, '_internal')):
            raise UpdateError('the download is not a RetroDB standalone release')


class UpdateJob:
    """Download, verify and unpack one release. One at a time."""

    def __init__(self):
        self._lock = threading.Lock()
        self.reset()

    def reset(self):
        self.state = 'idle'        # idle | downloading | ready | installing | error
        self.version = None
        self.kind = None
        self.asset = None
        self.done_bytes = 0
        self.total_bytes = 0
        self.error = None
        self.tree = None

    def snapshot(self) -> dict:
        with self._lock:
            return {'state': self.state, 'version': self.version,
                    'done_bytes': self.done_bytes, 'total_bytes': self.total_bytes,
                    'error': self.error}

    def start(self, release) -> dict:
        kind, reason = install_kind()
        asset = pick_asset(release, kind, host_platform()) if kind else None
        if not asset:
            return {'success': False, 'error': reason or 'no_asset'}
        with self._lock:
            if self.state in ('downloading', 'installing'):
                return {'success': False, 'error': 'busy'}
            self.reset()
            self.state, self.version, self.kind = 'downloading', release['version'], kind
            self.asset, self.total_bytes = asset, asset['size']
        threading.Thread(target=self._run, name='update-download', daemon=True).start()
        return {'success': True}

    def _run(self):
        p = _paths()
        try:
            for d in (p['download'], p['staging']):
                shutil.rmtree(d, ignore_errors=True)
                os.makedirs(d, exist_ok=True)
            sums = self._fetch_small(self.asset['checksum_url'], MAX_CHECKSUM_FILE,
                                     'the checksum file').decode('utf-8', 'replace')
            bundle = self._fetch_small(self.asset['bundle_url'], MAX_BUNDLE_FILE,
                                       'the signature')
            expected = checksum_for(sums, self.asset['name'])
            if not expected:
                raise UpdateError('the release lists no checksum for this download')
            archive = os.path.join(p['download'], self.asset['name'])
            if self._download(archive) != expected:
                os.remove(archive)
                raise UpdateError('the download failed its checksum')
            try:
                verify_signature(archive, bundle, self.version)
            except Exception:
                os.remove(archive)
                raise
            safe_extract(archive, p['staging'])
            tops = [n for n in os.listdir(p['staging']) if not n.startswith('.')]
            if len(tops) != 1:
                raise UpdateError('the download is not a RetroDB release')
            tree = os.path.join(p['staging'], tops[0])
            validate_tree(tree, self.kind, self.version)
            with self._lock:
                self.tree, self.state = tree, 'ready'
            logger.info(f"update {self.version} downloaded and verified")
        except (UpdateError, OSError, zipfile.BadZipFile, requests.RequestException) as e:
            logger.warning(f"update download failed: {e}")
            self._discard(p)
            with self._lock:
                self.state, self.error = 'error', str(e)
        except Exception as e:
            # Anything else (an encrypted zip member, a bad value) must still
            # end the job, or it stays 'downloading' and refuses every retry.
            logger.exception("update download failed unexpectedly")
            self._discard(p)
            with self._lock:
                self.state, self.error = 'error', str(e) or type(e).__name__

    @staticmethod
    def _discard(p):
        """A failed download leaves nothing on disk: the archive can be
        3 GiB and the unpacked tree 8 GiB."""
        for d in (p['download'], p['staging']):
            shutil.rmtree(d, ignore_errors=True)

    def _fetch_small(self, url, limit, what) -> bytes:
        r = _http_get(url, stream=True)
        try:
            if r.status_code != 200:
                raise UpdateError(f'HTTP {r.status_code} for {what}')
            body = b''
            for chunk in r.iter_content(8192):
                body += chunk
                if len(body) > limit:
                    raise UpdateError(f'{what} is too large')
            return body
        finally:
            r.close()

    def _download(self, dest) -> str:
        r = _http_get(self.asset['url'], stream=True, timeout=60)
        digest = hashlib.sha256()
        try:
            if r.status_code != 200:
                raise UpdateError(f'HTTP {r.status_code} for the download')
            with open(dest, 'wb') as f:
                for chunk in r.iter_content(_CHUNK):
                    with self._lock:
                        self.done_bytes += len(chunk)
                        if self.done_bytes > MAX_DOWNLOAD:
                            raise UpdateError('the download is larger than 3 GiB')
                    digest.update(chunk)
                    f.write(chunk)
        finally:
            r.close()
        return digest.hexdigest()


job = UpdateJob()


# -----------------------------------------------------------------------------
# Install: hand over to the new version's helper
# -----------------------------------------------------------------------------

def _restart_argv() -> tuple:
    if getattr(sys, 'frozen', False):
        return [sys.executable] + sys.argv[1:], os.path.dirname(sys.executable)
    return [sys.executable] + sys.argv, os.getcwd()


def _install_dir(kind) -> str:
    return os.path.dirname(sys.executable) if kind == 'standalone' else _base()


def build_plan(tree, kind, version, port, db_backup) -> dict:
    import updater_apply
    p = _paths()
    argv, cwd = _restart_argv()
    return {
        # Read by the new release's helper: see updater_apply.PLAN_VERSION.
        'plan_version': updater_apply.PLAN_VERSION, 'kind': kind,
        'from_version': config.APP_VERSION, 'to_version': version,
        'install_dir': _install_dir(kind),
        'staging_root': p['staging'], 'staging_dir': tree,
        'download_dir': p['download'],
        'rollback_dir': os.path.join(p['root'], f'rollback-{config.APP_VERSION}'),
        'pid': os.getpid(), 'port': port,
        'restart_argv': argv, 'restart_cwd': cwd,
        'host': config.SERVER_HOST,
        # In full: the helper runs in another folder.
        'db_path': os.path.abspath(config.DB_PATH), 'db_backup': db_backup,
        'status_path': p['status'], 'log_path': p['log'],
    }


def helper_argv(tree, kind, plan_path) -> list:
    if kind == 'standalone':
        return [os.path.join(tree, program_name()), '--apply-update', plan_path]
    return [sys.executable, os.path.join(tree, 'updater_apply.py'), plan_path]


def _backup_path(version) -> str:
    """Where the helper copies the database once this process has stopped
    (PASS-59-174): a copy taken here would miss what the job drain saves."""
    backup_dir = os.path.abspath(backups_dir())
    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    return os.path.join(backup_dir, f'pre_update_{config.APP_VERSION}_to_{version}_{stamp}.db')


def _prune_update_backups(backup_dir, keep=4):
    """Delete all but the newest `keep` database copies earlier updates made;
    with the one this update makes, five stay."""
    try:
        copies = sorted(
            (os.path.join(backup_dir, n) for n in os.listdir(backup_dir)
             if n.startswith('pre_update_') and n.endswith('.db')),
            key=os.path.getmtime)
        for path in copies[:-keep]:
            os.remove(path)
    except OSError as e:
        logger.warning(f"Old update backups not pruned: {e}")


def _spawn(argv, cwd):
    import updater_apply
    return updater_apply.spawn_detached(argv, cwd, _paths()['log'])


def _shutdown_soon():
    """As /api/shutdown: let the reply flush, drain jobs, SIGTERM."""
    import signal
    from services import upscale_worker
    from services.jobs.base import request_shutdown

    def go():
        time.sleep(1)
        # On Windows os.kill ends the process at once, so app.py's SIGTERM
        # handler never runs there: drain here.
        request_shutdown(timeout=5.0)
        # A standalone's helpers run from the _internal folder the update
        # moves; Windows will not move a folder whose files are in use.
        upscale_worker.stop_all()
        os.kill(os.getpid(), signal.SIGTERM)
    threading.Thread(target=go, daemon=True).start()


def install(port) -> dict:
    """Start the update that `job` has ready. Returns a result dict."""
    with job._lock:
        if job.state != 'ready':
            return {'success': False, 'error': 'not_ready'}
        job.state = 'installing'
        tree, kind, version = job.tree, job.kind, job.version
    try:
        db_backup = _backup_path(version)
        _prune_update_backups(os.path.dirname(db_backup))
        plan = build_plan(tree, kind, version, port, db_backup)
        plan_path = _paths()['plan']
        with open(plan_path, 'w', encoding='utf-8') as f:
            json.dump(plan, f)
        try:
            os.remove(_paths()['status'])
        except OSError:
            pass
        _spawn(helper_argv(tree, kind, plan_path), tree)
    except Exception as e:
        logger.error(f"update install could not start: {e}", exc_info=True)
        with job._lock:
            job.state, job.error = 'error', str(e)
        return {'success': False, 'error': 'start_failed'}
    logger.info(f"updating to {version}: helper started, shutting down")
    _shutdown_soon()
    return {'success': True}


# -----------------------------------------------------------------------------
# Status
# -----------------------------------------------------------------------------

def last_result() -> Optional[dict]:
    """The helper's outcome file, after cleaning what the helper could not."""
    try:
        with open(_paths()['status'], encoding='utf-8') as f:
            result = json.load(f)
    except (OSError, ValueError):
        return None
    helper = result.get('helper_pid')
    if helper and helper != os.getpid():
        import updater_apply
        # Under the job's lock, and only while no job owns the folders: the
        # outcome file outlives its update until dismissed, and a later
        # download unpacks into these same folders.
        with job._lock:
            # The helper gave up while this server still runs: without this
            # the job stays 'installing' and every download answers busy.
            if job.state == 'installing' and result.get('result') == 'failed':
                job.reset()
            if job.state not in ('downloading', 'ready', 'installing') \
                    and not updater_apply.pid_alive(helper):
                shutil.rmtree(_paths()['staging'], ignore_errors=True)
                shutil.rmtree(_paths()['download'], ignore_errors=True)
    return result


def dismiss_result() -> None:
    try:
        os.remove(_paths()['status'])
    except OSError:
        pass


def status() -> dict:
    _background_check_if_due()
    cached = _load_check() or {}
    release = cached.get('release')
    kind, reason = install_kind()
    available = bool(release and is_newer(release.get('version'), config.APP_VERSION))
    can_install = False
    if available and kind:
        can_install = pick_asset(release, kind, host_platform()) is not None
        if not can_install:
            reason = 'no_asset'
    return {
        'current': config.APP_VERSION,
        'latest': {k: release.get(k) for k in ('version', 'notes', 'url', 'published_at')}
        if release else None,
        'desktop': cached.get('desktop'),
        'available': available,
        'can_install': can_install,
        'reason': None if can_install else (reason if available else None),
        'checked_at': cached.get('checked_at'),
        'check_error': cached.get('error'),
        'job': job.snapshot(),
        'last_result': last_result(),
    }
