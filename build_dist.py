#!/usr/bin/env python3
"""
RetroDB Distribution Builder
Creates platform-specific distributable ZIP files for Patreon release.

Two distribution shapes:

  Source     — small ZIP, end user must install Python + run requirements.txt
               (default; works on all 3 platforms from any host)
  Standalone — self-contained PyInstaller bundle (Python runtime + deps + assets
               baked in; user just unzips and runs the launcher). Built via
               retrodb.spec; can ONLY produce the host platform's binary
               (PyInstaller has no cross-compile).

Outputs to: /mnt/Games/Scripts/Linux/Staging_Area/RetroDB/ (or RETRODB_STAGING_DIR)
Filenames:  RetroDB-vX.Y.Z-Linux.zip            (source)
            RetroDB-vX.Y.Z-Linux-Standalone.zip (standalone)

Usage:
    python build_dist.py                          # All 3 source ZIPs
    python build_dist.py linux                    # Linux source only
    python build_dist.py --standalone             # Standalone for host platform
    python build_dist.py --standalone linux       # Standalone Linux (host=Linux)
    python build_dist.py --standalone --cpu-only  # CPU-only standalone (~600 MB)
"""

import os
import platform
import shutil
import subprocess
import sys
import zipfile

# Status output below contains Unicode (e.g. "→" in the size summary). Windows'
# legacy cp1252 console codec can't encode those and aborts the build with
# UnicodeEncodeError — which is exactly what broke the standalone Windows
# bundle. Force UTF-8 on stdout/stderr so output is safe on every platform.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass


# ── Staging area (outside project dir) ──────────────────────────────────────
# RETRODB_STAGING_DIR overrides the hardcoded path — used by release.yml
# to redirect output to /tmp/staging on CI runners that don't have the
# host's drive layout. Default mirrors the maintainer's local layout.
# Must name a drive that is mounted and writable: makedirs below raises
# PermissionError otherwise, which is what the retired /mnt/Storage did.
STAGING_DIR = os.environ.get(
    'RETRODB_STAGING_DIR',
    '/mnt/Games/Scripts/Linux/Staging_Area/RetroDB',
)

# ── Platform definitions ────────────────────────────────────────────────────
# Each platform excludes the start scripts for the other two platforms
PLATFORMS = {
    'Linux':   {'exclude_files': {'start.bat', 'start.command'}},
    'macOS':   {'exclude_files': {'start.bat', 'start.sh'}},
    'Windows': {'exclude_files': {'start.sh', 'start.command'}},
}

# ── Global exclusions (same across all platforms) ───────────────────────────
EXCLUDE_FILES = {
    'config.py',
    'data/scraper_settings.json',
    'data/settings.json',
    'data/rom_tools_config.json',
    'data/psn_tokens.json',
    'data/update_check.json',    # self-updater state (PASS-59-169)
    'data/update_status.json',
    'data/xbox_tokens.json',
    'data/psn_tokens.json.migrated-015',
    'data/xbox_tokens.json.migrated-015',
    'data/.secret_key',
    'data/retrodb.db',
    'docs/psn-npsso.env',
    'RetroDB_Directory_Listing.txt',
    '.continueignore',
    # Maintainer-only audit ledger (tracked, but meaningless to end users).
    '.ants_review_falsepos.jsonl',
}

EXCLUDE_DIRS = {
    '__pycache__', '.claude', '.git', '.vscode', '.idea',
    'demo', 'dist', 'venv', '.venv', 'node_modules',
    'database', 'logs',  # .gitkeep files added explicitly
    '.update',  # self-updater work folder (PASS-59-169)
}

# .db-shm joins .db-wal/.db-journal — WAL mode (v3.22.1) leaves all three behind.
EXCLUDE_EXTENSIONS = {'.db', '.db-journal', '.db-wal', '.db-shm', '.log', '.pyc', '.pyo', '.bak'}

