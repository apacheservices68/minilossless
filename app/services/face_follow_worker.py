# Author: Banh Vinh (@apacheservices68)
"""Background job for face_follow_service."""
from PyQt6.QtCore import QThread, pyqtSignal

from app.core.i18n import _
from app.core.process_control import Job, JobCancelled
from app.services import face_follow_service


class FaceFollowWorker(QThread):
    progress = pyqtSignal(int)
    finished_signal = pyqtSignal()  # the outcome is in `done`, `error`, `keyframes` and `path`

    def __init__(self, input_path: str, layer_id: str, start: float, end: float, center: tuple, frame_size: tuple):
        super().__init__()
        self.input_path = input_path
        self.layer_id = layer_id
        self.start_time = start
        self.end_time = end
        self.center = center
        self.frame_size = frame_size
        self.path = None
        self.keyframes = []
        self.done = False
        self.error = ""
        self.job = Job()

    def cancel(self):
        self.job.cancel()

    def run(self):
        try:
            self.path = face_follow_service.find_path(
                self.input_path, self.start_time, self.end_time, self.center, self.frame_size,
                self.progress.emit, self.job.check)
            self.keyframes = face_follow_service.keyframes_from(self.path)
        except JobCancelled:
            self.error = _("Cancelled by user.")
        except Exception as error:
            self.error = str(error) or type(error).__name__
        self.done = True
        self.finished_signal.emit()
