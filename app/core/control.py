from PyQt6.QtCore import QObject, Qt
from PyQt6.QtGui import QKeySequence, QShortcut

from app.core.constants import KEYBOARD_SEEK


class KeyboardSeekController(QObject):
    """Seek a QMediaPlayer with the keyboard.

    The shortcuts belong to `widget`, so only a visible player reacts.
    """

    def __init__(self, player, widget, step_ms=KEYBOARD_SEEK.STEP_MS):
        super().__init__(widget)
        self.player = player
        self.step_ms = step_ms
        self._init_shortcuts(widget)

    def _init_shortcuts(self, widget):
        bindings = (
            (KEYBOARD_SEEK.KEY_BACKWARD, self.seek_backward),
            (KEYBOARD_SEEK.KEY_FORWARD, self.seek_forward),
        )
        for key, handler in bindings:
            shortcut = QShortcut(QKeySequence(key), widget)
            shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
            shortcut.activated.connect(handler)

    def seek_backward(self):
        self.seek_by(-self.step_ms)

    def seek_forward(self):
        self.seek_by(self.step_ms)

    def seek_by(self, offset_ms):
        """Move the playback position by offset_ms, clamped to the media length."""
        duration = self.player.duration()
        if duration <= 0:
            return
        target = self.player.position() + offset_ms
        self.player.setPosition(max(0, min(target, duration)))
