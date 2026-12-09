# Author: Banh Vinh (@apacheservices68)
from PyQt6.QtCore import QTime, pyqtSignal
from PyQt6.QtWidgets import QGridLayout, QGroupBox, QLabel, QLineEdit, QTimeEdit

from app.core.i18n import _
from app.services import subtitle_service
from app.ui.components.icon_button import IconButton

TIME_FORMAT = "HH:mm:ss.zzz"


def to_qtime(seconds: float) -> QTime:
    return QTime(0, 0).addMSecs(int(round(max(0.0, seconds) * 1000)))


def to_seconds(time: QTime) -> float:
    return time.msecsSinceStartOfDay() / 1000.0


class RightEditBlockWidget(QGroupBox):
    """
    Edit the selected line: start, end (arrows, typed, or taken from the playhead) and text.
    12062026 Every change is sent with the row it belongs to, so it can never land on another line.
    """

    line_edited = pyqtSignal(int, object)  # row, SubtitleLine
    playhead_requested = pyqtSignal(str)  # "start" or "end"

    def __init__(self, parent=None):
        super().__init__(_("Edit Line"), parent)
        self._line = None
        self._row = -1
        self.init_ui()
        self.set_line(None)

    def init_ui(self):
        layout = QGridLayout(self)
        self.time_start = self._make_time_edit()
        self.time_end = self._make_time_edit()
        self.btn_start_now = IconButton("⏱️", _("Use the playhead as the start"))
        self.btn_end_now = IconButton("⏱️", _("Use the playhead as the end"))
        # 12092026 Single-line input: the old multi-line box took too much room
        self.txt_text = QLineEdit()
        self.txt_text.setPlaceholderText(_("Subtitle text"))
        self.btn_update = IconButton("✔️", _("Update the line"))

        layout.addWidget(QLabel(_("Start")), 0, 0)
        layout.addWidget(self.time_start, 0, 1)
        layout.addWidget(self.btn_start_now, 0, 2)
        layout.addWidget(QLabel(_("End")), 1, 0)
        layout.addWidget(self.time_end, 1, 1)
        layout.addWidget(self.btn_end_now, 1, 2)
        layout.addWidget(QLabel(_("Text")), 2, 0)
        layout.addWidget(self.txt_text, 2, 1)
        layout.addWidget(self.btn_update, 2, 2)
        layout.setColumnStretch(1, 1)

        self.time_start.timeChanged.connect(lambda _time: self._on_time_changed("start"))
        self.time_end.timeChanged.connect(lambda _time: self._on_time_changed("end"))
        # 12092026 textEdited fires only on user typing, so showing a line never rewrites it
        self.txt_text.textEdited.connect(self._commit_text)
        self.txt_text.returnPressed.connect(self.flush)
        self.btn_start_now.clicked.connect(lambda: self.playhead_requested.emit("start"))
        self.btn_end_now.clicked.connect(lambda: self.playhead_requested.emit("end"))
        self.btn_update.clicked.connect(self.flush)

    @staticmethod
    def _make_time_edit() -> QTimeEdit:
        edit = QTimeEdit()
        edit.setDisplayFormat(TIME_FORMAT)
        # 12062026 Off: typing "12" must not count as a time before the user has finished
        edit.setKeyboardTracking(False)
        edit.setToolTip(_("Type a time or use the arrows; it is saved when you press Enter or leave the box"))
        return edit

    def set_line(self, line, row: int = -1):
        """Show a line (or nothing). No signal is sent."""
        self._line = line
        self._row = row
        self._show(line)
        for widget in (self.time_start, self.time_end, self.txt_text, self.btn_start_now, self.btn_end_now,
                       self.btn_update):
            widget.setEnabled(line is not None)

    def _show(self, line):
        for widget in (self.time_start, self.time_end, self.txt_text):
            widget.blockSignals(True)
        self.time_start.setTime(to_qtime(line.start if line else 0.0))
        self.time_end.setTime(to_qtime(line.end if line else 0.0))
        # 12092026 A multi-line text is shown on one line here
        shown = line.text.replace("\n", " ") if line else ""
        if self.txt_text.text() != shown:
            self.txt_text.setText(shown)
        for widget in (self.time_start, self.time_end, self.txt_text):
            widget.blockSignals(False)

    def set_time(self, which: str, seconds: float):
        (self.time_start if which == "start" else self.time_end).setTime(to_qtime(seconds))

    def focus_text(self):
        self.txt_text.setFocus()
        self.txt_text.selectAll()

    def flush(self):
        """Take whatever is typed in the time boxes now."""
        self.time_start.interpretText()
        self.time_end.interpretText()
        self.txt_text.setFocus()

    def _on_time_changed(self, which: str):
        if self._line is None:
            return
        edit = self.time_start if which == "start" else self.time_end
        line = subtitle_service.retime(self._line, which, to_seconds(edit.time()))
        self._emit(line.start, line.end, line.text)

    def _commit_text(self, text: str):
        if self._line is not None:
            self._emit(self._line.start, self._line.end, text)

    def _emit(self, start, end, text):
        # 12092026 A text change keeps the word times (spread over the same span), so the highlight survives a typo fix
        line = subtitle_service.SubtitleLine(start, end, self._line.text, self._line.words)
        self._line = subtitle_service.retext(line, text) if text != line.text else line
        self._show(self._line)
        self.line_edited.emit(self._row, self._line)

    def reset_ui(self):
        self.set_line(None)
