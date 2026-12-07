# Author: Banh Vinh (@apacheservices68)
from PyQt6.QtCore import QPointF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPen, QPolygonF
from PyQt6.QtWidgets import QWidget

MARGIN = 12
SNAP_PIXELS = 7


class KeyframeBar(QWidget):
    """
    12062026 A thin timeline for the selected layer, like the keyframe bar in Kdenlive: one diamond per keyframe,
    a band for the time the layer is visible, and the playhead. Click or drag to move the playhead.
    """

    seek_requested = pyqtSignal(int)  # milliseconds

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(40)
        self._duration_ms = 0
        self._times = []  # keyframe times, seconds
        self._position_ms = 0
        self._visible_from = 0.0
        self._visible_to = None
        self._enabled_layer = False

    def set_data(self, duration_ms, times, position_ms, visible_from=0.0, visible_to=None, has_layer=True):
        self._duration_ms = max(0, int(duration_ms))
        self._times = list(times)
        self._position_ms = int(position_ms)
        self._visible_from = visible_from
        self._visible_to = visible_to
        self._enabled_layer = has_layer
        self.update()

    # ---- geometry ----
    def x_of(self, seconds: float) -> float:
        usable = max(1, self.width() - 2 * MARGIN)
        if self._duration_ms <= 0:
            return float(MARGIN)
        return MARGIN + min(1.0, max(0.0, seconds * 1000 / self._duration_ms)) * usable

    def ms_at(self, x: float) -> int:
        usable = max(1, self.width() - 2 * MARGIN)
        return int(min(1.0, max(0.0, (x - MARGIN) / usable)) * self._duration_ms)

    def snapped_ms(self, x: float) -> int:
        """The time of a diamond when the click is close to it, so a keyframe can be reached exactly."""
        for seconds in self._times:
            if abs(self.x_of(seconds) - x) <= SNAP_PIXELS:
                return int(round(seconds * 1000))
        return self.ms_at(x)

    # ---- painting ----
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        middle = self.height() * 0.55
        painter.setPen(QPen(QColor("#888888"), 1))
        painter.drawLine(QPointF(MARGIN, middle), QPointF(self.width() - MARGIN, middle))
        if self._enabled_layer and self._duration_ms > 0:
            end = self._visible_to if self._visible_to is not None else self._duration_ms / 1000.0
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(45, 140, 220, 200))
            left, right = self.x_of(self._visible_from), self.x_of(end)
            painter.drawRoundedRect(QPointF(left, middle + 5).toPoint().x(), int(middle + 5),
                                    max(2, int(right - left)), 5, 2, 2)
            for seconds in self._times:
                on_it = abs(seconds * 1000 - self._position_ms) <= 20
                self._diamond(painter, self.x_of(seconds), middle - 4, QColor("#ff3b30") if on_it else QColor("#ffffff"))
        # The playhead
        x = self.x_of(self._position_ms / 1000.0)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#e8e8e8"))
        painter.drawPolygon(QPolygonF([QPointF(x - 6, self.height() - 12), QPointF(x + 6, self.height() - 12),
                                       QPointF(x, self.height() - 2)]))

    @staticmethod
    def _diamond(painter, x, y, color):
        painter.setPen(QPen(QColor("#222222"), 1))
        painter.setBrush(color)
        painter.drawPolygon(QPolygonF([QPointF(x, y - 7), QPointF(x + 6, y), QPointF(x, y + 7), QPointF(x - 6, y)]))

    # ---- mouse ----
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.seek_requested.emit(self.snapped_ms(event.position().x()))

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.MouseButton.LeftButton:
            self.seek_requested.emit(self.snapped_ms(event.position().x()))
