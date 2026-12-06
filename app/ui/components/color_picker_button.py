# Author: Banh Vinh (@apacheservices68)
from PyQt6.QtCore import QPoint, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QGuiApplication
from PyQt6.QtWidgets import QColorDialog, QFrame, QGridLayout, QPushButton

from app.core.i18n import _

PRESET_COLORS = ("#ffffff", "#000000", "#ff3b30", "#ffcc00", "#34c759", "#0a84ff", "#ff9500", "#ff2d92")
COLUMNS = 4


def _swatch_style(color: QColor) -> str:
    return f"background-color: {color.name()}; border: 1px solid #555555; border-radius: 3px;"


class ColorPalettePopup(QFrame):
    """A few ready colors and a button for any other color; closes as soon as one is chosen."""

    color_chosen = pyqtSignal(QColor)

    def __init__(self, current: QColor, parent=None):
        super().__init__(parent, Qt.WindowType.Popup)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self._current = current

        layout = QGridLayout(self)
        layout.setSpacing(4)
        for index, name in enumerate(PRESET_COLORS):
            swatch = QPushButton()
            swatch.setFixedSize(26, 26)
            swatch.setStyleSheet(_swatch_style(QColor(name)))
            swatch.setToolTip(name)
            swatch.clicked.connect(lambda _checked, value=name: self._choose(QColor(value)))
            layout.addWidget(swatch, index // COLUMNS, index % COLUMNS)

        custom = QPushButton(_("Other color..."))
        custom.clicked.connect(self._choose_custom)
        layout.addWidget(custom, 2, 0, 1, COLUMNS)

    def _choose(self, color: QColor):
        self.color_chosen.emit(color)
        self.close()

    def _choose_custom(self):
        self.close()
        # 12062026 The dialog brings its own screen color picker and a field for a hex code
        color = QColorDialog.getColor(self._current, self.parentWidget(), _("Select Color"))
        if color.isValid():
            self.color_chosen.emit(color)


class ColorPickerButton(QPushButton):
    """A small button showing a color. A click opens the quick palette; the choice is sent as a signal."""

    color_changed = pyqtSignal(QColor)

    def __init__(self, color="#ffffff", tooltip="", parent=None):
        super().__init__(parent)
        self._color = QColor(color)
        self.setFixedSize(34, 24)
        self.setToolTip(tooltip)
        self.clicked.connect(self._open_palette)
        self._refresh()

    def color(self) -> QColor:
        return QColor(self._color)

    def set_color(self, color, notify=False) -> None:
        """Show another color. The signal is sent only when `notify` is True."""
        color = QColor(color)
        if color == self._color:
            return
        self._color = color
        self._refresh()
        if notify:
            self.color_changed.emit(QColor(color))

    def _refresh(self) -> None:
        self.setStyleSheet(_swatch_style(self._color))

    def _open_palette(self) -> None:
        # 12062026 Not a child of the button, or it would inherit the button's colored background
        self._popup = ColorPalettePopup(self._color, self.window())
        self._popup.color_chosen.connect(lambda color: self.set_color(color, notify=True))
        point = self.mapToGlobal(QPoint(0, self.height()))
        self._popup.adjustSize()
        area = (QGuiApplication.screenAt(point) or QGuiApplication.primaryScreen()).availableGeometry()
        self._popup.move(min(point.x(), area.right() - self._popup.width()),
                         min(point.y(), area.bottom() - self._popup.height()))
        self._popup.show()
