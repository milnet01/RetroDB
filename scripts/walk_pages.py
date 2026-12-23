#!/usr/bin/env python3
"""Walk RetroDB pages headless on a throwaway copy, and report what broke.

Copies the tracked tree to a scratch folder, backs up the live database
read-only into it, starts the copy on its own port, signs in as an admin
with a throwaway password set only in the copy, and opens each page at
each width in headless Chrome. For every page it saves a screenshot
(halved at desktop widths) and records the HTTP status, console errors and warnings,
uncaught script errors, failed requests and sideways overflow. It prints
one JSON summary and stops the server with SIGKILL (a plain kill makes
ROCm's exit handler abort and dump core).

The database, images, logs, settings, videos and controller images all
live under the scratch copy, and PSN tokens are removed from the copy
before the server starts. The copied settings still name the real ROM
and emulator folders, so the walker only opens pages: it presses nothing.
The server listens on 127.0.0.1 only, and is stopped even when the
walker itself is stopped with SIGTERM.

    python3 scripts/walk_pages.py /settings /login
    python3 scripts/walk_pages.py --src <worktree> --widths 1440,375 /
"""
from __future__ import annotations

import argparse
import json
import os
import secrets
import shutil
import signal
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SCRATCH = Path('/mnt/Emulators/.claude/Scratchpad/RetroDB/walk')
LIVE_DB = REPO_ROOT / 'database' / 'roms.db'
# Copied from the live install when present, so pages render with the
# user's real settings; scraper settings come from the example (no keys).
LIVE_SETTINGS = ('data/settings.json', 'data/rom_tools_config.json')
MAX_MESSAGES = 10
MESSAGE_CHARS = 200
SERVER_START_SECONDS = 120
PAGE_TIMEOUT_MS = 30_000
# Console lines dropped from the report: Chrome's echo of a failed load,
# which failed_requests already lists.
IGNORED_CONSOLE = ('Failed to load resource',)
# The scratch copy starts with no scraped media, so these always 404 there.
MEDIA_PREFIX = '/static/images/'
# Wide screenshots are halved to save the reader's tokens; narrow ones are
# kept at full size, where half would make text unreadable.
SHRINK_FROM_WIDTH = 800


def copy_tree(src: Path, dest: Path) -> None:
    """Mirror the tracked files of src into dest (rsync keeps reruns quick)."""
    files = subprocess.run(['git', 'ls-files', '-z'], cwd=src, check=True,
                           capture_output=True).stdout
    dest.mkdir(parents=True, exist_ok=True)
    subprocess.run(['rsync', '-a', '--from0', '--files-from=-', './', str(dest)],
                   cwd=src, input=files, check=True)
    config = src / 'config.py'
    shutil.copy(config if config.exists() else src / 'config.example.py',
                dest / 'config.py')
    for rel in LIVE_SETTINGS:
        if (REPO_ROOT / rel).exists():
            shutil.copy(REPO_ROOT / rel, dest / rel)
    shutil.copy(src / 'data' / 'scraper_settings.example.json',
                dest / 'data' / 'scraper_settings.json')


def prepare_db(db: Path, fresh: bool) -> None:
    """Back up the live DB into scratch once, and strip PSN tokens from it.

    The PSN keep-alive thread renews tokens near expiry; renewing from a
    copy can invalidate the live token, so the copy must hold none.
    """
    if fresh or not db.exists():
        db.unlink(missing_ok=True)
        subprocess.run(['sqlite3', '-readonly', str(LIVE_DB), f'.backup {db}'],
                       check=True)
    with sqlite3.connect(db) as conn:
        conn.execute('DELETE FROM user_platform_tokens')
        conn.execute('UPDATE user_settings SET psn_npsso = NULL')


