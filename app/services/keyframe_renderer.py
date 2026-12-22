# Author: Banh Vinh (@apacheservices68)
"""Draws the keyframed layers of one moment onto a transparent frame, with the same item code as the preview."""
import math

import cv2
import numpy as np
from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QImage, QPainter

from app.services import keyframe_service as kf
from app.ui.overlay.image_overlay_item import ImageOverlayItem
from app.ui.overlay.pixelate_overlay_item import PixelateOverlayItem
from app.ui.overlay.text_overlay_item import TextOverlayItem


def corners(values: dict) -> list:
    return [QPointF(values[f"q{2 * i}"], values[f"q{2 * i + 1}"]) for i in range(4)]


def font_points(size: float) -> int:
    """12062026 TextOverlayItem sizes its font in whole points, so an in-between size is rounded."""
    return max(int(kf.MIN_FONT_SIZE), int(round(size)))


def make_item(layer: kf.Layer):
    """The overlay item for a layer, or None when it cannot be made (e.g. the picture file is gone)."""
    values = layer.keyframes[0].values
    if layer.kind == kf.KIND_PIXELATE:
        return PixelateOverlayItem(values["w"], values["h"])
    if layer.kind == kf.KIND_TEXT:
        static = {**kf.TEXT_STATIC_DEFAULTS, **layer.static}
        return TextOverlayItem(
            text=static["text"], font_size=font_points(values["font_size"]), angle=values["angle"], opacity=values["opacity"],
            font_family=static["font_family"], color=static["color"], border_color=static["border_color"],
            border=static["border"])
    return ImageOverlayItem.from_file(layer.static.get("path", ""))


def apply_values(layer: kf.Layer, item, values: dict) -> None:
    """Put the values of one moment on the item."""
    if layer.kind == kf.KIND_PIXELATE:
        item.set_rect(values["x"], values["y"], values["w"], values["h"], values.get("angle", 0.0))
    elif layer.kind == kf.KIND_TEXT:
        item.setPos(values["x"], values["y"])
        item.update_style(font_size=font_points(values["font_size"]), angle=values["angle"],
                          opacity=values["opacity"])
    else:
        item.set_quad(corners(values))  # a shape that is not acceptable simply keeps the last good one
        item.apply_properties({"opacity": values["opacity"]})


class FrameRenderer:
    """
    Keeps one item per layer and moves it to where the layer is at time t. It makes its own items and never
    puts them in a scene, so it can run in a worker thread while the preview lives on the UI thread.
    """

    def __init__(self, layers: list, width: int, height: int):
        self.layers = layers
        self.width = width
        self.height = height
        self.pixelate = kf.pixelate_layers(layers)
        # A pixelate area is not drawn here; it is sent as a mask (see masks())
        self.items = {layer.id: make_item(layer) for layer in kf.drawn_layers(layers) if layer.keyframes}
        self._black = bytes(width * height * 4)

    def missing(self) -> list:
        """Layers that could not be built (their picture is gone); they are left out of every frame."""
        return [layer for layer in kf.drawn_layers(self.layers) if layer.keyframes and self.items.get(layer.id) is None]

    def masks(self, t: float) -> bytes:
        """
        12072026 One picture per pixelate area, stacked: white where the area is at time t, black elsewhere.
        The area is hidden (all black) outside its visible range.
        """
        pictures = []
        for layer in self.pixelate:
            if not kf.visible_at(layer, t):
                pictures.append(self._black)
                continue
            values = kf.values_at(layer, t)
            if values.get("angle", 0.0) % 360:
                pictures.append(self._turned_mask(values))
                continue
            left = max(0, min(self.width, int(round(values["x"]))))
            top = max(0, min(self.height, int(round(values["y"]))))
            right = max(left, min(self.width, int(round(values["x"] + values["w"]))))
            bottom = max(top, min(self.height, int(round(values["y"] + values["h"]))))
            picture = np.zeros((self.height, self.width, 4), dtype=np.uint8)
            picture[:, :, 3] = 255
            picture[top:bottom, left:right, :3] = 255
            pictures.append(picture.tobytes())
        return b"".join(pictures)

    def _turned_mask(self, values: dict) -> bytes:
        """12222026 The mask of an area turned around its centre (degrees, clockwise on screen, like QGraphicsItem)."""
        angle = math.radians(values["angle"])
        cos_a, sin_a = math.cos(angle), math.sin(angle)
        # A pixel index names the middle of a pixel, and OpenCV fills the outline too: hence the half pixels
        center_x, center_y = values["x"] + values["w"] / 2 - 0.5, values["y"] + values["h"] / 2 - 0.5
        half_w, half_h = (values["w"] - 1) / 2, (values["h"] - 1) / 2
        points = [(center_x + dx * cos_a - dy * sin_a, center_y + dx * sin_a + dy * cos_a)
                  for dx, dy in ((-half_w, -half_h), (half_w, -half_h), (half_w, half_h), (-half_w, half_h))]
        picture = np.zeros((self.height, self.width, 4), dtype=np.uint8)
        picture[:, :, 3] = 255
        shift = 3  # sub-pixel corners, so a slow turn does not step
        corners_fixed = np.array(points) * (1 << shift)
        cv2.fillConvexPoly(picture, np.round(corners_fixed).astype(np.int32), (255, 255, 255, 255), cv2.LINE_AA, shift)
        return picture.tobytes()

    def render(self, t: float) -> QImage:
        image = QImage(self.width, self.height, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        # Layers are stacked in list order: the first one is at the bottom
        for layer in self.layers:
            item = self.items.get(layer.id)
            if item is None or not kf.visible_at(layer, t) or not layer.keyframes:
                continue
            apply_values(layer, item, kf.values_at(layer, t))
            painter.save()
            painter.setTransform(item.sceneTransform(), True)
            painter.setOpacity(item.opacity())
            item.paint_overlay(painter)
            painter.restore()
        painter.end()
        return image


def to_bgra_bytes(image: QImage) -> bytes:
    """Straight (not premultiplied) BGRA, the layout FFmpeg's `bgra` raw format expects."""
    straight = image.convertToFormat(QImage.Format.Format_ARGB32)
    pointer = straight.constBits()
    pointer.setsize(straight.sizeInBytes())
    return bytes(pointer)
