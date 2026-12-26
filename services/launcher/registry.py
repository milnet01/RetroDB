# =============================================================================
# RETRODB - Launcher process registry
# =============================================================================
# In-memory, thread-safe map of {token: ProcessEntry}. Used by LocalLauncher
# to track active subprocesses and to expose them to /api/launches/active.
#
# Entries linger `post_exit_ttl_s` seconds after exit so the UI can surface
# "exited 30s ago, exit code 1" before the entry GCs. Default 3600s (1h).
#
# v1 is process-scoped; multi-worker deployments need a DB-backed registry
# (see docs/specs/2026-04-25-retrodb-multi-emulator-launch.md, Future work F1).
# =============================================================================

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Callable, Optional

from services.launcher.base import LaunchHandle


@dataclass
class ProcessEntry:
    handle: LaunchHandle
    proc: object                 # subprocess.Popen — typed as object to avoid
                                 # importing subprocess just for an annotation
    exit_time: Optional[float] = None
    stderr_tail: str = ''        # set by LocalLauncher's watcher at exit
    term_sent_at: Optional[float] = None  # first SIGTERM (monotonic); kill() sends one
    watcher: Optional[threading.Thread] = None  # that waiter
    started_steady: float = field(default_factory=time.monotonic)  # measures the session
    on_exit: Optional[Callable[[], None]] = None  # LaunchContext.on_exit
    quit_port: Optional[int] = None  # LaunchContext.quit_port
    command_port: Optional[int] = None  # LaunchContext.command_port
    user_id: Optional[int] = None    # LaunchContext.user_id
    save_check: Optional[Callable[[], bool]] = None  # LaunchContext.save_check
    exit_done: threading.Event = field(default_factory=threading.Event)  # on_exit finished


class ProcessRegistry:
    def __init__(self, post_exit_ttl_s: float = 3600.0):
        self._lock = threading.Lock()
        self._entries: dict[str, ProcessEntry] = {}
        self._ttl = post_exit_ttl_s

    def register(self, *, token: str, proc, game_id: int, emulator_id: int,
                 started_at: float, on_exit: Optional[Callable[[], None]] = None,
                 quit_port: Optional[int] = None,
                 command_port: Optional[int] = None,
                 user_id: Optional[int] = None,
                 save_check: Optional[Callable[[], bool]] = None) -> LaunchHandle:
        """Add an entry whole: a status read may mark it exited the moment
        it is listed, and its on_exit must already be there."""
        h = LaunchHandle(token=token, pid=proc.pid, game_id=game_id,
                         emulator_id=emulator_id, started_at=started_at)
        with self._lock:
            self._entries[token] = ProcessEntry(
                handle=h, proc=proc, on_exit=on_exit,
                quit_port=quit_port, command_port=command_port,
                user_id=user_id, save_check=save_check)
        return h

    def get(self, token: str) -> Optional[ProcessEntry]:
        with self._lock:
            return self._entries.get(token)

    def active(self) -> list[LaunchHandle]:
        """Return handles for entries whose proc.poll() is None (still running)."""
        with self._lock:
            return [e.handle for e in self._entries.values() if e.proc.poll() is None]

    def newly_exited(self) -> list[str]:
        """Tokens whose process has ended but which are not yet marked exited."""
        with self._lock:
            return [t for t, e in self._entries.items()
                    if e.exit_time is None and e.proc.poll() is not None]

    def mark_exited(self, token: str, *, exit_time: float) -> bool:
        """Mark an entry exited; True only for the call that did it."""
        with self._lock:
            entry = self._entries.get(token)
            if entry is not None and entry.exit_time is None:
                entry.exit_time = exit_time
                return True
            return False

    def gc(self) -> None:
        """Remove entries that exited more than ttl seconds ago."""
        cutoff = time.time() - self._ttl
        with self._lock:
            doomed = [t for t, e in self._entries.items()
                      if e.exit_time is not None and e.exit_time < cutoff]
            for t in doomed:
                del self._entries[t]

    def __len__(self) -> int:
        with self._lock:
            return len(self._entries)