def set_password(srv: Path, db: Path, user_id: int, password: str, env: dict) -> None:
    """Give one user in the scratch DB a throwaway password (never printed)."""
    code = ('import os, sys\n'
            'from services.auth import hash_password\n'
            'sys.stdout.write(hash_password(sys.stdin.read()))\n'
            'sys.stdout.flush(); os._exit(0)\n')
    digest = subprocess.run([sys.executable, '-c', code], cwd=srv, env=env,
                            input=password, capture_output=True, text=True,
                            check=True).stdout
    if not digest:
        raise SystemExit('hash_password printed nothing; no password set')
    with sqlite3.connect(db) as conn:
        found = conn.execute('UPDATE users SET password_hash = ?, '
                             'force_password_change = 0 WHERE id = ?',
                             (digest, user_id)).rowcount
    if not found:
        raise SystemExit(f'no user with id {user_id} in the scratch DB')


def port_in_use(port: int) -> bool:
    with socket.socket() as s:
        return s.connect_ex(('127.0.0.1', port)) == 0


def wait_healthy(base: str, server: subprocess.Popen) -> None:
    deadline = time.monotonic() + SERVER_START_SECONDS
    while time.monotonic() < deadline:
        if server.poll() is not None:
            raise SystemExit(f'server exited with {server.returncode}; see its log')
        try:
            with urllib.request.urlopen(f'{base}/health', timeout=2):
                return
        except OSError:
            time.sleep(1)
    raise SystemExit('server did not answer /health in time')


def clip(text: str) -> str:
    return text if len(text) <= MESSAGE_CHARS else text[:MESSAGE_CHARS] + '…'


def sign_in(page, base: str, user_id: int, password: str) -> None:
    """Sign in and wait to leave the login page; stop the walk if it stays.

    The login page's loginUser() returns nothing, so the address is the answer.
    """
    page.goto(f'{base}/login', timeout=PAGE_TIMEOUT_MS)
    page.evaluate('([i, p]) => loginUser(i, p)', [user_id, password])
    try:
        page.wait_for_url(lambda url: not url.split('?')[0].endswith('/login'),
                          wait_until='networkidle', timeout=PAGE_TIMEOUT_MS)
    except Exception as exc:
        raise SystemExit('sign-in failed on the scratch server: '
                         'still on the login page') from exc


