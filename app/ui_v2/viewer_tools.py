# Author: Banh Vinh (@apacheservices68)
"""12222026 Small buttons beside the time of every v2 player: they show a state of the shared engine and change it."""
from PyQt6.QtWidgets import QPushButton

from app.core.i18n import _


def set_active(button: QPushButton, active: bool):
    """Light the button up. The style sheet reads the property only when it polishes the widget."""
    button.setProperty("active", active)
    button.style().unpolish(button)
    button.style().polish(button)


class ZoomButton(QPushButton):
    """Shows how the picture is drawn now, "Fit" or "1:1"; a click changes to the other."""

    def __init__(self, engine, parent=None):
        super().__init__(parent)
        self.setProperty("tool", True)
        self.setToolTip(_("Fit: the whole picture. 1:1: one pixel of the video is one pixel of the screen, to check the "
                          "details; drag the picture or turn the wheel to move it. The exported video is not changed."))
        engine.zoom_changed.connect(self.show_zoom)
        self.clicked.connect(lambda _checked=False: engine.set_actual_size(not engine.actual_size))
        self.show_zoom(engine.actual_size)

    def show_zoom(self, actual: bool):
        self.setText("1:1" if actual else _("Fit"))
        set_active(self, actual)


class SpeedButton(QPushButton):
    """The playback speed ("1.5x"). A click goes back to the normal speed."""

    def __init__(self, engine, parent=None):
        super().__init__(parent)
        self.setProperty("tool", True)
        self.setToolTip(_("Playback speed: ] faster, [ slower. Click to go back to 1x. The exported video is not changed."))
        engine.speed_changed.connect(self.show_speed)
        self.clicked.connect(lambda _checked=False: engine.set_speed(1.0))
        self.show_speed(engine.speed)

    def show_speed(self, speed: float):
        self.setText(f"{speed:.1f}x")
        set_active(self, speed != 1.0)
