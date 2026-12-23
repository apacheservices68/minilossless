# Author: Banh Vinh (@apacheservices68)
"""12232026 The merge list of v1; vertical and horizontal videos together are stopped, with black bars as the way on."""
import os

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QMessageBox

from app.core.i18n import _
from app.services import framed_merge_service
from app.ui.components.merge_dialog import MergeListDialog
from app.ui_v2.output_names import dated_path

NAMES_SHOWN = 3


def short_list(paths: list[str]) -> str:
    names = ", ".join(os.path.basename(path) for path in paths[:NAMES_SHOWN])
    return names + (f" (+{len(paths) - NAMES_SHOWN})" if len(paths) > NAMES_SHOWN else "")


class MergeListDialogV2(MergeListDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.black_bars = False

    def open_confirm(self):
        self.black_bars = False
        horizontal, vertical = framed_merge_service.split_by_direction(self.paths())
        if not (horizontal and vertical):
            super().open_confirm()
        elif self.wants_black_bars(horizontal, vertical):
            self.black_bars = True
            self.output_path = dated_path(self.paths()[0], "Merged", ".mp4")
            self.accept()

    def wants_black_bars(self, horizontal, vertical) -> bool:
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle(_("Merge Videos"))
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setText(_("Cannot join: vertical and horizontal videos are mixed"))
        box.setInformativeText("\n".join((
            _("Horizontal: {names}").format(names=short_list(horizontal)),
            _("Vertical: {names}").format(names=short_list(vertical)), "",
            _("Joined as they are, the picture would lie on its side or be distorted."), "",
            _("If you still want to join them, choose \"Add black bars and join\": every video is fitted into the frame "
              "of the first one. The videos are encoded again, so it takes longer."))))
        add_bars = box.addButton(_("Add black bars and join"), QMessageBox.ButtonRole.AcceptRole)
        back = box.addButton(_("Back to the list"), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(back)
        box.setEscapeButton(back)
        box.exec()
        return box.clickedButton() is add_bars
