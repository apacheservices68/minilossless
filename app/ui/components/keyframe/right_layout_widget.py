# Author: Banh Vinh (@apacheservices68)
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QLabel, QVBoxLayout, QWidget

from app.core.constants import UI_LAYOUT
from app.core.i18n import _

from .right_keyframes_block_widget import RightKeyframesBlockWidget
from .right_layers_block_widget import RightLayersBlockWidget
from .right_props_block_widget import RightPropsBlockWidget


class RightLayoutWidget(QWidget):
    """Function column of the keyframe tab: layers, keyframes, properties, then the log console."""

    def __init__(self, parent=None):
        super().__init__(parent)
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)

        self.layers_block = RightLayersBlockWidget()
        self.keyframes_block = RightKeyframesBlockWidget()
        self.props_block = RightPropsBlockWidget()

        self.apply_button = self.keyframes_block.btn_apply  # 12072026 The export button is on the keyframe row

        for block in (self.layers_block, self.keyframes_block, self.props_block):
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
