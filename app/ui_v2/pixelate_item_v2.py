# Author: Banh Vinh (@apacheservices68)
"""
12222026 The frame of a pixelate area on the v2 preview: the v1 item, drawn with a white edge around the red lines and a
dark plate behind the size, so it is seen on a red or a busy picture too. Moving, turning and the export are v1's.
"""
from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QFontMetricsF, QPen

from app.ui.overlay.pixelate_overlay_item import HANDLE, PixelateOverlayItem

EDGE = 6  # width of the white line; the red one drawn over it is 2


class PixelateItemV2(PixelateOverlayItem):
    def paint(self, painter, option, widget=None):
        pen = QPen(QColor("white"), EDGE)
        pen.setCosmetic(True)  # the same width at every zoom, like the red line
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(QRectF(0, 0, self._w, self._h))
        quarter = HANDLE / 4
        for corner in self._corners():
            painter.drawRect(QRectF(corner.x() - quarter, corner.y() - quarter, 2 * quarter, 2 * quarter))

        font = QFont()
        font.setPixelSize(16)  # as v1 draws the size
        width = QFontMetricsF(font).horizontalAdvance(f"{int(round(self._w))}x{int(round(self._h))}")
        plate = QRectF(HANDLE - 4, HANDLE / 2, min(width + 8, max(0.0, self._w - 2 * HANDLE + 8)), 24)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 190))
        painter.drawRoundedRect(plate, 3, 3)
        super().paint(painter, option, widget)
