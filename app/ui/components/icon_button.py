from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton

from app.core.constants import UI_LAYOUT


def icon_label(icon, tooltip, field):
    """Nhãn emoji cho một dòng form; hover vào nhãn hoặc ô nhập đều hiện tên."""
    label = QLabel(icon)
    label.setToolTip(tooltip)
    field.setToolTip(tooltip)
    return label


def action_row(*buttons):
    """Hàng nút thao tác, căn giữa."""
    row = QHBoxLayout()
    row.addStretch()
    for button in buttons:
        row.addWidget(button)
    row.addStretch()
    return row


class IconButton(QPushButton):
    """Nút chỉ hiện emoji, tên chức năng nằm trong tooltip.

    `states` ánh xạ text logic (vd "Play"/"Pause") sang (icon, tooltip), để code
    đang gọi setText() bằng chữ vẫn hoạt động nguyên như cũ.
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
