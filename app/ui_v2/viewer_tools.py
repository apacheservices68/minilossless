# Author: Banh Vinh (@apacheservices68)
"""12222026 Small buttons beside the time of every v2 player: they show a state of the shared engine and change it."""
from PyQt6.QtWidgets import QPushButton

from app.core.i18n import _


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
        self.setProperty("active", speed != 1.0)
        self.style().unpolish(self)  # the style sheet reads the property only when it polishes
        self.style().polish(self)
