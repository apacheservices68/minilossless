# Author: Banh Vinh (@apacheservices68)
"""Loads the video into a tab's player only when that tab is opened, with a spinner until it is ready."""
import math
import time

from PyQt6.QtCore import QEvent, QObject, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtMultimedia import QMediaPlayer
from PyQt6.QtWidgets import QWidget

from app.core.i18n import _

LOAD_TIMEOUT_MS = 10000
SPINNER_STEP_MS = 1000  # the spinner stays up for a whole number of seconds, at least one
READY_STATUSES = (QMediaPlayer.MediaStatus.LoadedMedia, QMediaPlayer.MediaStatus.BufferedMedia,
                  QMediaPlayer.MediaStatus.EndOfMedia)


def spinner_rest_ms(elapsed_ms: float) -> float:
    """How much longer the spinner stays up: the total is the next whole second, and one second at least."""
    total = max(SPINNER_STEP_MS, math.ceil(elapsed_ms / SPINNER_STEP_MS) * SPINNER_STEP_MS)
    return total - elapsed_ms


class LoadingOverlay(QWidget):
    """A turning arc over the whole tab; it swallows the mouse so nothing is clicked while the video loads."""

    def __init__(self, tab: QWidget):
        super().__init__(tab)
        self._angle = 0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._turn)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        tab.installEventFilter(self)
        self.hide()

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Resize and self.isVisible():
            self.setGeometry(self.parentWidget().rect())
        return False

    def start(self):
        self.setGeometry(self.parentWidget().rect())
        self.raise_()
        self.show()
        self._timer.start(40)

    def stop(self):
        self._timer.stop()
        self.hide()

    def _turn(self):
        self._angle = (self._angle + 30) % 360
        self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor(255, 255, 255, 150))
        size = min(self.width(), self.height(), 120) * 0.5
        box = QRectF(self.width() / 2 - size / 2, self.height() / 2 - size / 2, size, size)
        painter.setPen(QPen(QColor(230, 90, 40), 6, cap=Qt.PenCapStyle.RoundCap))
        painter.drawArc(box, -self._angle * 16, 100 * 16)
        painter.setPen(QColor(80, 80, 80))
        painter.drawText(self.rect().adjusted(0, int(size) + 20, 0, 0), Qt.AlignmentFlag.AlignHCenter
                         | Qt.AlignmentFlag.AlignVCenter, _("Loading video..."))

    def mousePressEvent(self, event):
        event.accept()

    def mouseReleaseEvent(self, event):
        event.accept()

    def wheelEvent(self, event):
        event.accept()


class LazyPlayers(QObject):
    """
    12072026 Every tab has its own QMediaPlayer, and each one costs about 25 threads and 140 MB once it holds the
    video. Only the tab that is open gets the video at once; another tab gets it the first time it is opened (or
    when it still holds an older video), with a spinner until the player has the full data. A tab that already has
    the current video is left alone. A tab provides load_player(path) and returns its QMediaPlayer.
    """

    def __init__(self, main_window, tabs: list):
        super().__init__(main_window)
        self.main_window = main_window
        self.tabs = list(tabs)
        self.loaded = {}  # tab -> path its player was given
        self.overlays = {tab: LoadingOverlay(tab) for tab in self.tabs}
        self._watch = {}  # tab -> (player, handler, timer)
        self._pads = set()  # tabs whose video is loaded and whose spinner is only waiting for its last second

    def forget_all(self):
        """The workspace was reset: every player is empty again."""
        for tab in list(self._watch):
            self._finish(tab)
        self.loaded.clear()

    def is_loaded(self, tab) -> bool:
        path = self.main_window.selected_video_path
        return bool(path) and self.loaded.get(tab) == path

    def ensure(self, tab, spinner: bool = True):
        path = self.main_window.selected_video_path
        if not path or tab not in self.overlays or self.is_loaded(tab):
            return
        player = tab.load_player(path)
        self.loaded[tab] = path
        if spinner and player is not None:
            self._wait(tab, player)

    def _padding(self, tab) -> bool:
        return tab in self._pads

    def _ready(self, player) -> bool:
        return player.mediaStatus() in READY_STATUSES and player.duration() > 0

    def _wait(self, tab, player):
        self._finish(tab)
        self.overlays[tab].start()
        started = time.monotonic()
        timer = QTimer(self)
        timer.setSingleShot(True)

        def check(*_args):
            if tab not in self._watch:
                return
            if player.mediaStatus() == QMediaPlayer.MediaStatus.InvalidMedia:
                self.main_window.log(_("The video could not be loaded into this tab."))
                self._finish(tab)
            elif self._ready(player) and not self._padding(tab):
                # 12072026 Loaded: keep the spinner up until the next whole second
                elapsed_ms = (time.monotonic() - started) * 1000
                rest = spinner_rest_ms(elapsed_ms)
                timer.stop()
                timer.timeout.disconnect()
                timer.timeout.connect(lambda: self._finish(tab))
                timer.start(int(rest))
                self._pads.add(tab)

        def timeout():
            self.main_window.log(_("Loading the video into this tab took too long."))
            self._finish(tab)

        player.mediaStatusChanged.connect(check)
        player.durationChanged.connect(check)
        timer.timeout.connect(timeout)
        timer.start(LOAD_TIMEOUT_MS)
        self._watch[tab] = (player, check, timer)

    def _finish(self, tab):
        self._pads.discard(tab)
        watch = self._watch.pop(tab, None)
        if watch:
            player, check, timer = watch
            timer.stop()
            timer.deleteLater()
            for signal in (player.mediaStatusChanged, player.durationChanged):
                try:
                    signal.disconnect(check)
                except TypeError:
                    pass
        self.overlays[tab].stop()
