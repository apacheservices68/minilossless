# Author: Banh Vinh (@apacheservices68)
"""The red frame that marks the area to pixelate on the preview: drag it, pull a corner to resize it, drag just outside
a corner to turn it."""
import math

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QGraphicsItem

from app.ui.overlay.overlay_item import OverlayItem

MIN_SIZE = 8.0
HANDLE = 14.0  # corner square, in scene units
ROTATE_REACH = 36.0  # 12222026 distance from a corner, outside the frame, where dragging turns it
ROTATE_STEP = 15.0  # degrees, with Shift
FRAME_COLOR = "#ff2a2a"


class PixelateOverlayItem(OverlayItem, QGraphicsItem):
    """12072026 Only a frame on the preview; the pixelation itself is made by FFmpeg in the export."""

    kind = "pixelate"

    def __init__(self, width: float = 320.0, height: float = 180.0):
        super().__init__()
        self._w = max(MIN_SIZE, float(width))
        self._h = max(MIN_SIZE, float(height))
        self._corner = None  # index of the corner being dragged: 0 top-left, 1 top-right, 2 bottom-right, 3 bottom-left
        self._turn = None  # 12222026 while turning: (last mouse direction, angle without the Shift steps), degrees
        self._anchor = QPointF()  # the corner opposite to the one being dragged, in scene coordinates
        self.setFlags(QGraphicsItem.GraphicsItemFlag.ItemIsMovable | QGraphicsItem.GraphicsItemFlag.ItemIsSelectable
                      | QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges)
        self.setTransformOriginPoint(self._w / 2, self._h / 2)
        self.setAcceptHoverEvents(True)

    # ---- the area ----
    def rect_values(self) -> dict:
        return {"x": float(self.pos().x()), "y": float(self.pos().y()), "w": self._w, "h": self._h,
                "angle": float(self.rotation())}

    def set_rect(self, x: float, y: float, w: float, h: float, angle: float = None) -> None:
        """x, y, w, h: the area before it is turned around its centre. `angle` None keeps the angle it has."""
        self.prepareGeometryChange()
        self._w, self._h = max(MIN_SIZE, float(w)), max(MIN_SIZE, float(h))
        self.setTransformOriginPoint(self._w / 2, self._h / 2)
        if angle is not None:
            self.setRotation(float(angle))
        self.setPos(x, y)
        self.update()

    def _corners(self) -> list:
        return [QPointF(0, 0), QPointF(self._w, 0), QPointF(self._w, self._h), QPointF(0, self._h)]

    def _corner_at(self, point: QPointF):
        for index, corner in enumerate(self._corners()):
            if abs(point.x() - corner.x()) <= HANDLE and abs(point.y() - corner.y()) <= HANDLE:
                return index
        return None

    def _turns_at(self, point: QPointF) -> bool:
        """Whether `point` is just outside a corner, where dragging turns the area."""
        if QRectF(0, 0, self._w, self._h).contains(point) or self._corner_at(point) is not None:
            return False
        return any(math.hypot(point.x() - c.x(), point.y() - c.y()) <= ROTATE_REACH for c in self._corners())

    def _direction(self, scene_point: QPointF) -> float:
        center = self.mapToScene(QPointF(self._w / 2, self._h / 2))
        return math.degrees(math.atan2(scene_point.y() - center.y(), scene_point.x() - center.x()))

    # ---- drawing ----
    def boundingRect(self) -> QRectF:
        margin = ROTATE_REACH
        return QRectF(-margin, -margin, self._w + 2 * margin, self._h + 2 * margin)

    def shape(self):
        path = QPainterPath()
        path.setFillRule(Qt.FillRule.WindingFill)
        path.addRect(QRectF(-HANDLE, -HANDLE, self._w + 2 * HANDLE, self._h + 2 * HANDLE))
        if self.isSelected():
            for corner in self._corners():
                path.addEllipse(corner, ROTATE_REACH, ROTATE_REACH)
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
    def hoverMoveEvent(self, event):
        if self.isSelected() and self._turns_at(event.pos()):
            self.setCursor(Qt.CursorShape.CrossCursor)
        else:
            self.unsetCursor()
        super().hoverMoveEvent(event)

    def mousePressEvent(self, event):
        self._corner = self._corner_at(event.pos())
        if self._corner is not None:
            self._anchor = self.mapToScene(self._corners()[(self._corner + 2) % 4])
            event.accept()
            return
        if (event.button() == Qt.MouseButton.LeftButton and self.isSelected()
                and self._turns_at(event.pos())):
            self._turn = (self._direction(event.scenePos()), self.rotation())
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._turn is not None:
            last, angle = self._turn
            now = self._direction(event.scenePos())
            # The short way round: the angle keeps counting past 180, so keyframes glide the way it was dragged
            angle += (now - last + 180.0) % 360.0 - 180.0
            self._turn = (now, angle)
            snap = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
            self.setRotation(round(angle / ROTATE_STEP) * ROTATE_STEP if snap else angle)
            return
        if self._corner is None:
            super().mouseMoveEvent(event)
            return
        # The opposite corner stays put; width and height are measured along the turned sides
        point, anchor = event.scenePos(), self._anchor
        theta = math.radians(self.rotation())
        dx, dy = point.x() - anchor.x(), point.y() - anchor.y()
        width = abs(dx * math.cos(theta) + dy * math.sin(theta))
        height = abs(-dx * math.sin(theta) + dy * math.cos(theta))
        center_x, center_y = (point.x() + anchor.x()) / 2, (point.y() + anchor.y()) / 2
        self.set_rect(center_x - width / 2, center_y - height / 2, width, height)

    def mouseReleaseEvent(self, event):
        if self._corner is None and self._turn is None:
            super().mouseReleaseEvent(event)
        else:
            self._corner = self._turn = None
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
        self.set_rect(values["x"], values["y"], values["w"], values["h"], values["angle"])
