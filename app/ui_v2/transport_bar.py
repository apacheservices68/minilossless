# Author: Banh Vinh (@apacheservices68)
"""
12222026 The row under the video: time, play and segment buttons, sound. In a narrow window it folds into two rows, so
the window still fits a small laptop screen; in a wide one it stays a single row and leaves the height to the video.
"""
from PyQt6.QtCore import QSize, Qt
from PyQt6.QtWidgets import QGridLayout, QHBoxLayout, QWidget

SPACING = 6


class TransportBar(QWidget):
    def __init__(self, time, keys, sound, parent=None):
        """Three lists of widgets: left, middle and right part of the row."""
        super().__init__(parent)
        self.parts = [self._part(widgets) for widgets in (time, keys, sound)]
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(10, 4, 10, 8)
        self.grid.setHorizontalSpacing(2 * SPACING)
        self.grid.setVerticalSpacing(SPACING)
        self.grid.setColumnStretch(1, 1)
        self.folded = None
        self.arrange(False)

    @staticmethod
    def _part(widgets) -> QWidget:
        part = QWidget()
        part.setObjectName("clear")
        row = QHBoxLayout(part)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(SPACING)
        for widget in widgets:
            row.addWidget(widget)
        return part

    def _widths(self) -> list:
        return [part.sizeHint().width() for part in self.parts]

    def _frame(self) -> int:
        margins = self.grid.contentsMargins()
        return margins.left() + margins.right()

    def full_width(self) -> int:
        """Width that one row needs."""
        return sum(self._widths()) + 2 * self.grid.horizontalSpacing() + self._frame()

    def arrange(self, folded: bool):
        if folded == self.folded:
            return
        self.folded = folded
        time, keys, sound = self.parts
        for part in self.parts:
            self.grid.removeWidget(part)
        if folded:
            self.grid.addWidget(keys, 0, 0, 1, 3, Qt.AlignmentFlag.AlignHCenter)
            self.grid.addWidget(time, 1, 0)
            self.grid.addWidget(sound, 1, 2)
        else:
            self.grid.addWidget(time, 0, 0)
            self.grid.addWidget(keys, 0, 1, Qt.AlignmentFlag.AlignLeft)
            self.grid.addWidget(sound, 0, 2)
        self.updateGeometry()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.arrange(event.size().width() < self.full_width())

    def minimumSizeHint(self) -> QSize:
        """The folded width: the window may shrink to it whatever the arrangement is now."""
        time, keys, sound = self._widths()
        width = max(keys, time + sound + 2 * self.grid.horizontalSpacing()) + self._frame()
        return QSize(width, super().minimumSizeHint().height())
