# Author: Banh Vinh (@apacheservices68)
# app/ui/components/snapshot_widget.py
from PyQt6.QtWidgets import QWidget, QGroupBox, QHBoxLayout, QComboBox, QLineEdit

from app.ui.components.icon_button import IconButton

class SnapshotWidget(QWidget):
    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self.init_ui()

    def init_ui(self):
        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        group = QGroupBox("Capture Frames")
        layout = QHBoxLayout(group)
        main_layout.addWidget(group)


        self.btn_snapshot = IconButton("📸", "Capture frame")
        self.cb_snapshot_format = QComboBox()
        self.cb_snapshot_format.addItem("JPG", "jpg")
        self.cb_snapshot_format.addItem("PNG", "png")
        self.txt_snapshot_pattern = QLineEdit("[filename]_Frame_[timestamp].[ext]")
        self.cb_snapshot_format.setToolTip("Snapshot format")
        self.txt_snapshot_pattern.setToolTip("Snapshot file name pattern")

        layout.addWidget(self.btn_snapshot)
        layout.addWidget(self.cb_snapshot_format)
        layout.addWidget(self.txt_snapshot_pattern, 1)
