# Author: Banh Vinh (@apacheservices68)
"""Photoshop-style free transform handles for any item that exposes four movable corners."""
import math
from dataclasses import dataclass
from typing import List, Optional

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QPainterPath, QPen, QPolygonF
from PyQt6.QtWidgets import QGraphicsItem

from app.ui.overlay import quad_geometry as geometry

CORNER, EDGE, ROTATE, BODY = "corner", "edge", "rotate", "body"


@dataclass(frozen=True)
class Hit:
    kind: str
    index: int = 0  # corner 0-3 (TL, TR, BR, BL) or edge 0-3 (top, right, bottom, left)


@dataclass
class _Drag:
    hit: Hit
    press: QPointF
    start: geometry.Quad
    moved: bool = False


class TransformBox(QGraphicsItem):
    """Handles drawn over a selected item, as the child of the item it edits.

    The target must offer `quad()`, `set_quad(quad) -> bool`, `isSelected()` and `notify_changed()`,
    with its corners in its own coordinates (the item sits at the scene origin, without a transform).

    Mouse use:
      - drag the body: move
      - drag a corner: resize, keeping the proportions (Shift: free; Ctrl: move only that corner)
      - drag an edge: stretch (Ctrl+Shift: skew)
      - drag just outside a corner: rotate (Shift: steps of 15 degrees)
    """

    HANDLE_PX = 10      # drawn size of a handle, on screen
    GRAB_PX = 8         # distance from a handle that still grabs it
    ROTATE_PX = 28      # distance outside a corner where dragging rotates
    ROTATE_STEP = math.radians(15)
    # 12062026 Bounds must not depend on the zoom of the view, because Qt caches them
    MARGIN = 300.0

    def __init__(self, target):
        super().__init__(target)
        self._target = target
        self._drag: Optional[_Drag] = None
        self.setAcceptHoverEvents(True)
        self.setAcceptedMouseButtons(Qt.MouseButton.LeftButton)

    def sync(self) -> None:
        """Call after the corners or the selection of the target changed."""
        self.prepareGeometryChange()
        self.update()

    # --- Geometry on screen ---
    def _scale(self) -> float:
        scene = self.scene()
        views = scene.views() if scene else []
        return abs(views[0].transform().m11()) or 1.0 if views else 1.0

    def _edge_midpoint(self, quad, edge: int) -> QPointF:
        return geometry.midpoint(quad[edge], quad[(edge + 1) % 4])

    def boundingRect(self) -> QRectF:
        return QPolygonF(self._target.quad()).boundingRect().adjusted(
            -self.MARGIN, -self.MARGIN, self.MARGIN, self.MARGIN)

    def shape(self) -> QPainterPath:
        quad = self._target.quad()
        path = QPainterPath()
        path.addPolygon(QPolygonF(quad))
        path.closeSubpath()
        if self._target.isSelected():
            scale = self._scale()
            for corner in quad:
                path.addEllipse(corner, self.ROTATE_PX / scale, self.ROTATE_PX / scale)
            for edge in range(4):
                path.addEllipse(self._edge_midpoint(quad, edge), self.GRAB_PX / scale, self.GRAB_PX / scale)
        return path

    def paint(self, painter, option, widget=None):
        if not self._target.isSelected():
            return
        quad = self._target.quad()
        scale = self._scale()

        outline = QPen(QColor("cyan"), 1.5, Qt.PenStyle.DashLine)
        outline.setCosmetic(True)
        painter.setPen(outline)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPolygon(QPolygonF(quad))

        handle_pen = QPen(QColor("#1b1b1b"), 1.0)
        handle_pen.setCosmetic(True)
        painter.setPen(handle_pen)
        painter.setBrush(QColor("white"))
        size = self.HANDLE_PX / scale
        points = quad + [self._edge_midpoint(quad, edge) for edge in range(4)]
        for point in points:
            painter.drawRect(QRectF(point.x() - size / 2, point.y() - size / 2, size, size))

    # --- Which part is under the mouse ---
    def hit_test(self, point: QPointF) -> Optional[Hit]:
        quad = self._target.quad()
        inside = QPolygonF(quad).containsPoint(point, Qt.FillRule.WindingFill)
        if self._target.isSelected():
            scale = self._scale()
            grab = self.GRAB_PX / scale
            for index, corner in enumerate(quad):
                if geometry.length(point - corner) <= grab:
                    return Hit(CORNER, index)
            for edge in range(4):
                if geometry.length(point - self._edge_midpoint(quad, edge)) <= grab:
                    return Hit(EDGE, edge)
            if not inside:
                for index, corner in enumerate(quad):
                    if geometry.length(point - corner) <= self.ROTATE_PX / scale:
                        return Hit(ROTATE, index)
        return Hit(BODY) if inside else None

    # --- Mouse ---
    def hoverMoveEvent(self, event):
        hit = self.hit_test(event.pos())
        self.setCursor(self._cursor_for(hit)) if hit else self.unsetCursor()
        super().hoverMoveEvent(event)

    def hoverLeaveEvent(self, event):
        self.unsetCursor()
        super().hoverLeaveEvent(event)

    @staticmethod
    def _cursor_for(hit: Hit):
        if hit.kind == CORNER:
            return Qt.CursorShape.SizeFDiagCursor if hit.index % 2 == 0 else Qt.CursorShape.SizeBDiagCursor
        if hit.kind == EDGE:
            return Qt.CursorShape.SizeVerCursor if hit.index % 2 == 0 else Qt.CursorShape.SizeHorCursor
        if hit.kind == ROTATE:
            return Qt.CursorShape.CrossCursor
        return Qt.CursorShape.SizeAllCursor

    def mousePressEvent(self, event):
        hit = self.hit_test(event.pos())
        if hit is None:
            event.ignore()
            return
        if not self._target.isSelected():
            self.scene().clearSelection()
            self._target.setSelected(True)
        self._drag = _Drag(hit, event.pos(), self._target.quad())
        event.accept()

    def mouseMoveEvent(self, event):
        if self._drag is None:
            return
        quad = self.transformed_quad(self._drag.hit, self._drag.start, self._drag.press,
                                     event.pos(), event.modifiers())
        if quad is not None and self._target.set_quad(quad):
            self._drag.moved = True

    def mouseReleaseEvent(self, event):
        drag, self._drag = self._drag, None
        if drag is not None and drag.moved:
            self._target.notify_changed()

    # --- The transforms ---
    def transformed_quad(self, hit: Hit, start: geometry.Quad, press: QPointF, point: QPointF,
                         modifiers) -> Optional[geometry.Quad]:
        """The quad after dragging `hit` from `press` to `point`, or None when nothing sensible results."""
        delta = point - press
        shift = bool(modifiers & Qt.KeyboardModifier.ShiftModifier)
        ctrl = bool(modifiers & Qt.KeyboardModifier.ControlModifier)
        if hit.kind == BODY:
            return geometry.translate(start, delta)
        if hit.kind == ROTATE:
            return self._rotated(start, press, point, shift)
        if hit.kind == CORNER:
            return self._corner_dragged(start, hit.index, delta, shift, ctrl)
        if hit.kind == EDGE:
            return self._skewed(start, hit.index, delta) if ctrl and shift \
                else self._stretched(start, hit.index, delta)
        return None

    def _rotated(self, start, press, point, snap) -> geometry.Quad:
        center = geometry.centroid(start)
        angle = (math.atan2(point.y() - center.y(), point.x() - center.x())
                 - math.atan2(press.y() - center.y(), press.x() - center.x()))
        if snap:
            angle = round(angle / self.ROTATE_STEP) * self.ROTATE_STEP
        return geometry.rotate(start, center, angle)

    def _corner_dragged(self, start, index, delta, free, distort) -> Optional[geometry.Quad]:
        corner, opposite = start[index], start[(index + 2) % 4]
        target = corner + delta
        if distort:
            moved = list(start)
            moved[index] = target
            return moved
        if free:
            return self._scaled_in_axes(start, opposite, corner, target, scale_u=True, scale_v=True)
        diagonal = corner - opposite
        squared = geometry.dot(diagonal, diagonal)
        factor = geometry.dot(target - opposite, diagonal) / squared if squared else 0.0
        return geometry.scale_uniform(start, opposite, factor) if factor > 0 else None

    def _stretched(self, start, edge, delta) -> Optional[geometry.Quad]:
        anchor = self._edge_midpoint(start, (edge + 2) % 4)
        grabbed = self._edge_midpoint(start, edge)
        vertical = edge % 2 == 0  # top and bottom edges change the height
        return self._scaled_in_axes(start, anchor, grabbed, grabbed + delta,
                                    scale_u=not vertical, scale_v=vertical)

    @staticmethod
    def _scaled_in_axes(start, anchor, grabbed, target, scale_u, scale_v) -> Optional[geometry.Quad]:
        u, v = geometry.axes(start)
        before = geometry.coordinates_in(grabbed - anchor, u, v)
        after = geometry.coordinates_in(target - anchor, u, v)
        if before is None or after is None:
            return None
        factors = [after[i] / before[i] if flag and abs(before[i]) > 1e-9 else 1.0
                   for i, flag in enumerate((scale_u, scale_v))]
        if min(factors) <= 0:
            return None
        return geometry.scale_axes(start, anchor, u, v, factors[0], factors[1])

    @staticmethod
    def _skewed(start, edge, delta) -> geometry.Quad:
        first, second = edge, (edge + 1) % 4
        direction = geometry.unit(start[second] - start[first])
        shift = direction * geometry.dot(delta, direction)
        skewed = list(start)
        skewed[first] = start[first] + shift
        skewed[second] = start[second] + shift
        return skewed
