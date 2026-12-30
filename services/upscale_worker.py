"""The AI upscaler in its own process (PASS-59-269).

Real-ESRGAN loads onnxruntime and, on an AMD card, the ROCm libraries:
several hundred MB that a Python process never gives back. So the server
never loads them. The first image that needs an upscale starts a helper
process (`app.py --upscale-worker`, or the standalone binary with that
flag), which loads the model and upscales one image at a time sent over
its stdin/stdout pipes. It exits after `IDLE_SECONDS` without work, and
the next upscale starts it again.

Inside the helper, `image_utils._get_local_upscaler()` and its GPU thread
and GPU-to-CPU breaker work as before (docs/specs/image-pipeline.md §5).
Here, in the server: a helper that crashes in an upscale is followed by a
CPU-only one; a CPU-only helper that crashes turns upscaling off until
the server restarts. Every failure raises, and the caller falls back to
Lanczos. A helper whose GPU stops answering exits, since only the end of
the process gives the card back; that counts as a crash (PASS-59-156).
A helper that cannot load its model is asked again after `RETRY_SECONDS`.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import logging
import os
import queue
import signal
import subprocess
import sys
import threading
import time
import weakref
from pathlib import Path

logger = logging.getLogger(__name__)

FLAG = '--upscale-worker'
CPU_FLAG = '--cpu'
IDLE_SECONDS = 120
# One call's ceiling: warm-up on a first call, then up to the tile cap
# (about a minute on GPU or CPU). A helper past it is killed. A model
# download sends 'wait' every KEEPALIVE_SECONDS, and each one restarts the
# clock, so a slow link is not taken for a hang.
CALL_TIMEOUT = 600
KEEPALIVE_SECONDS = 30
# How long a helper that could not load its model is left before the next
# try: a failed download is often a passing network fault.
RETRY_SECONDS = 15 * 60
# The helper's exit code when its GPU stopped answering.
GPU_HUNG_EXIT = 4
# How much the helper lowers its own CPU priority.
LOW_PRIORITY_NICENESS = 10
_LOG_NAME = 'upscale_worker.log'
_LOG_MAX_BYTES = 5 * 1024 * 1024


# -----------------------------------------------------------------------------
# The pipe: a 4-byte length, a JSON header, then a .npy array when the header
# says so. No pickle, so neither side can be made to run code by the other.
# -----------------------------------------------------------------------------

def _send(stream, kind, arr=None, text=''):
    payload = b''
    if arr is not None:
        import numpy as np
        buf = io.BytesIO()
        np.save(buf, np.asarray(arr), allow_pickle=False)
        payload = buf.getvalue()
    header = json.dumps({'kind': kind, 'text': text, 'array': arr is not None,
                         'size': len(payload)}).encode()
    stream.write(len(header).to_bytes(4, 'big') + header + payload)
    stream.flush()


def _read_exact(stream, n):
    data = stream.read(n)
    if len(data) != n:
        raise EOFError('pipe closed')
    return data


def _recv(stream):
    """(kind, array or None, text). EOFError when the pipe has closed."""
    header = json.loads(_read_exact(stream, int.from_bytes(_read_exact(stream, 4), 'big')))
    arr = None
    if header['array']:
        import numpy as np
        arr = np.load(io.BytesIO(_read_exact(stream, header['size'])), allow_pickle=False)
    return header['kind'], arr, header['text']


# -----------------------------------------------------------------------------
# Server side
# -----------------------------------------------------------------------------

_remotes = weakref.WeakSet()    # every helper stand-in, for stop_all()


class _Remote:
    """Stands in for the upscaler: `enhance()` sends the image to the helper.
    `services/rembg_worker.py` reuses it for background removal, with its
    own FLAG and NAME (PASS-59-273)."""

    _gpu = False   # the helper owns the GPU and its breaker
    FLAG = FLAG
    NAME = 'Upscale'
    NICENESS = LOW_PRIORITY_NICENESS   # the helper yields to the server and to games

    def __init__(self):
        self._lock = threading.Lock()
        self._proc = None
        self.cpu_only = False
        self.disabled = False
        self.retry_at = 0.0    # monotonic time before which 'unavailable' stands
        self.stopped = False   # the server is closing for an update
        _remotes.add(self)

    def _argv(self):
        if getattr(sys, 'frozen', False):
            argv = [sys.executable, self.FLAG]
        else:
            argv = [sys.executable, str(Path(__file__).resolve().parent.parent / 'app.py'), self.FLAG]
        return argv + ([CPU_FLAG] if self.cpu_only else [])

    def stop(self):
        """End the helper, busy or not, and start no other. Takes no lock: the
        call in progress holds it."""
        self.stopped = True
        proc = self._proc
        if proc is not None and proc.poll() is None:
            proc.kill()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                logger.warning(f"{self.NAME} helper did not stop")

    def _start(self):
        if self.stopped:
            raise RuntimeError(f"{self.NAME.lower()} helper stopped for an update")
        if self._proc is not None:      # the ended helper's pipes
            for pipe in (self._proc.stdin, self._proc.stdout):
                try:
                    pipe.close()
                except OSError:
                    pass
        flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)   # Windows: no console
        if self.NICENESS:   # Windows has no setpriority: start it below normal
            flags |= getattr(subprocess, 'BELOW_NORMAL_PRIORITY_CLASS', 0)
        # Its own session on POSIX, so a Ctrl-C in the server's terminal does
        # not reach it: it exits when the server's end of its stdin closes.
        try:
            self._proc = subprocess.Popen(
                self._argv(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL, creationflags=flags,
                start_new_session=os.name == 'posix')
        except OSError as e:
            # Not a crash: it turns neither the GPU nor the upscaler off.
            raise RuntimeError(f"{self.NAME.lower()} helper did not start: {e}") from e
        self._lower_priority(self._proc.pid)
        # Collect its exit status as soon as it ends, idle or not, so it
        # does not linger as a zombie until the next upscale.
        threading.Thread(target=self._proc.wait, daemon=True,
                         name=f'{self.NAME.lower()}-helper-reaper').start()
        logger.info(f"{self.NAME} helper started (pid {self._proc.pid}"
                    f"{', CPU only' if self.cpu_only else ''})")

    def _lower_priority(self, pid):
        """Lower the helper's CPU priority (PASS-59-395). Linux gives each thread
        its own niceness and a new thread starts with its creator's, so the
        model's threads, made after start-up, follow the main one."""
        if not self.NICENESS or not hasattr(os, 'setpriority'):
            return
        try:
            os.setpriority(os.PRIO_PROCESS, pid, self.NICENESS)
        except OSError as e:
            logger.debug(f"{self.NAME} helper: could not lower priority: {e}")

    def _ask(self, arr):
        if self._proc is None or self._proc.poll() is not None:
            self._start()
        proc = self._proc
        watchdog = threading.Timer(CALL_TIMEOUT, proc.kill)
        watchdog.start()
        try:
            _send(proc.stdin, 'work', arr)
            while True:
                reply = _recv(proc.stdout)
                if reply[0] != 'wait':
                    return reply
                watchdog.cancel()          # still downloading: restart the clock
                watchdog = threading.Timer(CALL_TIMEOUT, proc.kill)
                watchdog.start()
        finally:
            watchdog.cancel()

    def _close(self):
        """Let the helper go: closing its stdin makes it exit at once."""
        if self._proc is not None and self._proc.poll() is None:
            try:
                self._proc.stdin.close()
            except OSError:
                pass

    def _call(self, arr):
        """The helper's (kind, array, text) reply; the caller holds _lock.
        A helper that crashes is followed by a CPU-only one; a CPU-only one
        that crashes turns the work off until the server restarts. Raises
        RuntimeError on a crash."""
        for attempt in (1, 2):
            try:
                return self._ask(arr)
            except (EOFError, OSError, ValueError) as e:
                code = self._ended()
                if code == 0 and attempt == 1:
                    continue    # it left for idleness as the work went in
                if code == GPU_HUNG_EXIT:
                    logger.warning(f"{self.NAME} helper's GPU stopped answering; "
                                   f"the helper exited to free it")
                if self.cpu_only:
                    self.disabled = True
                    logger.warning(f"{self.NAME} helper crashed again on CPU (exit {code}); "
                                   f"it is off until the server restarts")
                else:
                    self.cpu_only = True
                    logger.warning(f"{self.NAME} helper crashed (exit {code}); "
                                   f"the next one runs on CPU only")
                raise RuntimeError(f"{self.NAME.lower()} helper ended: {e!r}") from e

    def _ended(self):
        """The helper's exit code once its pipe has closed."""
        try:
            return self._proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self._proc.kill()
            return self._proc.wait()

    def enhance(self, arr, outscale=4):
        """(upscaled array, None), or (None, None) when the image is over
        the tile cap or no upscaler can load. Raises when the helper fails."""
        with self._lock:
            if self.disabled or time.monotonic() < self.retry_at:
                return None, None
            kind, out, text = self._call(arr)
            if kind == 'ok':
                return out, None
            if kind == 'unavailable':
                self.retry_at = time.monotonic() + RETRY_SECONDS
                self._close()
                logger.warning(f"Real-ESRGAN could not load in the upscale helper; "
                               f"see logs/upscale_worker.log. Upscaling uses Lanczos "
                               f"and tries again in {RETRY_SECONDS // 60} minutes.")
                return None, None
            raise RuntimeError(text)


