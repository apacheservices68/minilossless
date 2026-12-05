# Author: Banh Vinh (@apacheservices68)
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton

from app.core.constants import UI_LAYOUT


def icon_label(icon, tooltip, field):
    """Emoji label for a form row; hovering the label or the input shows the name."""
    label = QLabel(icon)
    label.setToolTip(tooltip)
    field.setToolTip(tooltip)
    return label


def action_row(*buttons):
    """Centered row of action buttons."""
    row = QHBoxLayout()
    row.addStretch()
    for button in buttons:
        row.addWidget(button)
    row.addStretch()
    return row


class IconButton(QPushButton):
    """Button showing only an emoji, with the function name in the tooltip.

    `states` maps a logical text (e.g. "Play"/"Pause") to (icon, tooltip), so existing code
    that calls setText() with words keeps working as before.
    """

    def __init__(self, text, tooltip="", states=None, parent=None):
        super().__init__(parent)
        self._states = states or {}
        self.setFixedSize(*UI_LAYOUT.BUTTON_SIZE)
        self.setToolTip(tooltip)
        self.setText(text)

    def setText(self, text):
        if text in self._states:
            icon, tooltip = self._states[text]
            self.setToolTip(tooltip)
            text = icon
        super().setText(text)
