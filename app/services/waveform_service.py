# Author: Banh Vinh (@apacheservices68)
"""
12222026 The loudness of a video along its time, for the waveform on the timeline. FFmpeg decodes the first audio track
to low-rate mono samples on a pipe and only the peak of each 10 ms is kept, so a long video needs little memory and
nothing is written to disk.
"""
import subprocess
import threading
import time

import numpy as np
from PyQt6.QtCore import QCoreApplication, QObject, QThread, pyqtSignal, pyqtSlot

from app.core.ffmpeg_config import FFMPEG_PATH

SAMPLE_RATE = 8000
PEAKS_PER_SECOND = 100
SAMPLES_PER_PEAK = SAMPLE_RATE // PEAKS_PER_SECOND
CHUNK_BYTES = SAMPLES_PER_PEAK * 2 * 500  # 5 seconds of 16-bit samples
UPDATE_EVERY = 0.7  # seconds between two partial results of a long video


def build_waveform_command(path: str) -> list:
    # first_pts=0: a track that starts later than the video gets silence in front, so the peaks match the timeline
    return [FFMPEG_PATH, "-v", "error", "-nostdin", "-threads", "2", "-i", path, "-map", "0:a:0", "-vn", "-sn", "-dn",
            "-af", "aresample=async=1:first_pts=0", "-ac", "1", "-ar", str(SAMPLE_RATE), "-f", "s16le", "-"]


def peaks_of(samples: bytes) -> np.ndarray:
    """The loudest sample of every 10 ms, from 0 to 1."""
    values = np.abs(np.frombuffer(samples[:len(samples) // 2 * 2], dtype="<i2").astype(np.float32)) / 32768.0
    if not len(values):
        return values
    return np.maximum.reduceat(values, np.arange(0, len(values), SAMPLES_PER_PEAK))


class WaveformWorker(QThread):
    loaded = pyqtSignal(str, object)  # video path, peaks so far (a long video sends several, each longer)

    def __init__(self, path: str):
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
                self._process = subprocess.Popen(build_waveform_command(self.path), stdout=subprocess.PIPE,
                                                 stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
            parts, sent = [], time.monotonic()
            with self._process.stdout as pipe:
                while chunk := pipe.read(CHUNK_BYTES):  # a buffered pipe: always whole peaks, except at the end
                    parts.append(peaks_of(chunk))
                    if not self._cancelled and time.monotonic() - sent > UPDATE_EVERY:
                        self.loaded.emit(self.path, np.concatenate(parts))
                        sent = time.monotonic()
            self._process.wait()
            if parts and not self._cancelled:  # no parts: a video without sound
                self.loaded.emit(self.path, np.concatenate(parts))
        except (OSError, ValueError) as error:
            print(f"[Waveform Error] {error}")

    def cancel(self):
        with self._lock:
            self._cancelled = True
            if self._process is not None and self._process.poll() is None:
                self._process.kill()


class WaveformLoader(QObject):
    """Keeps at most one worker, like KeyframeLoader: a new video cancels the running one."""

    loaded = pyqtSignal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.worker = None
        QCoreApplication.instance().aboutToQuit.connect(self.stop)

    def load(self, path: str):
        self.stop()
        self.worker = WaveformWorker(path)
        self.worker.loaded.connect(self._on_loaded)
        self.worker.start()

    @pyqtSlot()
    def stop(self):
        if self.worker is not None:
            self.worker.cancel()
            self.worker.wait()
            self.worker = None

    @pyqtSlot(str, object)
    def _on_loaded(self, path, peaks):
        # A result of the previous video may still wait in the signal queue
        if self.worker is not None and path == self.worker.path:
            self.loaded.emit(peaks)
