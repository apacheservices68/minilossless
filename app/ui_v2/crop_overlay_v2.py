# Author: Banh Vinh (@apacheservices68)
"""
12222026 The crop box of the v2 preview. v1 can only draw a new box; here the box is moved by dragging inside it, resized
by its eight handles, and a new one is drawn by dragging outside it. A chosen ratio is kept in all three.
"""
from PyQt6.QtCore import QPoint, QRect, Qt, pyqtSignal

from app.ui.components.crop.crop_overlay_widget import CropOverlayWidget
from app.ui_v2 import crop_geometry as geometry

GRIP = 9  # pixels of the screen around a handle
CURSORS = {(-1, -1): Qt.CursorShape.SizeFDiagCursor, (1, 1): Qt.CursorShape.SizeFDiagCursor,
           (1, -1): Qt.CursorShape.SizeBDiagCursor, (-1, 1): Qt.CursorShape.SizeBDiagCursor,
           (-1, 0): Qt.CursorShape.SizeHorCursor, (1, 0): Qt.CursorShape.SizeHorCursor,
           (0, -1): Qt.CursorShape.SizeVerCursor, (0, 1): Qt.CursorShape.SizeVerCursor}


class CropOverlayV2(CropOverlayWidget):
    drag_finished = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.ratio = None  # width / height, or None: free
        self._drag = None  # ("move" / "draw" / a handle, point at the press, box at the press)

    @property
    def dragging(self) -> bool:
        return self._drag is not None

    def to_video(self, point: QPoint) -> QPoint:
        return QPoint(round(point.x() * self.video_width / max(1, self.width())),
                      round(point.y() * self.video_height / max(1, self.height())))

    def part_at(self, point: QPoint):
        """What a press at this point takes hold of: a handle, "move" inside the box, "draw" elsewhere."""
        box = self.get_display_crop_rect()
        if box.isEmpty():
            return "draw"
        near = []
        for sx, sy in geometry.HANDLES:
            x = box.x() + (sx + 1) * box.width() / 2
            y = box.y() + (sy + 1) * box.height() / 2
            distance = max(abs(point.x() - x), abs(point.y() - y))
            if distance <= GRIP:
                near.append((distance, (sx, sy)))
        if near:
            return min(near)[1]
        return "move" if box.contains(point) else "draw"

    def show_box(self, box: QRect):
        """Set the box and tell the page, which fills the fields and the rulers."""
        self.set_crop_rect(box)
        self.crop_rect_changed.emit(box)

    # ----- mouse: other buttons and moves without a drag go to the container (1:1 mode) -----
    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton or self.video_width <= 1:
            event.ignore()
            return
        self._drag = (self.part_at(event.pos()), self.to_video(event.pos()), QRect(self.crop_rect))

    def mouseMoveEvent(self, event):
        if self._drag is None:
            part = self.part_at(event.pos())
            self.setCursor(CURSORS.get(part, Qt.CursorShape.SizeAllCursor if part == "move"
                                       else Qt.CursorShape.CrossCursor))
            event.ignore()
            return
        part, start, box = self._drag
        point, size = self.to_video(event.pos()), (self.video_width, self.video_height)
        if part == "move":
            self.show_box(geometry.moved(box, point.x() - start.x(), point.y() - start.y(), *size))
        elif part == "draw":
            if (point - start).manhattanLength() >= geometry.MIN_SIDE:  # a plain click keeps the box
                self.show_box(geometry.drawn(start, point, self.ratio, *size))
        else:
            self.show_box(geometry.resized(box, part, point, self.ratio, *size))

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            event.ignore()
            return
        if self._drag is not None:
            self._drag = None
            self.drag_finished.emit()

    def reset_ui(self):
        self._drag = None
        super().reset_ui()
