# Author: Banh Vinh (@apacheservices68)
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QGroupBox, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from app.core.constants import UI_LAYOUT
from app.core.i18n import _
from app.ui.components.icon_button import IconButton

from .right_keyframes_block_widget import RightKeyframesBlockWidget
from .right_layers_block_widget import RightLayersBlockWidget
from .right_props_block_widget import RightPropsBlockWidget


class RightLayoutWidget(QWidget):
    """Function column of the keyframe tab: layers, keyframes, properties, export, then the log console."""

    def __init__(self, parent=None):
        super().__init__(parent)
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)

        self.layers_block = RightLayersBlockWidget()
        self.keyframes_block = RightKeyframesBlockWidget()
        self.props_block = RightPropsBlockWidget()

        self.apply_group = QGroupBox(_("Export"))
        apply_layout = QHBoxLayout(self.apply_group)
        self.lbl_note = QLabel(_("Re-encodes the video (not lossless)"))
        self.lbl_note.setWordWrap(True)
        self.apply_button = IconButton("🎬", _("Apply (draw the layers into a new video)"))
        apply_layout.addWidget(self.lbl_note, 1)
        apply_layout.addWidget(self.apply_button)

        for block in (self.layers_block, self.keyframes_block, self.props_block, self.apply_group):
            main_layout.addWidget(block)

        self.lbl_progress_status = QLabel(_("Idle"))
        self.lbl_progress_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        main_layout.addWidget(self.lbl_progress_status)

        # Slot for the Global Log Console (MainWindow moves it here while this tab is open)
        self.log_slot = QVBoxLayout()
        main_layout.addLayout(self.log_slot, 1)
        self.setFixedWidth(UI_LAYOUT.RIGHT_COLUMN_WIDTH)

    def reset_ui(self):
        self.layers_block.reset_ui()
        self.keyframes_block.reset_ui()
        self.props_block.reset_ui()
        self.apply_button.setEnabled(True)
        self.lbl_progress_status.setText(_("Idle"))
