from PyQt6.QtWidgets import QPushButton


class IconButton(QPushButton):
    """Nút chỉ hiện emoji, tên chức năng nằm trong tooltip.

    `states` ánh xạ text logic (vd "Play"/"Pause") sang (icon, tooltip), để code
    đang gọi setText() bằng chữ vẫn hoạt động nguyên như cũ.
    """

    def __init__(self, text, tooltip="", states=None, parent=None):
        super().__init__(parent)
        self._states = states or {}
        self.setMinimumWidth(44)
        self.setToolTip(tooltip)
        self.setText(text)

    def setText(self, text):
        if text in self._states:
            icon, tooltip = self._states[text]
            self.setToolTip(tooltip)
            text = icon
        super().setText(text)