_remote = _Remote()
_installed = None


def stop_all():
    """Stop every helper this server started (both kinds)."""
    for remote in list(_remotes):
        remote.stop()


def get():
    """The upscaler stand-in, or None when onnxruntime is not installed."""
    global _installed
    if _installed is None:
        _installed = importlib.util.find_spec('onnxruntime') is not None
    return _remote if _installed and not _remote.disabled else None


# -----------------------------------------------------------------------------
# Helper side
# -----------------------------------------------------------------------------

def _log_to_file(log_name=_LOG_NAME):
    """Send fds 1 and 2, and Python logging, to logs/<log_name>, so native
    libraries' messages (a missing ROCm library) are kept there."""
    import config
    path = os.path.join(config.BASE_DIR, 'logs', log_name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.exists(path) and os.path.getsize(path) > _LOG_MAX_BYTES:
        os.replace(path, path + '.1')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
    os.dup2(fd, 1)
    os.dup2(fd, 2)
    os.close(fd)
    sys.stdout = sys.stderr = open(2, 'w', buffering=1, closefd=False,
                                   encoding='utf-8', errors='replace')
    logging.basicConfig(level=logging.INFO, stream=sys.stderr, force=True,
                        format=f'%(asctime)s - {log_name[:-4]} - %(name)s - %(levelname)s - %(message)s')


_replies = None              # the helper's reply pipe, while serve() runs
_replies_lock = threading.Lock()


def _reply(kind, arr=None, text=''):
    with _replies_lock:
        _send(_replies, kind, arr, text)


@contextlib.contextmanager
def still_working():
    """In a helper, send 'wait' every KEEPALIVE_SECONDS while the block runs,
    so the server does not kill a slow model download as a hang. Does
    nothing outside a helper."""
    if _replies is None:
        yield
        return
    stop = threading.Event()

    def _beat():
        while not stop.wait(KEEPALIVE_SECONDS):
            try:
                _reply('wait')
            except OSError:
                return
    beat = threading.Thread(target=_beat, daemon=True, name='helper-keepalive')
    beat.start()
    try:
        yield
    finally:
        stop.set()
        beat.join()


def serve(handle, log_name=_LOG_NAME, idle_seconds=None):
    """Answer each request with handle(array) -> (kind, array or None, text)
    until stdin closes or idle_seconds (IDLE_SECONDS unless given) pass
    without one, then exit."""
    global _replies
    replies = _replies = os.fdopen(os.dup(1), 'wb')   # the pipe, before fd 1 moves
    requests = os.fdopen(os.dup(0), 'rb')
    _log_to_file(log_name)
    # A Ctrl-C ends it through os._exit too (see the end of this function).
    if threading.current_thread() is threading.main_thread():
        signal.signal(signal.SIGINT, lambda *_a: os._exit(0))

    inbox = queue.Queue()

    def _read():
        try:
            while True:
                inbox.put(_recv(requests))
        except Exception:
            inbox.put(None)     # the server closed the pipe
    threading.Thread(target=_read, daemon=True).start()

    while True:
        try:
            item = inbox.get(timeout=idle_seconds or IDLE_SECONDS)
        except queue.Empty:
            break
        if item is None:
            break
        try:
            reply = handle(item[1])
        except Exception as e:
            reply = ('error', None, f"{type(e).__name__}: {e}")
        try:
            _reply(*reply)
        except OSError:
            break               # the server has gone
    # os._exit skips exit handlers: ROCm's roctracer aborts in them and
    # leaves a core dump behind.
    with contextlib.suppress(OSError):
        replies.flush()
    os._exit(0)


def child_main(argv):
    """Serve upscales until stdin closes or IDLE_SECONDS pass without one."""
    from services import image_utils
    if CPU_FLAG in argv:
        image_utils._cpu_only = True

    def _upscale(arr):
        try:
            if image_utils._get_local_upscaler() is None:
                return 'unavailable', None, ''
            # None when the image is over the tile cap
            return 'ok', image_utils._enhance_local(arr), ''
        finally:
            if image_utils._gpu_hung:
                # The stuck GPU call still holds the card, and nothing in a
                # process can cancel it: only exiting gives it back. The
                # server sees a crash and starts a CPU-only helper.
                logging.getLogger(__name__).warning(
                    "GPU stopped answering; exiting to free it")
                os._exit(GPU_HUNG_EXIT)

    serve(_upscale)
