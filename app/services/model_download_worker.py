# Author: Banh Vinh (@apacheservices68)
"""Background job for model_download_service."""
from PyQt6.QtCore import QThread, pyqtSignal

from app.services import model_download_service


class ModelDownloadWorker(QThread):
    progress = pyqtSignal(object, object)  # downloaded bytes, total bytes
    finished_signal = pyqtSignal(bool, str)  # success, error text (empty when cancelled)

    def __init__(self):
        super().__init__()
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def run(self):
        try:
            model_download_service.download_model(
                on_progress=self.progress.emit, is_cancelled=lambda: self._cancelled)
        except model_download_service.DownloadCancelled:
            self.finished_signal.emit(False, "")
        except Exception as error:
            self.finished_signal.emit(False, str(error))
        else:
            self.finished_signal.emit(True, "")
