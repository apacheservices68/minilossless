# Author: Banh Vinh (@apacheservices68)
"""The red frame that marks the area to pixelate on the preview: drag it, pull a corner to resize it."""
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QGraphicsItem

from app.ui.overlay.overlay_item import OverlayItem

MIN_SIZE = 8.0
HANDLE = 14.0  # corner square, in scene units
FRAME_COLOR = "#ff2a2a"


class PixelateOverlayItem(OverlayItem, QGraphicsItem):
    """12072026 Only a frame on the preview; the pixelation itself is made by FFmpeg in the export."""

    kind = "pixelate"

    def __init__(self, width: float = 320.0, height: float = 180.0):
        super().__init__()
        self._w = max(MIN_SIZE, float(width))
        self._h = max(MIN_SIZE, float(height))
        self._corner = None  # index of the corner being dragged: 0 top-left, 1 top-right, 2 bottom-right, 3 bottom-left
        self._anchor = QPointF()  # the corner opposite to the one being dragged, in scene coordinates
        self.setFlags(QGraphicsItem.GraphicsItemFlag.ItemIsMovable | QGraphicsItem.GraphicsItemFlag.ItemIsSelectable
                      | QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges)

    # ---- the area ----
    def rect_values(self) -> dict:
        return {"x": float(self.pos().x()), "y": float(self.pos().y()), "w": self._w, "h": self._h}

    def set_rect(self, x: float, y: float, w: float, h: float) -> None:
        self.prepareGeometryChange()
        self._w, self._h = max(MIN_SIZE, float(w)), max(MIN_SIZE, float(h))
        self.setPos(x, y)
        self.update()

    def _corners(self) -> list:
        return [QPointF(0, 0), QPointF(self._w, 0), QPointF(self._w, self._h), QPointF(0, self._h)]

    def _corner_at(self, point: QPointF):
        for index, corner in enumerate(self._corners()):
            if abs(point.x() - corner.x()) <= HANDLE and abs(point.y() - corner.y()) <= HANDLE:
                return index
        return None

    # ---- drawing ----
    def boundingRect(self) -> QRectF:
        margin = HANDLE
        return QRectF(-margin, -margin, self._w + 2 * margin, self._h + 2 * margin)

    def shape(self):
        path = QPainterPath()
        path.addRect(self.boundingRect())
        return path

    def paint(self, painter, option, widget=None):
        color = QColor(FRAME_COLOR)
        pen = QPen(color, 2)
        pen.setCosmetic(True)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(QRectF(0, 0, self._w, self._h))
        painter.setBrush(color)
        half = HANDLE / 2
        for corner in self._corners():
            painter.drawRect(QRectF(corner.x() - half / 2, corner.y() - half / 2, half, half))
        font = QFont()
        font.setPixelSize(16)
        painter.setFont(font)
        painter.setPen(color)
        painter.drawText(QRectF(HANDLE, HANDLE / 2, max(0.0, self._w - 2 * HANDLE), 24),
                         Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                         f"{int(round(self._w))}x{int(round(self._h))}")

    # ---- mouse ----
    def mousePressEvent(self, event):
        self._corner = self._corner_at(event.pos())
        if self._corner is not None:
            self._anchor = self.mapToScene(self._corners()[(self._corner + 2) % 4])
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._corner is None:
            super().mouseMoveEvent(event)
            return
        point, anchor = event.scenePos(), self._anchor
        left, right = sorted((point.x(), anchor.x()))
        top, bottom = sorted((point.y(), anchor.y()))
        self.set_rect(left, top, right - left, bottom - top)

    def mouseReleaseEvent(self, event):
        if self._corner is None:
            super().mouseReleaseEvent(event)
        else:
            self._corner = None
        self.notify_changed()

    # ---- OverlayItem ----
    def list_label(self) -> str:
        return "Pixelate"

    def paint_overlay(self, painter: QPainter) -> None:
        """Nothing: the area is made by an FFmpeg filter, it is not part of the drawn overlay."""

    def to_state(self) -> dict:
        return self.rect_values()

    def editor_properties(self) -> dict:
        return self.rect_values()

    def apply_properties(self, properties: dict) -> None:
        values = {**self.rect_values(), **properties}
        self.set_rect(values["x"], values["y"], values["w"], values["h"])
