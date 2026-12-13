# Author: Banh Vinh (@apacheservices68)
from PyQt6.QtCore import QEvent, Qt
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import QSlider, QStyle, QStyleOptionSlider, QWidget


class TimelineSegmentOverlay(QWidget):
    """
    Transparent layer on top of a QSlider timeline. It tints the parts that will be removed
    and draws a faint line where every kept segment starts. Mouse events go through to the slider.
    """

    def __init__(self, slider: QSlider):
        super().__init__(slider)
        self._slider = slider
        self._duration_ms = 0
        self._keep_ranges = []  # (start, end) in seconds
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        slider.installEventFilter(self)
        self.setGeometry(slider.rect())
        self.hide()

    def set_data(self, duration_ms: int, keep_ranges: list):
        self._duration_ms = duration_ms
        self._keep_ranges = keep_ranges
        self.setVisible(bool(keep_ranges) and duration_ms > 0)
        self.raise_()
        self.update()

    def eventFilter(self, obj, event):
        if obj is self._slider and event.type() == QEvent.Type.Resize:
            self.setGeometry(self._slider.rect())
        return super().eventFilter(obj, event)

    def _track(self):
        """Left x and width in which the slider handle centre travels."""
        option = QStyleOptionSlider()
        self._slider.initStyleOption(option)
        style = self._slider.style()
        groove = style.subControlRect(QStyle.ComplexControl.CC_Slider, option, QStyle.SubControl.SC_SliderGroove, self._slider)
        handle = style.subControlRect(QStyle.ComplexControl.CC_Slider, option, QStyle.SubControl.SC_SliderHandle, self._slider)
        return groove.x() + handle.width() / 2, max(1, groove.width() - handle.width()), groove

    def paintEvent(self, event):
        if self._duration_ms <= 0 or not self._keep_ranges:
            return
        left, width, groove = self._track()
        total = self._duration_ms / 1000.0

        def x_at(seconds):
            return left + min(1.0, max(0.0, seconds / total)) * width

        painter = QPainter(self)
        top, height = self.rect().top(), self.rect().height()
        dim = QColor(0, 0, 0, 55)  # removed part: black at ~0.2 opacity
        edge = QColor(255, 255, 255, 70)
        previous_end = 0.0
        for start, end in self._keep_ranges:
            if start > previous_end:
                painter.fillRect(int(x_at(previous_end)), top, max(1, int(x_at(start) - x_at(previous_end))), height, dim)
            painter.setPen(edge)
            painter.drawLine(int(x_at(start)), top, int(x_at(start)), top + height)
            previous_end = end
        if previous_end < total:
            painter.fillRect(int(x_at(previous_end)), top, max(1, int(x_at(total) - x_at(previous_end))), height, dim)
        painter.end()
