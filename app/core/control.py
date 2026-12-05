# Author: Banh Vinh (@apacheservices68)
from PyQt6.QtCore import QObject, Qt
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QAbstractItemView, QAbstractSpinBox, QApplication, QComboBox, QPlainTextEdit, QTextEdit
)

from app.core.constants import KEYBOARD_SEEK, KEYBOARD_VOLUME

# Widgets that use Up/Down themselves: while one is focused, the volume is not changed
UP_DOWN_WIDGETS = (QAbstractItemView, QAbstractSpinBox, QComboBox, QPlainTextEdit, QTextEdit)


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


class KeyboardVolumeController(QObject):
    """Change the volume of a QMediaPlayer with the Up/Down keys.

    The shortcuts belong to `widget`, so only a visible player reacts.
    When the player has a volume `slider`, it is moved so the UI stays in sync.
    """

    def __init__(self, player, widget, slider=None, step=KEYBOARD_VOLUME.STEP_PERCENT):
        super().__init__(widget)
        self.player = player
        self.slider = slider
        self.step = step
        self.shortcuts = []
        self._init_shortcuts(widget)
        QApplication.instance().focusChanged.connect(self._on_focus_changed)

    def _init_shortcuts(self, widget):
        bindings = (
            (KEYBOARD_VOLUME.KEY_UP, self.volume_up),
            (KEYBOARD_VOLUME.KEY_DOWN, self.volume_down),
        )
        for key, handler in bindings:
            shortcut = QShortcut(QKeySequence(key), widget)
            shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
            shortcut.activated.connect(handler)
            self.shortcuts.append(shortcut)

    def _on_focus_changed(self, _old, new):
        for shortcut in self.shortcuts:
            shortcut.setEnabled(not isinstance(new, UP_DOWN_WIDGETS))

    def volume_up(self):
        self.change_by(self.step)

    def volume_down(self):
        self.change_by(-self.step)

    def change_by(self, offset):
        """Change the volume by offset percent, clamped to 0-100. No-op without media."""
        if self.player.duration() <= 0:
            return
        if self.slider is not None:
            self.slider.setValue(self.slider.value() + offset)
            return
        output = self.player.audioOutput()
        percent = round(output.volume() * 100) + offset
        output.setVolume(max(0, min(percent, 100)) / 100.0)

