# Author: Banh Vinh (@apacheservices68)
"""Cancel a background job together with every FFmpeg process it has started."""
import os
import subprocess
import threading
import time
from contextlib import contextmanager
from app.core.i18n import _

_current = threading.local()


class JobCancelled(Exception):
    pass


def check_current():
    """12272026 For long loops without a process: raises JobCancelled when the job of this thread was cancelled."""
    job = getattr(_current, "job", None)
    if job is not None:
        job.check()


class Job:
    def __init__(self):
        self.cancelled = False
        self.completed = False  # 12052026 Set by the worker once its output is whole
        self._processes = []
        self._lock = threading.Lock()

    def cancel(self):
        """Safe to call from any thread."""
        with self._lock:
            self.cancelled = True
            for process in self._processes:
                if process.poll() is None:
                    process.kill()

    def check(self):
        if self.cancelled:
            raise JobCancelled(_("Cancelled by user."))

    def add(self, process):
        with self._lock:
            self._processes.append(process)
            if self.cancelled:
                process.kill()

    @contextmanager
    def running(self, *outputs):
        """
        Track the processes started by this thread. If the job is cancelled or fails before it
        completes, remove the half-written outputs; files it never touched are kept.
        12272026 So a worker that gives outputs must set `completed` before it leaves this block.
        """
        before = {path: _stamp(path) for path in outputs}
        previous = getattr(_current, "job", None)
        _current.job = self
        try:
            yield self
        finally:
            _current.job = previous
            if not self.completed:
                for process in self._processes:
                    process.wait()  # 12052026 Windows cannot remove a file that is still open
                for path, stamp in before.items():
                    if _stamp(path) not in (None, stamp):
                        _remove_with_retry(path)


def _remove_with_retry(path, attempts=20, delay=0.1):
    """Remove a file. On Windows a virus scanner or the indexer may still hold a just-written file."""
    for attempt in range(attempts):
        try:
            os.remove(path)
            return
        except FileNotFoundError:
            return
        except OSError as e:
            if attempt == attempts - 1:
                print(f"Could not remove partial output {path}: {e}")
            else:
                # 12062026 Wait a moment and try again: the lock is released shortly
                time.sleep(delay)


def _stamp(path):
    try:
        info = os.stat(path)
    except OSError:
        return None
    return info.st_mtime_ns, info.st_size


def _install():
    """12052026 subprocess.run and ffmpeg-python both create processes through subprocess.Popen."""
    base = subprocess.Popen
    if getattr(base, "tracks_jobs", False):
        return

    class TrackedPopen(base):
        tracks_jobs = True

        def __init__(self, *args, **kwargs):
            job = getattr(_current, "job", None)
            if job is not None:
                job.check()
            super().__init__(*args, **kwargs)
            if job is not None:
                job.add(self)

    subprocess.Popen = TrackedPopen


_install()
