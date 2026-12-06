# Author: Banh Vinh (@apacheservices68)
import os
from typing import Optional

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QImage, QImageReader, QPainter, QPainterPath, QPolygonF, QTransform
from PyQt6.QtWidgets import QGraphicsItem

from app.ui.overlay import quad_geometry as geometry
from app.ui.overlay.overlay_item import OverlayItem
from app.ui.overlay.transform_box import TransformBox


class ImageOverlayItem(OverlayItem, QGraphicsItem):
    """A picture whose four corners can be moved freely (scale, rotate, skew, perspective).

    The item stays at the origin of the scene and keeps its corners as scene coordinates in `quad()`,
    so what it paints is exactly where the corners are. TransformBox, its child, edits those corners.
    """

    kind = "image"

    def __init__(self, image: QImage, path: str = ""):
        super().__init__()
        self.path = path
        self.opacity_val = 1.0
        self._image = image
        self._quad = geometry.rect_quad(0, 0, image.width(), image.height())
        self._transform = QTransform()
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges)
        self._update_transform()
        self._box = TransformBox(self)

    @classmethod
    def from_file(cls, path: str) -> Optional["ImageOverlayItem"]:
        reader = QImageReader(path)
        reader.setAutoTransform(True)  # honour the orientation stored by cameras
        image = reader.read()
        if image.isNull():
            return None
        return cls(image.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied), path)

    @classmethod
    def from_state(cls, state: dict) -> Optional["ImageOverlayItem"]:
        path = state.get("path", "")
        item = cls.from_file(path) if os.path.isfile(path) else None
        if item is None:
            return None
        values = state.get("quad") or []
        if len(values) == 8:
            item.set_quad([QPointF(float(values[i]), float(values[i + 1])) for i in range(0, 8, 2)])
        item.apply_properties({"opacity": state.get("opacity", 1.0)})
        return item

    def place_in(self, frame: QRectF, fraction: float = 0.3) -> None:
        """Center the picture in the frame, at most `fraction` of its width and height."""
        scale = min(frame.width() * fraction / self._image.width(),
                    frame.height() * fraction / self._image.height())
        width, height = self._image.width() * scale, self._image.height() * scale
        center = frame.center()
        self.set_quad(geometry.rect_quad(center.x() - width / 2, center.y() - height / 2, width, height))

    # --- Quad (the TransformBox target interface) ---
    def quad(self) -> geometry.Quad:
        return list(self._quad)

    def set_quad(self, quad: geometry.Quad) -> bool:
        """Move the corners. Returns False, and changes nothing, when the new shape is not acceptable."""
        if len(quad) != 4 or not geometry.is_valid(quad):
            return False
        self.prepareGeometryChange()
        self._quad = list(quad)
        self._update_transform()
        self._box.sync()
        self.update()
        return True

    def _update_transform(self) -> None:
        source = QPolygonF(geometry.rect_quad(0, 0, self._image.width(), self._image.height()))
        transform = QTransform()
        if QTransform.quadToQuad(source, QPolygonF(self._quad), transform):
            self._transform = transform

    # --- QGraphicsItem ---
    def boundingRect(self) -> QRectF:
        return QPolygonF(self._quad).boundingRect().adjusted(-2, -2, 2, 2)

    def shape(self) -> QPainterPath:
        path = QPainterPath()
        path.addPolygon(QPolygonF(self._quad))
        path.closeSubpath()
        return path

    def paint(self, painter, option, widget=None):
        self.paint_overlay(painter)

    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemSelectedHasChanged:
            self._box.sync()
        return super().itemChange(change, value)

    # --- OverlayItem ---
    def paint_overlay(self, painter: QPainter) -> None:
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setTransform(self._transform, True)
        painter.drawImage(0, 0, self._image)
        painter.restore()

    def list_label(self) -> str:
        return "🖼️ " + os.path.basename(self.path)

    def to_state(self) -> dict:
        return {
            'path': self.path,
            'quad': [value for p in self._quad for value in (float(p.x()), float(p.y()))],
            'opacity': self.opacity_val,
        }

    def editor_properties(self) -> dict:
        return {'opacity': self.opacity_val}

    def apply_properties(self, properties: dict) -> None:
        if 'opacity' in properties:
            self.opacity_val = properties['opacity']
            self.setOpacity(self.opacity_val)
