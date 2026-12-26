# Author: Banh Vinh (@apacheservices68)
"""12262026 The renders that wait, run one at a time and are finished. It belongs to the window, not to the dialog."""
import os
import time

from PyQt6.QtCore import QObject, pyqtSignal

from app.core.i18n import _
from app.services.render_worker import RenderWorker

WAITING, RUNNING, DONE, FAILED, CANCELLED = "waiting", "running", "done", "failed", "cancelled"
STATE_NAMES = {WAITING: lambda: _("Waiting"), RUNNING: lambda: _("Rendering"), DONE: lambda: _("Finished"),
               FAILED: lambda: _("Failed"), CANCELLED: lambda: _("Cancelled")}


class RenderJob:
    def __init__(self, plan, play=False, open_folder=False):
        self.plan, self.play, self.open_folder = plan, play, open_folder
        self.state, self.percent, self.message = WAITING, 0, ""
        self.started = self.ended = None

    @property
    def is_over(self) -> bool:
        return self.state in (DONE, FAILED, CANCELLED)

    def seconds(self) -> float:
        return 0.0 if self.started is None else (self.ended or time.monotonic()) - self.started

    def seconds_left(self):
        """None until there is enough to tell."""
        if self.state != RUNNING or self.percent < 3:
            return None
        return self.seconds() * (100 - self.percent) / self.percent


class RenderQueue(QObject):
    changed = pyqtSignal()  # another job, or another state
    progressed = pyqtSignal(object)  # RenderJob
    finished = pyqtSignal(object)  # RenderJob
    log = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.jobs = []
        self.worker = None
        self.running = None
        self.closed = False

    def add(self, job: RenderJob):
        self.jobs.append(job)
        self.changed.emit()
        self.start_next()

    def writes_to(self, path: str) -> bool:
        """A job that is not over makes this file."""
        same = os.path.normcase(os.path.abspath(path))
        return any(not job.is_over and os.path.normcase(os.path.abspath(job.plan.output)) == same for job in self.jobs)

    def start_next(self):
        if self.worker is not None or self.closed:
            return
        job = next((job for job in self.jobs if job.state == WAITING), None)
        if job is None:
            return
        job.state, job.started, self.running = RUNNING, time.monotonic(), job
        worker = self.worker = RenderWorker(job.plan)
        worker.log_signal.connect(self.log)
        worker.progress.connect(self.on_progress)
        worker.finished_signal.connect(self.on_finished)
        self.log.emit(_("Render started: {path}").format(path=job.plan.output))
        self.changed.emit()
        worker.start()

    def on_progress(self, percent: int):
        if self.running is not None:
            self.running.percent = percent
            self.progressed.emit(self.running)

    def on_finished(self, success: bool, message: str):
        worker, job = self.worker, self.running
        worker.wait()  # the signal is emitted from inside run()
        self.worker = self.running = None
        worker.deleteLater()
        job.ended = time.monotonic()
        job.message = message
        if success:
            job.state, job.percent = DONE, 100
            self.log.emit(_("Render finished: {path}").format(path=message))
        elif worker.job.cancelled:
            job.state = CANCELLED
            self.log.emit(_("Render cancelled: {path}").format(path=job.plan.output))
        else:
            job.state = FAILED
            self.log.emit(_("Render failed: {error}").format(error=message))
        self.changed.emit()
        self.finished.emit(job)
        self.start_next()

    def abort(self, job: RenderJob):
        if job is self.running:
            self.worker.cancel()  # on_finished does the rest
        elif job.state == WAITING:
            job.state = CANCELLED
            self.changed.emit()

    def clean_up(self):
        self.jobs = [job for job in self.jobs if not job.is_over]
        self.changed.emit()

    def close(self):
        """The window closes: nothing more is started. The window itself cancels the job that runs."""
        self.closed = True
