# Author: Banh Vinh (@apacheservices68)
"""12262026 What Python draws for a render: the texts and pictures at their final place, and the blur as a cut-out."""
import cv2
import numpy as np
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QImage, QPainter

from app.services import keyframe_renderer
from app.services import keyframe_service as kf
from app.services.render_service import Geometry, PipeLayout

EDGE = np.ones((5, 5), np.uint8)


def paint_items(items: list, size: tuple, geometry: Geometry = None, unit: tuple = (1.0, 1.0)) -> QImage:
    """
    The overlay items (in pixels of the source) on a transparent picture. With `geometry` they go where their place of
    the picture goes; the picture may be turned, but a text stays upright, because turning comes before writing.
    `unit`: pixels of the source in one unit of the scene the items live in.
    """
    image = QImage(*size, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    for item in items:
        painter.save()
        if geometry is not None:
            center = item.sceneTransform().mapRect(item.boundingRect()).center()
            before = center.x() * unit[0], center.y() * unit[1]
            x, y = geometry.turn(*before)
            painter.scale(*geometry.scale)
            painter.translate(x - before[0], y - before[1])
        painter.scale(*unit)
        painter.setTransform(item.sceneTransform(), True)
        painter.setOpacity(item.opacity())
        item.paint_overlay(painter)
        painter.restore()
    painter.end()
    return image


class LayerPainter(keyframe_renderer.FrameRenderer):
    """The keyframed layers of the export of their own page, at their final place."""

    def __init__(self, layers: list, layout: PipeLayout, geometry: Geometry = None):
        super().__init__(layers, *layout.source)
        self.size, self.geometry = layout.overlay, geometry

    def render(self, t: float) -> QImage:
        shown = []
        for layer in self.layers:
            item = self.items.get(layer.id)
            if item is not None and layer.keyframes and kf.visible_at(layer, t):
                keyframe_renderer.apply_values(layer, item, kf.values_at(layer, t))
                shown.append(item)
        return paint_items(shown, self.size, self.geometry)


def pixels(image: QImage) -> np.ndarray:
    return np.frombuffer(keyframe_renderer.to_bgra_bytes(image), np.uint8).reshape(image.height(), image.width(), 4)


def blur_cutout(before: np.ndarray, after: np.ndarray, target: np.ndarray):
    """Into `target` (BGRA): the blurred picture, visible only where it differs from the frame."""
    # OpenCV and not numpy: several times faster on a full HD frame
    changed = cv2.bitwise_not(cv2.inRange(cv2.absdiff(before, after), (0, 0, 0), (0, 0, 0)))
    # The whole picture: the colours next to the edge are mixed into it when they become YUV
    cv2.cvtColor(after, cv2.COLOR_BGR2BGRA, dst=target)
    cv2.insertChannel(cv2.dilate(changed, EDGE), target, 3)
