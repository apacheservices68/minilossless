# Author: Banh Vinh (@apacheservices68)
import os

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QAbstractItemView, QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPushButton, QVBoxLayout,
)

from app.core.i18n import _
from app.services import merge_service, original_file_service

VIDEO_FILTER = "Video Files (*.mp4 *.mkv *.avi *.mov *.flv *.webm *.ts);;All Files (*)"


class MergeListDialog(QDialog):
    """Pick the files to merge and put them in order."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("Merge Videos"))
        self.setMinimumSize(560, 380)
        self.output_path = ""
        self.check_compat = True

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(_("Files are joined one after the other, in this order. Drag to reorder.")))

        self.list = QListWidget()
        self.list.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.list.model().rowsMoved.connect(self.update_state)
        layout.addWidget(self.list, 1)

        row = QHBoxLayout()
        for text, slot in ((_("Add files"), self.add_files), (_("Up"), lambda: self.move(-1)),
                           (_("Down"), lambda: self.move(1)), (_("Sort A→Z"), self.sort_by_name),
                           (_("Remove"), self.remove_selected), (_("Clear"), self.clear_all)):
            button = QPushButton(text)
            button.clicked.connect(slot)
            row.addWidget(button)
        layout.addLayout(row)

        buttons = QDialogButtonBox()
        self.btn_merge = buttons.addButton(_("Merge files"), QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton(_("Cancel"), QDialogButtonBox.ButtonRole.RejectRole).clicked.connect(self.reject)
        self.btn_merge.clicked.connect(self.open_confirm)
        layout.addWidget(buttons)
        self.update_state()

    def paths(self) -> list[str]:
        return [self.list.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.list.count())]

    def add_paths(self, paths):
        known = set(self.paths())
        for path in paths:
            if path in known:
                continue
            item = QListWidgetItem(os.path.basename(path))
            item.setToolTip(path)
            item.setData(Qt.ItemDataRole.UserRole, path)
            self.list.addItem(item)
            known.add(path)
        self.update_state()

    def add_files(self):
        paths, _filter = QFileDialog.getOpenFileNames(self, _("Select Video Files to Merge"), "", VIDEO_FILTER)
        self.add_paths(paths)

    def move(self, step):
        rows = sorted((self.list.row(i) for i in self.list.selectedItems()), reverse=step > 0)
        for row in rows:
            target = row + step
            if 0 <= target < self.list.count() and not self.list.item(target).isSelected():
                self.list.insertItem(target, self.list.takeItem(row))
                self.list.item(target).setSelected(True)
        self.update_state()

    def sort_by_name(self):
        self.refill(sorted(self.paths(), key=lambda p: os.path.basename(p).lower()))

    def refill(self, paths):
        self.list.clear()
        self.add_paths(paths)

    def remove_selected(self):
        for item in self.list.selectedItems():
            self.list.takeItem(self.list.row(item))
        self.update_state()

    def clear_all(self):
        self.list.clear()
        self.update_state()

    def update_state(self, *args):
        self.btn_merge.setEnabled(self.list.count() >= 2)

    def open_confirm(self):
        dialog = MergeConfirmDialog(self.paths(), self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.output_path = dialog.output_path()
            self.accept()


class MergeConfirmDialog(QDialog):
    """Last step before processing: compatibility check and the output file."""

    def __init__(self, paths, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("Merge/concatenate files"))
        self.setMinimumWidth(560)
        self.paths = paths

        layout = QVBoxLayout(self)
        note = QLabel(_("The files are joined in series, one after the other. All files must have exactly "
                        "the same codecs and codec parameters (fps, resolution, etc.)."))
        note.setWordWrap(True)
        layout.addWidget(note)

        self.list = QListWidget()
        self.list.setMaximumHeight(160)
        for index, path in enumerate(paths, 1):
            self.list.addItem(f"{index}. {os.path.basename(path)}")
        layout.addWidget(self.list)

        self.lbl_result = QLabel()
        self.lbl_result.setWordWrap(True)
        self.lbl_result.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.lbl_result)

        layout.addWidget(QLabel(_("Output file:")))
        out_row = QHBoxLayout()
        self.txt_output = QLineEdit(merge_service.default_output_path(paths))
        btn_browse = QPushButton(_("Browse..."))
        btn_browse.clicked.connect(self.browse)
        out_row.addWidget(self.txt_output, 1)
        out_row.addWidget(btn_browse)
        layout.addLayout(out_row)

        buttons = QHBoxLayout()
        self.chk_check = QCheckBox(_("Check compatibility"))
        self.chk_check.setChecked(True)
        self.chk_check.toggled.connect(self.run_check)
        btn_cancel = QPushButton(_("Cancel"))
        btn_cancel.clicked.connect(self.reject)
        self.btn_ok = QPushButton(_("Merge files"))
        self.btn_ok.setDefault(True)
        self.btn_ok.clicked.connect(self.apply)
        buttons.addWidget(self.chk_check)
        buttons.addStretch(1)
        buttons.addWidget(btn_cancel)
        buttons.addWidget(self.btn_ok)
        layout.addLayout(buttons)
        self.run_check(True)

    def output_path(self) -> str:
        return self.txt_output.text().strip()

    def run_check(self, enabled):
        for row in range(self.list.count()):
            self.list.item(row).setText(f"{row + 1}. {os.path.basename(self.paths[row])}")
            self.list.item(row).setToolTip("")
        if not enabled:
            self.lbl_result.setText(_("Compatibility was not checked."))
            return
        problems = merge_service.check_compatibility(self.paths)
        for row, issues in enumerate(problems):
            item = self.list.item(row)
            item.setText(f"{row + 1}. {os.path.basename(self.paths[row])}   {'⚠' if issues else '✓'}")
            item.setToolTip("\n".join(issues))
        if any(problems):
            lines = [f"{os.path.basename(self.paths[i])}: {'; '.join(p)}" for i, p in enumerate(problems) if p]
            self.lbl_result.setText(_("A mismatch was detected in at least one file. You may proceed, "
                                      "but the resulting file might not be playable.") + "\n" + "\n".join(lines))
        else:
            self.lbl_result.setText(_("All files are compatible."))

    def browse(self):
        path, _filter = QFileDialog.getSaveFileName(self, _("Save Merged Video As"), self.output_path())
        if path:
            self.txt_output.setText(path)

    def apply(self):
        output = self.output_path()
        if not output:
            return
        if any(original_file_service.is_same_file(p, output) for p in self.paths):
            QMessageBox.warning(self, _("Warning"), _("The output file must not be one of the input files."))
            return
        if os.path.exists(output):
            answer = QMessageBox.question(self, _("Overwrite?"),
                                          _("This file already exists. Overwrite it?\n{path}").format(path=output),
                                          QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                          QMessageBox.StandardButton.No)
            if answer != QMessageBox.StandardButton.Yes:
                return
        self.accept()
