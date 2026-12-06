# Author: Banh Vinh (@apacheservices68)
"""
Diagnostics log: when the app freezes or crashes, the stacks of all threads end up in a file.

Force Quit sends SIGKILL, which no program can catch, so a freeze must be recorded while it
is happening. The main thread beats once a second; if it stops for HANG_SECONDS, faulthandler's
own C thread (it needs neither the GIL nor the Qt event loop) writes every thread's stack.
"""
import faulthandler
import os
import platform
import signal
import sys
import threading
import time
import traceback

from PyQt6.QtCore import QObject, QTimer

from app.core import user_cache

LOG_FILE_NAME = "diagnostics.log"
MAX_LOG_BYTES = 1024 * 1024
HANG_SECONDS = 8
BEAT_MS = 1000

_log_file = None
_previous_hooks = None


def log_path() -> str:
    return os.path.join(user_cache.cache_dir(), LOG_FILE_NAME)


def _open_log():
    """Append to the log; a log over MAX_LOG_BYTES is moved to diagnostics.log.1 first."""
    path = log_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        if os.path.getsize(path) > MAX_LOG_BYTES:
            os.replace(path, path + ".1")
    except OSError:
        pass
    return open(path, "a", encoding="utf-8", buffering=1)


def write_event(text: str) -> None:
    if _log_file is not None:
        _log_file.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {text}\n")
        _log_file.flush()


def _log_exception(exc_type, exc, tb, where: str) -> None:
    write_event(f"Unhandled exception in {where}:\n" + "".join(traceback.format_exception(exc_type, exc, tb)))


def _install_hooks() -> None:
    global _previous_hooks
    previous = (sys.excepthook, threading.excepthook)
    _previous_hooks = previous

    def excepthook(exc_type, exc, tb):
        _log_exception(exc_type, exc, tb, "the main thread")
        previous[0](exc_type, exc, tb)

    def thread_hook(args):
        _log_exception(args.exc_type, args.exc_value, args.exc_traceback, f"thread {args.thread.name if args.thread else '?'}")
        previous[1](args)

    sys.excepthook = excepthook
    threading.excepthook = thread_hook


class Heartbeat(QObject):
    """Re-arms the hang timer every BEAT_MS; if the event loop stalls, the timer fires and dumps the stacks."""

    def __init__(self, hang_seconds: float = HANG_SECONDS, beat_ms: int = BEAT_MS, parent=None):
        super().__init__(parent)
        self.hang_seconds = hang_seconds
        self.timer = QTimer(self)
        self.timer.setInterval(beat_ms)
        self.timer.timeout.connect(self.beat)

    def start(self):
        self.beat()
        self.timer.start()

    def beat(self):
        faulthandler.cancel_dump_traceback_later()
        faulthandler.dump_traceback_later(self.hang_seconds, repeat=False, file=_log_file)

    def stop(self):
        self.timer.stop()
        faulthandler.cancel_dump_traceback_later()


def install(parent=None, hang_seconds: float = HANG_SECONDS, beat_ms: int = BEAT_MS, fatal_handler: bool = True):
    """Start logging. Returns the Heartbeat (keep it alive), or None if the log cannot be opened."""
    global _log_file
    try:
        _log_file = _open_log()
    except OSError:
        return None
    write_event(f"=== session start | pid {os.getpid()} | Python {platform.python_version()} | {platform.platform()} ===")
    _install_hooks()
    if fatal_handler:
        # Segfault / abort: stacks go to the file instead of a terminal that may not exist
        faulthandler.enable(file=_log_file, all_threads=True)
        if hasattr(signal, "SIGUSR1"):
            faulthandler.register(signal.SIGUSR1, file=_log_file, all_threads=True)  # kill -USR1 <pid>
    heartbeat = Heartbeat(hang_seconds, beat_ms, parent)
    heartbeat.start()
    return heartbeat


def uninstall(heartbeat=None) -> None:
    """Used by tests; the app keeps the log until it exits."""
    global _log_file, _previous_hooks
    if heartbeat is not None:
        heartbeat.stop()
    if _previous_hooks is not None:
        sys.excepthook, threading.excepthook = _previous_hooks
        _previous_hooks = None
    if _log_file is not None:
        _log_file.close()
        _log_file = None