# Scraped/runtime media (excluded from distribution)
# static/videos/ is a top-level directory under static/
# static/images/ uses a whitelist — only the INCLUDE_IMAGE_DIRS below are included
# controllers: the museum's controller photos ship with it (PASS-59-181).
INCLUDE_IMAGE_DIRS = {'hardware', 'ratings', 'systems', 'avatars', 'controllers'}
# App icons living in a dir that is otherwise per-user downloads:
# static/images/trophies/ also holds each user's PSN trophy art.
# Mirrored in .gitignore and retrodb.spec.
INCLUDE_IMAGE_FILES = {
    f'static/images/trophies/{name}' for name in (
        'bronze.png', 'silver.png', 'gold.png', 'platinum.png',
        'default_trophy.png', 'clz-games-web.svg', 'psn.png', 'ra.webp',
        'rpcs3.png', 'steam.png', 'xbox.png',
    )
}
EXCLUDE_STATIC_DIRS = {'videos'}  # Top-level dirs under static/ to skip entirely


def get_version(base_dir):
    """Read APP_VERSION from config.example.py, the file that ships, as the
    updater and the release workflow do; a local config.py can be stale."""
    config_path = os.path.join(base_dir, 'config.example.py')
    if os.path.exists(config_path):
        with open(config_path, 'r') as f:
            for line in f:
                if line.strip().startswith('APP_VERSION'):
                    return line.split('=')[1].strip().strip('"').strip("'")
    return '0.0.0'


def _tracked_files(base_dir):
    """Project-relative paths of every git-tracked file, or None.

    Pass 59.13 — the exclusion lists below are a deny-list, so anything new and
    untracked (audit output, a stray venv, a downloaded dataset) shipped in the
    source ZIP until somebody remembered to add it in two places. `git
    ls-files` is the allow-list `.gitignore` already maintains, and every
    generated artifact the ZIP needs (main.min.css, both JS bundles,
    translations/**/*.mo) is committed. The deny-lists still run afterwards,
    for the tracked-but-maintainer-only files.

    Returns None when git is unavailable or this is not a checkout, so a
    tarball build still works off the filesystem walk.
    """
    try:
        result = subprocess.run(
            ['git', '-C', base_dir, 'ls-files', '-z'],
            capture_output=True, check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    paths = [p for p in result.stdout.decode('utf-8').split('\0') if p]
    return paths or None


def _is_excluded(rel_normalized, all_exclude_files):
    """True when a project-relative path matches any deny-list rule."""
    if rel_normalized in all_exclude_files:
        return True

    parts = rel_normalized.split('/')
    filename = parts[-1]

    if os.path.splitext(filename)[1] in EXCLUDE_EXTENSIONS:
        return True
    if filename.startswith('.') and filename not in ('.gitkeep', '.gitignore'):
        return True
    # Any directory component excluded or hidden takes the whole path with it.
    for part in parts[:-1]:
        if part in EXCLUDE_DIRS or part.startswith('.'):
            return True
    if parts[0] == 'static':
        if len(parts) >= 2 and parts[1] in EXCLUDE_STATIC_DIRS:
            return True
        # static/images/ is a whitelist; files directly in it are always kept.
        if (len(parts) >= 4 and parts[1] == 'images' and parts[2] not in INCLUDE_IMAGE_DIRS
                and rel_normalized not in INCLUDE_IMAGE_FILES):
            return True
    return False


def collect_files(base_dir, platform_exclude_files):
    """Yield (rel_path, full_path) tuples to include in a source ZIP."""
    all_exclude_files = EXCLUDE_FILES | {f for f in platform_exclude_files}

    tracked = _tracked_files(base_dir)
    if tracked is not None:
        for rel_normalized in tracked:
            if _is_excluded(rel_normalized, all_exclude_files):
                continue
            full_path = os.path.join(base_dir, rel_normalized)
            if not os.path.isfile(full_path):
                continue  # tracked but deleted in the working tree
            yield os.path.normpath(rel_normalized), full_path
        return

    for root, dirs, files in os.walk(base_dir):
        rel_root = os.path.relpath(root, base_dir)
        if rel_root == '.':
            rel_root = ''

        # Skip excluded directories (inside the project: a checkout may
        # itself sit in a folder named dist or demo)
        dir_name = os.path.basename(root)
        if rel_root and dir_name in EXCLUDE_DIRS:
            dirs.clear()
            continue

        # Skip hidden directories (except root)
        if rel_root and dir_name.startswith('.'):
            dirs.clear()
            continue

        # Skip excluded top-level dirs under static/ (e.g. static/videos/)
        rel_normalized = rel_root.replace('\\', '/')
        if rel_normalized.startswith('static/'):
            parts = rel_normalized.split('/')
            if len(parts) >= 2 and parts[1] in EXCLUDE_STATIC_DIRS:
                dirs.clear()
                continue

        # Whitelist for static/images/ — only include hardware, ratings, systems
        # Files directly in static/images/ (e.g. placeholder.png) are always included
        if rel_normalized.startswith('static/images/'):
            parts = rel_normalized.split('/')
            if len(parts) >= 3 and parts[2] not in INCLUDE_IMAGE_DIRS:
                dirs.clear()
                for filename in files:
                    rel_path = os.path.join(rel_root, filename)
                    if rel_path.replace('\\', '/') in INCLUDE_IMAGE_FILES:
                        yield rel_path, os.path.join(root, filename)
                continue

        # Filter subdirs so os.walk doesn't recurse into them
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS and not d.startswith('.')]

        for filename in files:
            _, ext = os.path.splitext(filename)
            if ext in EXCLUDE_EXTENSIONS:
                continue

            if filename.startswith('.') and filename not in ('.gitkeep', '.gitignore'):
                continue

            rel_path = os.path.join(rel_root, filename) if rel_root else filename
            rel_normalized = rel_path.replace('\\', '/')

            if rel_normalized in all_exclude_files:
                continue

            yield rel_path, os.path.join(root, filename)


