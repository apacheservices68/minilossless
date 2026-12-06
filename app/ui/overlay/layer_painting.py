# Author: Banh Vinh (@apacheservices68)
"""Paint a shape at the painter's opacity as one flat layer.

Drawing an outline and a fill one after the other at a low opacity lets the outline show through the
fill. Here the shape is first drawn fully opaque into a temporary layer, then the layer is blended once.
"""
import math
from typing import Callable

from PyQt6.QtCore import QRectF
from PyQt6.QtGui import QImage, QPainter

# 12062026 Above this the difference is invisible, so the layer is skipped
_OPAQUE = 0.999


def paint_as_layer(painter: QPainter, rect: QRectF, draw: Callable[[QPainter], None]) -> None:
    """Call draw(painter) so that the result looks the same at any opacity, apart from being fainter.

    rect must contain everything draw() paints, in the painter's current coordinates.
    """
    opacity = painter.opacity()
    if opacity >= _OPAQUE:
        draw(painter)
        return

    # 12062026 The layer has the pixel size the shape has on the device, so it stays sharp when scaled
    transform = painter.worldTransform()
    scale_x = math.hypot(transform.m11(), transform.m12())
    scale_y = math.hypot(transform.m21(), transform.m22())
    width = max(1, math.ceil(rect.width() * scale_x))
    height = max(1, math.ceil(rect.height() * scale_y))

    layer = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
    layer.fill(0)
    layer_painter = QPainter(layer)
    layer_painter.setRenderHints(painter.renderHints())
    layer_painter.scale(width / rect.width(), height / rect.height())
    layer_painter.translate(-rect.topLeft())
    draw(layer_painter)
    layer_painter.end()

    painter.save()
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    painter.drawImage(rect, layer)
    painter.restore()
