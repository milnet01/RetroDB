# =============================================================================
# RETRODB - LocalLauncher: subprocess.Popen impl
# =============================================================================
# Launches emulator processes on the same host as the Flask worker. Always
# shell=False; argv comes from the resolver as literal, already-split words
# (no shell quoting), so pass it to Popen unchanged.
#
# Lifecycle:
#   launch()  -> Popen, register handle
#   status()  -> proc.poll(); transition to 'exited' on first non-None
#   kill()    -> SIGTERM (once per process), poll up to timeout_s, then SIGKILL;
#                a player with a quit_port gets a network QUIT instead (§4.6)
#   exit      -> the call that first marks an entry exited runs its on_exit
#   wait()    -> block until the child exits; raises TimeoutExpired after timeout_s
#
# stderr goes to a file per launch, never to a pipe RetroDB holds: a restart
# would close its reader, and the running emulator would die of SIGPIPE at
# its next write. A watcher thread waits for the child, keeps the file's last
# 4KB so a quickly-exiting emulator's failure can be shown, and records the
# play session (PASS-59-332), so a session's end is the process's own,
# polled or not.
# =============================================================================

from __future__ import annotations

import logging
import os
import signal
import subprocess
import threading
import time
from pathlib import Path
from typing import Optional

import config

from services.child_env import host_env
from services.launcher.base import (
    LaunchContext, LaunchHandle, LaunchStatus, LauncherError,
)
from services.launcher.registry import ProcessEntry, ProcessRegistry
from services.play_sessions import session_ended
from services.retroarch_command import send_quit

logger = logging.getLogger(__name__)


_STDERR_TAIL_BYTES = 4096
_DRAIN_JOIN_S = 0.5
# An error file a restart left behind is removed after this long.
_STDERR_KEEP_S = 7 * 24 * 3600
# How long a second exit watcher waits for the first one's on_exit. Bounded,
# so a hung clean-up cannot hang every status poll with it.
_ON_EXIT_WAIT_S = 30.0


