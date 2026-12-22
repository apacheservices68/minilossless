# Author: Banh Vinh (@apacheservices68)
"""
12212026 Rulers of the v2 Crop page, styled like the rulers of Figma / Premiere: flat dark strip, thin ticks, quiet
labels, the crop span lit in the accent colour and its two edges tagged with their value.
The tick and label placement is the v1 code (RulerWidget); only the painting is new.
"""
from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPen

from app.ui.components.crop.ruler_widget import (
    MAJOR_TICK, MIN_MAJOR_PX, MINOR_TICK, RulerWidget, layout_labels, minor_step, nice_step,
)
from app.ui_v2.theme import COLORS

TAG_PAD = 4


class RulerV2(RulerWidget):
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        painter.fillRect(self.rect(), QColor(COLORS["bar"]))
        horizontal = self.orientation == Qt.Orientation.Horizontal
        length = self.width() if horizontal else self.height()
        thickness = self.height() if horizontal else self.width()
        font = QFont(self.font())
        font.setPixelSize(10)
        painter.setFont(font)
        metrics = painter.fontMetrics()
        measure = metrics.horizontalAdvance if horizontal else (lambda text: metrics.height())

        self._draw_span(painter, length, thickness, horizontal)
        self._draw_scale(painter, length, thickness, horizontal, measure, metrics)
        self._draw_tags(painter, length, thickness, horizontal, metrics)

    def _draw_span(self, painter, length, thickness, horizontal):
        if not self.range:
            return
        start, end = (self._to_px(v, length) for v in self.range)
        fill = QColor(COLORS["accent"])
        fill.setAlpha(46)
        rect = QRectF(start, 0, end - start, thickness) if horizontal else QRectF(0, start, thickness, end - start)
        painter.fillRect(rect, fill)

    def _draw_scale(self, painter, length, thickness, horizontal, measure, metrics):
        tick = QColor(COLORS["dim"])
        faint = QColor(COLORS["border_field"])
        painter.setPen(QPen(QColor(COLORS["border"]), 1))
        if horizontal:
            painter.drawLine(0, thickness - 1, length, thickness - 1)
        else:
            painter.drawLine(thickness - 1, 0, thickness - 1, length)
        step = nice_step(self.max_value, length, MIN_MAJOR_PX[self.orientation])
        sub = minor_step(step, length, self.max_value)
        if sub:
            painter.setPen(QPen(faint, 1))
            for value in range(0, self.max_value + 1, sub):
                self._tick(painter, self._to_px(value, length), thickness, MINOR_TICK, horizontal)
        painter.setPen(QPen(tick, 1))
        for value in list(range(0, self.max_value + 1, step)) + [self.max_value]:
            self._tick(painter, self._to_px(value, length), thickness, MAJOR_TICK + 2, horizontal)

        # Labels sit beside their tick, as in Figma: right of it on the top ruler, left of it on the side ruler
        tags = [rect for _text, rect in self._tag_rects(length, thickness, horizontal, metrics)]
        for value, start, is_end in layout_labels(self.max_value, length, measure, length,
                                                  MIN_MAJOR_PX[self.orientation]):
            painter.setPen(QColor(COLORS["muted"]))
            text = str(value)
            width = metrics.horizontalAdvance(text)
            # A label that would run under a tag is left out: the tag already says the number there
            box = (QRectF(start, 0, width + 2, thickness) if horizontal
                   else QRectF(0, start, thickness, metrics.height()))
            if any(box.adjusted(-3, -3, 3, 3).intersects(tag) for tag in tags):
                continue
            if horizontal:
                painter.drawText(QRectF(start, 2, width + 2, thickness - MAJOR_TICK - 6),
                                 Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, text)
            else:
                painter.drawText(QRectF(0, start, thickness - MAJOR_TICK - 6, metrics.height()),
                                 Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, text)

    def _tag_rects(self, length, thickness, horizontal, metrics):
        """(value, rect) of the two crop-edge tags: the first sits before its edge, the second after it."""
        if not self.range:
            return []
        tags = []
        for index, value in enumerate(self.range):
            edge = self._to_px(value, length)
            text = str(value)
            w = metrics.horizontalAdvance(text) + TAG_PAD * 2
            h = metrics.height() + 2
            if horizontal:
                x = edge - w - 1 if index == 0 else edge + 1
                rect = QRectF(min(max(x, 0), length - w), (thickness - h) / 2 - 3, w, h)
            else:
                rect = QRectF((thickness - w) / 2 - 1, edge - h - 1 if index == 0 else edge + 1, w, h)
                rect.moveTop(min(max(rect.top(), 0), length - h))
            tags.append((text, rect))
        return tags

    def _draw_tags(self, painter, length, thickness, horizontal, metrics):
        accent = QColor(COLORS["accent"])
        painter.setPen(QPen(accent, 1))
        for value in (self.range or ()):
            edge = int(self._to_px(value, length))
            painter.drawLine(*((edge, 0, edge, thickness) if horizontal else (0, edge, thickness, edge)))
        for text, rect in self._tag_rects(length, thickness, horizontal, metrics):
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(accent)
            painter.drawRoundedRect(rect, 3, 3)
            painter.setPen(QColor("white"))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)
