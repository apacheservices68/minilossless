# Author: Banh Vinh (@apacheservices68)
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QGroupBox, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from app.core.constants import UI_LAYOUT
from app.core.i18n import _
from app.ui.components.icon_button import IconButton
from .right_edit_block_widget import RightEditBlockWidget
from .right_source_block_widget import RightSourceBlockWidget
from .right_style_block_widget import RightStyleBlockWidget


class RightLayoutWidget(QWidget):
    """Function column of the Subtitle tab: source, edit line, style, apply, then the log console."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)

        self.source_block = RightSourceBlockWidget()
        self.edit_block = RightEditBlockWidget()
        self.style_block = RightStyleBlockWidget()

        self.apply_group = QGroupBox(_("Burn Subtitles"))
        apply_layout = QHBoxLayout(self.apply_group)
        self.apply_button = IconButton("🎬", _("Apply (burn the subtitles into a new video)"))
        self.lbl_note = QLabel(_("Re-encodes the video (not lossless)"))
        self.lbl_note.setWordWrap(True)
        apply_layout.addWidget(self.lbl_note, 1)
        apply_layout.addWidget(self.apply_button)

        for block in (self.source_block, self.edit_block, self.style_block, self.apply_group):
            main_layout.addWidget(block)

        self.lbl_progress_status = QLabel(_("Idle"))
        self.lbl_progress_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        main_layout.addWidget(self.lbl_progress_status)

        # Slot for the Global Log Console (MainWindow moves it here while this tab is open)
        self.log_slot = QVBoxLayout()
        main_layout.addLayout(self.log_slot, 1)
        self.setFixedWidth(UI_LAYOUT.RIGHT_COLUMN_WIDTH)

    def reset_ui(self):
        self.source_block.reset_ui()
        self.edit_block.reset_ui()
        self.style_block.reset_ui()
        self.apply_button.setEnabled(True)
        self.lbl_progress_status.setText(_("Idle"))
