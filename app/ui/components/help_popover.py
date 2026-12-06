# Author: Banh Vinh (@apacheservices68)
from typing import Sequence, Tuple

from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtWidgets import QFrame, QGridLayout, QLabel, QVBoxLayout


class HelpPopover(QFrame):
    """A small window with a title and a two-column list (gesture, what it does).

    It closes on a click anywhere else or on Escape. Texts are given by the caller, already translated.
    """

    def __init__(self, title: str, rows: Sequence[Tuple[str, str]], parent=None):
        super().__init__(parent, Qt.WindowType.Popup)
        self.setFrameShape(QFrame.Shape.StyledPanel)

        layout = QVBoxLayout(self)
        heading = QLabel(f"<b>{title}</b>")
        layout.addWidget(heading)

        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        for row, (gesture, action) in enumerate(rows):
            gesture_label = QLabel(f"<b>{gesture}</b>")
            gesture_label.setTextFormat(Qt.TextFormat.RichText)
            grid.addWidget(gesture_label, row, 0, Qt.AlignmentFlag.AlignTop)
            grid.addWidget(QLabel(action), row, 1)
        layout.addLayout(grid)

    def show_below(self, anchor) -> None:
        """Open under the anchor widget, moved back inside the screen when it would stick out."""
        self.adjustSize()
        point = anchor.mapToGlobal(QPoint(0, anchor.height()))
        screen = QGuiApplication.screenAt(point) or QGuiApplication.primaryScreen()
        area = screen.availableGeometry()
        x = min(point.x(), area.right() - self.width())
        y = point.y()
        if y + self.height() > area.bottom():
            y = anchor.mapToGlobal(QPoint(0, 0)).y() - self.height()
        self.move(max(area.left(), x), max(area.top(), y))
        self.show()
