# Author: Banh Vinh (@apacheservices68)
from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QGridLayout, QGroupBox, QLabel, QLineEdit, QPlainTextEdit

from app.core.i18n import _
from app.services import subtitle_service
from app.ui.components.icon_button import IconButton


class RightEditBlockWidget(QGroupBox):
    """Edit the selected line: start, end (typed or taken from the playhead) and text."""

    line_edited = pyqtSignal(object)  # SubtitleLine
    playhead_requested = pyqtSignal(str)  # "start" or "end"

    def __init__(self, parent=None):
        super().__init__(_("Edit Line"), parent)
        self._line = None
        self.init_ui()
        self.set_line(None)

    def init_ui(self):
        layout = QGridLayout(self)
        self.txt_start = QLineEdit()
        self.txt_end = QLineEdit()
        self.btn_start_now = IconButton("⏱️", _("Use the playhead as the start"))
        self.btn_end_now = IconButton("⏱️", _("Use the playhead as the end"))
        self.txt_text = QPlainTextEdit()
        self.txt_text.setPlaceholderText(_("Subtitle text (Enter makes a new row)"))
        self.txt_text.setFixedHeight(64)

        layout.addWidget(QLabel(_("Start")), 0, 0)
        layout.addWidget(self.txt_start, 0, 1)
        layout.addWidget(self.btn_start_now, 0, 2)
        layout.addWidget(QLabel(_("End")), 1, 0)
        layout.addWidget(self.txt_end, 1, 1)
        layout.addWidget(self.btn_end_now, 1, 2)
        layout.addWidget(QLabel(_("Text")), 2, 0)
        layout.addWidget(self.txt_text, 2, 1, 1, 2)
        layout.setColumnStretch(1, 1)

        self.txt_start.editingFinished.connect(self._commit_times)
        self.txt_end.editingFinished.connect(self._commit_times)
        self.txt_text.textChanged.connect(self._commit_text)
        self.btn_start_now.clicked.connect(lambda: self.playhead_requested.emit("start"))
        self.btn_end_now.clicked.connect(lambda: self.playhead_requested.emit("end"))

    def set_line(self, line):
        """Show a line (or nothing). No signal is sent."""
        self._line = line
        for widget in (self.txt_start, self.txt_end, self.txt_text):
            widget.blockSignals(True)
        self.txt_start.setText(subtitle_service.format_time(line.start) if line else "")
        self.txt_end.setText(subtitle_service.format_time(line.end) if line else "")
        if not line or self.txt_text.toPlainText() != line.text:
            self.txt_text.setPlainText(line.text if line else "")
        for widget in (self.txt_start, self.txt_end, self.txt_text):
            widget.blockSignals(False)
            widget.setEnabled(line is not None)
        self.btn_start_now.setEnabled(line is not None)
        self.btn_end_now.setEnabled(line is not None)

    def set_time(self, which: str, seconds: float):
        (self.txt_start if which == "start" else self.txt_end).setText(subtitle_service.format_time(seconds))
        self._commit_times()

    def focus_text(self):
        self.txt_text.setFocus()
        self.txt_text.selectAll()

    def _commit_times(self):
        if self._line is None:
            return
        try:
            start = subtitle_service.parse_time(self.txt_start.text())
            end = subtitle_service.parse_time(self.txt_end.text())
        except ValueError:
            # 12062026 A typo restores the last good times instead of breaking the line
            self.set_line(self._line)
            return
        if end - start < subtitle_service.MIN_DURATION:
            self.set_line(self._line)
            return
        self._emit(start, end, self._line.text)

    def _commit_text(self):
        if self._line is not None:
            self._emit(self._line.start, self._line.end, self.txt_text.toPlainText())

    def _emit(self, start, end, text):
        self._line = subtitle_service.SubtitleLine(start, end, text)
        self.line_edited.emit(self._line)

    def reset_ui(self):
        self.set_line(None)
