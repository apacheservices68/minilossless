# Author: Banh Vinh (@apacheservices68)
from PyQt6.QtWidgets import QLabel, QWidget, QVBoxLayout
from .right_rotate_block_widget import RightRotateBlockWidget
from .right_resize_block_widget import RightResizeBlockWidget
from .right_speed_block_widget import RightSpeedBlockWidget
from .right_periodic_cut_block_widget import RightPeriodicCutBlockWidget
from .right_stabilize_block_widget import RightStabilizeBlockWidget
from PyQt6.QtCore import Qt

from app.core.constants import UI_LAYOUT
from app.core.i18n import _

class RightLayoutWidget(QWidget):
    """
    A widget that arranges the rotate and resize control blocks vertically.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()

    def init_ui(self):
        """
        Initializes the user interface by arranging child widgets.
        """
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)

        self.rotate_block = RightRotateBlockWidget()
        self.resize_block = RightResizeBlockWidget()
        self.speed_block = RightSpeedBlockWidget()
        self.cut_block = RightPeriodicCutBlockWidget()
        self.stabilize_block = RightStabilizeBlockWidget()

        main_layout.addWidget(self.rotate_block)
        main_layout.addWidget(self.resize_block)
        main_layout.addWidget(self.speed_block)
        main_layout.addWidget(self.cut_block)
        main_layout.addWidget(self.stabilize_block)
        self.lbl_progress_status = QLabel(_("Idle"))
        self.lbl_progress_status.setText(_("Idle"))
        self.lbl_progress_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        main_layout.addWidget(self.lbl_progress_status)

        # Slot for the Global Log Console (MainWindow moves it here while this tab is open)
        self.log_slot = QVBoxLayout()
        main_layout.addLayout(self.log_slot, 1)

        self.setLayout(main_layout)
        self.setFixedWidth(UI_LAYOUT.RIGHT_COLUMN_WIDTH)

    def reset_ui(self):
        """
        Resets the UI of all child control blocks.
        """
        self.rotate_block.reset_ui()
        self.resize_block.reset_ui()
        self.speed_block.reset_ui()
        self.cut_block.reset_ui()
        self.stabilize_block.reset_ui()
        self.lbl_progress_status.setText(_("Idle"))