def walk(base: str, pages: list[str], widths: list[int], out: Path,
         user_id: int | None, password: str, full_page: bool) -> list[dict]:
    from PIL import Image
    from playwright.sync_api import sync_playwright

    results = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel='chrome', headless=True)
        for width in widths:
            height = 812 if width < 600 else 900
            context = browser.new_context(viewport={'width': width, 'height': height})
            page = context.new_page()
            if user_id is not None:
                sign_in(page, base, user_id, password)
            for path in pages:
                log: dict = {'console': [], 'page_errors': [], 'failed_requests': []}
                missing_media = []
                handlers = {
                    'console': lambda m, log=log: m.type in ('error', 'warning')
                    and not any(s in m.text for s in IGNORED_CONSOLE)
                    and log['console'].append(clip(f'{m.type}: {m.text}')),
                    'pageerror': lambda e, log=log: log['page_errors'].append(clip(str(e))),
                    'response': lambda r, log=log, mm=missing_media: r.status >= 400
                    and (mm if r.url.replace(base, '').startswith(MEDIA_PREFIX)
                         else log['failed_requests']).append(
                             f'{r.status} {r.url.replace(base, "")}'),
                    'requestfailed': lambda r, log=log: log['failed_requests'].append(
                        clip(f'failed {r.url.replace(base, "")}: {r.failure}')),
                }
                for event, handler in handlers.items():
                    page.on(event, handler)
                entry = {'page': path, 'width': width}
                try:
                    # A fresh load each time, so a hash-only change such as
                    # /settings#logging runs the page's own tab selection.
                    page.goto('about:blank')
                    response = page.goto(f'{base}{path}', wait_until='networkidle',
                                         timeout=PAGE_TIMEOUT_MS)
                    entry['status'] = response.status if response else None
                    entry['final_url'] = page.url.replace(base, '')
                    entry['title'] = page.title()
                    entry['overflow_px'] = page.evaluate(
                        'document.documentElement.scrollWidth - window.innerWidth')
                    name = (path.strip('/').replace('/', '_') or 'home')[:60]
                    shot = out / f'{name}-{width}.png'
                    page.screenshot(path=str(shot), full_page=full_page)
                    if width >= SHRINK_FROM_WIDTH:
                        with Image.open(shot) as img:
                            img.resize((img.width // 2, img.height // 2)).save(shot)
                    entry['screenshot'] = str(shot)
                except Exception as exc:  # report the page, walk the rest
                    entry['error'] = clip(str(exc))
                for event, handler in handlers.items():
                    page.remove_listener(event, handler)
                for key, items in log.items():
                    entry[key] = list(dict.fromkeys(items))[:MAX_MESSAGES]
                entry['missing_media'] = len(set(missing_media))
                results.append(entry)
            context.close()
        browser.close()
    return results


def server_errors(log_path: Path) -> list[str]:
    lines = log_path.read_text(errors='replace').splitlines()
    hits = [clip(line) for line in lines if 'Traceback' in line or ' ERROR ' in line
            or line.startswith(('Exception', 'Error'))]
    return list(dict.fromkeys(hits))[:20]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('pages', nargs='+', help='paths to open, e.g. /settings')
    ap.add_argument('--src', type=Path, default=REPO_ROOT,
                    help='tree to serve (a worktree, say); default this repo')
    ap.add_argument('--scratch', type=Path, default=DEFAULT_SCRATCH)
    ap.add_argument('--port', type=int, default=5001)
    ap.add_argument('--widths', default='1440,375',
                    help='comma-separated viewport widths (default 1440,375)')
    ap.add_argument('--user', type=int, default=1,
                    help='user id to sign in as (admin is 1)')
    ap.add_argument('--anon', action='store_true', help='do not sign in')
    ap.add_argument('--fresh', action='store_true',
                    help='take a new backup of the live DB')
    ap.add_argument('--full-page', action='store_true',
                    help='screenshot the whole page, not just the first screen')
    args = ap.parse_args()

    if args.port in (5000,) or port_in_use(args.port):
        raise SystemExit(f'port {args.port} is the live server or already in use')
    srv, db = args.scratch / 'srv', args.scratch / 'roms.db'
    out = args.scratch / 'shots'
    shutil.rmtree(out, ignore_errors=True)
    for folder in (out, args.scratch / 'images'):
        folder.mkdir(parents=True, exist_ok=True)
    copy_tree(args.src.resolve(), srv)
    prepare_db(db, args.fresh)

    env = {k: v for k, v in os.environ.items() if not k.startswith('RETRODB_')}
    env.update(PORT=str(args.port), RETRODB_HOST='127.0.0.1', RETRODB_DB_PATH=str(db),
               RETRODB_IMAGE_PATH=str(args.scratch / 'images'),
               HSA_OVERRIDE_GFX_VERSION='10.3.0')
    password = secrets.token_urlsafe(18)
    if not args.anon:
        set_password(srv, db, args.user, password, env)

    log_path = args.scratch / 'server.log'
    with open(log_path, 'w') as log_file:
        server = subprocess.Popen([sys.executable, 'app.py'], cwd=srv, env=env,
                                  stdout=log_file, stderr=subprocess.STDOUT,
                                  start_new_session=True)

    def stop_on_signal(signum, _frame):
        raise SystemExit(f'walker stopped by signal {signum}')

    # SIGTERM (a tool's timeout, say) would skip the finally below and
    # leave the copy serving; turn it into an exit that runs the finally.
    signal.signal(signal.SIGTERM, stop_on_signal)
    try:
        base = f'http://127.0.0.1:{args.port}'
        wait_healthy(base, server)
        widths = [int(w) for w in args.widths.split(',')]
        results = walk(base, args.pages, widths, out,
                       None if args.anon else args.user, password, args.full_page)
    finally:
        os.killpg(server.pid, signal.SIGKILL)
        server.wait()
    summary = {
        'pages': results,
        'server_errors': server_errors(log_path),
        'server_log': str(log_path),
        'problems': sum(1 for r in results if r.get('error') or r.get('page_errors')
                        or r.get('failed_requests') or r.get('overflow_px', 0) > 0
                        or (r.get('status') or 200) >= 400 or r.get('console')),
    }
    print(json.dumps(summary, indent=1))
    sys.stdout.flush()
    os._exit(0)  # skip ROCm's exit handler in this process too


if __name__ == '__main__':
    main()
