# Author: Banh Vinh (@apacheservices68)
"""Background job for preview_service."""
from PyQt6.QtCore import QThread, pyqtSignal

from app.services import preview_service


class PreviewWorker(QThread):
    progress = pyqtSignal(int)
    finished_signal = pyqtSignal(bool, str)  # success, preview path or error text (empty when cancelled)

    def __init__(self, path: str):
        super().__init__()
        self.path = path
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def run(self):
        try:
            output = preview_service.build_preview(self.path, self.progress.emit, lambda: self._cancelled)
        except preview_service.PreviewCancelled:
            self.finished_signal.emit(False, "")
        except Exception as error:
            self.finished_signal.emit(False, str(error))
        else:
            self.finished_signal.emit(True, output)
