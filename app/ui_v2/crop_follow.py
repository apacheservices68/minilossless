# Author: Banh Vinh (@apacheservices68)
"""
12222026 The "Follow face" button of the Crop page. One search finds the face in the whole video; from then on the camera
path is worked out again, at once, whenever the box changes: a new size keeps the face in the middle, and dragging the
box changes where in it the face is. The preview shows the box moving; the export uses the same path.
"""
import time

from PyQt6.QtCore import QCoreApplication, QObject, QRect, QTimer, pyqtSignal
from PyQt6.QtMultimedia import QMediaPlayer

from app.core.i18n import _
from app.services.crop_follow_service import Camera
from app.services.crop_follow_worker import CropFaceSearchWorker

TICK_MS = 33
LONGEST_GUESS = 0.25  # seconds; the player tells its position only a few times per second


class FacePath:
    """What a search found. Compared by identity: an undo step holds it, and it can be large."""

    def __init__(self, runs):
        self.runs = runs

    def __deepcopy__(self, _memo):
        return self


class CropFollow(QObject):
    changed = pyqtSignal()  # started, stopped, or another framing

    def __init__(self, page):
        super().__init__(page)
        self.page = page
        self.button = page.right_layout.follow_button
        self.overlay = page.overlay_widget
        self.player = page.main_window.engine.player
        self.worker = None
        self.path = None
        self.camera = None
        self.offset = (0, 0)
        self._showing = False  # the box is being set by the camera, not by the user
        self._told = (0.0, time.perf_counter())  # last position from the player, and when it came
        self.timer = QTimer(self)
        self.timer.setInterval(TICK_MS)
        self.timer.timeout.connect(self.show_box)
        self.button.clicked.connect(self.on_clicked)
        self.overlay.crop_rect_changed.connect(self.on_box_changed)
        self.overlay.drag_finished.connect(self.on_drag_finished)
        self.player.positionChanged.connect(self.on_position)
        self.player.playbackStateChanged.connect(self.on_state)
        QCoreApplication.instance().aboutToQuit.connect(self.stop)

    @property
    def active(self) -> bool:
        return self.camera is not None

    # ----- the button -----
    def on_clicked(self):
        if self.worker is not None or self.active:
            self.stop()
        else:
            self.search()
        self.refresh_button()

    def search(self):
        page, size, box = self.page, self.page.picture_size(), self.overlay.crop_rect
        if not page.current_video_path or not size:
            page.log_message.emit(_("Please select a video file first."))
            return
        if page.crop_worker is not None and page.crop_worker.isRunning():
            return
        if box.width() >= size[0] and box.height() >= size[1]:
            page.log_message.emit(_("The crop box is as large as the picture: choose a ratio or make it smaller first."))
            return
        center = (box.x() + box.width() / 2, box.y() + box.height() / 2)
        self.worker = CropFaceSearchWorker(page.current_video_path, self.now(), center, size)
        self.worker.progress.connect(self.on_progress)
        self.worker.finished_signal.connect(self.on_found)
        page.right_layout.process_button.setEnabled(False)
        page.log_message.emit(_("Looking for the face..."))
        self.worker.start()

    def on_progress(self, percent):
        if self.worker is not None:
            self.button.setText(_("Stop {percent}%").format(percent=percent))

    def on_found(self):
        # The signal of a search that was stopped may still arrive
        if self.worker is None or not self.worker.done:
            return
        worker = self.drop_worker()
        if worker.error:
            self.page.log_message.emit(_("The crop box does not follow a face: {error}").format(error=worker.error))
        else:
            self.path, self.offset = FacePath(worker.runs), (0, 0)
            self.make_camera()
            self.page.log_message.emit(
                _("The crop box follows the face. Play the video to check it; drag the box to change where the face is."))
        self.refresh_button()

    def drop_worker(self):
        worker, self.worker = self.worker, None
        if worker is not None:
            worker.wait()
            self.page.right_layout.process_button.setEnabled(True)
        return worker

    def stop(self):
        """Back to a box that stands still, at the place it is now."""
        if self.worker is not None:
            self.worker.cancel()
            self.drop_worker()
        self.timer.stop()
        self.camera, self.path = None, None
        self.refresh_button()
        self.changed.emit()

    def resume(self, path: FacePath, size: tuple, offset: tuple):
        """Follow a path found before, with this size and framing of the box (undo and redo)."""
        self.path, self.offset, self.camera = path, offset, None
        self.page.show_box(self.overlay.crop_rect.x(), self.overlay.crop_rect.y(), *size)
        self.make_camera()
        self.refresh_button()

    def refresh_button(self):
        self.button.setChecked(self.worker is not None or self.active)
        if self.worker is None:
            self.button.setText(_("Follow face"))

    # ----- the camera -----
    def make_camera(self):
        box, size = self.overlay.crop_rect, self.page.picture_size()
        even = tuple(max(2, side - side % 2) for side in (box.width(), box.height()))  # H.264 needs even sides
        self.camera = Camera(self.path.runs, even, size, self.offset)
        self.show_box()
        self.on_state(self.player.playbackState())
        self.changed.emit()

    def on_box_changed(self, _box):
        if self.active and not self._showing and not self.overlay.dragging:
            self.take_user_box()

    def on_drag_finished(self):
        if self.active:
            self.take_user_box()

    def take_user_box(self):
        box = self.overlay.crop_rect
        if (box.width(), box.height()) == self.camera.size:
            x, y = self.camera.corner_at(self.now())
            if (box.x(), box.y()) == (x, y):
                return
            self.offset = (self.offset[0] + box.x() - x, self.offset[1] + box.y() - y)
        self.make_camera()

    def show_box(self):
        if not self.active or self.overlay.dragging:
            return
        box = QRect(*self.camera.corner_at(self.now()), *self.camera.size)
        if box != self.overlay.crop_rect:
            self._showing = True
            try:
                self.overlay.show_box(box)
            finally:
                self._showing = False

    # ----- time -----
    def now(self) -> float:
        """Seconds. Between two reports of the player the time that went by is added, so the box glides."""
        position, told_at = self._told
        if self.player.playbackState() != QMediaPlayer.PlaybackState.PlayingState:
            return self.player.position() / 1000
        return position + min(LONGEST_GUESS, time.perf_counter() - told_at) * self.page.main_window.engine.speed

    def on_position(self, position):
        self._told = (position / 1000, time.perf_counter())
        self.show_box()

    def on_state(self, state):
        self._told = (self.player.position() / 1000, time.perf_counter())
        if self.active and state == QMediaPlayer.PlaybackState.PlayingState:
            self.timer.start()
        else:
            self.timer.stop()
