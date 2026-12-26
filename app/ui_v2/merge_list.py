# Author: Banh Vinh (@apacheservices68)
"""12232026 The merge list of v1; vertical and horizontal videos together are stopped, with a frame as the way on."""
import os

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QMessageBox

from app.core.i18n import _
from app.services import framed_merge_service
from app.services.framed_merge_service import BLACK, SQUARE, WIDEST
from app.ui.components.merge_dialog import MergeListDialog
from app.ui_v2.output_names import dated_path

NAMES_SHOWN = 3


def short_list(paths: list[str]) -> str:
    names = ", ".join(os.path.basename(path) for path in paths[:NAMES_SHOWN])
    return names + (f" (+{len(paths) - NAMES_SHOWN})" if len(paths) > NAMES_SHOWN else "")


class MergeListDialogV2(MergeListDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.framing = ""  # 12252026 joined as they are
        self.cb_framing = QComboBox()
        self.cb_framing.addItem(_("Join as they are (no re-encode)"), "")
        self.cb_framing.addItem(_("Frame of the widest video, blurred sides"), WIDEST)
        self.cb_framing.addItem(_("Square frame, blurred sides"), SQUARE)
        self.cb_framing.addItem(_("Frame of the first video, black bars"), BLACK)
        self.cb_framing.setToolTip(_("For videos of different shapes, such as vertical and horizontal. "
                                     "A frame means the videos are encoded again, so it takes longer."))
        row = QHBoxLayout()
        row.addWidget(QLabel(_("Frame:")))
        row.addWidget(self.cb_framing, 1)
        self.layout().insertLayout(self.layout().count() - 1, row)  # above Merge files / Cancel

    def open_confirm(self):
        self.framing = self.cb_framing.currentData()
        if not self.framing:
            horizontal, vertical = framed_merge_service.split_by_direction(self.paths())
            if not (horizontal and vertical):
                super().open_confirm()
                return
            self.framing = self.ask_framing(horizontal, vertical)
        if self.framing:
            self.output_path = dated_path(self.paths()[0], "Merged", ".mp4")
            self.accept()

    def ask_framing(self, horizontal, vertical) -> str:
        """SQUARE, BLACK, or "" to go back to the list."""
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle(_("Merge Videos"))
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setText(_("Cannot join: vertical and horizontal videos are mixed"))
        box.setInformativeText("\n".join((
            _("Horizontal: {names}").format(names=short_list(horizontal)),
            _("Vertical: {names}").format(names=short_list(vertical)), "",
            _("Joined as they are, the picture would lie on its side or be distorted."), "",
            _("To join them anyway, choose a frame: a square with blurred sides, or the frame of the first video "
              "with black bars. The videos are encoded again, so it takes longer."))))
        blurred = box.addButton(_("Blur the sides and join"), QMessageBox.ButtonRole.AcceptRole)
        black = box.addButton(_("Add black bars and join"), QMessageBox.ButtonRole.AcceptRole)
        back = box.addButton(_("Back to the list"), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(back)
        box.setEscapeButton(back)
        box.exec()
        return {blurred: SQUARE, black: BLACK}.get(box.clickedButton(), "")