def build_platform(base_dir, version, platform_name, platform_cfg):
    """Build a single platform ZIP."""
    zip_name = f"RetroDB-v{version}-{platform_name}.zip"
    zip_path = os.path.join(STAGING_DIR, zip_name)
    folder_name = f"RetroDB-v{version}"

    print(f"\n  Building {zip_name}...")

    # Remove old zip if exists
    if os.path.exists(zip_path):
        os.remove(zip_path)

    file_count = 0
    total_size = 0

    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for rel_path, full_path in collect_files(base_dir, platform_cfg['exclude_files']):
            file_size = os.path.getsize(full_path)
            arc_name = os.path.join(folder_name, rel_path)
            zf.write(full_path, arc_name)
            file_count += 1
            total_size += file_size

        # Explicitly add .gitkeep for empty directories
        for gitkeep_dir in ['database', 'logs']:
            gitkeep_path = os.path.join(base_dir, gitkeep_dir, '.gitkeep')
            if os.path.exists(gitkeep_path):
                arc_name = os.path.join(folder_name, gitkeep_dir, '.gitkeep')
                zf.write(gitkeep_path, arc_name)
                file_count += 1

    zip_size = os.path.getsize(zip_path)
    ratio = (1 - zip_size / total_size) * 100 if total_size else 0

    print(f"    Files: {file_count}  |  "
          f"Size: {total_size / (1024*1024):.1f} MB → {zip_size / (1024*1024):.1f} MB  |  "
          f"Compression: {ratio:.0f}%")

    return zip_path


def _host_platform():
    """Map platform.system() to one of {'Linux', 'macOS', 'Windows'}."""
    sysname = platform.system()
    if sysname == 'Darwin':
        return 'macOS'
    if sysname in ('Linux', 'Windows'):
        return sysname
    return None


def _cpu_build_python(base_dir):
    """Create (or reuse) an isolated CPU-only build venv and return its python.

    The Standalone bundle inherits whatever onnxruntime flavour is installed in
    the build environment. The maintainer's working env typically has
    onnxruntime-rocm (~2 GB of ROCm libs) for AMD GPU acceleration, which bloats
    the bundle to ~3.7 GB. requirements.txt pins the *vanilla* CPU onnxruntime,
    so building inside a clean venv yields the ~600 MB CPU variant regardless of
    the host env. The two flavours share an import name (`onnxruntime`) and
    cannot coexist in one interpreter, hence a separate venv rather than an
    in-place package swap.

    The venv lives under STAGING_DIR (outside the project tree, so it never
    leaks into a source ZIP) and is reused across runs. Delete it to force a
    clean rebuild. Everything comes from hash-pinned locks, so the signed
    bundle carries only checked packages (PASS-59-365): requirements.lock for
    the app and requirements-build.lock for PyInstaller and its dependencies.
    Both are compiled --universal, so each OS finds its own wheels' hashes.
    The venv's own pip is not upgraded: an upgrade would be an unhashed install.
    """
    venv_dir = os.path.join(STAGING_DIR, '.cpu-build-venv')
    bin_dir = 'Scripts' if os.name == 'nt' else 'bin'
    py = os.path.join(venv_dir, bin_dir, 'python.exe' if os.name == 'nt' else 'python')

    if not os.path.exists(py):
        print(f"  Creating CPU-only build venv at {venv_dir} …")
        subprocess.run([sys.executable, '-m', 'venv', venv_dir], check=True)

    print("  Installing CPU deps (vanilla onnxruntime) + PyInstaller into venv …")
    subprocess.run(
        [py, '-m', 'pip', 'install', '--quiet', '--require-hashes',
         '-r', os.path.join(base_dir, 'requirements.lock'),
         '-r', os.path.join(base_dir, 'requirements-build.lock')],
        check=True,
    )
    return py


