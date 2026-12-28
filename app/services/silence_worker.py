# Author: Banh Vinh (@apacheservices68)
"""14122026 Find the parts of a video that have speech, so the silent parts between them can be cut out."""
import os

from PyQt6.QtCore import QThread, pyqtSignal

from app.core import audio_constants as const
from app.core.i18n import _
from app.core.process_control import Job


def speech_segments(intervals: list, duration: float = 0.0) -> list:
    """Keep the intervals as segments: drop empty ones, clip to the video length, sort by start."""
    segments = []
    for item in intervals:
        start = max(0.0, float(item["start"]))
        end = float(item["end"])
        if duration > 0:
            end = min(end, duration)
        if end - start > 0.001:
            segments.append({"start": start, "end": end})
    segments.sort(key=lambda segment: segment["start"])
    return segments


class SilenceWorker(QThread):
    log_signal = pyqtSignal(str)
    finished_signal = pyqtSignal(list)  # segments with speech
    error_signal = pyqtSignal(str)

    def __init__(self, video_path: str, min_silence: float, margin: float, duration: float = 0.0, parent=None):
        super().__init__(parent)
        self.video_path = video_path
        self.min_silence = min_silence
        self.margin = margin
        self.duration = duration
        self.job = Job()

    def cancel(self):
        """12272026 Stops FFmpeg and the speech search (process_control.check_current), so closing the app is quick."""
        self.job.cancel()

    def run(self):
        with self.job.running():
            try:
                self._find()
            except Exception as e:
                if not self.job.cancelled:
                    self.error_signal.emit(str(e))

    def _find(self):
        # Imported here: AudioService loads the VAD model, which the app should not do at start-up
        from app.services.audio_service import AudioService
        service = AudioService()
        self.log_signal.emit(_("Looking for speech in the audio track..."))
        audio_file = service.extract_audio(self.video_path)
        try:
            self.job.check()
            if not audio_file:
                self.error_signal.emit(_("Cannot read the audio of this video (does it have an audio track?)."))
                return
            intervals = service.find_speech_intervals(
                audio_file, const.THRESHOLD_DEFAULT, const.DURATION_DEFAULT,
                # 14122026 The margin is added on both sides first, so the gap that decides a cut is what is left of the silence
                padding=self.margin, min_gap=max(0.0, self.min_silence - 2 * self.margin),
            )
            self.job.check()
            self.finished_signal.emit(speech_segments(intervals, self.duration))
        finally:
            if audio_file and os.path.exists(audio_file):
                try:
                    os.remove(audio_file)
                except OSError:
                    pass
