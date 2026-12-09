# Author: Banh Vinh (@apacheservices68)
"""Background job for transcribe_service: speech to subtitle lines, off the UI thread."""
from PyQt6.QtCore import QThread, pyqtSignal

from app.core.i18n import _
from app.services import transcribe_service


class TranscribeWorker(QThread):
    progress = pyqtSignal(int)
    log_signal = pyqtSignal(str)
    finished_signal = pyqtSignal(bool, object)  # success, list of lines or an error text

    def __init__(self, video_path: str, model_path: str = "", hint: str = ""):
        super().__init__()
        self.video_path = video_path
        self.model_path = model_path
        self.hint = hint
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def run(self):
        try:
            lines = transcribe_service.transcribe(
                self.video_path, self.model_path, self.progress.emit, self.log_signal.emit, lambda: self._cancelled,
                self.hint)
        except transcribe_service.TranscribeCancelled:
            self.finished_signal.emit(False, _("Cancelled by user."))
            return
        except Exception as error:
            self.finished_signal.emit(False, str(error))
            return
        if not lines:
            self.finished_signal.emit(False, _("No speech was found in this video."))
            return
        self.progress.emit(100)
        self.finished_signal.emit(True, lines)