def build_standalone(base_dir, version, host_name, cpu_only=False):
    """Run PyInstaller against retrodb.spec and zip dist/retrodb/ into a
    Standalone bundle for the host platform.

    PyInstaller cannot cross-compile — the produced zip is valid only for
    the OS that built it. Linux→Linux, macOS→macOS, Windows→Windows.

    cpu_only=True builds inside an isolated CPU-only venv (see
    _cpu_build_python) and tags the artifact `-CPU`, producing the smaller
    ~600 MB bundle that ships alongside the full GPU-accelerated one.
    """
    spec_path = os.path.join(base_dir, 'retrodb.spec')
    if not os.path.exists(spec_path):
        print(f"ERROR: retrodb.spec not found at {spec_path}")
        sys.exit(1)

    variant = '-CPU' if cpu_only else ''
    print(f"\n  Building standalone {host_name}{variant} bundle via PyInstaller…")
    print("  (this takes 3–6 min and uses ~5 GB temp during the build)")

    # Wipe any prior PyInstaller output so we don't ship leftover files
    # from an aborted earlier run. (The CPU venv lives under STAGING_DIR, not
    # here, so it survives the wipe and is reused.)
    for tmp_dir in ('build', 'dist'):
        tmp_path = os.path.join(base_dir, tmp_dir)
        if os.path.isdir(tmp_path):
            shutil.rmtree(tmp_path)

    # cpu_only runs PyInstaller from the isolated venv's interpreter so the
    # bundle picks up that venv's CPU onnxruntime; otherwise use the host's
    # `pyinstaller` on PATH (inherits the host env's onnxruntime flavour).
    if cpu_only:
        pyinstaller_cmd = [_cpu_build_python(base_dir), '-m', 'PyInstaller']
    else:
        pyinstaller_cmd = ['pyinstaller']

    # PyInstaller writes to ./build and ./dist; cwd must be project root.
    result = subprocess.run(
        pyinstaller_cmd + [spec_path, '--noconfirm', '--log-level', 'WARN'],
        cwd=base_dir,
    )
    if result.returncode != 0:
        print(f"ERROR: PyInstaller exited {result.returncode}")
        sys.exit(result.returncode)

    bundle_dir = os.path.join(base_dir, 'dist', 'retrodb')
    if not os.path.isdir(bundle_dir):
        print(f"ERROR: PyInstaller produced no output at {bundle_dir}")
        sys.exit(1)
    if cpu_only:
        # Beside the executable: the updater then fetches the CPU build again
        # (services/updater.py CPU_MARKER).
        with open(os.path.join(bundle_dir, 'CPU-BUILD'), 'w') as f:
            f.write('CPU-only build\n')

    zip_name = f"RetroDB-v{version}-{host_name}{variant}-Standalone.zip"
    zip_path = os.path.join(STAGING_DIR, zip_name)
    folder_name = f"RetroDB-v{version}{variant}-Standalone"
    if os.path.exists(zip_path):
        os.remove(zip_path)

    print(f"  Packaging {zip_name}…")
    file_count = 0
    total_size = 0
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        # compresslevel=6 — bundle is already mostly compressed binaries
        # (libMIOpen.so etc). Level 9 saves <1 % at 3× the CPU cost.
        for root, _dirs, files in os.walk(bundle_dir):
            for filename in files:
                full_path = os.path.join(root, filename)
                rel_path = os.path.relpath(full_path, bundle_dir)
                arc_name = os.path.join(folder_name, rel_path)
                zf.write(full_path, arc_name)
                file_count += 1
                total_size += os.path.getsize(full_path)

        # Ship the platform's start script next to the binary so users get a
        # one-click launch, plus (Linux) the .desktop + icon + the substituting
        # installer that pins RetroDB to the taskbar.
        #
        # These come from packaging/standalone/, NOT from the repo root: the
        # root scripts are the SOURCE-install launchers and run `python3
        # app.py`, which the bundle has no .py files for (Pass 59.10).
        _start = {'Linux': 'start.sh', 'macOS': 'start.command',
                  'Windows': 'start.bat'}[host_name]
        # (source path, path inside the zip folder)
        _extras = [(f'packaging/standalone/{_start}', _start)]
        if host_name == 'Linux':
            _extras += [
                ('packaging/RetroDB.desktop', 'packaging/RetroDB.desktop'),
                ('packaging/icons/retrodb-256.png', 'packaging/icons/retrodb-256.png'),
                ('packaging/standalone/install-launcher.sh', 'install-launcher.sh'),
            ]
        for src_rel, arc_rel in _extras:
            src = os.path.join(base_dir, src_rel)
            zf.write(src, os.path.join(folder_name, arc_rel))
            file_count += 1
            total_size += os.path.getsize(src)

    zip_size = os.path.getsize(zip_path)
    ratio = (1 - zip_size / total_size) * 100 if total_size else 0
    print(f"    Files: {file_count}  |  "
          f"Size: {total_size / (1024*1024):.0f} MB → {zip_size / (1024*1024):.0f} MB  |  "
          f"Compression: {ratio:.0f}%")
    return zip_path


