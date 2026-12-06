# Author: Banh Vinh (@apacheservices68)
"""Rulers around the crop preview: round steps, labels in line with their ticks, and the full video size at the end."""
from PyQt6.QtWidgets import QWidget
from PyQt6.QtCore import Qt, QRectF
from PyQt6.QtGui import QPainter, QPen, QFont, QColor

H_THICKNESS = 34   # height of the horizontal ruler
V_THICKNESS = 46   # width of the vertical ruler
MAJOR_TICK = 10
MINOR_TICK = 5
LABEL_GAP = 8      # smallest gap between two labels, in pixels
MIN_MAJOR_PX = {Qt.Orientation.Horizontal: 70, Qt.Orientation.Vertical: 36}

BACKGROUND = QColor("#262626")
BASELINE = QColor("#7a7a7a")
TEXT = QColor("#cfcfcf")
ACCENT = QColor("#ffd400")  # the same yellow as the crop box


def nice_step(max_value: int, length_px: int, min_px: int) -> int:
    """Smallest 1/2/5 x 10^n step whose ticks are at least min_px apart on screen."""
    wanted = max_value * min_px / max(length_px, 1)
    magnitude = 1
    while True:
        for mantissa in (1, 2, 5):
            if mantissa * magnitude >= wanted:
                return mantissa * magnitude
        magnitude *= 10


def minor_step(step: int, length_px: int, max_value: int) -> int:
    """Ticks between the labelled ones; 0 when they would be too close to draw."""
    divisions = 4 if str(step).startswith("2") else 5  # 200 -> 50, 100 -> 20, 500 -> 100
    sub = step // divisions
    if sub < 1 or sub * length_px / max(max_value, 1) < 4:
        return 0
    return sub


def layout_labels(max_value: int, length_px: int, measure, extent: float, min_px: int):
    """
    Which values get a label, and where it starts along the ruler (a list of (value, start, is_end)).
    The last label is always the full size of the video: labels that would touch it are dropped.
    """
    step = nice_step(max_value, length_px, min_px)
    values = list(range(0, max_value + 1, step))
    end_value = max_value
    if values and values[-1] == end_value:
        values.pop()

    def start_of(value):
        size = measure(str(value))
        position = value / max(max_value, 1) * (length_px - 1)
        return min(max(position - size / 2, 0), max(extent - size, 0)), size

    labels = []
    last_end = -LABEL_GAP
    for value in values:
        start, size = start_of(value)
        if start >= last_end + LABEL_GAP:
            labels.append((value, start, False))
            last_end = start + size
    end_start, _ = start_of(end_value)
    labels = [(v, s, False) for v, s, _ in labels if s + measure(str(v)) + LABEL_GAP <= end_start]
    labels.append((end_value, end_start, True))
    return labels


class RulerWidget(QWidget):
    def __init__(self, orientation=Qt.Orientation.Horizontal, parent=None):
        super().__init__(parent)
        self.orientation = orientation
        self.max_value = 1920
        self.range = None  # (start, end) of the crop box, in video pixels
        if orientation == Qt.Orientation.Horizontal:
            self.setFixedHeight(H_THICKNESS)
        else:
            self.setFixedWidth(V_THICKNESS)

    def set_max_value(self, value):
        self.max_value = value if value > 0 else 1920
        self.update()

    def set_range(self, start, end):
        """Highlight the part of the ruler that the crop box covers."""
        self.range = (start, end) if end > start else None
        self.update()

    def clear_range(self):
        self.range = None
        self.update()

    def _to_px(self, value, length):
        return value / max(self.max_value, 1) * (length - 1)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), BACKGROUND)
        horizontal = self.orientation == Qt.Orientation.Horizontal
        length = self.width() if horizontal else self.height()
        thickness = self.height() if horizontal else self.width()
        font = QFont("Arial", 8)
        painter.setFont(font)
        metrics = painter.fontMetrics()
        measure = metrics.horizontalAdvance if horizontal else (lambda text: metrics.height())

        self._draw_range(painter, length, thickness, horizontal)
        self._draw_ticks(painter, length, thickness, horizontal)
        self._draw_labels(painter, length, thickness, horizontal, font, measure, metrics)

    def _draw_range(self, painter, length, thickness, horizontal):
        if not self.range:
            return
        start = self._to_px(self.range[0], length)
        end = self._to_px(self.range[1], length)
        fill = QColor(ACCENT)
        fill.setAlpha(55)
        rect = QRectF(start, 0, end - start, thickness) if horizontal else QRectF(0, start, thickness, end - start)
        painter.fillRect(rect, fill)
        painter.setPen(QPen(ACCENT, 1))
        for edge in (start, end):
            if horizontal:
                painter.drawLine(int(edge), 0, int(edge), thickness)
            else:
                painter.drawLine(0, int(edge), thickness, int(edge))

    def _draw_ticks(self, painter, length, thickness, horizontal):
        painter.setPen(QPen(BASELINE, 1))
        # The baseline sits on the side that faces the video
        if horizontal:
            painter.drawLine(0, thickness - 1, length, thickness - 1)
        else:
            painter.drawLine(thickness - 1, 0, thickness - 1, length)

        step = nice_step(self.max_value, length, MIN_MAJOR_PX[self.orientation])
        sub = minor_step(step, length, self.max_value)
        if sub:
            for value in range(0, self.max_value + 1, sub):
                self._tick(painter, self._to_px(value, length), thickness, MINOR_TICK, horizontal)
        for value in list(range(0, self.max_value + 1, step)) + [self.max_value]:
            self._tick(painter, self._to_px(value, length), thickness, MAJOR_TICK, horizontal)

    @staticmethod
    def _tick(painter, position, thickness, size, horizontal):
        p = int(round(position))
        if horizontal:
            painter.drawLine(p, thickness - 1 - size, p, thickness - 1)
        else:
            painter.drawLine(thickness - 1 - size, p, thickness - 1, p)

    def _draw_labels(self, painter, length, thickness, horizontal, font, measure, metrics):
        labels = layout_labels(self.max_value, length, measure, length, MIN_MAJOR_PX[self.orientation])
        for value, start, is_end in labels:
            bold = QFont(font)
            bold.setBold(is_end)
            painter.setFont(bold)
            painter.setPen(ACCENT if is_end else TEXT)
            text = str(value)
            if horizontal:
                width = painter.fontMetrics().horizontalAdvance(text)
                painter.drawText(QRectF(start, 0, width + 2, thickness - MAJOR_TICK - 3),
                                 Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, text)
            else:
                painter.drawText(QRectF(0, start, thickness - MAJOR_TICK - 4, metrics.height()),
                                 Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, text)