class LocalLauncher:
    def __init__(self, registry: Optional[ProcessRegistry] = None):
        # `is None`, not `or`: an empty registry has len 0 and is falsy.
        self._registry = registry if registry is not None else ProcessRegistry()
        self._term_lock = threading.Lock()

    # ---------------- Launcher protocol --------------------------------------

    def launch(self, ctx: LaunchContext) -> LaunchHandle:
        errors, stderr_path = _open_stderr_file(ctx.token)
        try:
            proc = subprocess.Popen(
                ctx.argv,
                cwd=str(ctx.cwd) if ctx.cwd else None,
                env=host_env(ctx.env),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=errors or subprocess.DEVNULL,
                close_fds=True,
            )
        except OSError as e:
            if stderr_path:
                stderr_path.unlink(missing_ok=True)
            raise LauncherError(f"failed to spawn {ctx.argv[0]}: {e}") from e
        finally:
            if errors:
                errors.close()      # the child holds its own handle

        handle = self._registry.register(
            token=ctx.token, proc=proc,
            game_id=ctx.game_id, emulator_id=ctx.emulator_id,
            started_at=time.time(), on_exit=ctx.on_exit,
            quit_port=ctx.quit_port, command_port=ctx.command_port,
            user_id=ctx.user_id, save_check=ctx.save_check,
        )
        if ctx.on_start is not None:
            ctx.on_start(proc.pid)
        watcher = threading.Thread(target=self._watch, args=(ctx.token, proc, stderr_path),
                                   daemon=True)
        watcher.start()
        # Listed once running: a status read joins it, and joining a thread
        # not yet started raises.
        self._registry.get(ctx.token).watcher = watcher

        logger.info("launched game=%s emulator=%s pid=%s argv=%s",
                    ctx.game_id, ctx.emulator_id, proc.pid, ctx.argv)
        return handle

    def status(self, token: str) -> LaunchStatus:
        entry = self._registry.get(token)
        if entry is None:
            raise LauncherError(f"unknown token: {token}")
        return self._status_from_entry(entry)

    def kill(self, token: str, *, timeout_s: float = 5.0) -> LaunchStatus:
        entry = self._registry.get(token)
        if entry is None:
            raise LauncherError(f"unknown token: {token}")
        proc = entry.proc

        if proc.poll() is None:
            # SIGTERM at most once per process (PASS-59-64 INV-15): a repeat
            # request only waits out the first one's grace, then escalates.
            with self._term_lock:
                first = entry.term_sent_at is None
                if first:
                    # Steady clock: a time sync stepping the wall clock
                    # forward must not end the grace and kill the save.
                    entry.term_sent_at = time.monotonic()
                    self._ask_to_quit(entry)
            deadline = entry.term_sent_at + timeout_s
            resend_at = entry.term_sent_at + 1.0
            while time.monotonic() < deadline and proc.poll() is None:
                # The player drops a QUIT that lands as its menu opens or
                # closes, so a still-running one gets one more (§4.6).
                if first and entry.quit_port and resend_at and time.monotonic() >= resend_at:
                    resend_at = None
                    send_quit(entry.quit_port)
                time.sleep(0.1)
            if proc.poll() is None:
                try:
                    proc.kill()
                except OSError:
                    pass
                try:
                    proc.wait(timeout=2.0)
                except subprocess.TimeoutExpired:
                    pass

        # A child that outlived SIGKILL (stuck in the kernel) is still
        # running; marking it exited would let gc() drop it while it runs.
        if entry.exit_time is None and proc.poll() is not None:
            self._mark_exited(entry, time.time())
        return self._status_from_entry(entry)

    def wait(self, token: str, *, timeout_s: Optional[float] = None) -> LaunchStatus:
        """Block until the child exits, then return its status.

        Raises subprocess.TimeoutExpired if it is still running after
        timeout_s seconds. Not part of the Launcher protocol: callers that
        hold a LocalLauncher (tests, chiefly) use it to join a child
        instead of polling status()."""
        entry = self._registry.get(token)
        if entry is None:
            raise LauncherError(f"unknown token: {token}")
        entry.proc.wait(timeout=timeout_s)
        return self._status_from_entry(entry)

    def active(self) -> list[LaunchHandle]:
        # Mark every ended process exited, then collect the ones past their
        # TTL, so the registry stays bounded (PASS-59-64 §4.3).
        now = time.time()
        for token in self._registry.newly_exited():
            entry = self._registry.get(token)
            if entry is not None:
                self._mark_exited(entry, now)
        self._registry.gc()
        return self._registry.active()

    def command_port(self, token: str) -> Optional[int]:
        """The port a player launch listens on for commands, else None."""
        entry = self._registry.get(token)
        return entry.command_port if entry else None

    # ---------------- internals ---------------------------------------------

    @staticmethod
    def _ask_to_quit(entry: ProcessEntry) -> None:
        """The first stop request: a network QUIT to a player that has a
        quit port (macOS, Windows), else one SIGTERM."""
        if entry.quit_port:
            send_quit(entry.quit_port)
            return
        try:
            entry.proc.send_signal(signal.SIGTERM)
        except OSError:
            pass

    def _mark_exited(self, entry: ProcessEntry, exit_time: float) -> None:
        """Mark an entry exited; the one call that does runs its on_exit,
        synchronously, so it has finished before the next launch resolves
        (PASS-59-64 §4.5). Every other caller waits for that hook, since a
        status poll can be the one that won while Play waits behind it
        (PASS-59-446). A failing hook is logged, never raised."""
        if not self._registry.mark_exited(entry.handle.token, exit_time=exit_time):
            entry.exit_done.wait(timeout=_ON_EXIT_WAIT_S)
            return
        try:
            if entry.on_exit is not None:
                entry.on_exit()
        except Exception:
            logger.exception("post-exit hook failed for %s", entry.handle.token)
        finally:
            entry.exit_done.set()

    def _status_from_entry(self, entry: ProcessEntry) -> LaunchStatus:
        rc = entry.proc.poll()
        runtime = time.time() - entry.handle.started_at
        if rc is None:
            return LaunchStatus(state='running', exit_code=None, runtime_s=runtime,
                                user_id=entry.user_id)
        # The watcher may not have read the error file yet when the process
        # is already gone; give it a moment so the first status read carries
        # the error text.
        if entry.watcher is not None:
            entry.watcher.join(timeout=_DRAIN_JOIN_S)
        if entry.exit_time is None:
            self._mark_exited(entry, time.time())
        if entry.exit_time:
            runtime = entry.exit_time - entry.handle.started_at
        return LaunchStatus(state='exited', exit_code=rc, runtime_s=runtime,
                            stderr_tail=entry.stderr_tail, user_id=entry.user_id)

    def _watch(self, token: str, proc, stderr_path: Optional[Path]):
        """Background thread: wait for the child, keep the last 4KB of its
        stderr; then, for a launch someone pressed Play on, record the
        session."""
        try:
            proc.wait()
            entry = self._registry.get(token)
            if entry is not None:
                entry.stderr_tail = _take_tail(stderr_path)
        except Exception as e:
            logger.warning("waiting for %s failed: %s", token, e)
            return
        if entry is None or entry.user_id is None:
            return
        try:
            session_ended(entry, time.time(),
                          seconds=time.monotonic() - entry.started_steady)
        except Exception:
            # PASS-59-332 INV-8: never out of this thread.
            logger.exception("play session for %s not recorded", token)


def _open_stderr_file(token: str):
    """(open file, its path) for a launch's error output, and (None, None)
    when it cannot be made: the game still starts."""
    folder = Path(getattr(config, 'LOGS_DIR', os.path.join(config.BASE_DIR, 'logs'))) / 'emulator'
    try:
        folder.mkdir(parents=True, exist_ok=True)
        cutoff = time.time() - _STDERR_KEEP_S
        for old in folder.glob('*.err'):
            if old.stat().st_mtime < cutoff:
                old.unlink(missing_ok=True)
        path = folder / f'{token}.err'
        return open(path, 'wb'), path
    except OSError as e:
        logger.warning("emulator error output is not kept: %s", e)
        return None, None


def _take_tail(path: Optional[Path]) -> str:
    """The last of a launch's error file, which is then removed."""
    if path is None:
        return ''
    try:
        with open(path, 'rb') as f:
            f.seek(max(0, f.seek(0, os.SEEK_END) - _STDERR_TAIL_BYTES))
            tail = f.read()
    except OSError:
        return ''   # the logs were cleared during play: the session still counts
    try:
        path.unlink()
    except OSError:
        pass        # a helper process still holds it (Windows)
    return tail.decode('utf-8', errors='replace')