def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    version = get_version(base_dir)

    # Parse args: optional --standalone / --cpu-only flags + optional platform
    standalone = False
    cpu_only = False
    args = list(sys.argv[1:])
    if '--standalone' in args:
        standalone = True
        args.remove('--standalone')
    if '--cpu-only' in args:
        cpu_only = True
        args.remove('--cpu-only')

    if cpu_only and not standalone:
        print("ERROR: --cpu-only is only valid together with --standalone.")
        print("Usage: python build_dist.py [--standalone [--cpu-only]] [linux|macos|windows]")
        sys.exit(1)

    requested = None
    if args:
        arg = args[0].lower()
        platform_map = {'linux': 'Linux', 'macos': 'macOS', 'windows': 'Windows'}
        if arg in platform_map:
            requested = platform_map[arg]
        else:
            print(f"Unknown platform: {args[0]}")
            print("Usage: python build_dist.py [--standalone [--cpu-only]] [linux|macos|windows]")
            sys.exit(1)

    # Ensure staging directory exists
    os.makedirs(STAGING_DIR, exist_ok=True)

    if standalone:
        mode = 'Standalone CPU-only (PyInstaller bundle)' if cpu_only else 'Standalone (PyInstaller bundle)'
    else:
        mode = 'Source (Python required)'
    print(f"\n{'='*60}")
    print(f"  RetroDB v{version} — Distribution Builder")
    print(f"  Mode:   {mode}")
    print(f"  Output: {STAGING_DIR}")
    print(f"{'='*60}")

    if standalone:
        host = _host_platform()
        if host is None:
            print(f"ERROR: unrecognised host OS '{platform.system()}' for --standalone")
            sys.exit(1)
        if requested and requested != host:
            print(f"ERROR: PyInstaller cannot cross-compile. Host is '{host}', "
                  f"but you asked for '{requested}'. Run on a {requested} host instead.")
            sys.exit(1)
        path = build_standalone(base_dir, version, host, cpu_only=cpu_only)
        built = [path]
    else:
        platforms_to_build = {requested: PLATFORMS[requested]} if requested else PLATFORMS
        built = []
        for name, cfg in platforms_to_build.items():
            path = build_platform(base_dir, version, name, cfg)
            built.append(path)

    print(f"\n{'='*60}")
    print(f"  Done! {len(built)} ZIP(s) created:")
    for p in built:
        print(f"    → {p}")
    print(f"{'='*60}\n")


if __name__ == '__main__':
    main()
