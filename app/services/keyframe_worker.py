# Author: Banh Vinh (@apacheservices68)
import subprocess
import threading

from PyQt6.QtCore import QCoreApplication, QObject, QThread, pyqtSignal, pyqtSlot

from app.core import problems
from app.core.keyframes_helper import build_keyframe_probe_cmd, parse_keyframes


class KeyframeWorker(QThread):
    """Read keyframes with ffprobe in a background thread; cancel() stops it immediately even for large files."""
    loaded = pyqtSignal(str, list)  # video path, keyframes (seconds from the file start)

    def __init__(self, path):
        super().__init__()
        self.path = path
        self._process = None
        self._cancelled = False
        self._lock = threading.Lock()

    def run(self):
        try:
            with self._lock:
                if self._cancelled:
                    return
                self._process = subprocess.Popen(
                    build_keyframe_probe_cmd(self.path),
                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                    text=True, encoding="utf-8", errors="replace"
                )
            output, _ = self._process.communicate()
            if self._cancelled or self._process.returncode != 0:
                return
            self.loaded.emit(self.path, parse_keyframes(output, from_file_start=True))
        except (OSError, ValueError) as e:
            problems.note("Cannot read the keyframes for the timeline", e)

    def cancel(self):
        with self._lock:
            self._cancelled = True
            if self._process is not None and self._process.poll() is None:
                self._process.kill()


class KeyframeLoader(QObject):
    """Keep at most one KeyframeWorker: loading a new video cancels the running one."""
    loaded = pyqtSignal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.worker = None
        QCoreApplication.instance().aboutToQuit.connect(self.stop)

    def load(self, path):
        self.stop()
        self.worker = KeyframeWorker(path)
        self.worker.loaded.connect(self._on_loaded)
        self.worker.start()

    @pyqtSlot()
    def stop(self):
        if self.worker is not None:
            self.worker.cancel()
            self.worker.wait()
            self.worker = None

    @pyqtSlot(str, list)
    def _on_loaded(self, path, keyframes):
        # Results for the previous video may still be waiting in the signal queue
        if self.worker is not None and path == self.worker.path:
            self.loaded.emit(keyframes)
