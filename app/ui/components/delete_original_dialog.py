# Author: Banh Vinh (@apacheservices68)
import os

from PyQt6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QLabel, QVBoxLayout
from PyQt6.QtCore import Qt

from app.core.i18n import _


class DeleteOriginalDialog(QDialog):
    """Ask what to do with the source video before the processed one replaces it."""

    def __init__(self, source_path, output_path: str, parent=None):
        super().__init__(parent)
        # 12062026 source_path may also be a list of files (merge)
        if not isinstance(source_path, str):
            source_path = "\n".join(source_path)
        self.setWindowTitle(_("Delete Original File?"))
        self.delete_original = False

        layout = QVBoxLayout(self)
        message = QLabel(_(
            "Processing finished. The new video will be loaded:\n{output}\n\n"
            "Do you want to delete the original file?\n{source}\n\n"
            "Deleted files are moved to the system trash."
        ).format(output=os.path.basename(output_path), source=source_path))
        message.setTextFormat(Qt.TextFormat.PlainText)
        message.setWordWrap(True)
        message.setMinimumWidth(460)
        layout.addWidget(message)

        self.chk_delete_data = QCheckBox(_("Also delete its data (project .json file)"))
        self.chk_remember = QCheckBox(_("Remember my choice (do not ask again)"))
        layout.addWidget(self.chk_delete_data)
        layout.addWidget(self.chk_remember)

        buttons = QDialogButtonBox()
        self.btn_delete = buttons.addButton(_("Delete Original"), QDialogButtonBox.ButtonRole.DestructiveRole)
        self.btn_keep = buttons.addButton(_("Keep Original"), QDialogButtonBox.ButtonRole.AcceptRole)
        self.btn_delete.setAutoDefault(False)
        # 12052026 Enter must never delete anything
        self.btn_keep.setDefault(True)
        self.btn_delete.clicked.connect(lambda: self._answer(True))
        self.btn_keep.clicked.connect(lambda: self._answer(False))
        layout.addWidget(buttons)

    def _answer(self, delete_original: bool):
        self.delete_original = delete_original
        self.accept()

    @property
    def delete_data(self) -> bool:
        return self.delete_original and self.chk_delete_data.isChecked()

    @property
    def remember(self) -> bool:
        # 12052026 Closing the dialog (Esc) is not an answer worth remembering
        return self.result() == QDialog.DialogCode.Accepted and self.chk_remember.isChecked()
