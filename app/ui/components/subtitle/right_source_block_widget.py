# Author: Banh Vinh (@apacheservices68)
from dataclasses import replace

from PyQt6.QtCore import QTimer, Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QAbstractItemView, QButtonGroup, QFileDialog, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QRadioButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from app.core.i18n import _
from app.services import subtitle_service
from app.ui.components.icon_button import IconButton
from .right_auto_caption_widget import AutoCaptionWidget


ROW_BREAK = " ⏎ "  # shown in the table instead of a new line


class LineTable(QTableWidget):
    """12062026 The line table. A drop only reports the two rows; the block moves the data itself."""

    row_moved = pyqtSignal(int, int)  # from row, to row

    def dropEvent(self, event):
        source = self.currentRow()
        target = self.rowAt(int(event.position().y()))
        if target < 0:
            target = self.rowCount() - 1
        # Ignored on purpose: Qt would otherwise move or delete the cells itself
        event.setDropAction(Qt.DropAction.IgnoreAction)
        event.accept()
        if source >= 0:
            self.row_moved.emit(source, target)


class RightSourceBlockWidget(QGroupBox):
    """Where the subtitle lines come from: typed in the table, or loaded from an .srt / .vtt file."""

    lines_changed = pyqtSignal()
    selection_changed = pyqtSignal(int)  # row, or -1
    add_requested = pyqtSignal()
    log_message = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(_("Subtitle Source"), parent)
        self._lines = []
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)

        mode_row = QHBoxLayout()
        self.radio_type = QRadioButton(_("Type text"))
        self.radio_file = QRadioButton(_("Load file"))
        self.radio_auto = QRadioButton(_("Auto caption"))
        self.radio_type.setChecked(True)
        group = QButtonGroup(self)
        group.addButton(self.radio_type)
        group.addButton(self.radio_file)
        group.addButton(self.radio_auto)
        mode_row.addWidget(self.radio_type)
        mode_row.addWidget(self.radio_file)
        mode_row.addWidget(self.radio_auto)
        mode_row.addStretch()
        layout.addLayout(mode_row)

        self.file_row = QWidget()
        file_layout = QHBoxLayout(self.file_row)
        file_layout.setContentsMargins(0, 0, 0, 0)
        self.txt_file = QLineEdit()
        self.txt_file.setReadOnly(True)
        self.txt_file.setPlaceholderText(_("Choose an .srt or .vtt file"))
        self.btn_browse = IconButton("📂", _("Browse subtitle file"))
        file_layout.addWidget(self.txt_file, 1)
        file_layout.addWidget(self.btn_browse)
        self.file_row.setVisible(False)
        layout.addWidget(self.file_row)

        self.auto_widget = AutoCaptionWidget()
        self.auto_widget.setVisible(False)
        layout.addWidget(self.auto_widget)

        self.table = LineTable(0, 3)
        self.table.setHorizontalHeaderLabels([_("Start"), _("End"), _("Text")])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        # 12102026 The row order is the user's own: a dragged row takes its time and look with it
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked)
        self.table.setDragEnabled(True)
        self.table.setAcceptDrops(True)
        self.table.setDropIndicatorShown(True)
        self.table.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.table.setToolTip(_("Double-click a cell to edit it, drag a row to move it"))
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.setMinimumHeight(150)
        layout.addWidget(self.table)

        buttons = self.buttons_row = QHBoxLayout()
        self.btn_add = IconButton("➕", _("Add a line at the playhead"))
        self.btn_delete = IconButton("🗑️", _("Delete the selected line"))
        self.btn_clear = IconButton("🧹", _("Remove all lines"))
        self.lbl_count = QLabel("")
        buttons.addWidget(self.btn_add)
        buttons.addWidget(self.btn_delete)
        buttons.addWidget(self.btn_clear)
        buttons.addStretch()
        buttons.addWidget(self.lbl_count)
        layout.addLayout(buttons)

        self.radio_file.toggled.connect(self.file_row.setVisible)
        self.radio_auto.toggled.connect(self.auto_widget.setVisible)
        self.btn_browse.clicked.connect(self.browse_file)
        self.btn_add.clicked.connect(self.add_requested.emit)
        self.btn_delete.clicked.connect(self.remove_selected)
        self.btn_clear.clicked.connect(self.clear)
        self.table.itemChanged.connect(self._on_cell_edited)
        self.table.row_moved.connect(self.move_row)
        self.table.itemSelectionChanged.connect(lambda: self.selection_changed.emit(self.selected_row()))
        self._update_state()

    # ---- state ----
    def lines(self) -> list:
        return list(self._lines)

    def selected_row(self) -> int:
        rows = self.table.selectionModel().selectedRows()
        return rows[0].row() if rows else -1

    def select_row(self, row: int):
        if 0 <= row < len(self._lines):
            self.table.selectRow(row)
        else:
            self.table.clearSelection()

    def set_lines(self, lines: list, select: int = -1):
        self._lines = list(lines)
        self._refresh_table(select)
        self.lines_changed.emit()

    def add_line(self, line, row: int = -1) -> int:
        """Insert above `row`, or by start time when no row is given; returns the row of the new line."""
        if not 0 <= row < len(self._lines):
            row = next((i for i, other in enumerate(self._lines) if other.start >= line.start), len(self._lines))
        self._lines.insert(row, line)
        self._refresh_table(row)
        self.lines_changed.emit()
        return row

    def update_line(self, row: int, line):
        if not 0 <= row < len(self._lines):
            return
        self._lines[row] = line
        self._refresh_table(row)
        self.lines_changed.emit()

    def fill_missing_styles(self, style):
        """12092026 Give a copy of `style` to every line that has none yet (new, loaded or from an old project)."""
        for index, line in enumerate(self._lines):
            if line.style is None:
                self._lines[index] = replace(line, style=replace(style))

    def set_line_style(self, row: int, style):
        """The look of one line changed. The table shows no style, so it is not rebuilt."""
        if 0 <= row < len(self._lines):
            self._lines[row] = replace(self._lines[row], style=replace(style))
            self.lines_changed.emit()

    def set_highlight_for_all(self, enabled: bool, color: str):
        """12092026 The word highlight is one choice for the whole video, so it goes to every line."""
        for index, line in enumerate(self._lines):
            if line.style is not None:
                self._lines[index] = replace(line, style=replace(line.style, highlight=enabled, highlight_color=color))
        if self._lines:
            self.lines_changed.emit()

    def apply_style_to_all(self, style) -> int:
        """12092026 One look for every line; each line keeps its own position. Returns how many lines changed."""
        for index, line in enumerate(self._lines):
            own = line.style or style
            self._lines[index] = replace(line, style=replace(style, pos_x=own.pos_x, pos_y=own.pos_y))
        if self._lines:
            self.lines_changed.emit()
        return len(self._lines)

    def remove_selected(self):
        row = self.selected_row()
        if row < 0:
            return
        del self._lines[row]
        self._refresh_table(min(row, len(self._lines) - 1))
        self.lines_changed.emit()

    def clear(self):
        if not self._lines:
            return
        self._lines = []
        self._refresh_table(-1)
        self.lines_changed.emit()

    def move_row(self, source: int, target: int):
        """12102026 Move a whole line (time, text, look, word times) to another row."""
        count = len(self._lines)
        if not (0 <= source < count and 0 <= target < count) or source == target:
            return
        lines = list(self._lines)
        lines.insert(target, lines.pop(source))
        self.set_lines(lines, target)

    def _on_cell_edited(self, item):
        """12062026 A typed cell becomes a line change. It runs after the signal, since it rebuilds the table."""
        row, column, value = item.row(), item.column(), item.text()
        QTimer.singleShot(0, lambda: self._apply_cell(row, column, value))

    def _apply_cell(self, row: int, column: int, value: str):
        if not 0 <= row < len(self._lines):
            return
        line = self._lines[row]
        try:
            if column == 2:
                text = value.replace(ROW_BREAK, "\n").strip()
                if not text:
                    raise ValueError(_("Line {number} has no text.").format(number=row + 1))
                line = subtitle_service.retext(line, text)
            else:
                line = subtitle_service.retime(line, "start" if column == 0 else "end",
                                               subtitle_service.parse_time(value))
        except ValueError as error:
            self.log_message.emit(str(error))
            self._refresh_table(row)  # shows the old value again
            return
        self.update_line(row, line)

    def browse_file(self):
        path, _filter = QFileDialog.getOpenFileName(
            self, _("Open subtitle file"), "", _("Subtitles (*.srt *.vtt)"))
        if path:
            self.load_file(path)

    def load_file(self, path: str) -> bool:
        try:
            lines = subtitle_service.load_subtitle_file(path)
        except (OSError, ValueError) as error:
            self.log_message.emit(_("Cannot load the subtitle file: {error}").format(error=error))
            return False
        self.txt_file.setText(path)
        self.set_lines(lines, 0)
        self.log_message.emit(_("Loaded {count} subtitle lines from: {path}").format(count=len(lines), path=path))
        return True

    # ---- table ----
    def _refresh_table(self, select: int):
        self.table.blockSignals(True)
        self.table.setRowCount(len(self._lines))
        for row, line in enumerate(self._lines):
            self.table.setItem(row, 0, QTableWidgetItem(subtitle_service.format_time(line.start)))
            self.table.setItem(row, 1, QTableWidgetItem(subtitle_service.format_time(line.end)))
            self.table.setItem(row, 2, QTableWidgetItem(line.text.replace("\n", ROW_BREAK)))
        if 0 <= select < len(self._lines):
            self.table.selectRow(select)
        else:
            self.table.clearSelection()
        self.table.blockSignals(False)
        self._update_state()
        self.selection_changed.emit(self.selected_row())

    def _update_state(self):
        self.lbl_count.setText(_("{count} lines").format(count=len(self._lines)))
        self.btn_delete.setEnabled(bool(self._lines))
        self.btn_clear.setEnabled(bool(self._lines))

    def reset_ui(self):
        self.radio_type.setChecked(True)
        self.auto_widget.reset_ui()
        self.txt_file.clear()
        self.set_lines([])
