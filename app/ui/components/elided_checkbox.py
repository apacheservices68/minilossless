# Author: Banh Vinh (@apacheservices68)
from PyQt6.QtCore import QSize, Qt
from PyQt6.QtWidgets import QCheckBox, QSizePolicy, QStyle, QStyleOptionButton, QStylePainter


class ElidedCheckBox(QCheckBox):
    """Check box that shortens its text with "..." when the row is too narrow; the tooltip keeps the full text."""

    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)

    def minimumSizeHint(self):
        # 13122026 Room for the indicator, the icon and a few letters only
        hint = super().sizeHint()
        return QSize(self.fontMetrics().horizontalAdvance("W" * 3) + 24, hint.height())

    def paintEvent(self, event):
        option = QStyleOptionButton()
        self.initStyleOption(option)
        available = self.style().subElementRect(QStyle.SubElement.SE_CheckBoxContents, option, self).width()
        option.text = self.fontMetrics().elidedText(self.text(), Qt.TextElideMode.ElideRight, available)
        QStylePainter(self).drawControl(QStyle.ControlElement.CE_CheckBox, option)
